#!/usr/bin/env python3
"""Keyboard arts (mxkeys, q3, bcorne): keycap = outline only, transparent inside; grain stays on the case.
Also re-stipples the MX Keys top bezel evenly (the old dendrite clusters looked like marble).
Usage: clear_keycaps.py   (rewrites assets/art/{mxkeys,q3,bcorne}-art.png in place; safe to run again)"""
import json, os, random
from PIL import Image, ImageChops, ImageDraw

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
ART = os.path.join(ROOT, "assets", "art")
NAMES = ("mxkeys", "q3", "bcorne")
INNER = 4    # clear this many px inside the cap's w/h box (outline stroke is ~3 px wide)
RING = 3     # outline band kept around every cap edge: INNER-RING.. outside by 2


def _shape(k, grow, size):
    w, h = k["w"] + 2 * grow, k["h"] + 2 * grow
    if w <= 0 or h <= 0:
        return None
    m = Image.new("L", (int(w) + 4, int(h) + 4), 0)
    d = ImageDraw.Draw(m)
    box = (2, 2, 2 + w - 1, 2 + h - 1)
    if k.get("round"):
        d.ellipse(box, fill=255)
    else:
        d.rounded_rectangle(box, radius=max(2, 12 + grow), fill=255)
    if k.get("a"):
        m = m.rotate(-k["a"], resample=Image.BICUBIC, expand=True)
    return m


def _union(keys, grow, size, minus=None):
    out = Image.new("L", size, 0)
    for k in keys:
        s = _shape(k, grow, size)
        if s is None:
            continue
        out.paste(255, (int(round(k["cx"] - s.width / 2)), int(round(k["cy"] - s.height / 2))), s.point(lambda v: 255 if v > 127 else 0))
    return out


def inside_mask(keys, size, inset):
    """pixels strictly inside the caps (inset px from the w/h box), minus the outline band of every cap"""
    inner = _union(keys, -inset, size)
    ring = ImageChops.subtract(_union(keys, 2, size), _union(keys, -INNER, size))   # band hugging each outline
    return ImageChops.subtract(inner, ring)


def load(name):
    d = json.load(open(os.path.join(ART, name + ".keys.json")))
    return d, Image.open(os.path.join(ART, name + "-art.png")).convert("RGBA")


def clear_caps(name):
    d, im = load(name)
    m = inside_mask(d["keys"], im.size, INNER)
    a = ImageChops.subtract(im.getchannel("A"), m)
    im.putalpha(a)
    return im


def restipple_bezel(im, seed=7):
    """MX Keys: top bezel bands (above and below the long line) get an even random dot grain at the case density"""
    px = im.load()
    rnd = random.Random(seed)
    bands = [(110, 6, 1255, 42), (110, 52, 1255, 72)]
    keep = [(650, 0, 710, 45), (1180, 8, 1230, 38)]            # glyph, LED
    cov = 0.045                                               # 2x2 dots per pixel block: ~ coverage of the lower case
    for x0, y0, x1, y1 in bands:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if any(a <= x <= c and b <= y <= e for a, b, c, e in keep):
                    continue
                px[x, y] = (255, 255, 255, 0)
        for y in range(y0, y1, 2):
            for x in range(x0, x1, 2):
                if any(a - 2 <= x <= c and b - 2 <= y <= e for a, b, c, e in keep):
                    continue
                if rnd.random() < cov:
                    al = rnd.choice((149, 149, 142, 115, 67))
                    for dx in (0, 1):
                        for dy in (0, 1):
                            px[x + dx, y + dy] = (255, 255, 255, al)
    return im


if __name__ == "__main__":
    for n in NAMES:
        im = clear_caps(n)
        if n == "mxkeys":
            im = restipple_bezel(im)
        im.save(os.path.join(ART, n + "-art.png"), optimize=True)
        print("wrote", n)
