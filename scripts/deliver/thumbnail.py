"""YouTube thumbnail: one clean frame + big hook text + a red arrow pointing at the thing. 16:9 (1280x720) or 9:16 (1080x1920).

Usage:
  python thumbnail.py FRAME.jpg OUT.jpg --lines "WHAT IF|HAMILTON WON?" --colors "#ffd21a|#ffffff"
         --arrow 330,1290,790,1090 [--y 1480] [--size 150] [--curve 0.25]
FRAME: a clean render (no captions / callouts). Landscape frames give 1280x720, portrait frames 1080x1920.
--lines: hook lines separated by |, ALL CAPS, 2-5 words total ideally; --colors one colour per line.
--y: vertical centre of the text block in OUTPUT pixels (16:9 default 560; 9:16 keep inside 900-1600, the Shorts UI covers the edges).
--arrow coordinates are in OUTPUT pixels too.
--arrow: tail x,y then head x,y in frame pixels; --curve bends it (0 = straight).
Writes OUT.jpg and a half-size _preview.jpg next to it. Keep the right-bottom corner clear on 16:9 (the duration badge).
"""
import argparse
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("frame"); ap.add_argument("out")
ap.add_argument("--lines", required=True); ap.add_argument("--colors", default="")
ap.add_argument("--arrow", required=True); ap.add_argument("--y", type=int, default=None)
ap.add_argument("--size", type=int, default=150); ap.add_argument("--curve", type=float, default=0.2)
a = ap.parse_args()

im = Image.open(a.frame).convert("RGB"); LAND = im.width >= im.height
im = im.resize((1280, 720) if LAND else (1080, 1920), Image.LANCZOS)
if a.y is None: a.y = 560 if LAND else 1450
if LAND and a.size == 150: a.size = 110
im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.15)).enhance(1.06)
W, H = im.size
lines = a.lines.split("|")
cols = (a.colors.split("|") if a.colors else []) + ["#ffffff"] * len(lines)
font_path = next(p for p in ["C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/impact.ttf", "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if __import__("os").path.exists(p))

# fit each line to 92 % of the width
fonts = []
for l in lines:
    s = a.size
    while True:
        f = ImageFont.truetype(font_path, s)
        if f.getbbox(l)[2] - f.getbbox(l)[0] <= W * 0.92 or s < 40: break
        s -= 4
    fonts.append(f)
heights = [f.getbbox(l)[3] - f.getbbox(l)[1] for f, l in zip(fonts, lines)]
gap = int(a.size * 0.18)
block = sum(heights) + gap * (len(lines) - 1)
top = a.y - block // 2

# soft dark band behind the text
band = Image.new("L", (W, H), 0)
ImageDraw.Draw(band).rectangle([0, top - 80, W, top + block + 80], fill=150)
band = band.filter(ImageFilter.GaussianBlur(70))
im = Image.composite(Image.new("RGB", (W, H), (10, 12, 22)), im, band)

d = ImageDraw.Draw(im)

# arrow (quadratic curve shaft + triangular head), white outline under red
x0, y0, x1, y1 = map(float, a.arrow.split(","))
mx, my = (x0 + x1) / 2, (y0 + y1) / 2
nx, ny = -(y1 - y0), (x1 - x0)
cx, cy = mx + nx * a.curve, my + ny * a.curve
t = np.linspace(0, 1, 60)
px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1
py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1
dx, dy = px[-1] - px[-6], py[-1] - py[-6]
L = np.hypot(dx, dy); ux, uy = dx / L, dy / L
head_len, head_w, shaft = 110, 95, 34
bx, by = x1 - ux * head_len, y1 - uy * head_len
head = [(x1, y1), (bx - uy * head_w / 2 * 1.0, by + ux * head_w / 2), (bx + uy * head_w / 2, by - ux * head_w / 2)]
pts = [(float(x), float(y)) for x, y in zip(px, py) if np.hypot(x - x1, y - y1) > head_len * 0.8]
for width, col in ((shaft + 16, "white"), (shaft, "#e3141b")):
    d.line(pts, fill=col, width=width, joint="curve")
    r = width / 2; d.ellipse([pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r], fill=col)
big = [(x1 + ux * 10, y1 + uy * 10), (bx - uy * (head_w / 2 + 10) - ux * 6, by + ux * (head_w / 2 + 10) - uy * 6), (bx + uy * (head_w / 2 + 10) - ux * 6, by - ux * (head_w / 2 + 10) - uy * 6)]
d.polygon(big, fill="white"); d.polygon(head, fill="#e3141b")

# hook text: thick black outline + drop shadow
y = top
for l, f, h, c in zip(lines, fonts, heights, cols):
    bb = f.getbbox(l); w = bb[2] - bb[0]
    x = (W - w) // 2 - bb[0]
    d.text((x + 8, y - bb[1] + 10), l, font=f, fill=(0, 0, 0))
    d.text((x, y - bb[1]), l, font=f, fill=c, stroke_width=max(8, f.size // 12), stroke_fill=(0, 0, 0))
    y += h + gap

im.save(a.out, quality=93)
im.resize((W // 2, H // 2), Image.LANCZOS).save(a.out.rsplit(".", 1)[0] + "_preview.jpg", quality=88)
print(a.out)
