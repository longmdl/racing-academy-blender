"""Full mix from <project>/sound.json: cinematic score (cine.py) ducked under the voice + engine/ambience SFX -> mix.wav.

python sound_mix.py <project_dir>      (needs voice.wav + words.json + overlay.json + sound.json)

sound.json:
{
 "music": {"bpm": 112, "key": 40, "seed": 7,
           "sections": [[0, 12, 0, "minor"], [12, 60, 2, "minor"], [60, 75, -1, "minor"], [75, 120, 3, "major"]],
           "braams": [[0, 1.0], [60, 0.9]], "risers": [[58.5, 60]], "drops": [], "hits": []},
           level 0 = drone+pad, 1 = +pulse, 2 = +percussion, 3 = full; -1 = tension bed only (mechanism explained / dramatic pause)
 "sfx": [ {"shot": 3, "kind": "engine", "mode": "pass|accel|decel|cruise|idle", "engine": "v6h|v8|v10|v12", "at": 0.4, "gain": 0.55, "pan": -0.1},
          {"shot": 5, "kind": "wind", "gain": 0.25}, {"shot": 5, "kind": "crowd", "gain": 0.3, "at": 1.0} ],
 "levels": {"music_lu": -13, "sfx_lu": -12, "target_lufs": -14, "ceiling_dbtp": -1.2, "duck_db": -3}
}
Levels are relative to the voice loudness (music 13 LU under, SFX 12 LU under). YouTube normalises to -14 LUFS.
Engine sounds are synthesised (f1_engine.py): never paste in sounds ripped from games or broadcasts.
"""
import json, os, sys, wave
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dsp import SR, ns, rng, lp, bp, colored, fades, pan, st, place, dbg, integrated, true_peak, write_wav
import cine
from f1_engine import engine

D = sys.argv[1]
OV = json.load(open(os.path.join(D, "overlay.json"), encoding="utf8")); SN = json.load(open(os.path.join(D, "sound.json"), encoding="utf8"))
DUR = OV["total"]; N = ns(DUR); SH = {int(k): v for k, v in OV["shots"].items()}; LV = {"music_lu": -13, "sfx_lu": -12, "target_lufs": -14, "ceiling_dbtp": -1.2, "duck_db": -3}
LV.update(SN.get("levels", {}))

def wind(dur, r):
    n = ns(dur); return fades(lp(colored(n, r, 0.6), 900) * 0.5, 0.3, 0.6)
def crowd(dur, r):
    n = ns(dur); t = np.arange(n) / SR
    return fades(bp(colored(n, r, 0.3), 450, 3400) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * t)), 0.5, 0.8)

def sfx():
    s = np.zeros((2, N)); r = rng(11)
    def put(y, at, gain=1.0, p=0.0):
        y = np.asarray(y, float); y = pan(y, p) if y.ndim == 1 else y; place(s, y * gain, at)
    for e in SN.get("sfx", []):
        a, b = SH[e["shot"]]; d = b - a - e.get("at", 0.0); at = a + e.get("at", 0.0)
        if e["kind"] == "engine": y = engine(d, mode=e.get("mode", "cruise"), kind=e.get("engine", "v6h"), seed=e.get("seed", e["shot"]))
        elif e["kind"] == "wind": y = wind(d, r)
        elif e["kind"] == "crowd": y = crowd(d, r)
        else: continue
        put(fades(y, 0.01, 0.08), at, e.get("gain", 0.5), e.get("pan", 0.0))
    return s

def duck(words, depth, pre=0.08, post=0.12):
    ctrl = 1000; va = np.zeros(int(DUR * ctrl) + 2)
    for w in words: va[max(0, int((w["s"] - pre) * ctrl)): int((w["e"] + post) * ctrl)] = 1
    env = np.zeros_like(va); e = 0.0; ka, kr = 1 - np.exp(-1 / (0.07 * ctrl)), 1 - np.exp(-1 / (0.45 * ctrl))
    for i, x in enumerate(va): e += (x - e) * (ka if x > e else kr); env[i] = e
    return dbg(np.interp(np.arange(N) / SR, np.arange(len(env)) / ctrl, depth * env))

def limiter(x, ceil_db):
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    c = dbg(ceil_db)
    for _ in range(4):
        up = np.abs(signal.resample_poly(x, 4, 1, axis=-1)).max(0); env = up[: (len(up) // 4) * 4].reshape(-1, 4).max(1)
        env = np.pad(env, (0, x.shape[1] - len(env)), mode="edge")
        x = x * uniform_filter1d(minimum_filter1d(np.minimum(1.0, c / np.maximum(env, 1e-9)), ns(0.012)), ns(0.005))
        if true_peak(x) <= ceil_db: break
        c *= dbg(-0.3)
    return x

if __name__ == "__main__":
    w = wave.open(os.path.join(D, "voice.wav")); vr = w.getframerate()
    v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    if vr != SR: v = signal.resample_poly(v, SR, vr)
    vv = np.zeros(N); vv[: min(N, len(v))] = v[:N]; V = st(vv)
    words = json.load(open(os.path.join(D, "words.json"), encoding="utf8")); m = SN["music"]
    M = cine.score(DUR, [tuple(x) for x in m["sections"]], braams=[tuple(x) for x in m.get("braams", [])], risers=[tuple(x) for x in m.get("risers", [])],
                   drops=m.get("drops", []), hits=m.get("hits", []), bpm=m.get("bpm", 112), key=m.get("key", 40), seed=m.get("seed", 7), end=DUR - 0.6)
    M = M * duck(words, LV["duck_db"]); S = sfx(); Lv = integrated(V)
    M *= dbg(Lv + LV["music_lu"] - integrated(M))
    if np.abs(S).max() > 0: S *= dbg(Lv + LV["sfx_lu"] - integrated(S))
    pre = V + M + S; g = LV["target_lufs"] - integrated(pre)
    for _ in range(3):
        mix = limiter(pre * dbg(g), LV["ceiling_dbtp"]); err = LV["target_lufs"] - integrated(mix)
        if abs(err) < 0.1: break
        g += err
    mix = fades(mix, 0.002, 0.05); write_wav(os.path.join(D, "mix.wav"), mix)
    print(f"MIX_DONE {integrated(mix):.1f} LUFS, true peak {true_peak(mix):.1f} dBTP, {mix.shape[1] / SR:.2f} s")
