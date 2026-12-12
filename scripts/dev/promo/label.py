#!/usr/bin/env python3
"""A line of text for reddit.sh, as a transparent 1920x1080 picture: label.py OUT.png X Y SIZE ALIGN "Rigset" "what it is" """
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
out, x, y, size, align, name, text = sys.argv[1:8]; x, y, size = int(x), int(y), int(size)
F = lambda s, w: (lambda f: (f.set_variation_by_axes([min(32, max(14, s)), w]), f)[1])(ImageFont.truetype("/usr/share/fonts/inter/InterVariable.ttf", s))
a, b = F(size, 720), F(size, 520); gap = int(size * 0.45); w = a.getlength(name) + gap + b.getlength(text); x = int(x - w / 2) if align == "center" else x
im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)); sh = im.copy(); d = ImageDraw.Draw(sh)
for f, t, p in ((a, name, x), (b, text, x + a.getlength(name) + gap)): d.text((p, y), t, font=f, fill=(0, 0, 0, 235))
im = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)), sh.filter(ImageFilter.GaussianBlur(4))); d = ImageDraw.Draw(im)
d.text((x, y), name, font=a, fill=(178, 194, 255, 255)); d.text((x + a.getlength(name) + gap, y), text, font=b, fill=(244, 246, 252, 255)); im.save(out)
