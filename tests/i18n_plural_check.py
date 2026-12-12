#!/usr/bin/env python3
"""Plural keys: every Th.tn(n, one, other) pair in qml/ has both forms in es and en, with %1."""
import json, re, pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
bad = []
pairs = set()
for f in (root / "qml").glob("*.qml"):
    pairs.update(re.findall(r'Th\.tn\([^,]+,\s*"([^"]+)",\s*"([^"]+)"\)', f.read_text()))
assert pairs, "no Th.tn pairs found"
for lang in ("es", "en"):
    cat = json.loads((root / "i18n" / f"{lang}.json").read_text())
    for one, other in pairs:
        for k in (one, other):
            if k not in cat or "%1" not in cat[k]: bad.append((lang, k))
        if lang == "es" and cat.get(one) == cat.get(other): bad.append((lang, "same form", one))
print("plural keys:", len(pairs) * 2, "bad:", bad)
sys.exit(1 if bad else 0)
