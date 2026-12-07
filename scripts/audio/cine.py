"""Cinematic hybrid trailer score (procedural, no samples): sub drone, string pulse, taikos, braams, risers.
Layers by intensity: 0 = sub drone + dark pad, 1 = + 16th string/synth pulse, 2 = + taiko/boom percussion + ticks,
3 = + full hybrid kit (snare hits, double taikos) + high string ostinato. Braams (low brass blasts), sub drops, risers.
score(dur, sections, braams, risers, drops, bpm, key, seed) -> stereo (2, n) at dsp.SR.
sections: [(t0, t1, level, mode)]  level -1 = tension bed only (crash/aftermath), mode 'minor' | 'major'.
"""
import numpy as np
from dsp import SR, ns, rng, lp, hp, bp, colored, fades, pan, st, place, dbg, make_ir, convolve_st, widen

MINOR = [(0, "m"), (-4, "M"), (3, "M"), (-2, "M")]     # i - VI - III - VII
MAJOR = [(0, "M"), (7, "M"), (9, "m"), (5, "M")]       # I - V - vi - IV
def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)
def triad(root, q): return [root, root + (3 if q == "m" else 4), root + 7]


def _saw(f, n, r, det=(0.0,), ph=None):
    t = np.arange(n) / SR; y = np.zeros(n)
    for d in det:
        ff = f * 2 ** (d / 1200); p = (t * ff + (r.random() if ph is None else ph)) % 1.0
        y += 2 * p - 1
    return y / len(det)


def braam(root, dur, r, vel=1.0, open_t=0.35):
    """low brass blast: 3-octave detuned saw stack, filter opens fast, saturated, long decay"""
    n = ns(dur); t = np.arange(n) / SR
    y = sum(_saw(mtof(m), n, r, det=(-9, 0, 8)) * g for m, g in ((root - 12, 0.9), (root, 1.0), (root + 7, 0.55), (root + 12, 0.45)))
    env = np.minimum(1, t / 0.04) * np.exp(-t / (dur * 0.45))
    cut = 180 + 2200 * np.minimum(1, t / open_t) * np.exp(-t / (dur * 0.35))
    out = np.zeros(n); blk = 2048
    for i in range(0, n, blk):                       # time-varying low-pass in blocks
        out[i:i + blk] = lp(y[max(0, i - 512):i + blk], max(120, cut[i]), 2)[-len(y[i:i + blk]):]
    out = np.tanh(out * 2.2) * env
    sub = np.sin(2 * np.pi * mtof(root - 24) * t) * np.exp(-t / (dur * 0.5)) * np.minimum(1, t / 0.02)
    return fades((out * 0.8 + sub * 0.7) * vel, 0.002, 0.3)


def subdrop(r, dur=2.2, f0=95, f1=28, vel=1.0):
    n = ns(dur); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.25)
    y = np.tanh(1.6 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-t / (dur * 0.4))
    y += 0.25 * lp(colored(n, r, 0.5), 300) * np.exp(-t / 0.15)
    return fades(y * vel, 0.001, 0.2)


def boom(r, vel=1.0):
    """cinematic hit: sub kick + taiko body + noise crack"""
    n = ns(1.6); t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t / 0.05)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.45)
    y += 0.5 * np.sin(2 * np.pi * np.cumsum(110 * (1 + 0.5 * np.exp(-t / 0.02))) / SR) * np.exp(-t / 0.18)
    y += 0.35 * bp(colored(n, r, 0.2), 200, 5000) * np.exp(-t / 0.05)
    return fades(np.tanh(y * 1.3) * vel, 0.0005, 0.2)


def taiko(r, vel=0.7, f=72):
    n = ns(0.9); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.7 * np.exp(-t / 0.025))) / SR) * np.exp(-t / 0.3)
    y += 0.45 * lp(colored(n, r, 0.1), 1500) * np.exp(-t / 0.03)
    return fades(y * vel, 0.0005, 0.08)


def snare_hit(r, vel=0.6):
    """big processed cinematic snare: body + noise + gated room"""
    n = ns(0.5); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * np.cumsum(190 * (1 + 0.3 * np.exp(-t / 0.01))) / SR) * np.exp(-t / 0.06)
    y += 0.9 * bp(colored(n, r, 0.0), 1200, 9000) * np.exp(-t / 0.12) * (t < 0.22)
    return fades(np.tanh(y * 1.5) * vel, 0.0003, 0.05)


def tick(r, vel=0.15):
    n = ns(0.05); t = np.arange(n) / SR
    return fades(bp(colored(n, r, 0.0), 3500, 11000) * np.exp(-t / 0.008) * vel, 0.0002, 0.01)


def pulse_note(f, dur, r, vel, cut):
    n = ns(dur); t = np.arange(n) / SR
    y = _saw(f, n, r, det=(-6, 5)) * 0.7 + _saw(f * 2, n, r, det=(3,)) * 0.25
    y = lp(y, cut, 2) * np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.35))
    return fades(y * vel, 0.001, 0.01)


def pad(chord, dur, r, cut=900.0, vel=0.5):
    n = ns(dur); t = np.arange(n) / SR
    y = sum(_saw(mtof(m), n, r, det=(-11, -3, 4, 12)) for m in chord) / len(chord)
    y = lp(y, cut, 2) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.17 * t + r.random() * 6))
    return fades(y * vel, min(0.8, dur * 0.3), min(0.8, dur * 0.3))


def strings_hi(notes, dur, r, vel=0.35):
    """high octave spiccato/legato line: soft saw ensemble, bright but filtered"""
    n = ns(dur); t = np.arange(n) / SR
    y = sum(_saw(mtof(m), n, r, det=(-8, 0, 7)) for m in notes) / len(notes)
    y = bp(y, 400, 4200) * np.minimum(1, t / 0.12) * (1 - 0.3 * np.minimum(1, t / dur))
    return fades(y * vel, 0.05, 0.15)


def riser(dur, r, vel=0.6):
    """noise sweep + rising detuned tone, ends on the target time"""
    n = ns(dur); t = np.arange(n) / SR; u = t / dur
    nz = colored(n, r, 0.2); out = np.zeros(n); blk = 2048
    for i in range(0, n, blk):
        c = 400 + 7000 * u[i] ** 2; seg = nz[max(0, i - 512):i + blk]
        out[i:i + blk] = bp(seg, c * 0.6, min(20000, c * 1.6), 2)[-len(nz[i:i + blk]):]
    f = 110 * 2 ** (3 * u ** 1.5)
    tone = sum(np.sin(2 * np.pi * np.cumsum(f * k) / SR) for k in (1, 1.5, 2.003)) / 3
    return fades((out * 0.7 + tone * 0.35) * u ** 2.2 * vel, 0.02, 0.01)


def tension(dur, r, root, vel=0.35):
    """crash/aftermath bed: low cluster + sub heartbeat + airy shimmer"""
    n = ns(dur); t = np.arange(n) / SR
    cl = sum(np.sin(2 * np.pi * mtof(m) * t + r.random() * 6) for m in (root - 12, root - 11, root - 5)) / 3
    hb = np.zeros(n)
    for k in np.arange(0, dur, 1.1):
        for o, g in ((0, 1.0), (0.24, 0.6)):
            i = ns(k + o); m = min(n - i, ns(0.3))
            if m > 0: tt_ = np.arange(m) / SR; hb[i:i + m] += g * np.sin(2 * np.pi * 45 * tt_) * np.exp(-tt_ / 0.08)
    sh = hp(colored(n, r, 0.0), 6000) * 0.08 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
    return fades((cl * 0.6 + hb * 0.8 + sh) * vel, 0.6, 1.0)


def score(dur, sections, braams=(), risers=(), drops=(), hits=(), bpm=120, key=38, seed=7, end=None):
    r = rng(seed); N = ns(dur); beat = 60.0 / bpm; s16 = beat / 4; bar = beat * 4
    dry = np.zeros((2, N)); wet = np.zeros((2, N))   # wet = sent to the hall reverb
    put = lambda buf, x, t, g=1.0, p=0.0: place(buf, pan(x, p) if np.ndim(x) == 1 else x, t, g)
    for (t0, t1, L, mode) in sections:
        prog = MAJOR if mode == "major" else MINOR
        if L < 0:
            x = tension(t1 - t0, r, key); put(dry, x, t0, 0.8); put(wet, x, t0, 0.5); continue
        k0 = int(t0 // (2 * bar))
        tc = k0 * 2 * bar
        while tc < t1:                                      # chords change every 2 bars on the global grid
            off, q = prog[int(round(tc / (2 * bar))) % 4]; root = key + off
            a, b = max(t0, tc), min(t1, tc + 2 * bar)
            if b - a > 0.05:
                ch = triad(root + 12, q)
                pd = pad(ch, b - a + 0.6, r, cut=700 + 500 * L, vel=0.32 + 0.06 * L)
                put(wet, widen(pd, r, 9, 0.8), a, 1.0); put(dry, widen(pd, r, 9, 0.8), a, 0.5)
                tt_ = np.arange(ns(b - a + 0.4)) / SR
                put(dry, fades(np.sin(2 * np.pi * mtof(root - 12) * tt_) * 0.5, 0.3, 0.4), a, 0.7)   # sub
                if L >= 1:                                   # 16th pulse, accents 1 & 3 of each 8
                    k = int(np.ceil((a - 1e-6) / s16)); tp = k * s16
                    while tp < b - 0.01:
                        j = k % 16; acc = 1.0 if j % 4 == 0 else (0.75 if j % 2 == 0 else 0.55)
                        m = root + (12 if j in (6, 14) else 0) + (7 if j in (3, 11) and L >= 2 else 0)
                        cut = 900 + 600 * L + 1200 * ((tp - t0) / max(0.1, t1 - t0))
                        put(dry, pulse_note(mtof(m), s16 * 0.9, r, 0.22 * acc, cut), tp, 1.0, (-0.25, 0.25)[j % 2])
                        put(wet, pulse_note(mtof(m), s16 * 0.9, r, 0.08 * acc, cut), tp, 1.0)
                        k += 1; tp = k * s16
                if L >= 2:                                   # percussion per beat
                    kb = int(np.ceil((a - 1e-6) / beat)); tb = kb * beat
                    while tb < b - 0.01:
                        jb = kb % 8
                        if jb in (0, 4): put(dry, boom(r, 0.55 if L == 2 else 0.7), tb); put(wet, taiko(r, 0.4), tb)
                        if jb in (3, 7) or (L >= 3 and jb in (1, 5)): put(dry, taiko(r, 0.5, 68 + 10 * (jb % 3)), tb + (s16 if jb == 7 else 0), 1.0, (-0.3, 0.3)[jb % 2])
                        if L >= 3 and jb in (2, 6): x = snare_hit(r, 0.5); put(dry, x, tb); put(wet, x, tb, 0.6)
                        for q16 in range(4): put(dry, tick(r, 0.12 if q16 else 0.18), tb + q16 * s16, 1.0, 0.35 * ((q16 % 2) * 2 - 1))
                        kb += 1; tb = kb * beat
                if L >= 3:                                   # high strings: chord tones, 2 notes per bar
                    for h in range(4):
                        th = tc + h * bar / 2 * 2
                        if a <= th < b: put(wet, strings_hi([ch[h % 3] + 24, ch[(h + 1) % 3] + 24], bar, r, 0.22), th, 1.0)
            tc += 2 * bar
    for t, *rest in braams:
        v = rest[0] if rest else 1.0; x = widen(braam(key, 3.5, r, v), r, 13, 0.9)
        put(dry, x, t, 0.8); put(wet, x, t, 0.8); put(dry, boom(r, 0.9 * v), t)
    for t0, t1 in risers: x = widen(riser(t1 - t0, r), r, 7, 0.9); put(dry, x, t0, 0.7); put(wet, x, t0, 0.5)
    for t in drops: put(dry, subdrop(r), t, 0.9)
    for t in hits: put(dry, boom(r, 1.0), t); put(wet, boom(r, 0.6), t)
    ir = make_ir(3.2, seed + 1, hf=1.4, pre=0.02)
    mix = dry + 0.55 * convolve_st(wet, ir)
    mix = hp(mix, 28, 2)
    if end is not None and ns(end) < mix.shape[1]:
        e = ns(end); mix[:, e:] *= np.linspace(1, 0, mix.shape[1] - e)[None, :]
    return mix
