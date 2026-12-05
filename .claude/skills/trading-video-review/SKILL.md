---
name: trading-video-review
description: Turn a trading video link (YouTube, Instagram reel) into study notes. Download it with yt-dlp, transcribe the audio (or read the captions), look at the frames, and write a trading notes .md into agents/trading/knowledge-base/research/video-notes with a few key screenshots. Says what the video teaches, how it works, and whether and how it fits our trading (the TradeAim strategy knowledge base) or should be a separate thing. Use when the user drops a video link and says "go over it", "review this video", "make notes", "what does this teach", or sends trading/tutorial links to study. NOT for clipping or making Shorts (that is the hookline / shorts skills).
---

# trading-video-review

This skill turns a video link into **trading notes**. It is not clipping, editing or posting.

- **Input:** a YouTube or Instagram link, or several.
- **Output:** `agents/trading/knowledge-base/research/video-notes/NN-short-slug.md`, plus 5–10 key frames in `agents/trading/knowledge-base/research/video-notes/assets/NN-short-slug/` (the notes are part of the knowledge base, this folder holds only the skill).
- **Lives in:** `.claude/skills/trading-video-review/`, used by the `trading` agent.

## What it does
1. **Download** the video with yt-dlp into a temp folder.
2. **Listen:** transcribe the audio locally. If the platform has captions, read them too.
3. **Look:** pull frames and contact sheets to see what is drawn on the chart.
4. **Understand** it in trading terms: the strategy, rules, entries, stops, targets, timeframes, sessions.
5. **Write notes:** what it is about, what it does, how it works. Then the verdict:
   - fits our strategy: say where in `agents/trading/knowledge-base/strategy/`, or
   - a separate thing: say so, or
   - not useful: say why.
6. If the video claims results or is a bot or strategy with hard rules, **backtest it** on the data in
   `agents/trading/backtesting/` data. Report it honestly, including when it loses.
7. **Delete** all downloaded media. Keep only the .md and the key frames.

## Steps (commands)
1. Work dir: `W=$(mktemp -d)` in the scratchpad, never inside the repo.
2. Download: `~/.local/bin/yt-dlp -f "bv*[height<=1080]+ba/b" --merge-output-format mp4 -o "$W/video.%(ext)s" --write-info-json "<url>"`
   - Captions, as a separate call (never in the same command, YouTube 429s and aborts the download):
     `yt-dlp --skip-download --write-subs --write-auto-subs --sub-langs en -o "$W/subs" "<url>"`
   - Instagram: same command. If it needs a login, add `--cookies-from-browser chrome` and tell the user.
3. Metadata: read `video.info.json` (title, creator, length, description). Ignore promo and affiliate links.
4. Audio: `ffmpeg -v error -i video.mp4 -vn -ac 1 -ar 16000 audio.wav`, then
   `HOOKLINE_TRANSCRIPTS=$W agents/marketing/hookline/bin/transcribe $W/audio.wav small en`
   (the env var keeps output out of `agents/marketing/hookline/1-content-in/`). Captions, if present, are the cross-check.
5. Visuals: `ffmpeg -v error -i video.mp4 -vf "fps=1/15,scale=960:-1" -q:v 4 $W/frames/f_%03d.jpg` (`fps=1/5` under
   3 min), and a contact sheet `-vf "fps=1/15,scale=640:-1,tile=3x4"`. Read the sheets; open a full frame if unclear.
6. Write the .md (template below). Logic comes from the transcript, drawings from the frames. Never guess what was not
   seen or heard. Say when a part was music-only, blurry or had no captions.
7. Copy 5–10 frames that carry information (annotated charts, rules slides) to `assets/NN-short-slug/`. Skip talking heads.
8. `rm -rf $W`. Then show the user a short summary and ask before committing. On a yes: commit the note and its assets
   to `badboydemo/TradeAim` and push.

## Notes template
```
# NN — <title>
- Creator / Link / Length / Reviewed (audio + visual, captions yes/no)

## What it is about (one paragraph)
## What it does / how it works   (rules as bullets, visual notes + key frames)
## Rules extracted (checklist)
## Fit with our trading
- strategy / indicators / backtesting: what to add, what to ignore
- or: separate project, not trading-related
## Backtest (if the video claims results)
## Things to question (claims without evidence)
```

## Batch of links
For several links (e.g. 8 reels): download all, transcribe all, and write ONE combined note with a table (creator,
topic, use for us) plus the rules worth keeping. 

## Mobile mode (Claude mobile app, or any session without yt-dlp / ffmpeg / local files)
Same notes, same template, built from what can be read instead of downloaded:
1. **Input** (any of): the link (try the platform's captions / transcript through a web fetch or the connected tools), a
   **pasted transcript**, or **screenshots of key frames** from the video. If none of that is readable, say so and ask for a
   transcript or screenshots; never write notes from a title alone.
2. Write the note with the template above. Logic from the transcript, drawings from the screenshots. Say what was not seen or heard.
3. **Skip** download, local transcription, frames and the backtest (it needs the local data). Mark "backtest: not run on mobile".
4. **Deliver the note in the chat** (short summary first, full note after), with the file name it should get (`NN-short-slug.md` in
   `agents/trading/knowledge-base/research/video-notes/`). The GitHub link on mobile is read-only, so it is filed into the repo the next time a computer
   session runs this skill (paste the note and ask Claude Code to file it), unless a write tool is available.
5. Fit with our trading: use `agents/trading/knowledge-base/` so the verdict matches our strategy.
