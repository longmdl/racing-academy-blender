"""Study 5 reference videos -> contact sheets + measurements + a DRAFT style bible with numbers (not adjectives).

python study.py <ref_dir> [--ffmpeg ffmpeg] [--whisper small.en] [--max-min 15]

<ref_dir>/vids/  : the 5 reference videos (any names, mp4/mov/mkv/webm, any aspect, shorts or long-form).
Writes:
  sheets/<stem>_overview.jpg      60 frames spread over the whole video (one-look summary)
  sheets/<stem>_m##.jpg           1 frame per second, one sheet per minute (60 tiles): pacing, framing, graphics
  frames/<stem>_####.jpg          6 full-size stills at 10/25/40/55/70/85 % (graphics close-up study)
  tx/<stem>.txt + .words.json     transcript (faster-whisper, local) if installed
  measure/summary.json            per video: duration, aspect, cuts/min, shot-length percentiles, hold vs move,
                                  luma/contrast/saturation, dominant hues, loudness (LUFS/LRA), speech rate, hook line
  STYLE_DRAFT.md                  measured numbers in the STYLE_BIBLE_TEMPLATE sections. Claude then LOOKS at the
                                  sheets and fills in the visual grammar (graphics, lenses, narration voice) by hand.
Rules: study the craft only. Never copy a reference's script, shots, branding, watermark, music or channel name.
"""
import argparse, json, pathlib, re, subprocess
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("ref_dir"); ap.add_argument("--ffmpeg", default="ffmpeg"); ap.add_argument("--whisper", default="small.en")
ap.add_argument("--max-min", type=float, default=15.0, help="analyse at most this many minutes per video")
a = ap.parse_args()
root = pathlib.Path(a.ref_dir); FF = a.ffmpeg
FP = str(pathlib.Path(FF).with_name("ffprobe" + pathlib.Path(FF).suffix)) if FF != "ffmpeg" else "ffprobe"
for d in ("sheets", "frames", "measure", "tx"): (root / d).mkdir(exist_ok=True)
vids = sorted(p for p in (root / "vids").iterdir() if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".m4v"))
if len(vids) < 5: print(f"NOTE: {len(vids)} videos found; 5 gives a reliable average (fewer works, numbers are noisier)")

def run(*args): subprocess.run([FF, "-v", "error", "-y", *args], check=True)
def probe(p):
    j = json.loads(subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                                   "-of", "json", str(p)], capture_output=True, text=True, check=True).stdout)
    s = j["streams"][0]; n, d = s["r_frame_rate"].split("/")
    return float(j["format"]["duration"]), int(s["width"]), int(s["height"]), float(n) / float(d)

def frames(path, W, H, fps, dur):
    p = subprocess.Popen([FF, "-v", "error", "-t", str(dur), "-i", str(path), "-vf", f"fps={fps},scale={W}:{H}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = W * H * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32) / 255

def shift(g0, g1, win):
    F = np.fft.fft2(g0 * win) * np.conj(np.fft.fft2(g1 * win)); r = np.fft.ifft2(F / (np.abs(F) + 1e-6)).real
    y, x = np.unravel_index(np.argmax(r), r.shape); H, W = g0.shape
    if y > H // 2: y -= H
    if x > W // 2: x -= W
    return float(np.hypot(x, y)), float(r.max())

def loudness(path):
    out = subprocess.run([FF, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", out); L = re.findall(r"LRA:\s+([\d.]+) LU", out)
    return (float(I[-1]) if I else None, float(L[-1]) if L else None)

def transcribe(path, stem):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    wav = root / "tx" / f"{stem}.wav"; run("-i", str(path), "-ac", "1", "-ar", "16000", str(wav))
    m = WhisperModel(a.whisper, device="cpu", compute_type="int8"); segs, _ = m.transcribe(str(wav), word_timestamps=True)
    words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in s.words if w.word.strip()]
    wav.unlink(missing_ok=True)
    if not words: return None
    text = " ".join(w["w"] for w in words); (root / "tx" / f"{stem}.txt").write_text(text, encoding="utf8")
    (root / "tx" / f"{stem}.words.json").write_text(json.dumps(words), encoding="utf8")
    ts = np.array([w["s"] for w in words]); gaps = np.diff(ts); sents = [s for s in re.split(r"(?<=[.?!])\s+", text) if s]
    return dict(words=len(words), wpm=round(60 * len(words) / max(ts[-1] - ts[0], 1e-3), 1), first_word_s=round(float(ts[0]), 2),
                pauses_over_0_6s_per_min=round(float((gaps > 0.6).sum()) / max((ts[-1] - ts[0]) / 60, 1e-3), 1),
                mean_sentence_words=round(float(np.mean([len(s.split()) for s in sents])), 1), questions=sum(s.endswith("?") for s in sents),
                hook=" ".join(w["w"] for w in words[:30]))

summary = {}
for v in vids:
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", v.stem)[:40]; dur, w0, h0, fps0 = probe(v); land = w0 >= h0
    W, H = (320, 180) if land else (180, 320); T = min(dur, a.max_min * 60)
    tile = f"scale={W}:{H}:flags=area,tile=10x6"
    run("-i", str(v), "-vf", f"fps=60/{dur:.3f},{tile}", "-frames:v", "1", "-q:v", "3", str(root / "sheets" / f"{stem}_overview.jpg"))
    run("-t", str(T), "-i", str(v), "-vf", f"fps=1,{tile}", "-q:v", "4", "-start_number", "1", str(root / "sheets" / f"{stem}_m%02d.jpg"))
    for k in (0.10, 0.25, 0.40, 0.55, 0.70, 0.85):
        run("-ss", f"{dur * k:.2f}", "-i", str(v), "-frames:v", "1", "-q:v", "2", str(root / "frames" / f"{stem}_{int(k * 100):02d}.jpg"))
    # picture stats at 10 fps (cuts, motion, grade); caption band = lower 25 % masked out of the grade stats
    mw, mh = (256, 144) if land else (144, 256); win = np.outer(np.hanning(mh), np.hanning(mw)).astype(np.float32)
    mask = np.ones((mh, mw), bool); mask[int(0.72 * mh):] = False
    lum, std, sat, hue_hist, motion, cuts = [], [], [], np.zeros(12), [], []; prev = prevh = None
    for i, f in enumerate(frames(v, mw, mh, 10, T)):
        g = f @ np.array([0.2126, 0.7152, 0.0722], np.float32); m = g[mask]; lum.append(m.mean()); std.append(m.std())
        mx, mn = f.max(2), f.min(2); s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0); sat.append(s[mask].mean())
        if i % 5 == 0:
            r, gg, b = (f[..., k][mask] for k in range(3)); sel = s[mask] > 0.35
            hue_hist += np.histogram((np.degrees(np.arctan2(np.sqrt(3) * (gg - b), 2 * r - gg - b)) % 360)[sel], 12, (0, 360))[0]
        h = np.histogram(g, 32, (0, 1))[0] / g.size
        if prev is not None:
            if 0.5 * np.abs(h - prevh).sum() > 0.45: cuts.append(i / 10)
            px, conf = shift(prev, g, win); motion.append(px if conf > 0.05 else np.nan)
        prev, prevh = g, h
    shots = np.diff([0.0] + cuts + [T]); mo = np.array(motion); I, LRA = loudness(v)
    hue_names = ["red", "orange", "yellow", "lime", "green", "teal", "cyan", "azure", "blue", "violet", "magenta", "rose"]
    hh = hue_hist / max(hue_hist.sum(), 1)
    summary[stem] = dict(duration_s=round(dur, 1), size=[w0, h0], fps=round(fps0, 2), aspect="16:9 landscape" if land else "9:16 vertical",
        cuts_per_min=round(60 * len(cuts) / T, 1), shot_len_s=dict(p10=round(float(np.percentile(shots, 10)), 2), median=round(float(np.median(shots)), 2),
        p90=round(float(np.percentile(shots, 90)), 2)), hold_frac=round(float(np.nanmean(mo < 0.4)), 2),
        luma=round(float(np.median(lum)), 3), contrast=round(float(np.median(std)), 3), saturation=round(float(np.median(sat)), 3),
        top_hues=[hue_names[i] for i in np.argsort(hh)[::-1][:3]], lufs=I, lra=LRA, speech=transcribe(v, stem))
    print(stem, summary[stem]["aspect"], summary[stem]["cuts_per_min"], "cuts/min", summary[stem]["shot_len_s"], "LUFS", I, flush=True)
(root / "measure" / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf8")

def avg(key, sub=None):
    vals = [(s[key][sub] if sub else s[key]) for s in summary.values() if s.get(key) is not None and (not sub or s[key].get(sub) is not None)]
    return round(float(np.median(vals)), 2) if vals else "n/a"
sp = [s["speech"] for s in summary.values() if s["speech"]]
md = f"""# STYLE DRAFT (measured from {len(summary)} reference videos)

Fill the [LOOK] items by studying sheets/ and frames/, then copy into the project's STYLE_BIBLE.md.
Craft only: never copy their scripts, shots, branding, watermark, music or channel name.

## Format
- Aspect: {", ".join(sorted(set(s["aspect"] for s in summary.values())))}; durations {", ".join(str(s["duration_s"]) + " s" for s in summary.values())}
- Frame rates: {", ".join(str(s["fps"]) for s in summary.values())}

## Pacing (median of the videos)
- Cuts per minute: {avg("cuts_per_min")}
- Shot length: p10 {avg("shot_len_s", "p10")} s / median {avg("shot_len_s", "median")} s / p90 {avg("shot_len_s", "p90")} s
- Camera holding still: {avg("hold_frac")} of the time (the rest is moving)

## Grade
- Luma {avg("luma")}, contrast {avg("contrast")}, saturation {avg("saturation")}  (0-1; ~0.35 sat = natural, >0.5 = punchy)
- Dominant hues: {"; ".join(", ".join(s["top_hues"]) for s in summary.values())}

## Sound
- Loudness: {avg("lufs")} LUFS integrated, LRA {avg("lra")} LU

## Narration
- Speech rate: {round(float(np.median([x["wpm"] for x in sp])), 0) if sp else "n/a"} words/min; mean sentence {round(float(np.median([x["mean_sentence_words"] for x in sp])), 1) if sp else "n/a"} words
- Voice starts at {round(float(np.median([x["first_word_s"] for x in sp])), 2) if sp else "n/a"} s; pauses >0.6 s: {round(float(np.median([x["pauses_over_0_6s_per_min"] for x in sp])), 1) if sp else "n/a"} per minute
- Hooks (first ~30 words; study the SHAPE, do not reuse the words):
""" + "".join(f"  - {s['speech']['hook']}\n" for s in summary.values() if s["speech"]) + """
## [LOOK] fill in from the sheets
- Shot types and their share (aerial / broadcast long lens / onboard / macro / diagram / presenter):
- Lenses and camera heights:
- Graphics grammar (title cards, callouts, lower thirds, data panels, track maps, speed traces): position, font weight, colours, motion in/out
- Teaching devices (racing-line ribbons, brake markers, ghost cars, slow motion, freeze frames, split screen):
- Transitions (hard cut / whip / dissolve / wipe) and where they are used:
- Captions on screen? size, position, words per card:
- Music role (bed under voice / stings on chapters / silence for beats):
- Structure: hook length, chapter count, recap, outro / call to action:
"""
(root / "STYLE_DRAFT.md").write_text(md, encoding="utf8"); print("STUDY_DONE", root / "STYLE_DRAFT.md")
