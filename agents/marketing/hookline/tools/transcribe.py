"""Transcribe a video/audio file with word-level timestamps.
Usage: transcribe.py <media file> [model=base] [language=nl]
Writes <name>.json (words) and <name>.srt into 1-content-in/transcripts/.
"""
import json, sys, pathlib
from faster_whisper import WhisperModel

root = pathlib.Path(__file__).resolve().parent.parent
src = pathlib.Path(sys.argv[1])
model = sys.argv[2] if len(sys.argv) > 2 else "base"
lang = sys.argv[3] if len(sys.argv) > 3 else "nl"
import os
out = pathlib.Path(os.environ.get("HOOKLINE_TRANSCRIPTS", root / "1-content-in" / "transcripts"))
out.mkdir(parents=True, exist_ok=True)

m = WhisperModel(model, device="cpu", compute_type="int8",
                 download_root=str(root / "tools" / "models"))
segs, info = m.transcribe(str(src), language=lang, word_timestamps=True, vad_filter=True)

def ts(t):
    h, r = divmod(t, 3600); mi, s = divmod(r, 60)
    return f"{int(h):02}:{int(mi):02}:{int(s):02},{int((s % 1) * 1000):03}"

data, srt = [], []
for i, s in enumerate(segs, 1):
    data.append({"start": s.start, "end": s.end, "text": s.text.strip(),
                 "words": [{"w": w.word, "start": w.start, "end": w.end} for w in s.words]})
    srt.append(f"{i}\n{ts(s.start)} --> {ts(s.end)}\n{s.text.strip()}\n")

(out / f"{src.stem}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
(out / f"{src.stem}.srt").write_text("\n".join(srt))
print(f"done: {len(data)} segments, {info.duration:.0f}s audio -> {out / src.stem}.json/.srt")
