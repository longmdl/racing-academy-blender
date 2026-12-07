"""F1 engine family (original additive synthesis, no game/real recordings reused).
The V10 is the reference model (a late-90s style scream). The others follow the same physics:
a comb of harmonics on the engine-cycle tone f0 = rpm/120, loudest at the firing order = cylinder count
(V12 -> order 12, V10 -> 10, V8 -> 8, V6 -> 6), each with its own harmonic balance and extras.

    from f1_engine import engine
    y = engine(dur, mode="accel"|"cruise"|"decel"|"idle"|"pass", kind="v12"|"v10"|"v8"|"v6h", seed=1, top=None)

kind  era / revs at `top`        scream            character
v12   1989-95, ~14,500 rpm       order 12 ~1.45 kHz silky, bright, dense, strong order 6
v10   1995-2005, ~16,500 rpm     order 10 ~1.38 kHz the classic V10 scream (reference)
v8    2006-13, 19,000 rpm 2.4 L  order 8  ~1.27 kHz harder, raspier edge, strong order 4
v6h   2014+, ~12,000 rpm 1.6 L T order 6  ~600 Hz  deep, muffled by the turbo, turbo whistle, MGU-K whine,
                                                    fast 8-speed shifts, wastegate chatter on lift
"""
import numpy as np
from dsp import SR, ns, lp, hp, fades

KINDS = {
    "v12": dict(top=121, orders={12: 0, 6: -3, 24: -8, 3: -8, 18: -10, 1: -12, 2: -12, 4: -11, 9: -12, 8: -13,
                                 10: -14, 14: -14, 15: -13, 16: -14, 20: -13, 30: -12, 36: -13},
                rest=(-16, 0.2, 24), max_hz=6000, wobble=0.05, air=0.006, drops=(0.85, 0.9), rasp=0.0),
    "v10": dict(top=138, orders={1: -8, 2: -10, 3: -2, 4: -14, 5: -3, 6: -15, 7: -15, 8: -12, 9: -15, 10: 0, 11: -16,
                                 12: -12, 13: -15, 14: -16, 15: -12, 16: -16, 17: -17, 18: -16, 19: -17, 20: -9},
                rest=(-15, 0.35, 20), max_hz=4500, wobble=0.08, air=0.01, drops=(0.85, 0.9), rasp=0.0),
    "v8": dict(top=158, orders={8: 0, 4: -2, 16: -7, 2: -6, 12: -9, 1: -10, 6: -11, 3: -12, 5: -12, 10: -12,
                                24: -11, 7: -13, 9: -13, 20: -13},
               rest=(-13, 0.3, 16), max_hz=5000, wobble=0.1, air=0.02, drops=(0.86, 0.9), rasp=0.35),
    "v6h": dict(top=100, orders={6: 0, 3: -1, 12: -8, 9: -8, 1: -6, 2: -8, 4: -10, 18: -12, 5: -13, 7: -14,
                                 8: -13, 15: -14, 24: -14},
                rest=(-16, 0.3, 18), max_hz=2800, wobble=0.06, air=0.015, drops=(0.9, 0.93), rasp=0.15,
                turbo=0.09, mguk=0.05, gearT=0.4),
}


def _db(spec, k):
    base, slope, k0 = spec["rest"]
    return spec["orders"].get(k, base - slope * max(0, k - k0))


def _pitch(n, dur, mode, top, drops=(0.85, 0.9), T0=0.55):
    t = np.arange(n) / SR
    pts = []
    if mode == "accel":                       # up through the gears, concave climb per gear
        tt, T, g = 0.0, T0, 0
        lo = top * 0.70
        while tt < dur:
            k = np.linspace(0, 1, 12)[1:]
            for u in k: pts.append((tt + u * T, lo + (top - lo) * (1 - (1 - u) ** 1.8)))
            drop = drops[0] if g < 3 else drops[1]
            pts.append((tt + T + 0.08, top * drop)); tt += T + 0.08
            lo = top * drop; T *= 1.4; g += 1
        pts.insert(0, (0, top * 0.70))
    elif mode == "cruise":                    # top gear on a straight, slow flattening climb
        for u in np.linspace(0, 1, 20): pts.append((u * dur, top * (0.9 + 0.1 * (1 - (1 - u) ** 2))))
    elif mode == "decel":                     # long brake dive with downshift steps
        tt, v = 0.0, top
        pts.append((0, v))
        while tt < dur:
            tt += 0.35; v *= 0.86; pts.append((tt, v)); pts.append((tt + 0.05, v * 1.08)); tt += 0.05
    elif mode == "idle":                      # pit lane: low idle with throttle blips
        base = top * 0.38
        pts = [(0, base)]
        for c in np.arange(0.3, dur, 0.6): pts += [(c, base), (c + 0.07, base * 1.9), (c + 0.4, base)]
    elif mode == "pass":                      # flat-out drive-by with doppler drop
        x = (t - dur * 0.5) / (dur * 0.12)
        return top * (1 + 0.13 * -np.tanh(x))
    else:
        raise ValueError(mode)
    pts.append((dur + 1, pts[-1][1]))
    ts, vs = zip(*sorted(pts))
    return np.interp(t, ts, vs)


def engine(dur, mode="cruise", kind="v10", seed=1, top=None, crackle=0.15, wobble_hz=8.0):
    spec = KINDS[kind]
    top = spec["top"] if top is None else top
    r = np.random.default_rng(seed)
    n = ns(dur)
    f0 = _pitch(n, dur, mode, top, spec["drops"], spec.get("gearT", 0.55))
    t = np.arange(n) / SR
    f0 = f0 * (1 + 0.002 * np.sin(2 * np.pi * 6.1 * t + r.random() * 6))
    ph = 2 * np.pi * np.cumsum(f0) / SR
    y = np.zeros(n)
    max_hz = spec["max_hz"]
    for k in range(1, 40):
        a = 10 ** (_db(spec, k) / 20) * np.clip((max_hz - k * f0) / 600, 0, 1)
        if not a.any(): continue
        y += a * np.sin(k * ph + r.random() * 6.28)
    y *= 1 + spec["wobble"] * np.sin(2 * np.pi * wobble_hz * t)
    y += spec["air"] * lp(r.standard_normal(n), 3000)
    if crackle > 0:                                                         # light cracks on upshifts / lifts
        df = np.diff(f0, prepend=f0[0]) * SR
        thr = -40 * top / 135
        drops = np.where((df < thr) & (np.roll(df, 1) >= thr))[0]
        L = ns(0.012)
        for e in drops:
            for j in range(int(r.integers(1, 3))):
                s0 = e + j * ns(0.025)
                if s0 + L < n:
                    y[s0:s0 + L] += crackle * 3 * hp(r.standard_normal(L), 800) * np.exp(-np.arange(L) / ns(0.003))
    rel = f0 / top                                                          # 0.4 idle .. 1 full revs
    if spec["rasp"] > 0:                                                    # combustion rasp gated on each firing
        fire = (((ph * spec_orders_firing(kind)) / (2 * np.pi)) % 1.0) < 0.25
        y += spec["rasp"] * 0.12 * bp_noise(r, n, 1500, 5000) * fire * rel
    if spec.get("turbo"):                                                   # turbo whistle: rises with boost (lags revs)
        boost = np.convolve(rel, np.ones(ns(0.25)) / ns(0.25), mode="same")
        ft = 3800 + 5200 * np.clip(boost, 0, 1) ** 2
        y += spec["turbo"] * np.sin(2 * np.pi * np.cumsum(ft) / SR) * np.clip(boost - 0.5, 0, 1) * 2
        fk = 30 * f0                                                        # MGU-K whine ~ crankshaft-geared
        y += spec["mguk"] * np.sin(2 * np.pi * np.cumsum(fk) / SR) * (0.4 + 0.6 * rel)
        lift = np.clip(-np.convolve(np.diff(f0, prepend=f0[0]) * SR, np.ones(ns(0.05)) / ns(0.05), mode="same") / (top * 0.5), 0, 1)
        flut = np.sign(np.sin(2 * np.pi * 22 * t)) * 0.5 + 0.5             # wastegate / blow-off chatter on lift
        y += 0.25 * lift * flut * bp_noise(r, n, 800, 4000)
    y = hp(y, 45)
    if mode == "pass":
        y = y * (0.3 + 0.7 * np.exp(-((t - dur * 0.5) / (dur * 0.3)) ** 2))
    return fades(y / (np.abs(y).max() + 1e-9), 0.03, 0.12)


def spec_orders_firing(kind):
    return {"v12": 12, "v10": 10, "v8": 8, "v6h": 6}[kind]


def bp_noise(r, n, lo, hi):
    return hp(lp(r.standard_normal(n), hi), lo)


if __name__ == "__main__":                 # demo: python f1_engine.py -> engine_demo_<kind>.wav + engine_demo_all.wav
    import os
    from dsp import st, write_wav
    here = os.path.dirname(os.path.abspath(__file__))
    allp = []
    for kind in KINDS:
        parts = [engine(6.0, "accel", kind, seed=1), engine(2.5, "cruise", kind, seed=2), engine(2.5, "decel", kind, seed=4),
                 engine(2.0, "pass", kind, seed=3), engine(2.5, "idle", kind, seed=5)]
        y = np.concatenate([np.concatenate([p, np.zeros(ns(0.3))]) for p in parts]) * 0.5
        write_wav(os.path.join(here, f"engine_demo_{kind}.wav"), st(y))
        allp += [y, np.zeros(ns(1.0))]
    write_wav(os.path.join(here, "engine_demo_all.wav"), st(np.concatenate(allp)))
