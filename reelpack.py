#!/usr/bin/env python3
"""reelpack — short-video packaging CLI for humans and AI agents.

Local-first, zero-cloud packaging and QA for short-form video (Reels,
TikTok, Shorts), built on ffmpeg/ffprobe and Pillow:

  cover-first  Prepend a cover image as the opening frame(s), so platforms
               that default to frame 0 show your designed cover.
  probe        Inspect a local video: duration, aspect, fps, audio, cut
               pacing, and timestamped contact sheets.
  loudnorm     Two-pass EBU R128 loudness normalization (default -16 LUFS).
  qa-strip     Render a labeled frame strip for visual QA before posting.
  mcp          Minimal stdio MCP server exposing the same tools to agents.

Everything runs locally. No uploads, no API keys, no telemetry.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

__version__ = "0.1.0"

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".flv"}
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


class ReelpackError(RuntimeError):
    pass


def require(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise ReelpackError(
            f"'{tool}' not found on PATH. Install ffmpeg "
            "(macOS: brew install ffmpeg · Debian/Ubuntu: sudo apt install ffmpeg)."
        )
    return path


def run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def run_checked(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    r = run(cmd, timeout=timeout)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-5:]
        raise ReelpackError("command failed: " + " ".join(cmd[:2]) + " …\n" + "\n".join(tail))
    return r


def ffprobe_json(path: Path) -> dict:
    require("ffprobe")
    r = run_checked([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path),
    ])
    return json.loads(r.stdout)


def video_stream(info: dict) -> dict:
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            return s
    raise ReelpackError("no video stream found")


def audio_stream(info: dict) -> dict | None:
    for s in info.get("streams", []):
        if s.get("codec_type") == "audio":
            return s
    return None


def parse_fps(stream: dict) -> float:
    raw = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "30/1"
    try:
        num, den = raw.split("/")
        fps = int(num) / int(den) if int(den) else 30.0
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    return fps if fps > 0 else 30.0


def duration_of(info: dict) -> float:
    try:
        return float(info.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError):
        return 0.0


def aspect_label(w: int | None, h: int | None) -> str:
    if not w or not h:
        return "unknown"
    if h > w * 1.2:
        return f"portrait {w}x{h}"
    if w > h * 1.2:
        return f"landscape {w}x{h}"
    return f"square {w}x{h}"


# ---------------------------------------------------------------- cover-first

def cover_first(src: Path, cover: Path, out: Path, hold: float = 0.5,
                preset: str = "slow") -> Path:
    """Prepend `cover` for `hold` seconds; shift audio by the same amount.

    Adapted from video-packaging-koubo/scripts/cover_first.py: the cover is
    scaled/crop-filled to the source frame, audio is delayed and limited to
    ~-2 dBFS so AAC re-encoding keeps true peak at or below -1 dBTP.
    Silent sources are handled by synthesizing a matching silent track.
    Both video branches get setpts=PTS-STARTPTS: without it, concat can
    spin forever on some ffmpeg builds (verified on ffmpeg 9.1).
    """
    require("ffmpeg")
    for p, label in ((src, "source video"), (cover, "cover image")):
        if not p.is_file():
            raise ReelpackError(f"{label} not found: {p}")
    if hold <= 0:
        raise ReelpackError("--hold must be > 0 seconds")

    info = ffprobe_json(src)
    vs = video_stream(info)
    w, h = int(vs["width"]), int(vs["height"])
    fps = max(1, round(parse_fps(vs)))
    ms = round(hold * 1000)
    out.parent.mkdir(parents=True, exist_ok=True)

    cover_chain = (
        f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
        f"setsar=1,fps={fps},format=yuv420p,trim=duration={hold},setpts=PTS-STARTPTS[c];"
        f"[0:v]setsar=1,format=yuv420p,setpts=PTS-STARTPTS[m];"
        f"[c][m]concat=n=2:v=1:a=0[v]"
    )
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
           "-loop", "1", "-framerate", str(fps), "-t", str(hold), "-i", str(cover)]
    if audio_stream(info):
        total = duration_of(info) + hold
        fc = cover_chain + (
            f";[0:a]asetpts=PTS-STARTPTS,adelay={ms}:all=1,"
            f"alimiter=limit=0.79:level=false,apad,atrim=duration={total:.3f}[a]")
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]"]
    else:
        total = duration_of(info) + hold
        cmd += ["-f", "lavfi", "-t", f"{total:.3f}",
                "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-filter_complex", cover_chain, "-map", "[v]", "-map", "2:a",
                "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", "18",
            # -ac 2 is load-bearing: mono + 192k AAC exceeds the per-channel
            # bitrate cap and some ffmpeg builds spin instead of erroring.
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-ac", "2", "-ar", "48000",
            "-movflags", "+faststart", str(out)]
    run_checked(cmd)
    return out


# ---------------------------------------------------------------------- probe

def auto_frames(dur: float, requested: int) -> int:
    """Frame count for contact sheets: ~1 per 2s, clamped to 8–32, multiple of 4."""
    if requested and requested > 0:
        n = requested
    elif dur < 8:
        n = 8
    else:
        n = max(16, math.ceil(dur / 2))
    n = max(4, min(32, n))
    return int(math.ceil(n / 4) * 4)


def detect_cuts(path: Path, threshold: float = 0.2) -> list[float]:
    """Estimate hard-cut timestamps via scene-change detection.

    Crops to the centre band first so fixed title/subtitle bars do not
    register as cuts. Fast motion can still false-positive: treat the
    result as an estimate and verify against the contact sheet.
    """
    r = run(["ffmpeg", "-hide_banner", "-i", str(path), "-an", "-vf",
             f"crop=iw*0.9:ih*0.6:iw*0.05:ih*0.2,scale=160:-2,"
             f"select='gt(scene,{threshold})',showinfo",
             "-f", "null", "-"], timeout=300)
    cuts: list[float] = []
    for line in r.stderr.splitlines():
        if "showinfo" in line and "pts_time:" in line:
            try:
                t = float(line.split("pts_time:")[1].split()[0])
            except (IndexError, ValueError):
                continue
            if not cuts or t - cuts[-1] > 0.4:
                cuts.append(round(t, 1))
    return cuts


def make_sheet(path: Path, sheet: Path, start: float, step: float, k: int,
               width: int, font: str | None) -> bool:
    rows = math.ceil(k / 4)
    vf = f"fps={1 / step:.5f},scale={width}:-2"
    if font:
        vf += (f",drawtext=fontfile='{font}':text='%{{pts\\:hms\\:{start:.2f}}}':"
               "x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4")
    vf += f",tile=4x{rows}"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}",
           "-t", f"{step * k:.2f}", "-i", str(path),
           "-vf", vf, "-frames:v", "1", "-q:v", "3", str(sheet)]
    r = run(cmd)
    if (r.returncode != 0 or not sheet.exists()) and font:
        return make_sheet(path, sheet, start, step, k, width, None)
    return sheet.exists()


def probe(path: Path, out_dir: Path | None = None, frames_wanted: int = 0,
          detect: bool = True) -> dict:
    """Inspect a local video; optionally write contact sheets + probe.json."""
    require("ffmpeg")
    if not path.is_file():
        raise ReelpackError(f"video not found: {path}")
    info = ffprobe_json(path)
    vs, aus = video_stream(info), audio_stream(info)
    w, h = vs.get("width"), vs.get("height")
    dur = duration_of(info)
    result: dict = {
        "file": str(path),
        "duration_seconds": round(dur, 3),
        "width": w,
        "height": h,
        "aspect": aspect_label(w, h),
        "fps": round(parse_fps(vs), 3),
        "video_codec": vs.get("codec_name"),
        "audio_codec": aus.get("codec_name") if aus else None,
        "audio_channels": aus.get("channels") if aus else None,
        "size_bytes": path.stat().st_size,
    }
    if detect and dur > 0:
        cuts = detect_cuts(path)
        result["cuts_seconds"] = cuts
        result["cut_count"] = len(cuts)
        result["avg_seconds_per_cut"] = round(dur / (len(cuts) + 1), 1)
    if out_dir is not None and dur > 0:
        out_dir.mkdir(parents=True, exist_ok=True)
        frames_dir = out_dir / "frames"
        frames_dir.mkdir(exist_ok=True)
        n = auto_frames(dur, frames_wanted)
        step = (dur * 0.95) / n  # skip the last 5% (platform end cards)
        width = 320 if (h or 0) > (w or 0) else 480
        font = next((f for f in FONT_CANDIDATES if Path(f).exists()), None)
        sheets, seconds = [], []
        for c in range(math.ceil(n / 16)):
            k = min(16, n - c * 16)
            start = c * 16 * step
            sheet = frames_dir / f"{path.stem}-{c + 1}.jpg"
            if make_sheet(path, sheet, start, step, k, width, font):
                sheets.append(str(sheet))
                seconds.append([round(start + i * step, 1) for i in range(k)])
        result["contact_sheets"] = sheets
        result["frame_seconds"] = seconds
        (out_dir / "probe.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


# ------------------------------------------------------------------- loudnorm

def loudnorm(src: Path, out: Path, target: float = -16.0,
             true_peak: float = -1.0, lra: float = 11.0) -> dict:
    """Two-pass EBU R128 loudness normalization; video stream is copied."""
    require("ffmpeg")
    if not src.is_file():
        raise ReelpackError(f"source video not found: {src}")
    if not audio_stream(ffprobe_json(src)):
        raise ReelpackError(f"no audio stream to normalize: {src}")
    out.parent.mkdir(parents=True, exist_ok=True)

    measure = run_checked([
        "ffmpeg", "-hide_banner", "-i", str(src), "-vn", "-af",
        f"loudnorm=I={target}:TP={true_peak}:LRA={lra}:print_format=json",
        "-f", "null", "-",
    ])
    stats = None
    text = measure.stderr
    start = text.rfind("{")
    if start != -1:
        try:
            stats = json.loads(text[start:text.rfind("}") + 1])
        except json.JSONDecodeError:
            stats = None
    if not stats or "input_i" not in stats:
        raise ReelpackError("loudnorm measurement pass produced no stats")

    af = (
        f"loudnorm=I={target}:TP={true_peak}:LRA={lra}:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    run_checked([
        "ffmpeg", "-y", "-v", "error", "-i", str(src),
        "-map", "0:v?", "-map", "0:a:0", "-c:v", "copy",
        "-af", af, "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
        "-movflags", "+faststart", str(out),
    ])
    return {"output": str(out), "target_lufs": target, "true_peak_dbtp": true_peak,
            "measured_input": {k: stats[k] for k in
                               ("input_i", "input_tp", "input_lra", "input_thresh")}}


# ------------------------------------------------------------------- qa-strip

def qa_strip(src: Path, out: Path, frames: int = 12, cols: int = 4,
             thumb_width: int = 270) -> Path:
    """Extract evenly spaced frames and tile them with timestamp labels (PIL)."""
    require("ffmpeg")
    if not src.is_file():
        raise ReelpackError(f"source video not found: {src}")
    if frames < 1 or cols < 1:
        raise ReelpackError("--frames and --cols must be >= 1")
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as e:
        raise ReelpackError("Pillow is required for qa-strip: pip install Pillow") from e

    info = ffprobe_json(src)
    dur = duration_of(info)
    if dur <= 0:
        raise ReelpackError(f"could not read duration: {src}")
    # Sample inside the clip, avoiding the very first/last instants.
    times = [dur * (i + 0.5) / frames for i in range(frames)]

    font_path = next((f for f in FONT_CANDIDATES if Path(f).exists()), None)
    try:
        font = ImageFont.truetype(font_path, 20) if font_path else ImageFont.load_default()
    except OSError:
        font = ImageFont.load_default()

    thumbs: list = []
    with tempfile.TemporaryDirectory(prefix="reelpack-qa-") as tmp:
        for i, t in enumerate(times):
            frame = Path(tmp) / f"f{i:03d}.jpg"
            run_checked(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}",
                         "-i", str(src), "-frames:v", "1",
                         "-vf", f"scale={thumb_width}:-2", "-q:v", "3", str(frame)])
            if frame.exists():
                thumbs.append((t, Image.open(frame).convert("RGB").copy()))
    if not thumbs:
        raise ReelpackError("no frames could be extracted")

    cell_w = max(im.width for _, im in thumbs)
    cell_h = max(im.height for _, im in thumbs)
    label_h = 28
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * cell_w, rows * (cell_h + label_h)), (18, 18, 18))
    draw = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(thumbs):
        x, y = (i % cols) * cell_w, (i // cols) * (cell_h + label_h)
        sheet.paste(im, (x + (cell_w - im.width) // 2, y))
        draw.rectangle([x, y + cell_h, x + cell_w, y + cell_h + label_h], fill=(0, 0, 0))
        draw.text((x + 8, y + cell_h + 4), f"{t:.1f}s", fill=(255, 255, 255), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)
    return out


# ------------------------------------------------------------------------ MCP

MCP_TOOLS = [
    {"name": "probe_video",
     "description": "Inspect a local video: duration, aspect, fps, codecs, cut pacing, contact sheets.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "out_dir": {"type": "string"},
         "frames": {"type": "integer"}}, "required": ["path"]}},
    {"name": "cover_first",
     "description": "Prepend a cover image as the opening frame(s) of a video.",
     "inputSchema": {"type": "object", "properties": {
         "src": {"type": "string"}, "cover": {"type": "string"},
         "out": {"type": "string"}, "hold": {"type": "number"}},
         "required": ["src", "cover", "out"]}},
    {"name": "loudnorm",
     "description": "Two-pass EBU R128 loudness normalization (default -16 LUFS).",
     "inputSchema": {"type": "object", "properties": {
         "src": {"type": "string"}, "out": {"type": "string"},
         "target_lufs": {"type": "number"}}, "required": ["src", "out"]}},
    {"name": "qa_strip",
     "description": "Render a timestamp-labeled frame strip for visual QA.",
     "inputSchema": {"type": "object", "properties": {
         "src": {"type": "string"}, "out": {"type": "string"},
         "frames": {"type": "integer"}}, "required": ["src", "out"]}},
]


def mcp_call(name: str, args: dict) -> dict:
    if name == "probe_video":
        return probe(Path(args["path"]),
                     Path(args["out_dir"]) if args.get("out_dir") else None,
                     int(args.get("frames") or 0))
    if name == "cover_first":
        out = cover_first(Path(args["src"]), Path(args["cover"]), Path(args["out"]),
                          float(args.get("hold") or 0.5))
        return {"output": str(out)}
    if name == "loudnorm":
        return loudnorm(Path(args["src"]), Path(args["out"]),
                        float(args.get("target_lufs") or -16.0))
    if name == "qa_strip":
        out = qa_strip(Path(args["src"]), Path(args["out"]),
                       int(args.get("frames") or 12))
        return {"output": str(out)}
    raise ReelpackError(f"unknown tool: {name}")


def serve_mcp() -> int:
    """Minimal newline-delimited JSON-RPC MCP server over stdio."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        method, rid = req.get("method"), req.get("id")
        if rid is None:  # notification, e.g. notifications/initialized
            continue
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05",
                      "capabilities": {"tools": {}},
                      "serverInfo": {"name": "reelpack", "version": __version__}}
        elif method == "tools/list":
            result = {"tools": MCP_TOOLS}
        elif method == "tools/call":
            params = req.get("params") or {}
            try:
                payload = mcp_call(params.get("name", ""), params.get("arguments") or {})
                result = {"content": [{"type": "text",
                                        "text": json.dumps(payload, ensure_ascii=False)}],
                          "isError": False}
            except Exception as e:  # report, never crash the server loop
                result = {"content": [{"type": "text", "text": str(e)}], "isError": True}
        elif method == "ping":
            result = {}
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": rid,
                              "error": {"code": -32601, "message": f"unknown method {method}"}}),
                  flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result}), flush=True)
    return 0


# ------------------------------------------------------------------------ CLI

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="reelpack",
        description="Short-video packaging CLI + Agent Skill: cover-first frames, "
                    "probe/contact sheets, loudness normalization, QA strips. "
                    "Runs 100% locally on ffmpeg/ffprobe/Pillow.")
    ap.add_argument("--version", action="version", version=f"reelpack {__version__}")
    sub = ap.add_subparsers(dest="command", metavar="command")

    p = sub.add_parser("cover-first", help="prepend a cover image as the opening frame(s)")
    p.add_argument("src", help="source video")
    p.add_argument("cover", help="cover image (jpg/png)")
    p.add_argument("out", help="output video")
    p.add_argument("--hold", type=float, default=0.5,
                   help="seconds to hold the cover before cutting in (default 0.5)")
    p.add_argument("--preset", default="slow",
                   help="x264 preset (default slow; use veryfast for drafts)")

    p = sub.add_parser("probe", help="inspect a video: specs, cut pacing, contact sheets")
    p.add_argument("path", help="local video file")
    p.add_argument("-o", "--out", default=None,
                   help="output dir for contact sheets + probe.json (omit for JSON only)")
    p.add_argument("--frames", type=int, default=0,
                   help="contact-sheet frames (default: auto, ~1 per 2s, 8-32)")
    p.add_argument("--no-cuts", action="store_true", help="skip cut detection")

    p = sub.add_parser("loudnorm", help="two-pass EBU R128 loudness normalization")
    p.add_argument("src", help="source video")
    p.add_argument("out", help="output video (video stream copied, audio normalized)")
    p.add_argument("--target", type=float, default=-16.0, help="integrated LUFS (default -16)")
    p.add_argument("--true-peak", type=float, default=-1.0, help="true-peak ceiling dBTP (default -1)")
    p.add_argument("--lra", type=float, default=11.0, help="loudness range (default 11)")

    p = sub.add_parser("qa-strip", help="timestamp-labeled frame strip for visual QA")
    p.add_argument("src", help="source video")
    p.add_argument("-o", "--out", default=None, help="output image (default <src>-qa.jpg)")
    p.add_argument("--frames", type=int, default=12, help="frames to sample (default 12)")
    p.add_argument("--cols", type=int, default=4, help="grid columns (default 4)")

    sub.add_parser("mcp", help="run the stdio MCP server (for AI agents)")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not args.command:
        ap.print_help()
        return 0
    try:
        if args.command == "cover-first":
            out = cover_first(Path(args.src), Path(args.cover), Path(args.out),
                              args.hold, args.preset)
            print(f"→ {out} (cover {args.hold:g}s + video)")
        elif args.command == "probe":
            result = probe(Path(args.path),
                           Path(args.out) if args.out else None,
                           args.frames, detect=not args.no_cuts)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "loudnorm":
            result = loudnorm(Path(args.src), Path(args.out),
                              args.target, args.true_peak, args.lra)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "qa-strip":
            src = Path(args.src)
            out = Path(args.out) if args.out else src.with_name(src.stem + "-qa.jpg")
            print(f"→ {qa_strip(src, out, args.frames, args.cols)}")
        elif args.command == "mcp":
            return serve_mcp()
    except ReelpackError as e:
        print(f"reelpack: error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
