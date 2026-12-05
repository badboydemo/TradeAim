#!/usr/bin/env python3
"""Hookline core: pick clips from a transcript, cut + reframe to 9:16, burn captions.

  hookline.py pick <transcript.json> [--n 5] [--min 20] [--max 35] [--out clips.json]
  hookline.py cut  <video> <transcript.json|.jsonl> <clips.json> --outdir DIR
                   [--layout frame|follow|crop|fit] [--style bold|karaoke|pop|clean|rotate]
                   [--cta "Volg ons"] [--no-captions]

clips.json = list of clips. A clip is ONE moment or a multi-scene teaser:
  {"start": 12.3, "end": 41.0, "hook": "On-screen title", "title": "slug"}
  {"hook": "...", "title": "...", "scenes": [{"start": 1999.5, "end": 2008, "zoom": "in"},
                                              {"start": 2300, "end": 2310, "zoom": "out", "layout": "frame"}]}
Scene/clip options: layout, style, zoom (in|out|breathe|none), zoom_amp (default 0.2), period, tags (false = no
"full video at mm:ss" tag on multi-scene clips), tag_text, hook, title.
Everything runs offline with ffmpeg (+ OpenCV for face tracking). `pick` is a heuristic fallback;
the real clip choice is done by Claude following PLAYBOOK.md / METHOD.md (it writes clips.json).
"""
import argparse, json, os, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = shutil.which("ffmpeg") or str(pathlib.Path.home() / ".local/bin/ffmpeg")
W, H = 1080, 1920
BAND = 864       # height of the picture band in the "frame" layout (full width, blurred background above/below)
BAND_Y = 470     # where the band starts (hook text sits above it, captions below it)


# ---------- helpers ----------
def load_words(tr_path):
    p = pathlib.Path(tr_path)
    if p.suffix == ".jsonl":  # output of transcribe_chunks.py: one line per chunk
        segs = []
        for line in p.read_text().splitlines():
            if line.strip():
                segs.extend(json.loads(line)["segments"])
        return sorted(segs, key=lambda s: s["start"])
    return json.loads(p.read_text())


def ass_time(t):
    t = max(t, 0)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def mmss(t):
    t = int(t)
    return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%02d" % (t // 60, t % 60)


def slug(text, n=6):
    words = re.findall(r"[A-Za-z0-9]+", text.lower())[:n]
    return "-".join(words) or "clip"


# ---------- pick (heuristic fallback) ----------
def pick(segs, n=5, lo=20.0, hi=35.0):
    cands = []
    for i in range(len(segs)):
        for j in range(i, len(segs)):
            start, end = segs[i]["start"], segs[j]["end"]
            dur = end - start
            if dur > hi:
                break
            if dur < lo:
                continue
            text = " ".join(s["text"] for s in segs[i:j + 1])
            nwords = len(text.split())
            ends_clean = text.rstrip()[-1:] in ".?!"
            starts_clean = segs[i]["text"][:1].isupper()
            score = nwords / dur + (1.0 if ends_clean else 0) + (0.5 if starts_clean else 0)
            cands.append((score, start, end, i, text))
    cands.sort(reverse=True)
    chosen = []
    for score, start, end, i, text in cands:
        if all(end <= c["start"] or start >= c["end"] for c in chosen):
            first = " ".join(segs[i]["text"].split()[:8])
            chosen.append({"start": round(start, 2), "end": round(end, 2),
                           "hook": first.rstrip(",;:"), "title": slug(first), "score": round(score, 2)})
        if len(chosen) >= n:
            break
    return sorted(chosen, key=lambda c: c["start"])


# ---------- scenes ----------
def scenes_of(clip):
    if clip.get("scenes"):
        return [dict(s) for s in clip["scenes"]]
    return [{"start": clip["start"], "end": clip["end"], "zoom": clip.get("zoom")}]


def clip_words(segs, clip):
    """Words of the clip on the OUTPUT timeline (scenes are joined back to back).
    Returns (words, total_duration, marks) with marks = [(out_offset, scene_duration, source_start)]."""
    words, off, marks = [], 0.0, []
    for s in scenes_of(clip):
        t0, t1 = s["start"], s["end"]
        for sg in segs:
            for w in sg.get("words", []):
                if w["end"] > t0 - 0.05 and w["start"] < t1 + 0.05:
                    words.append((max(w["start"], t0) - t0 + off, min(w["end"], t1) - t0 + off, w["w"].strip()))
        marks.append((off, t1 - t0, t0))
        off += t1 - t0
    return words, off, marks


# ---------- captions (ASS, word-highlight) ----------
# Caption looks (owner-approved default = bold: white, black outline, NO box, spoken word yellow, lower third,
# max 3 words on screen). Pick per clip with "style" in clips.json or --style (rotate = a different one per clip).
STYLES = {
    "bold": {"line": "Style: Cap,Arial,70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,380,1",
             "words": 3, "chars": 20, "mode": "plain"},
    "karaoke": {"line": "Style: Cap,Arial,78,&H0000E6FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,380,1",
                "words": 3, "chars": 22, "mode": "k"},
    "pop": {"line": "Style: Cap,Arial,118,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,9,3,2,40,40,420,1",
            "words": 2, "chars": 14, "mode": "pop"},
    "clean": {"line": "Style: Cap,Arial,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,3,4,2,80,80,330,1",
              "words": 3, "chars": 26, "mode": "plain"},
}
HILITE = "&H0000E6FF&"      # colour of the word being spoken (ASS is BGR: this is yellow)
BASE_COLOUR = "&H00FFFFFF&"  # all other words (white)


def wrap_hook(text, width=22):
    """Break a hook into lines of <= width chars (ASS \\N) so it keeps a margin on a phone screen."""
    lines = []
    for part in text.split("\n"):          # explicit line breaks in clips.json are kept
        cur = ""
        for w in part.split():
            if cur and len(cur) + 1 + len(w) > width:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            lines.append(cur)
    return "\\N".join(lines)


def build_ass(segs, clip, cta=None, captions=True, style="bold"):
    cfg = STYLES[style]
    words, dur, marks = clip_words(segs, clip)
    head = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 2\n\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,"
        "MarginL,MarginR,MarginV,Encoding\n"
        "%s\n"
        "Style: Hook,Arial,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,2,8,60,60,230,1\n"
        "Style: Cta,Arial,66,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,200,1\n"
        "Style: Tag,Arial,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,7,50,50,70,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n" % (W, H, cfg["line"]))
    ev = []
    if clip.get("hook"):
        ev.append("Dialogue: 1,%s,%s,Hook,,0,0,0,,%s" % (ass_time(0.0), ass_time(min(3.5, dur)),
                                                           wrap_hook(clip["hook"])))
    if cta and dur > 4:
        ev.append("Dialogue: 1,%s,%s,Cta,,0,0,0,,%s" % (ass_time(dur - 2.5), ass_time(dur), cta))
    if len(marks) > 1 and clip.get("tags", True):  # teaser: show where each scene sits in the full video
        for off, d, t0 in marks:
            text = clip.get("tag_text", "Volledige video: {t}").format(t=mmss(t0))
            ev.append("Dialogue: 1,%s,%s,Tag,,0,0,0,,%s" % (ass_time(off), ass_time(off + d), text))
    if captions:
        line, groups = [], []
        for w in words:
            if line and (len(line) >= cfg["words"] or sum(len(x[2]) + 1 for x in line) + len(w[2]) > cfg["chars"]):
                groups.append(line)
                line = []
            line.append(w)
        if line:
            groups.append(line)
        for gi, g in enumerate(groups):
            start = g[0][0]
            end = groups[gi + 1][0][0] if gi + 1 < len(groups) else g[-1][1]
            end = min(max(end, g[-1][1]), start + 6)
            if cfg["mode"] == "k":
                parts = []
                for k, (ws, we, txt) in enumerate(g):
                    nxt = g[k + 1][0] if k + 1 < len(g) else we
                    parts.append("{\\k%d}%s" % (max(int(round((nxt - ws) * 100)), 1), txt))
                ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (ass_time(start), ass_time(end), " ".join(parts)))
            else:
                # the word being spoken right now is shown in the highlight colour (one event per word)
                pop = cfg["mode"] == "pop"
                anim = "{\\fscx70\\fscy70\\t(0,110,\\fscx100\\fscy100)}"
                for k, (ws, we, txt) in enumerate(g):
                    t_start = start if k == 0 else ws
                    t_end = g[k + 1][0] if k + 1 < len(g) else end
                    shown = []
                    for j, x in enumerate(g):
                        w = x[2].upper() if pop else x[2]
                        shown.append("{\\c%s}%s{\\c%s}" % (HILITE, w, BASE_COLOUR) if j == k else w)
                    text = (anim if (pop and k == 0) else "") + " ".join(shown)
                    ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (ass_time(t_start), ass_time(t_end), text))
    return head + "\n".join(ev) + "\n"


# ---------- framing ----------
FACE_MODEL = ROOT / "tools" / "models" / "face" / "yunet.onnx"


def probe_size(video):
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(video)], capture_output=True, text=True)
    m = re.search(r"Video:.*?, (\d{2,5})x(\d{2,5})", r.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else (1280, 720)


def face_track(video, t0, dur, src_w, step=0.5):
    """Where is the main face (as a 0-1 fraction of frame width) every `step` seconds? Returns [(t, cx)]
    smoothed, or [] if no face / OpenCV / model is missing. YuNet face detector via OpenCV."""
    try:
        import cv2, tempfile, glob
    except ImportError:
        return []
    if not FACE_MODEL.exists():
        return []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", "%.3f" % t0, "-t", "%.3f" % dur,
                        "-i", str(pathlib.Path(video).resolve()), "-vf", "fps=%g,scale=640:-2" % (1 / step),
                        tmp + "/f_%04d.jpg"], check=True)
        files = sorted(glob.glob(tmp + "/f_*.jpg"))
        det = None
        raw = []
        for f in files:
            img = cv2.imread(f)
            if img is None:
                raw.append(None)
                continue
            h, w = img.shape[:2]
            if det is None:
                det = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (w, h), 0.5, 0.3, 5000)
            det.setInputSize((w, h))
            _, faces = det.detect(img)
            if faces is None or len(faces) == 0:
                raw.append(None)
            else:
                x, y, fw, fh = max(faces, key=lambda r: r[2] * r[3])[:4]
                raw.append((x + fw / 2.0) / w)
    pts = [(i * step, v) for i, v in enumerate(raw) if v is not None]
    if not pts:
        return []
    filled, last = [], pts[0][1]       # hold the last known position through gaps, then smooth
    for v in raw:
        last = v if v is not None else last
        filled.append(last)
    k = 3
    sm = [sum(filled[max(0, i - k):i + k + 1]) / len(filled[max(0, i - k):i + k + 1]) for i in range(len(filled))]
    return [(i * step, sm[i]) for i in range(0, len(sm), int(round(1 / step)))] + [((len(sm) - 1) * step, sm[-1])]


def pw_expr(points, fmt="%.1f"):
    """ffmpeg expression in t: piecewise-linear path through [(t, value)]."""
    pts = []
    for t, v in points:
        if not pts or t > pts[-1][0] + 1e-6:
            pts.append((t, v))
    expr = fmt % pts[-1][1]
    for i in range(len(pts) - 2, -1, -1):
        (ta, va), (tb, vb) = pts[i], pts[i + 1]
        expr = ("if(lt(t,%.2f)," + fmt + "+(" + fmt + ")*(t-%.2f)/%.2f,%s)") % (tb, va, vb - va, ta, tb - ta, expr)
    return expr


def zoom_expr(mode, d, amp, period):
    """Zoom factor Z(t) for a scene of d seconds: 'in' 1->1+amp, 'out' 1+amp->1, 'breathe' in then back out."""
    if mode == "none":
        return "1"
    if mode == "in":
        return "(1+%.3f*(0.5-0.5*cos(PI*t/%.2f)))" % (amp, d)
    if mode == "out":
        return "(1+%.3f*(0.5+0.5*cos(PI*t/%.2f)))" % (amp, d)
    return "(1+%.3f*(0.5-0.5*cos(2*PI*t/%.2f)))" % (amp, period)


def bg_chain(i, d):
    """Designed background for scene i (needs [a<i>] = copy of the video): soft colour glow of the frame mixed with a
    deep-navy radial gradient so every scene sits on the same dark, branded canvas. Output label [bg<i>]."""
    return ("[a%d]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,boxblur=45:8,"
            "eq=brightness=0.04:saturation=1.4,format=yuv420p[bb%d];"
            "color=c=0x0d1a2a:s=%dx%d:r=30:d=%.3f,vignette=PI/3.2,format=yuv420p[nv%d];"
            "[bb%d][nv%d]blend=all_mode=normal:all_opacity=0.6[bg%d];"
            % (i, W, H, W, H, i, W, H, d, i, i, i, i))


def scene_chain(video, i, sc, layout, sw, sh, delogo=None):
    """ffmpeg filter chain for scene i: [i:v] -> [v<i>] at 1080x1920, 30 fps."""
    d = sc["end"] - sc["start"]
    lay = sc.get("layout") or layout
    pre = ""
    if delogo:  # mask the source broadcaster's corner logos before reframing
        pre = "[%d:v]%s[s%d];" % (i, ",".join("delogo=x=%d:y=%d:w=%d:h=%d" % tuple(r) for r in delogo), i)
    if lay == "frame":
        track = face_track(video, sc["start"], d, sw)
        fx = pw_expr(track, "%.4f") if track else "0.5"
        zmode = sc.get("zoom") or "breathe"
        z = zoom_expr(zmode, d, float(sc.get("zoom_amp", 0.2)), float(sc.get("period") or (d if d <= 15 else 14.0)))
        print("  scene %d: frame layout, zoom %s, %s" % (i, zmode, "face tracked" if track else "no face (centred)"))
        chain = ("[%d:v]split[a%d][b%d];" % (i, i, i)) + bg_chain(i, d) + (
            "[b%d]scale=w='trunc(%d*iw/ih*%s/2)*2':h='trunc(%d*%s/2)*2':eval=frame,"
            "crop=w=%d:h=%d:x='min(max(%s*iw-%d/2,0),iw-%d)':y='(ih-%d)*0.3'[fg%d];[bg%d][fg%d]overlay=0:%d"
            % (i, BAND, z, BAND, z, W, BAND, fx, W, W, BAND, i, i, i, BAND_Y))
    elif lay == "follow":
        cw = int(sh * W / H) // 2 * 2
        track = face_track(video, sc["start"], d, sw)
        expr = pw_expr([(t, min(max(cx * sw - cw / 2.0, 0), sw - cw)) for t, cx in track]) if track else str((sw - cw) // 2)
        print("  scene %d: follow crop (%s)" % (i, "face tracked" if track else "no face (centred)"))
        chain = "[%d:v]crop=w=%d:h=%d:x='%s':y=0,scale=%d:%d:flags=lanczos" % (i, cw, sh, expr, W, H)
    elif lay == "crop":
        chain = "[%d:v]scale=-2:%d,crop=%d:%d" % (i, H, W, H)
    else:  # fit: whole frame centred over a blurred copy (keeps everyone in shot)
        chain = ("[%d:v]split[a%d][b%d];" % (i, i, i)) + bg_chain(i, d) + (
            "[b%d]scale=%d:-2[fg%d];[bg%d][fg%d]overlay=(W-w)/2:(H-h)/2" % (i, W, i, i, i))
    if pre:
        chain = chain.replace("[%d:v]" % i, "[s%d]" % i, 1)
    return pre + chain + ",setsar=1,fps=30,format=yuv420p[v%d]" % i


# ---------- cut ----------
def cut(video, segs, clips, outdir, layout="frame", cta=None, captions=True, style="bold"):
    outdir = pathlib.Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    sw, sh = probe_size(video)
    names = list(STYLES)
    outs = []
    for n, clip in enumerate(clips, 1):
        base = "clip-%02d_%s" % (n, clip.get("title") or "clip")
        st = clip.get("style") or style
        if st == "rotate":
            st = names[(n - 1) % len(names)]
        if st not in STYLES:
            raise SystemExit("unknown caption style %r (use: %s, rotate)" % (st, ", ".join(names)))
        scenes = scenes_of(clip)
        print("  clip %d: %d scene(s), caption style %s" % (n, len(scenes), st))
        ass_name = base + ".ass"
        (outdir / ass_name).write_text(build_ass(segs, clip, cta, captions, st), encoding="utf-8")
        lay = clip.get("layout") or layout
        inputs, parts, concat_in = [], [], ""
        for i, sc in enumerate(scenes):
            d = sc["end"] - sc["start"]
            inputs += ["-ss", "%.3f" % sc["start"], "-t", "%.3f" % d, "-i", str(pathlib.Path(video).resolve())]
            parts.append(scene_chain(video, i, sc, sc.get("layout") or lay, sw, sh, clip.get("delogo")))
            fade = min(0.08, d / 4)
            parts.append("[%d:a]afade=t=in:st=0:d=0.05,afade=t=out:st=%.3f:d=%.3f[a%d]" % (i, d - fade, fade, i))
            concat_in += "[v%d][a%d]" % (i, i)
        parts.append("%sconcat=n=%d:v=1:a=1[vc][ac]" % (concat_in, len(scenes)))
        parts.append("[vc]subtitles=%s[vo]" % ass_name)
        out = base + ".mp4"
        cmd = ([FFMPEG, "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(parts), "-map", "[vo]", "-map", "[ac]",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out])
        subprocess.run(cmd, cwd=str(outdir), check=True)  # cwd=outdir so the .ass path needs no escaping
        outs.append(str(outdir / out))
        print("  made", outdir / out)
    return outs


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("transcript"); p.add_argument("--n", type=int, default=5)
    p.add_argument("--min", type=float, default=20); p.add_argument("--max", type=float, default=35)
    p.add_argument("--out")
    c = sub.add_parser("cut")
    c.add_argument("video"); c.add_argument("transcript"); c.add_argument("clips")
    c.add_argument("--outdir", required=True)
    c.add_argument("--layout", default="frame", choices=["frame", "follow", "crop", "fit"])
    c.add_argument("--cta"); c.add_argument("--no-captions", action="store_true")
    c.add_argument("--style", default="bold", help="bold|karaoke|pop|clean|rotate (per-clip 'style' in clips.json wins)")
    a = ap.parse_args()
    if a.cmd == "pick":
        clips = pick(load_words(a.transcript), a.n, a.min, a.max)
        txt = json.dumps(clips, ensure_ascii=False, indent=1)
        if a.out:
            pathlib.Path(a.out).write_text(txt)
            print("wrote %d clips -> %s" % (len(clips), a.out))
        else:
            print(txt)
    else:
        clips = json.loads(pathlib.Path(a.clips).read_text())
        cut(a.video, load_words(a.transcript), clips, a.outdir, a.layout, a.cta, not a.no_captions, a.style)


if __name__ == "__main__":
    main()
