#!/usr/bin/env python3
"""Render the keys footer PNG (outdir arg): MX Keys Mini Keys tab with a key picked (picker ends above the footer hints) over the MPG
Customization description. Fake helpers only, no device. Usage: tests/render_keys_footer.py OUT.png"""
import os, shutil, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from monitor_layouts import run

out = os.path.abspath(sys.argv[1])
tmp = tempfile.mkdtemp(prefix="keys-footer.", dir="/dev/shm")
try:
    keys = os.path.join(tmp, "keys.png")
    subprocess.run([sys.executable, os.path.join(ROOT, "tests/render_keys_remap.py"), keys], check=True, timeout=120)
    run([{"n": "mpg"}], out_dir=tmp, timeout=120)
    a, b = Image.open(keys).convert("RGB").crop((0, 0, 1128, 748)), Image.open(os.path.join(tmp, "mpg-tab0.png")).convert("RGB")
    im = Image.new("RGB", (1128, a.height + b.height + 8), "#14141a")
    im.paste(a, (0, 0)); im.paste(b, (0, a.height + 8))
    im.save(out)
    print("DONE", out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
