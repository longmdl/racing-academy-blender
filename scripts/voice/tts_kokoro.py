"""Script -> voice.wav with Kokoro (local, free, Apache-2.0 model). One steady narrator tone.

Run with the voice venv (pip install kokoro soundfile):  python tts_kokoro.py SCRIPT.txt out/voice.wav
  --voice bm_george    US male: am_michael, am_fenrir, am_puck | UK male: bm_george, bm_fable | UK female: bf_emma
  --lang a|b           a = US English, b = UK English (must match the voice prefix)
  --speed 1.15         keep it 1.0-1.3: higher speeds distort the voice (the old 1.6 sounded robotic)
  --max-gap 0.28       pauses longer than this are shortened to it (natural phrasing kept, dead air removed)
  --pron PRON.json     {"Verstappen": "fəɹstˈæpən", ...} IPA for names; fed to Kokoro as [word](/ipa/)
SCRIPT.txt: plain narration, one paragraph per line. Each LINE is synthesised in one pass, so Kokoro phrases whole
sentences together (never sentence-by-sentence with fixed gaps). Write numbers as they are spoken.
"""
import argparse, json, re, sys
import numpy as np
import soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument("script"); ap.add_argument("out")
ap.add_argument("--voice", default="bm_george"); ap.add_argument("--lang", default="b")
ap.add_argument("--speed", type=float, default=1.15); ap.add_argument("--max-gap", type=float, default=0.28)
ap.add_argument("--para-gap", type=float, default=0.22); ap.add_argument("--pron")
a = ap.parse_args()

from kokoro import KPipeline  # imported late so --help is instant
SR = 24000
pron = json.load(open(a.pron, encoding="utf8")) if a.pron else {}


def with_pron(line: str) -> str:
    for word, ipa in pron.items():
        line = re.sub(rf"\b{re.escape(word)}\b", f"[{word}](/{ipa}/)", line)
    return line


def squeeze(x: np.ndarray, max_gap: float, thr_db=-42.0) -> np.ndarray:
    """shorten silent runs longer than max_gap to max_gap (20 ms frames), keep everything else untouched"""
    hop = int(SR * 0.02)
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, 1) + 1e-12)
    quiet = 20 * np.log10(rms) < thr_db
    keep, i, lim = [], 0, int(max_gap / 0.02)
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]: j += 1
            run = j - i
            if run > lim:  # keep the head and tail of the pause so breaths/decays are not cut
                keep.append(x[i * hop: (i + lim // 2) * hop]); keep.append(x[(j - (lim - lim // 2)) * hop: j * hop])
            else:
                keep.append(x[i * hop: j * hop])
            i = j
        else:
            j = i
            while j < n and not quiet[j]: j += 1
            keep.append(x[i * hop: j * hop]); i = j
    keep.append(x[n * hop:])
    return np.concatenate(keep)


pipe = KPipeline(lang_code=a.lang, repo_id="hexgrad/Kokoro-82M")
lines = [l.strip() for l in open(a.script, encoding="utf8") if l.strip()]
parts = []
for line in lines:
    audio = [np.asarray(c.numpy() if hasattr(c, "numpy") else c, np.float32) for _, _, c in pipe(with_pron(line), voice=a.voice, speed=a.speed, split_pattern=r"\n+")]
    x = np.concatenate(audio)
    idx = np.where(np.abs(x) > 0.005)[0]
    x = x[max(0, idx[0] - 240): idx[-1] + 1200] if len(idx) else x
    parts += [x, np.zeros(int(SR * a.para_gap), np.float32)]
y = squeeze(np.concatenate(parts[:-1]), a.max_gap)
y = y / max(1e-6, np.abs(y).max()) * 0.89
sf.write(a.out, y, SR, subtype="PCM_16")
words = len(re.findall(r"[A-Za-z0-9']+", " ".join(lines)))
dur = len(y) / SR
print(f"{a.out}: {dur:.1f} s, {words} words, {words / dur:.2f} words/s, voice {a.voice} speed {a.speed}")
