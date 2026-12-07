"""Story + teaching graphics over the rendered frames (flat 2D, crisp, easy to change; no 3D text).

python overlay.py <project_dir> [first_frame last_frame]   -> <project_dir>/comp/%05d.png (0-based global frames)

Everything is driven by <project_dir>/overlay.json (see project_template/overlay.json):
  total, shots {id: [t0, t1]}, chapters, callouts, panels, terms, charts, bars, tags/no_tags, captions, capfix, theme, teams
Layout adapts to the project resolution: 16:9 (long-form) or 9:16 (shorts). Sizes scale with min(W, H).
Element timing is in seconds of the final video and should land on the narration word (words.json), 0-2 frames early.
"""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = sys.argv[1]
cfg = json.load(open(os.path.join(D, "overlay.json"), encoding="utf8"))
proj = json.load(open(os.path.join(D, "project.json"), encoding="utf8"))
FPS = int(proj.get("fps", 30)); W, H = proj.get("resolution", [1920, 1080]); LAND = W >= H; U = min(W, H) / 1440
SHOTS = {int(k): v for k, v in cfg["shots"].items()}
T = lambda s: int(round(s * FPS))
TH = {"accent": [255, 92, 42], "accent2": [40, 150, 255], "text": [255, 255, 255], "dim": [205, 210, 218], "bad": [235, 45, 45],
      "good": [60, 200, 110], "panel": [10, 14, 24, 205], "font": "", "captions": True}
TH.update(cfg.get("theme", {}))
C = lambda k: tuple(TH[k][:3])
ACC, ACC2, WHITE, GREY, RED, GREEN = C("accent"), C("accent2"), C("text"), C("dim"), C("bad"), C("good")

def _font_path():
    for p in (TH.get("font"), "C:/Windows/Fonts/bahnschrift.ttf", "/System/Library/Fonts/SFNS.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"):
        if p and os.path.exists(p): return p
    return None
FONT = _font_path()
def font(size, var="Bold Condensed"):
    size = max(8, int(size * U))
    if not FONT: return ImageFont.load_default()
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_name(var)
    except Exception: pass
    return f

# layout per orientation (pixels at U = 1)
if LAND:
    L = dict(margin=90, top=90, cap_y=0.86, cap_size=78, big=200, unit=84, label=46, sub=32, ch=58, panel_w=1100, chart=(0.56, 0.14, 0.40, 0.46))
else:
    L = dict(margin=90, top=210, cap_y=0.64, cap_size=96, big=230, unit=96, label=52, sub=36, ch=64, panel_w=1300, chart=(0.06, 0.16, 0.88, 0.30))
M = lambda k: int(L[k] * U)
TEAM = {k: (v[0], tuple(v[1])) for k, v in cfg.get("teams", {}).items()}

def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def fade(t, s, e, a=0.25): return ease((t - s) / a) * (1 - ease((t - (e - a)) / a))
def shadow_text(base, xy, txt, fn, fill, blur=6, off=(0, 4), alpha=150, anchor="la"):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + off[0] * U, xy[1] + off[1] * U), txt, font=fn, fill=(0, 0, 0, alpha), anchor=anchor)
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur * U))); ImageDraw.Draw(base).text(xy, txt, font=fn, fill=fill, anchor=anchor)
def with_alpha(layer, k): layer.putalpha(layer.split()[3].point(lambda v: int(v * k))); return layer
def card(dr, layer, x0, y0, x1, y1):
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 10 * U, x1, y1 + 10 * U], int(22 * U), fill=(0, 0, 0, 120))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16 * U))); dr.rounded_rectangle([x0, y0, x1, y1], int(22 * U), fill=tuple(TH["panel"]))

# ------------------------------------------------------------------ captions: 1-4 word groups from words.json
words = json.load(open(os.path.join(D, "words.json"), encoding="utf8")) if os.path.exists(os.path.join(D, "words.json")) else []
groups, cur = [], []
for i, w in enumerate(words):
    cur.append(w); end = w["w"][-1] in ".,?!"; nxt = words[i + 1]["s"] if i + 1 < len(words) else 1e9
    if end or len(cur) == 4 or nxt - w["e"] > 0.35 or (len(cur) >= 3 and len(w["w"]) > 9):
        txt_ = " ".join(x["w"] for x in cur).upper().strip(".,")
        for a_, b_ in cfg.get("capfix", {}).items(): txt_ = txt_.replace(a_, b_)
        groups.append((cur[0]["s"], (cur[-1]["e"] if nxt - cur[-1]["e"] > 0.4 else nxt), txt_)); cur = []

def draw_caption(img, t):
    if not TH.get("captions", True): return
    for s, e, txt in groups:
        if s - 0.02 <= t < e:
            k = ease((t - s) / 0.12); sz = L["cap_size"]; fn = font(sz, "Bold")
            while ImageDraw.Draw(img).textlength(txt, font=fn) > W - 2 * M("margin") and sz > 40: sz -= 4; fn = font(sz, "Bold")
            layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); y = int(H * L["cap_y"] + 18 * U * (1 - k))
            shadow_text(layer, (W // 2, y), txt, fn, WHITE + (255,), blur=10, off=(0, 5), alpha=170, anchor="mm")
            img.alpha_composite(with_alpha(layer, k)); return

def draw_chapter(img, t):
    for c in cfg.get("chapters", []):
        s, e = c["t"], c["t"] + c.get("dur", 2.6)
        if not (s <= t < e): continue
        k = fade(t, s, e); x0 = M("margin") - int(40 * U * (1 - k)); y0 = M("top")
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); fn = font(L["ch"])
        shadow_text(layer, (x0, y0), c["n"], fn, ACC + (255,)); nw = dr.textlength(c["n"], font=fn)
        shadow_text(layer, (x0 + nw + 26 * U, y0), c["title"].upper(), fn, WHITE + (255,))
        dr.rectangle([x0, y0 + 84 * U, x0 + (120 + 260 * k) * U, y0 + 88 * U], fill=WHITE + (230,))
        img.alpha_composite(with_alpha(layer, k))

def draw_callout(img, t):
    for c in cfg.get("callouts", []):
        s, e = c["t"], c["e"]
        if not (s <= t < e): continue
        k = fade(t, s, e, 0.22); big, unit = c["big"], c.get("unit", "")
        for st in c.get("steps", []):
            if t >= st[0]: big, unit = st[1], st[2]
        if c.get("count"):
            a0, a1, v0, v1 = c["count"]; v = v0 + (v1 - v0) * max(0, min(1, (t - a0) / (a1 - a0))); big = f"{v:.{c.get('dp', 1)}f}"
        col = ACC if c.get("color") == "accent" else ACC2 if c.get("color") == "accent2" else RED if c.get("color") == "bad" else WHITE
        right = c.get("side") == "right"; x0 = (W - M("margin") - int(700 * U)) if right else M("margin") - int(50 * U * (1 - k))
        y0 = M("top") + int((0 if LAND else 120) * U)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); BIG, UN = font(L["big"]), font(L["unit"])
        shadow_text(layer, (x0, y0), big, BIG, col + (255,), blur=10); bw = dr.textlength(big, font=BIG)
        shadow_text(layer, (x0 + bw + 14 * U, y0 + L["big"] * 0.49 * U), unit, UN, col + (255,))
        ly = y0 + int(L["big"] * 1.14 * U); dr.rectangle([x0 + 4 * U, ly, x0 + 4 * U + int(520 * U * k), ly + 5 * U], fill=WHITE + (235,))
        shadow_text(layer, (x0 + 4 * U, ly + 22 * U), c["label"].upper(), font(L["label"], "Bold SemiCondensed"), WHITE + (255,))
        if c.get("sub"): shadow_text(layer, (x0 + 4 * U, ly + (22 + L["label"] * 1.25) * U), c["sub"].upper(), font(L["sub"], "SemiBold SemiCondensed"), GREY + (255,))
        img.alpha_composite(with_alpha(layer, k))

def draw_panel(img, t):
    """stacked data rows (standings, rule values before/after, scenarios); rows slide in on their own time."""
    for pn in cfg.get("panels", []):
        s, e = pn["t"], pn["e"]
        if not (s <= t < e): continue
        k = fade(t, s, e); rh = int(pn.get("rh", 96) * U); w = int(pn.get("w", L["panel_w"]) * U)
        x0 = (W - M("margin") - w) if pn.get("side") == "right" else M("margin") - int(40 * U * (1 - k)); y0 = int(pn.get("y", L["top"] + 30) * U)
        rows = [r for r in pn["rows"] if t >= r["t"]]; h = int(96 * U) + rh * len(rows) + int(20 * U)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); card(dr, layer, x0, y0, x0 + w, y0 + h)
        dr.rectangle([x0, y0 + 84 * U, x0 + w, y0 + 87 * U], fill=ACC + (255,))
        dr.text((x0 + 36 * U, y0 + 22 * U), pn["title"].upper(), font=font(40, "Bold SemiCondensed"), fill=WHITE + (255,))
        if pn.get("note"): dr.text((x0 + w - 36 * U, y0 + 26 * U), pn["note"].upper(), font=font(34, "SemiBold SemiCondensed"), fill=GREY + (255,), anchor="ra")
        PL = font(54)
        for j, r in enumerate(rows):
            kr = ease((t - r["t"]) / 0.2); ry = y0 + int(100 * U) + j * rh; rx = x0 + int(30 * U * (1 - kr))
            hl = any(a_ <= t < b_ for a_, b_ in r.get("hl", [])) or r.get("hl_all")
            col = RED if r.get("bad") else GREEN if r.get("good") else (ACC if hl else WHITE)
            if hl or r.get("bad") or r.get("good"): dr.rounded_rectangle([x0 + 14 * U, ry - 4 * U, x0 + w - 14 * U, ry + rh - 14 * U], int(12 * U), fill=col + (46,))
            tc = TEAM.get(r.get("c", ""), ("", None))[1]
            if tc: dr.rectangle([rx + 24 * U, ry + 8 * U, rx + 34 * U, ry + rh - 26 * U], fill=tc + (int(255 * kr),))
            dr.text((rx + 52 * U, ry + 4 * U), r["l"].upper(), font=PL, fill=(GREY if r.get("dim") else col) + (int(255 * kr),))
            dr.text((x0 + w - 36 * U, ry + 4 * U), r["r"].upper(), font=PL, fill=col + (int(255 * kr),), anchor="ra")
        img.alpha_composite(with_alpha(layer, k))

def draw_terms(img, t):
    """term / definition card (lower third): {"t","e","term","def"} -> explains jargon the moment it is spoken."""
    for c in cfg.get("terms", []):
        s, e = c["t"], c["e"]
        if not (s <= t < e): continue
        k = fade(t, s, e); TF, DF = font(54), font(36, "SemiBold SemiCondensed")
        dr0 = ImageDraw.Draw(img); w = int(max(dr0.textlength(c["term"].upper(), font=TF), dr0.textlength(c["def"], font=DF)) + 90 * U)
        x0 = M("margin") - int(40 * U * (1 - k)); y1 = int(H * (0.78 if LAND else 0.56)); y0 = y1 - int(150 * U)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); card(dr, layer, x0, y0, x0 + w, y1)
        dr.rectangle([x0, y0, x0 + 10 * U, y1], fill=ACC2 + (255,))
        dr.text((x0 + 40 * U, y0 + 22 * U), c["term"].upper(), font=TF, fill=WHITE + (255,))
        dr.text((x0 + 40 * U, y0 + 92 * U), c["def"], font=DF, fill=GREY + (255,))
        img.alpha_composite(with_alpha(layer, k))

def draw_charts(img, t):
    """line chart revealed left->right: speed traces, energy state of charge, lap delta.
    {"t","e","title","x":[...],"series":[{"label","color":"accent|accent2|bad|good|text","y":[...]}],"ymin","ymax","unit","reveal":2.0,
     "marks":[{"x":..,"label":..}]}"""
    for c in cfg.get("charts", []):
        s, e = c["t"], c["e"]
        if not (s <= t < e): continue
        k = fade(t, s, e); rv = max(0.0, min(1.0, (t - s) / c.get("reveal", 2.0)))
        cx, cy, cw, ch = c.get("box", L["chart"]); x0, y0, w, h = int(cx * W), int(cy * H), int(cw * W), int(ch * H)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); card(dr, layer, x0, y0, x0 + w, y0 + h)
        dr.text((x0 + 30 * U, y0 + 20 * U), c["title"].upper(), font=font(38, "Bold SemiCondensed"), fill=WHITE + (255,))
        px0, py0, pw, ph = x0 + int(80 * U), y0 + int(90 * U), w - int(120 * U), h - int(140 * U)
        xs = c["x"]; xmin, xmax = min(xs), max(xs); ymin, ymax = c.get("ymin"), c.get("ymax")
        allv = [v for sr in c["series"] for v in sr["y"]]; ymin = min(allv) if ymin is None else ymin; ymax = max(allv) if ymax is None else ymax
        X = lambda v: px0 + (v - xmin) / max(1e-9, xmax - xmin) * pw; Y = lambda v: py0 + ph - (v - ymin) / max(1e-9, ymax - ymin) * ph
        for g in range(5):
            yy = py0 + ph * g / 4; dr.line([(px0, yy), (px0 + pw, yy)], fill=GREY + (50,), width=max(1, int(2 * U)))
            dr.text((px0 - 12 * U, yy), f"{ymax - (ymax - ymin) * g / 4:.0f}", font=font(24, "SemiBold"), fill=GREY + (200,), anchor="rm")
        if c.get("unit"): dr.text((px0, py0 - 14 * U), c["unit"], font=font(24, "SemiBold"), fill=GREY + (200,), anchor="ls")
        xcut = xmin + (xmax - xmin) * rv
        for j, sr in enumerate(c["series"]):
            col = C(sr.get("color", "accent")); pts = [(X(x), Y(y)) for x, y in zip(xs, sr["y"]) if x <= xcut]
            if len(pts) > 1: dr.line(pts, fill=col + (255,), width=max(2, int(6 * U)), joint="curve")
            dr.text((x0 + w - 30 * U, y0 + (24 + 34 * j) * U), sr["label"].upper(), font=font(28, "Bold SemiCondensed"), fill=col + (255,), anchor="ra")
        for mk in c.get("marks", []):
            if mk["x"] <= xcut:
                mx = X(mk["x"]); dr.line([(mx, py0), (mx, py0 + ph)], fill=WHITE + (160,), width=max(1, int(2 * U)))
                dr.text((mx + 8 * U, py0 + 6 * U), mk["label"].upper(), font=font(24, "Bold SemiCondensed"), fill=WHITE + (230,))
        img.alpha_composite(with_alpha(layer, k))

def draw_bars(img, t):
    """horizontal comparison bars growing to value: {"t","e","title","unit","max","rows":[{"l","v","color","t"}],"side"}"""
    for c in cfg.get("bars", []):
        s, e = c["t"], c["e"]
        if not (s <= t < e): continue
        k = fade(t, s, e); rows = [r for r in c["rows"] if t >= r.get("t", s)]; rh = int(84 * U); w = int(c.get("w", 980) * U)
        x0 = (W - M("margin") - w) if c.get("side", "right") == "right" else M("margin"); y0 = int(c.get("y", L["top"] + 30) * U)
        h = int(96 * U) + rh * len(rows) + int(20 * U)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(layer); card(dr, layer, x0, y0, x0 + w, y0 + h)
        dr.text((x0 + 30 * U, y0 + 22 * U), c["title"].upper(), font=font(40, "Bold SemiCondensed"), fill=WHITE + (255,))
        LF, VF = font(36, "Bold SemiCondensed"), font(40)
        for j, r in enumerate(rows):
            kr = ease((t - r.get("t", s)) / 0.6); ry = y0 + int(100 * U) + j * rh; col = C(r.get("color", "accent"))
            dr.text((x0 + 30 * U, ry + 8 * U), r["l"].upper(), font=LF, fill=WHITE + (255,))
            bx0 = x0 + int(300 * U); bw = int((w - 480 * U) * min(1.0, r["v"] / c["max"]) * kr)
            dr.rounded_rectangle([bx0, ry + 10 * U, bx0 + max(bw, int(8 * U)), ry + 54 * U], int(8 * U), fill=col + (255,))
            dr.text((x0 + w - 30 * U, ry + 6 * U), f"{r['v'] * kr:.{c.get('dp', 0)}f}{c.get('unit', '')}", font=VF, fill=col + (255,), anchor="ra")
        img.alpha_composite(with_alpha(layer, k))

def draw_tags(img, tags):
    TG, TS = font(46, "Bold"), font(26, "SemiBold")
    for code, x, y, dist in tags:
        if dist > 900: continue
        px, py = int(x * W), int(y * H) - int(40 * U); team, col = TEAM.get(code, ("", WHITE))
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        ld.line([(px, py + 8 * U), (px, py + 46 * U)], fill=WHITE + (200,), width=max(1, int(3 * U)))
        ld.ellipse([px - 7 * U, py + 42 * U, px + 7 * U, py + 56 * U], fill=col + (255,))
        shadow_text(layer, (px + 16 * U, py - 46 * U), code, TG, WHITE + (255,), blur=5, off=(0, 3), alpha=170)
        if team: shadow_text(layer, (px + 18 * U, py + 6 * U), team, TS, GREY + (255,), blur=4, off=(0, 2), alpha=160)
        img.alpha_composite(layer)

def main():
    total = T(cfg["total"]); a = int(sys.argv[2]) if len(sys.argv) > 2 else 0; b = int(sys.argv[3]) if len(sys.argv) > 3 else total
    out = os.path.join(D, "comp"); os.makedirs(out, exist_ok=True); tagcache = {}; no_tags = {str(x) for x in cfg.get("no_tags", [])}
    for g in range(a, b):
        t = g / FPS; sid = max(k for k, v in SHOTS.items() if T(v[0]) <= g); s0 = T(SHOTS[sid][0]); n = T(SHOTS[sid][1]) - s0; i = min(g - s0 + 1, n)
        src = os.path.join(D, "render", f"S{sid:02d}", f"{i:04d}.png")
        img = Image.open(src).convert("RGBA") if os.path.exists(src) else Image.new("RGBA", (W, H), (8, 8, 12, 255))
        if img.size != (W, H): img = img.resize((W, H), Image.LANCZOS)
        if sid not in tagcache:
            tp = os.path.join(D, "render", f"S{sid:02d}", "tags.json"); tagcache[sid] = json.load(open(tp)) if os.path.exists(tp) else {}
        if str(sid) not in no_tags: draw_tags(img, tagcache[sid].get(str(i), []))
        draw_chapter(img, t); draw_callout(img, t); draw_panel(img, t); draw_terms(img, t); draw_charts(img, t); draw_bars(img, t); draw_caption(img, t)
        img.convert("RGB").save(os.path.join(out, f"{g:05d}.png"), compress_level=1)
        if g % 300 == 0: print("comp", g, "/", total, flush=True)
    print("COMP_DONE", flush=True)

if __name__ == "__main__": main()
