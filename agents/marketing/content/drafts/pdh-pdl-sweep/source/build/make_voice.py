# Builds assets/voice.wav and build/timing.json from build/script.json using macOS `say` (free, local).
import json, re, subprocess, wave, sys, os, tempfile
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = json.load(open(os.path.join(root, 'build/script.json')))
FF = os.path.expanduser('~/.local/bin/ffmpeg')
tmp = tempfile.mkdtemp(prefix='voice_')

def tts_text(t):
    t = t.replace('*', '')
    for a, b in S['tts_replace']:
        t = re.sub(r'\b' + re.escape(a) + r'\b', b, t)
    return t

def sentences(text):
    parts = re.split(r'(?<=[.?!])\s+', text.strip())
    return [p for p in parts if p]

def render(sentence, path):
    aiff = path + '.aiff'
    subprocess.run(['say', '-v', 'Xander', '-r', str(S['rate']), '-o', aiff, tts_text(sentence)], check=True)
    trimmed = path + '.wav'
    af = 'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse'
    subprocess.run([FF, '-v', 'error', '-y', '-i', aiff, '-ac', '1', '-ar', '44100', '-af', af, trimmed], check=True)
    return trimmed

def read(path):
    w = wave.open(path, 'rb'); p = w.getparams(); d = w.readframes(w.getnframes()); w.close(); return p, d

RATE = 44100
out_frames = []
t = S['lead_in']; out_frames.append(b'\x00\x00' * int(RATE * t))
timing = []
n = 0
for si, seg in enumerate(S['segments']):
    seg_start = t
    sents = []
    for sent in sentences(seg['text']):
        n += 1
        p, d = read(render(sent, os.path.join(tmp, f's{n:03d}')))
        dur = len(d) / 2 / RATE
        out_frames.append(d)
        sents.append({'text': sent, 'start': round(t, 3), 'end': round(t + dur, 3)})
        t += dur
        out_frames.append(b'\x00\x00' * int(RATE * S['gap_sentence'])); t += S['gap_sentence']
    gap_seg = seg.get('gap_after', S['gap_segment'])
    out_frames.append(b'\x00\x00' * int(RATE * (gap_seg - S['gap_sentence']))); t += gap_seg - S['gap_sentence']
    timing.append({'id': seg['id'], 'start': round(seg_start, 3), 'end': round(sents[-1]['end'], 3), 'sentences': sents})
out_frames.append(b'\x00\x00' * int(RATE * S['tail']))
os.makedirs(os.path.join(root, 'assets'), exist_ok=True)
w = wave.open(os.path.join(root, 'assets/voice.wav'), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
w.writeframes(b''.join(out_frames)); w.close()
json.dump({'duration': round(sum(len(f) for f in out_frames) / 2 / RATE, 3), 'segments': timing}, open(os.path.join(root, 'build/timing.json'), 'w'), ensure_ascii=False, indent=1)
print('duration', round(sum(len(f) for f in out_frames) / 2 / RATE, 2), 's, sentences', n)
