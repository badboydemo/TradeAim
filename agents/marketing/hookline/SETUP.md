# Hookline setup on a new machine

The scripts and docs are here. The heavy installs are not in git (about 1.7 GB) and live in `tools/`:
- `whisper-env/` Python venv with faster-whisper, plus `models/` (Whisper models)
- `ffmpeg/` ffmpeg with libass (captions)
- `remotion/` Remotion project (motion graphics, caption rendering)
- `hyperframes/` optional

Also needed: yt-dlp and node. Run `bin/doctor` to see what is missing. Raw videos, drafts and finals stay out of git (see .gitignore).
