"""Chunked transcription for hard audio (mixed Dutch/Sranan/music).
Whisper loops and drops text on long stretches of such audio; short independent chunks work much better.
Usage: transcribe_chunks.py <video> <out.jsonl> <model> <lang> <chunk_s> <start:end> [<start:end> ...]
Writes one JSON line per chunk (absolute video times) as it goes, so partial results can be read early.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile
from faster_whisper import WhisperModel

root = pathlib.Path(__file__).resolve().parent.parent
ffmpeg = shutil.which("ffmpeg") or str(pathlib.Path.home() / ".local/bin/ffmpeg")
video, out, model_name, lang, chunk = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5])
regions = [tuple(float(x) for x in r.split(":")) for r in sys.argv[6:]]

m = WhisperModel(model_name, device="cpu", compute_type="int8", download_root=str(root / "tools" / "models"))
done = set()
if out.exists():  # resume
    for line in out.read_text().splitlines():
        done.add(json.loads(line)["chunk_start"])
with tempfile.TemporaryDirectory() as tmp, out.open("a") as fh:
    for (a, b) in regions:
        t = a
        while t < b:
            dur = min(chunk, b - t)
            if t in done:
                t += chunk
                continue
            wav = os.path.join(tmp, "c.wav")
            subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", "%.2f" % t, "-t", "%.2f" % dur, "-i", video,
                            "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
            segs, _ = m.transcribe(wav, language=lang, word_timestamps=True, vad_filter=True,
                                   condition_on_previous_text=False,
                                   beam_size=int(os.environ.get("HL_BEAM", "5")))
            rows = []
            for s in segs:
                rows.append({"start": t + s.start, "end": t + s.end, "text": s.text.strip(),
                             "words": [{"w": w.word, "start": t + w.start, "end": t + w.end} for w in s.words]})
            fh.write(json.dumps({"chunk_start": t, "chunk_end": t + dur, "segments": rows}, ensure_ascii=False) + "\n")
            fh.flush()
            t += chunk
print("finished")
