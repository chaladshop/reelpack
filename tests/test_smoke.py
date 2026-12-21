"""Smoke tests: CLI surface only (no ffmpeg media required).

Run: python3 -m pytest tests/  (or plain `python3 tests/test_smoke.py`)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = [sys.executable, str(ROOT / "reelpack.py")]


def test_help_exits_zero_and_lists_commands():
    r = subprocess.run(CLI + ["--help"], capture_output=True, text=True)
    assert r.returncode == 0
    for cmd in ("cover-first", "probe", "loudnorm", "qa-strip"):
        assert cmd in r.stdout


def test_each_subcommand_help_exits_zero():
    for cmd in ("cover-first", "probe", "loudnorm", "qa-strip", "mcp"):
        r = subprocess.run(CLI + [cmd, "--help"], capture_output=True, text=True)
        assert r.returncode == 0, cmd


if __name__ == "__main__":
    test_help_exits_zero_and_lists_commands()
    test_each_subcommand_help_exits_zero()
    print("smoke ok")
