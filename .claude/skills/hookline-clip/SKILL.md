---
name: hookline-clip
description: Run the Hookline clipping system in agents/marketing/hookline to turn a long video (podcast, interview, talk) into 9:16 Shorts/TikTok/Reels clips with word-highlight captions, hook title and call-out. Use when the user says clip this, make shorts from, cut this podcast/interview, repurpose, "run the clipper", or gives a YouTube link to clip. Also for approving or posting clips and for health-checking the system.
---

# Hookline clipping system

Home: `agents/marketing/hookline`. Read `agents/marketing/hookline/SYSTEM.md` for the full step-by-step. Rule that never bends:
**drafts and finals never mix.** Raw material -> `1-content-in/`, work -> `2-drafts/`, approved only -> `3-content-out/`.
Nothing enters `3-content-out/` except through `bin/approve`.

## Steps (always in this order)
1. `bin/doctor` if anything looks off (add `--full` for an end-to-end selftest).
2. `bin/clip <url|file> --pick manual --lang <nl|en> [--model small]` — downloads (720p), transcribes with word timestamps, stops.
3. **You pick the clips.** Read `1-content-in/transcripts/<id>.json` and the clip rules in the clip rules (20-35 s, one standalone idea) (20-35 s, one standalone idea, opens on the strongest line, ends clean, skip ads/private disputes/unclear audio). Use the `yt-shorts` skill for selection and `yt-script` for hook wording. Write `2-drafts/<id>/clips.json`:
   `[{"start":12.3,"end":41.0,"hook":"NEW first line shown on screen","title":"short-slug"}]`
   Never invent quotes; captions come from the transcript. If a Dutch/Sranan word looks mis-heard, ask the owner or leave it.
4. `bin/cut <id> [--layout fit|crop] [--cta "Volg ons"]` -> `2-drafts/<id>/clip-NN_*.mp4` (1080x1920).
   `fit` = whole frame over blurred background (keeps every speaker); `crop` = centre crop (single speaker only).
5. **Inspect before showing the user**: extract 2-3 frames with `ffmpeg -ss T -i clip.mp4 -frames:v 1 f.png` and look (hook text readable, captions inside safe area, nobody cropped out, audio not cut mid-word).
6. User approves -> `bin/approve <id> <n>`. Posting is the user's call; this system never posts by itself.
Shortcut for a first pass with no human pick: `bin/clip <url> --n 5` (heuristic picker, weaker hooks).

## Other productions (same folders, same rule)
- Tighten dead air: `yt-edit`. Titles/packaging/SEO: `yt-package`, `yt-seo`.
- Motion graphics, intros, promos, kinetic type, captions over footage: `remotion-motion-graphics` (Remotion in `tools/remotion/`) or `bang-motion` (browser/HTML).
- Narrated explainer from a topic: `anything2explainer` (heavy: ~2 GB disk per video, asks the user at 4 checkpoints, default voices are not Dutch).
- Research and references: vidIQ MCP (`vidiq_outliers`, `vidiq_youtube_search`, `vidiq_video_transcript`); each call costs credits, so batch and avoid `vidiq_video_stats` (huge output).
Build in `2-drafts/<project>/`; deliver finals only via `3-content-out/`.

## Limits (8 GB RAM Mac)
One heavy step at a time (transcribe OR render). Keep source videos < 10 min until tested. Whisper `base` is the default; `small` is better for Dutch if RAM is free.

Before starting any video, read agents/marketing/hookline/METHOD.md (locked-in recipes + mistakes log) and update it after each clip with what worked.
