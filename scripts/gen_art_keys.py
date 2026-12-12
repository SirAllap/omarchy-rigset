#!/usr/bin/env python3
"""Make assets/art/<name>.keys.json (one record per key cap: centre, width, height, angle, in art pixels) from the key
geometry that came with the approved art, and match each cap to its key id.
Usage: gen_art_keys.py KEYS_DIR   (KEYS_DIR holds q3-shapes.json, mk-shapes.json, bcorne-right-keys.json)
Q3 and MX Keys: the cap is matched to the key whose position in js/q3rects.js / js/mxrects.js (the photos the art was drawn on)
is nearest to its centre. BCORNE: right half = matrix rows 5-9, columns outward from the knob side; the left half is the
mirror (row - 5, column 6 - c, angle negated). Not run by the plugin: the output is committed."""
import json, math, os, re, sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
OUT = os.path.join(ROOT, "assets", "art")


def rects(js):
    s = open(os.path.join(ROOT, "js", js)).read()
    body = s[s.index("{", s.index("const RECTS")):s.rindex("}") + 1]
    return json.loads(re.sub(r",\s*([}\]])", r"\1", body))


def bbox(p):
    xs = [q[0] for q in p]; ys = [q[1] for q in p]
    return min(xs), min(ys), max(xs), max(ys)


def match(caps, rc, W, H, label):
    """greedy nearest-centre, shortest distance first; every id and every cap used once"""
    ids = {}
    for k, rs in rc.items():
        x0 = min(r[0] for r in rs); y0 = min(r[1] for r in rs); x1 = max(r[0] + r[2] for r in rs); y1 = max(r[1] + r[3] for r in rs)
        ids[k] = ((x0 + x1) / 2 * W, (y0 + y1) / 2 * H)
    pairs = sorted((math.hypot(c["cx"] - p[0], c["cy"] - p[1]), i, k) for i, c in enumerate(caps) for k, p in ids.items())
    used_c, used_k, out, worst = set(), set(), {}, 0
    for d, i, k in pairs:
        if i in used_c or k in used_k: continue
        used_c.add(i); used_k.add(k); out[i] = k; worst = max(worst, d)
    print(label, "caps", len(caps), "ids", len(ids), "matched", len(out), "worst distance px", round(worst, 1))
    return out


def caps_of(shapes, outer_lw):
    outer = [s for s in shapes if s.get("closed") and s["lw"] == outer_lw and "panel" not in s]
    inner = [s for s in shapes if s.get("closed") and s["lw"] == 1 and "panel" not in s]
    caps = []
    for o in outer:
        x0, y0, x1, y1 = bbox(o["p"])
        f = next((bbox(i["p"]) for i in inner if bbox(i["p"])[0] >= x0 and bbox(i["p"])[2] <= x1 and bbox(i["p"])[1] >= y0 and bbox(i["p"])[3] <= y1), None)
        fx0, fy0, fx1, fy1 = f or (x0, y0, x1, y1)
        caps.append({"cx": round((fx0 + fx1) / 2, 1), "cy": round((fy0 + fy1) / 2, 1), "w": round(x1 - x0, 1), "h": round(y1 - y0, 1),
                     "fw": round(fx1 - fx0, 1), "fh": round(fy1 - fy0, 1), "a": 0})
    return caps


def write(name, W, H, caps, ids):
    keys = [dict(id=ids[i], **c) for i, c in enumerate(caps) if i in ids]
    keys.sort(key=lambda k: (round(k["cy"] / 20), k["cx"]))
    json.dump({"w": W, "h": H, "keys": keys}, open(os.path.join(OUT, name + ".keys.json"), "w"), separators=(",", ":"))
    print("wrote", name, len(keys))


def main(kd):
    q = json.load(open(os.path.join(kd, "q3-shapes.json")))["shapes"]
    c = caps_of(q, 1.2); write("q3", 1600, 606, c, match(c, rects("q3rects.js"), 1600, 606, "q3"))
    m = json.load(open(os.path.join(kd, "mk-shapes.json")))["shapes"]
    mc = [s for s in m if s.get("closed") and s["lw"] == 1.2]
    c = []
    for s in mc:
        x0, y0, x1, y1 = bbox(s["p"])
        c.append({"cx": round((x0 + x1) / 2, 1), "cy": round((y0 + y1) / 2, 1), "w": round(x1 - x0, 1), "h": round(y1 - y0, 1), "fw": round(x1 - x0, 1), "fh": round(y1 - y0, 1), "a": 0})
    write("mxkeys", 1360, 602, c, match(c, rects("mxrects.js"), 1360, 602, "mxkeys"))
    b = json.load(open(os.path.join(kd, "bcorne-right-keys.json"))); KS = b["KS"]
    ks = b["keys"]                       # right half, local px: 2 inner-column keys (cols x 81.5), 4 rows x 6 columns, 3 thumbs
    ids = {}
    thumbs = sorted([k for k in ks if k[1] > 440], key=lambda k: k[0])
    for t, row in zip(thumbs, (1, 2, 3)): ids[tuple(t[:2])] = (9, row)
    inner = sorted([k for k in ks if k[0] == 81.5], key=lambda k: k[1])
    for k, r in zip(inner, (6, 7)): ids[tuple(k[:2])] = (r, 0)
    body = [k for k in ks if tuple(k[:2]) not in ids]
    xs = sorted({k[0] for k in body})
    for k in body: ids[tuple(k[:2])] = (5 + sorted([q for q in body if q[0] == k[0]], key=lambda q: q[1]).index(k), 1 + xs.index(k[0]))
    caps, idl = [], []
    for k in ks:                         # right half in the full image: x + 784; left half mirrored around x 744
        r, col = ids[tuple(k[:2])]; h = KS * k[3]
        caps.append({"cx": round(784 + k[0], 1), "cy": round(k[1], 1), "w": KS, "h": round(h, 1), "fw": KS - 14, "fh": round(h - 14, 1), "a": k[2]}); idl.append("%d,%d" % (r, col))
        caps.append({"cx": round(704 - k[0], 1), "cy": round(k[1], 1), "w": KS, "h": round(h, 1), "fw": KS - 14, "fh": round(h - 14, 1), "a": -k[2]}); idl.append("%d,%d" % (r - 5, 6 - col))
    # the knob press: third key of the inner column, drawn as a ring at the same x
    caps.append({"cx": round(784 + 81.5, 1), "cy": 338.5, "w": 76, "h": 76, "fw": 62, "fh": 62, "a": 0, "round": True}); idl.append("8,0")
    caps.append({"cx": round(704 - 81.5, 1), "cy": 338.5, "w": 76, "h": 76, "fw": 62, "fh": 62, "a": 0, "round": True}); idl.append("3,6")
    write("bcorne", 1488, 602, caps, dict(enumerate(idl)))


main(sys.argv[1])
