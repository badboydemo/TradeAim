# Hookline system: step by step

Goal: turn long videos (podcasts, interviews, talks) into finished vertical clips, repeatably,
so it can later run as a service. Everything below was tested on this Mac (8 GB, Apple Silicon).

## The three folders (never mix draft with final)
| Folder | Holds | Who writes to it |
|---|---|---|
| `1-content-in/` | raw downloads + transcripts | `bin/fetch`, `bin/transcribe` only |
| `2-drafts/<id>/` | clips.json, captions (.ass), draft .mp4 | `bin/cut`, `bin/clip`, you/Claude |
| `3-content-out/ready-to-post/` then `posted/` | approved finals | `bin/approve` only |

## The pipeline
| # | Step | Command | Tool | Tested |
|---|---|---|---|---|
| 0 | Health check | `bin/doctor [--full]` | all | yes, all green |
| 1 | Download (<=720p) | `bin/fetch <url>` | yt-dlp (+node runtime) | yes, real Short |
| 2 | Transcribe, word timestamps | `bin/transcribe <file> [model] [lang]` | faster-whisper, CPU int8 | yes: nl + en, ~3x realtime (base) |
| 3 | Pick clips | Claude writes `2-drafts/<id>/clips.json` (or heuristic `bin/clip` auto) | Claude + `yt-shorts` skill | yes (heuristic); manual = Claude |
| 4 | Cut, 9:16, captions, hook title, call-out | `bin/cut <id>` | ffmpeg + libass | yes, 1080x1920 verified on a frame |
| 5 | Inspect frames | extract frames, look | ffmpeg | process step |
| 6 | Approve | `bin/approve <id> <n>` | - | yes |
| 7 | Post + log | by hand (checklist in Youtube- repo PLAYBOOK.md) | - | - |

One-liner for everything up to review: `bin/clip <url> --lang nl --cta "Volg ons"`.
Manual-pick flow (better hooks): `bin/clip <url> --pick manual`, write clips.json, `bin/cut <id>`.

## Other production types (all feed the same folders)
| Production | Use | Status |
|---|---|---|
| Podcast / interview clips | this pipeline | working |
| Dead-air tightening | skill `yt-edit` (`deadair.py` reads our .srt) | working |
| Titles, hooks, packaging, SEO | skills `yt-script`, `yt-package`, `yt-seo` | installed |
| Motion graphics, intros, promos, kinetic type | skills `remotion-motion-graphics` (Remotion), `bang-motion` | installed, not yet rendered |
| Narrated explainer from a topic | skill `anything2explainer` | installed; needs TTS choice (no Dutch default) |
| Research, outliers, trends, transcripts | vidIQ MCP connector | working (costs credits) |

## Pruned (tested or read, then removed from ref/)
- `onetake`: PolyForm Noncommercial license, cannot be used in a paid service.
- `lemo-opuscar`: needs Python 3.11 + ffmpeg 7 (this Mac has 3.9 / 6.0); custom license.
- `vox-explainer-skill`, `gbro-collage-broll`: need paid API keys (Atlas Cloud, Gemini) and, for collage, Codex.
- `hand-drawn-explainer-video-nikola`: Chinese-focused, optional paid services.
- `ClaudeAnimationBase`: slow without a GPU; mascot character is Anthropic-branded, a risk for a sold product.
- `paint-mv-skills`: niche (music videos), untested.
- `whisper.cpp`: duplicate of faster-whisper (and needs cmake).
Any of them can be re-cloned from GitHub if a need appears.

## Before selling this as a service (open items)
1. **Licenses:** keep only MIT/Apache/BSD parts. yt-dlp and ffmpeg (libx264 = GPL build) have their own terms; check before redistributing binaries.
2. **Content rights:** the playbook's permission-first approach (pilot with channels, written terms) is the legal core. Downloading someone else's video without permission is the real risk, not the software.
3. **Captions accuracy:** Whisper base mishears Dutch words ("keiker"); Sranan will be worse. Use `small`/`medium` on a stronger machine or a hosted GPU, plus a human caption check.
4. **Speaker framing:** only centre crop + blurred-fit exist. Face tracking (mediapipe) is the next feature for single-speaker crops.
5. **Scale:** this Mac does ~1 hour of video per ~20 min of transcribing. A service needs a server/GPU and a job queue, a web UI, accounts and billing.
6. **Hook quality:** the heuristic picker uses the first words as a hook; real hooks need an LLM step (Claude API) in an automated service.

See `references/clipping-references.md` for the reference Shorts studied.

## Added 2026-11-14
- Caption styles: karaoke, box, pop, clean (set per clip with "style" in clips.json, or `--style rotate`). Max 3 words on screen in every style.
  The word being spoken is shown in yellow in every style.
- Hook text: explicit line breaks allowed (`"hook": "Kijken mag.\nAanraken niet."`).
- Layout `follow` (`bin/cut <id> --layout follow`): face-following 9:16 crop (OpenCV YuNet model in tools/models/face/). Use it for single-speaker clips.
- Transcription lesson: on mixed Dutch/Sranan/music audio, do NOT transcribe the whole video. Find moments first (YouTube captions via vidIQ + owner),
  then transcribe only a 60-100 s window around each chosen clip with Whisper `small` (about 13 s per 50 s of audio).
