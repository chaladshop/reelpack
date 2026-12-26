# reelpack


## 30-Second Live Demo

[![reelpack 30s Demo](https://www.chaladshop.store/demos/media/demo-storefront-hero.gif)](https://www.chaladshop.store/demos/media/demo-storefront-hero.mp4)

- **Watch HD MP4 (1280x720):** https://www.chaladshop.store/demos/media/demo-storefront-hero.mp4
- **Live Endpoint / Catalog:** https://www.chaladshop.store/mcp/reelpack
- **Optional Pro Pack ($39 Bundle, use `LAUNCH20` for 20% off):** https://buy.stripe.com/4gM7sK0QJ4XKbiG2q4cjS02
- **US Sales & Technical Concierge (SMS/Call):** `+1 (915) 335-7114` (Text `DEMO` or `LAUNCH20`)

**Short-Video Packaging CLI + Agent Skill for AI Agents.**

Package and QA Reels / TikTok / Shorts locally — no uploads, no API keys,
no per-render credits. One small Python CLI on top of `ffmpeg`/`ffprobe`
and Pillow, shipped as a clean Agent Skill that installs across agent
ecosystems from this single repo.

<!-- LIVE-MCP-START -->
## Try Live MCP (Zero Install)

Test the hosted Chaladshop MCP server directly in Claude Code, Cursor, or any Streamable HTTP MCP client — **no local install required** (listed in the [Official MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=chaladshop) as `store.chaladshop.www/ai-tools`):

```bash
claude mcp add --transport http chaladshop https://www.chaladshop.store/mcp
```

Or add to your Cursor / MCP client config (`https://www.chaladshop.store/mcp`, Streamable HTTP):

```json
{
  "mcpServers": {
    "chaladshop": {
      "type": "http",
      "url": "https://www.chaladshop.store/mcp"
    }
  }
}
```

Hosted tools: `estimate_context_tokens`, `audit_skill_markdown`, `calculate_storefront_fees`, `list_chaladshop_mit_tools`.
<!-- LIVE-MCP-END -->

## What it does

| Command | What you get |
|---|---|
| `reelpack cover-first in.mp4 cover.jpg out.mp4` | Your designed cover as the opening 0.5s frame (platforms default to frame 0 as the thumbnail), audio shifted in sync and peak-limited |
| `reelpack probe video.mp4 -o probe-out/` | JSON specs (duration, aspect, fps, codecs), estimated cut pacing, and timestamped contact sheets |
| `reelpack loudnorm in.mp4 out.mp4` | Two-pass EBU R128 loudness normalization to -16 LUFS / -1 dBTP, video stream untouched |
| `reelpack qa-strip final.mp4` | One timestamp-labeled frame strip for visual QA before posting |
| `reelpack mcp` | Stdio MCP server exposing the same four tools to AI agents |

## Install

Requirements: Python 3.9+, `ffmpeg`/`ffprobe` on PATH
(macOS: `brew install ffmpeg` · Debian/Ubuntu: `sudo apt install ffmpeg`).

```bash
git clone https://github.com/chaladshop/reelpack.git
cd reelpack
pip install .          # installs the `reelpack` command (+ Pillow)
reelpack --help
```

No install? It is a single file: `python3 reelpack.py --help`
(Pillow is only needed for `qa-strip`).

### As an Agent Skill

```bash
npx skills add chaladshop/reelpack
# or, with Hermes:
hermes skills install skills-sh/chaladshop/reelpack/reelpack
```

The canonical skill lives at [`skills/reelpack/SKILL.md`](skills/reelpack/SKILL.md).
This repo also ships manifests for Claude Code (`.claude-plugin/`),
Cursor (`.cursor-plugin/`), Grok Build (`.grok-plugin/`), Gemini CLI
(`gemini-extension.json`), and a local stdio MCP descriptor (`mcp.json`) —
one repo, zero duplicate code.

## Visual QA Output Example

Running `reelpack qa-strip` generates a timestamped visual verification grid so AI agents (or humans) can inspect the 0.5s cover frame, opening hook, pacing, and ending before posting:

![reelpack timestamped visual QA strip](assets/demo-qa-strip.jpg)

## Glama MCP Directory

`reelpack` is listed on [Glama MCP Servers](https://glama.ai/mcp/servers/chaladshop/reelpack) — browse its tools, inspect quality checks, or test it online via [MCP Inspector](https://glama.ai/mcp/inspector):

[![reelpack MCP server](https://glama.ai/mcp/servers/chaladshop/reelpack/badge)](https://glama.ai/mcp/servers/chaladshop/reelpack)

## Landing Page & Pricing

- Live docs & single-page checkout: **https://chaladshop.github.io/reelpack/**
- **Free Self-Hosted CLI + Skill + MCP:** `$0` forever (MIT)
- **Pro Creator Pack ($19 one-time):** [Buy via Stripe](https://buy.stripe.com/8x29ASfLD89W72qggUcjS00) — 48 packaging presets, 9:16 cover generator, 11-node n8n batch workflow
- **Pro Cloud API ($19/mo):** [Subscribe via Stripe](https://buy.stripe.com/7sY8wO6b33TG9ayd4IcjS01) — hosted render API & managed API keys
- Full breakdown: **[PRICING.md](PRICING.md)**

## Quickstart

```bash
# 1. Inspect the source (and any benchmark clip)
reelpack probe clip.mp4 -o probe-out/

# 2. Put the designed cover up front
reelpack cover-first clip.mp4 cover.jpg clip_with_cover.mp4 --hold 0.5

# 3. Normalize loudness for the feed
reelpack loudnorm clip_with_cover.mp4 clip_final.mp4

# 4. Visual QA before posting
reelpack qa-strip clip_final.mp4 -o clip_final-qa.jpg --frames 12
```

## Why local-first?

Agents stay wired into pipelines. A packaging step that runs locally, for
free, with deterministic output and JSON results is one an agent can call
on every render without a bill, a queue, or an upload. That is the whole
product — see [PRICING.md](PRICING.md) for the free self-hosted tier and
the planned Pro Cloud convenience tier.

## Development

```bash
python3 reelpack.py --help
python3 -m py_compile reelpack.py
```

## License

[MIT](LICENSE) — free to use, modify, and self-host, including commercially.

## All-Access Chaladshop AI Agent Suite ($39 Bundle)

- **[Get All-Access Bundle ($39 one-time via Stripe)](https://buy.stripe.com/4gM7sK0QJ4XKbiG2q4cjS02)** — includes `reelpack Pro Creator Pack` + [`llm-budget-guard Pro Router Pack`](https://github.com/chaladshop/llm-budget-guard) + all upcoming Chaladshop Pro Packs with lifetime updates.

<!-- CHALADSHOP-10-SUITE -->
---

## Part of the Chaladshop 11-Tool Local-First AI Agent Suite

Explore all **11 MIT open-core CLI tools & stdio MCP servers** plus our hosted Streamable HTTP MCP endpoint (`https://www.chaladshop.store/mcp`, Official MCP Registry: `store.chaladshop.www/ai-tools`):
- **GitHub Studio & All 11 Repos:** [github.com/chaladshop](https://github.com/chaladshop)
- **Full Directory & Live CLI Specimen:** [www.chaladshop.store](https://www.chaladshop.store)
- **All-Access Pro Suite Bundle ($39 one-time — use `LAUNCH20` for 20% off → $31.20):** [Unlock All-Access Suite](https://buy.stripe.com/4gM7sK0QJ4XKbiG2q4cjS02)
- **Free AI Agent Cheat Sheet:** [Get Free Kit](https://www.chaladshop.store/#free-kit)

If this saves you time or fees, a star helps other developers find it.
