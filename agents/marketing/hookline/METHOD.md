# Hookline METHOD: what works, locked in

Living document. **Update it after every clip**: add what worked, fix what didn't, move proven tricks into the recipes below.
Read this BEFORE starting a video so nothing is rebuilt from scratch. Rules from the owner are in `CLAUDE.md`.

## 1. Moments the owner wants (Bordo + host Simpel)
Laughing / funny, serious, emotional, guidance and advice. Hook-worthy first. One idea per scene, must make people want the full video.

## 2. Finding moments (cheapest signal first)
| Signal | How | Cost | Notes |
|---|---|---|---|
| YouTube caption markers | vidIQ `vidiq_video_transcript` (language nl) | 5 credits, ~15k tokens | text is garbled but `[Gelach]` = laughter, `[Applaus]`/`[Muziek]` = music/ads. Video 1: laughs near 10:24, 56:04, 1:05:58 |
| Viewer comments | vidIQ `vidiq_video_comments` (100 per call, by relevance) | 5 credits | video 1 had no timestamp comments; themes = rise from poverty, schooling, love life, haters/envy |
| Ad breaks | playbook / `[Muziek]` runs | free | video 1: ~13:00-19:00 and ~38:00-43:00, plus a greetings montage 19:56-22:48. Never clip these |
| Our own transcript | `tools/transcribe_chunks.py` | CPU time | see section 3 |
| Owner | asks for timestamps ("we are a team") | free | |
Avoid `vidiq_video_stats` (huge output).

## 3. Transcribing hard audio (Dutch + Sranan + music)
- NEVER run Whisper over a long stretch in one go: it loops ("Ik heb een vrouw" x10) and silently skips minutes.
- Chunk it: `tools/whisper-env/bin/python tools/transcribe_chunks.py <video> <out.jsonl> small nl 75 <start:end> ...` (writes one line per 75 s chunk, resumable, absolute times). Give it only the speech regions.
- For one chosen clip: cut a 60-100 s window and run `tools/transcribe.py <wav> small nl` (50 s of audio took 13 s).
- Do NOT add `repetition_penalty` or `hallucination_silence_threshold`: it made transcription about 10x slower.
- Do not run ffmpeg renders while a transcription job runs (both slow down). Start long jobs with `nohup ... &`.
- Whisper `base` is bad on this audio; `small` is the minimum. Sranan stays unreliable: flag, never guess.
- Signs the text is wrong: repeated lines, empty gaps of 30+ s, words like "Surinaam". Then ask the owner.

## 4. Cutting
- Single speaker: `--layout follow` (face-following 9:16 crop, YuNet model in `tools/models/face/`). Two speakers or unsure: `--layout fit` (blurred background, whole frame). `crop` = dead centre, only when the face never moves.
- Source is 720p AV1: ffmpeg decodes it fine; 9:16 crop looks a bit soft (known).
- One clip = 30-60 s. The 55 s clip length worked well for the owner.

## 5. Look (owner-approved)
- Caption: max 3 words on screen, bold white with black outline, NO box, the word being spoken is yellow, placed in the lower third (margin 380 px from the bottom, not in the middle). Style name: `bold` (default). Others: karaoke, pop, clean.
- Hook text on top, max 2 short lines, written by us from the clip's strongest line (`"hook": "Kijken mag.\nAanraken niet."`). First 3.5 s.
- End: "Volg ons" in the last 2.5 s.
- Captions are what we hear. Unclear bits go into `2-drafts/<id>/check-with-owner.md` (clip time + video time), then message the owner.

## 6. Review loop
1. Render to `2-drafts/<id>/`. 2. Contact sheet of 6 frames (check face, hook readable, caption position, yellow word). 3. `open` the mp4 for the owner (Mac) or tell them how to AirDrop it. 4. Owner corrects words. 5. `bin/approve <id> <n>` only after owner OK. 6. Clean up (CLAUDE.md cleanup rule).

## 7. Machine rules (8 GB Mac)
One heavy job at a time. Background jobs write progress files; wait for the notification instead of polling. Battery: plug in for long jobs.

## 8. Mistakes already made, do not repeat
- After a working-directory change, relative paths break: use absolute paths.
- `yt-dlp --print` skips the download: print metadata and download in separate calls.
- zsh treats a line of `=====` as a command: do not echo it.
- npm cache EACCES: use `--cache tools/.npm-cache`.
- macOS `sed` needs `-i ''`.
- ASS captions: hook with long text overflowed the screen: wrap at 22 chars or use `\n`.
- Center crop cut the speaker off when she sat left of centre: use `follow`.
- Scratchpad folders can disappear mid-session: keep working files in `2-drafts/<id>/work/`.

## 9. Multi-scene teaser (built and working)
`clips.json` clip with `"scenes": [{"start","end","zoom":"in|out|breathe"}, ...]`; layout `frame` (default). 30-60 s, 4-6 scenes of 4-10 s.
- Order: curiosity hook line (on-screen question, written by us) -> strongest emotional/funny lines -> clean ending. Each scene zooms differently (in / out / breathe, max ~1.2x, never tight on the face).
- Each scene carries a small tag "Bron: <channel> . volledige video m:ss" (credit + sends viewers to the full video). End card text via `--cta`.
- Layout `frame`: picture band 1080x864 with face tracking over a designed background (soft colour glow of the scene mixed with a deep-navy gradient). NOT a plain dark blur (looked amateur).
- Broadcaster corner logos are masked with `"delogo": [[x,y,w,h],...]` (source pixels) because panning cut them off; credit stays in the tag. For TapA Bankstel: [[122,72,135,62],[1005,582,160,75]].
- Test result on video 1: 35 s, 5 scenes, renders in ~1 minute.

## 10. Content safety (owner's playbook, applied)
Never use rumours or accusations (sexuality, crime, drugs, minors) as teaser material, even when the host reads them out. Teasing "veel geruchten" is fine, stating them is not. When unsure, ask the owner with a timestamp.

## 11. Transcript reality for this show
Host (Dutch) transcribes well. Guests speaking Sranan/mixed come out as loops/gibberish even with `small`. So: pick moments from what is verifiable + owner timestamps + visual checks (frames), never cut a quote we cannot read.
Discovery pass: `HL_BEAM=1 transcribe_chunks.py` (fast, ~1.5x real time). Final captions: careful pass (beam 5) on a 60-90 s window around each chosen scene.

## 12. Tools added in this session
rtk (token saver, hook in ~/.claude/settings.json, restart Claude Code), skills: ffmpeg-skill (needs FFmpeg 6.1+ and Python 3.10+: NOT yet usable on this Mac), shorts (claude-shorts, wants a GPU), threejs-skill-router (other 23 three.js skills archived in ~/.claude/skills-archive/threejs to save tokens).
