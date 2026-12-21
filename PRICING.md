# Pricing

reelpack follows the open-core model: the full packaging tool is free and
self-hostable, and the paid tier sells convenience — hosted rendering,
queues, and managed integrations — never features held back from the CLI.

## Free — Self-Hosted (available now)

**$0, forever. MIT-licensed.**

- Full CLI: `cover-first`, `probe`, `loudnorm`, `qa-strip`, and the MCP server
- Agent Skill for `npx skills add`, ClawHub, Hermes, Claude Code, Cursor,
  and Gemini CLI
- Runs 100% locally on your `ffmpeg`/`ffprobe` — no uploads, no API keys,
  no telemetry, no per-render credits
- Commercial use allowed; fork it, embed it, wire it into agent pipelines

## Pro Cloud — $19/month (planned, not yet live)

For teams and agent builders who would rather not run render workers:

- Hosted batch packaging queue (cover-first + loudnorm + QA in one call)
- Managed API keys and usage dashboard for agent/automation pipelines
- Higher-throughput rendering without local ffmpeg setup
- Priority support and done-for-you integration help

> Status: Pro Cloud is a roadmap tier, not a product you can buy today.
> There is no checkout yet — if you want it, open a GitHub issue titled
> "Pro Cloud" so demand is visible. The free CLI will not lose features
> when Pro launches; you pay for hosting and convenience, not unlocks.

## Why this split?

Open source builds trust and distribution; agents and automations pinned
into a pipeline are the buyers who stay. Charging for hosted convenience
while the core stays free keeps both sides honest.
