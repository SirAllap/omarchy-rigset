#!/usr/bin/env python3
"""Filled silhouette of each stipple art (assets/art/<n>-art.png -> assets/sil/<n>-sil.png, same size), used as the mask of FrostedBody.
The art's alpha is only lines and dots: close the gaps in the outline, then everything not reachable from outside is body."""
import glob
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "art")
SIL = os.path.join(ART, "..", "sil")
os.makedirs(SIL, exist_ok=True)

# see-through spots inside an outline (under a headband): one seed each, in art pixels
HOLES = {"ath-art.png": [(253, 345)], "xm4-art.png": [(298, 247)]}

for p in sorted(glob.glob(os.path.join(ART, "*-art.png"))):
    a = Image.open(p).convert("RGBA").getchannel("A")
    r = max(3, round(max(a.size) / 150)) | 1
    pad = 2 * r
    m = ImageOps.expand(a.point(lambda v: 255 if v > 40 else 0), pad, 0)
    m = m.filter(ImageFilter.MaxFilter(r)).filter(ImageFilter.MinFilter(r))   # close the gaps of the outline
    # outside = what a flood from the padded corner reaches; the rest is body
    out = m.copy()
    ImageDraw.floodfill(out, (0, 0), 255)
    for x, y in HOLES.get(os.path.basename(p), []):
        assert m.getpixel((x + pad, y + pad)) == 0, (p, x, y)
        ImageDraw.floodfill(out, (x + pad, y + pad), 255)
    body = ImageChops.lighter(m, ImageChops.invert(out)).crop((pad, pad, pad + a.width, pad + a.height))
    body = body.filter(ImageFilter.GaussianBlur(0.7))
    white = Image.new("L", a.size, 255)
    Image.merge("RGBA", (white, white, white, body)).save(os.path.join(SIL, os.path.basename(p).replace("-art.png", "-sil.png")), optimize=True)
    print(os.path.basename(p), round(sum(body.histogram()[128:]) / (a.width * a.height), 2))
