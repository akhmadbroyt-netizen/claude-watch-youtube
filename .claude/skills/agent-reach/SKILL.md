---
name: agent-reach
description: Internet access for the agent via Agent Reach (Panniantong/Agent-Reach) — YouTube search/subtitles/metadata, Twitter/X, Reddit, GitHub, Bilibili, web pages, RSS. Use to find a channel's videos, get transcripts when Gemini can't watch a video, or research a topic around the videos.
---

# Agent Reach (bundled pointer skill)

Upstream: https://github.com/Panniantong/Agent-Reach (MIT). This repo installs it; the full upstream skill is
generated locally so it documents only the channels you actually have.

## Install (once)
```bash
python scripts/setup.py --install          # installs agent-reach with the other requirements
# or manually:
pip install agent-reach
agent-reach install --env=auto
agent-reach skill --install                # writes the full upstream skill into ~/.claude/skills/agent-reach
agent-reach doctor                         # shows which channels work
```
Alternative skill install: `npx skills add Panniantong/Agent-Reach@agent-reach`.

## Use with watch-youtube
| Need | How |
|---|---|
| Video metadata | `yt-dlp --dump-json "<url>"` |
| Subtitles/transcript (fallback when Gemini can't watch) | `yt-dlp --write-auto-sub --write-sub --sub-langs "uz,en,ru" --skip-download -o "%(id)s" "<url>"` |
| Search YouTube | `yt-dlp "ytsearch10:<query>" --flat-playlist --dump-json` |
| Other platforms (Reddit, X, GitHub, web) | follow the upstream skill after `agent-reach skill --install`; check `agent-reach doctor` |

Transcript fallback → write the note in the same sections as `cw.py` notes and save it to
`<VAULT_PATH>/Claude Watch/<Source>/videos/`, then mark it in the index note.

Never paste user cookies/tokens into chat or commit them.
