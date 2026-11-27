---
name: watch-youtube
description: Watch YouTube channels (oldest→newest), single videos, playlists or local video files fully with Gemini (audio + visuals), save structured notes and a knowledge base to the Obsidian vault, then answer from that knowledge. Use whenever the user gives a YouTube/channel link or a video file/folder, or asks to learn/study/summarize videos.
---

# Watch YouTube (Claude + Gemini)

Gemini "watches" the video (it processes audio and frames), Claude orchestrates and uses the result.
Engine: `scripts/cw.py` (do not rewrite it — run it).

## 0. Preconditions
- `.env` has `GEMINI_API_KEY` and `VAULT_PATH`. If not → follow onboarding in `CLAUDE.md`.
- Quick check: `python scripts/setup.py --check` (only once per session).

## 1. Pick the command
| Input | Command |
|---|---|
| Channel `https://www.youtube.com/@name` | `python scripts/cw.py channel "<url>"` — oldest → newest |
| Channel + Shorts | add `--shorts` |
| Test first N videos | add `--limit N` |
| Playlist | `python scripts/cw.py channel "<playlist-url>"` |
| One video | `python scripts/cw.py video "<url>"` |
| Local file / folder | `python scripts/cw.py local "<path>" [--name "Nom"]` |
| Build knowledge base | `python scripts/cw.py synth "<source name>"` |
| Progress | `python scripts/cw.py status` |

## 2. Run
- Big job → run in background with a log, then read the log tail ONCE when it should be done:
  `python scripts/cw.py channel "<url>" > cw.log 2>&1` — finished when the last line starts with `CW_DONE`.
- `status=partial` → quota or errors; re-run the SAME command later, it resumes (state in `.cw-state.json`).
- After a channel finishes (or after every ~20 videos) → run `synth` so the knowledge base is fresh.

## 3. What gets written (Obsidian)
```
<VAULT_PATH>/Claude Watch/<Source>/
  <Source>.md                       # index: progress + checklist of all videos (wikilinks)
  <Source> — Bilimlar bazasi.md     # synthesis: topics, methods, playbook, style, top rules, agent guide
  videos/001 - <title>.md           # per video: TL;DR, ideas, timestamped notes, visuals, audio/style,
                                    #   step-by-step, facts, quotes, glossary, action items, tags
```
Frontmatter: `type: cw-video|cw-source|cw-knowledge`, url, video_id, upload_date, duration, order.

## 4. Using the knowledge
1. Read `<Source> — Bilimlar bazasi.md` first.
2. Open only the specific `videos/*.md` notes you need (grep the vault by keyword/tag).
3. Cite as `[[NNN - title]]`.

## 5. Tuning (.env)
- `GEMINI_MODEL` (default `gemini-3.6-flash`, auto-fallback to `gemini-flash-latest`, `gemini-2.5-flash`)
- `MEDIA_RESOLUTION` low|medium|high — low = cheaper, longer videos per request
- `CHUNK_MINUTES` (default 40) — long videos are split into segments, then merged
- `NOTES_LANG` uz|en|ru
- `YTDLP_COOKIES_FROM_BROWSER` chrome|firefox|edge — if YouTube blocks listing

## 6. Fallbacks
- Gemini can't access a video (private/age-restricted/region) → use the `agent-reach` skill (yt-dlp subtitles) to get a transcript, then write the note in the same format yourself.
- `yt-dlp` listing fails → `pip install -U yt-dlp`, or set cookies in `.env`.
- Free tier: ~8h of YouTube video/day. Tell the user upfront for big channels.
