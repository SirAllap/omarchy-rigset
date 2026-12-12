#!/usr/bin/env -S python3 -I
"""Check i18n catalogs against the Th.t("...") literals in the QML.

Usage: python3 -I scripts/i18n-check.py [--strict]

Reports:
  missing  literal Th.t("...") keys with no es.json entry
  stale    es.json/en.json keys that never appear as a quoted string anywhere
           in qml/, js/, BarWidget.qml or helpers/ (so they sit in no table of
           literals) and do not start with a prefix built as Th.t("Prefix " + x)
  helpers  (info) texts helpers return as "error"/"say"/deg.append(...) that es.json
           does not translate; a key found inside a helper text is never stale
  identity en.json entries whose value equals the key (Th.t falls back to the key)
Exit 1 with --strict when anything is missing, stale or identity.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIT = r'"((?:[^"\\\n]|\\.)*)"'
CALL = re.compile(r'\bTh\.t\(\s*' + LIT + r'\s*[,)]|\bTh\.t\(\s*' + LIT + r'\s*\+')
QSTR = re.compile(LIT + r"|'((?:[^'\\\n]|\\.)*)'")

def unq(s):
    try:
        return json.loads('"' + s + '"')
    except ValueError:
        return s

def sources():
    out = [ROOT / "BarWidget.qml"]
    out += sorted((ROOT / "qml").rglob("*.qml")) + sorted((ROOT / "qml").rglob("*.js"))
    out += sorted((ROOT / "js").rglob("*.js")) + sorted((ROOT / "helpers").rglob("*"))
    return [p for p in out if p.is_file()]

HTEXT = re.compile(r'(?:"(?:error|say|msg|note)"\s*:|\bdeg\.append\()\s*' + LIT)

def main():
    used, anystr, dyn, prefixes = set(), set(), [], set()
    htexts = set()
    for p in sources():
        txt = p.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'\bTh\.t\(\s*' + LIT, txt):
            used.add(unq(m.group(1)))
        for m in re.finditer(r'\bTh\.t\(\s*' + LIT + r'\s*\+', txt):
            prefixes.add(unq(m.group(1)))
        for m in re.finditer(r'\bTh\.t\(\s*([^"\s)])', txt):
            dyn.append(p.name)
        if p.parent.name == "helpers":
            htexts.update(unq(m.group(1)) for m in HTEXT.finditer(txt))
        for m in QSTR.finditer(txt):
            anystr.add(unq(m.group(1) if m.group(1) is not None else m.group(2)))
    es = json.loads((ROOT / "i18n/es.json").read_text(encoding="utf-8"))
    en = json.loads((ROOT / "i18n/en.json").read_text(encoding="utf-8"))
    missing = sorted(used - es.keys())
    def stale(k):
        return (k not in anystr and not any(k.startswith(x) for x in prefixes)
                and not any(k in h for h in htexts))
    stale_es = sorted(k for k in es if stale(k))
    stale_en = sorted(k for k in en if stale(k))
    ident = sorted(k for k, v in en.items() if v == k)
    untr = sorted(h for h in htexts if h not in es)
    print(f"helper texts without es.json entry (info): {len(untr)}")
    print(f"prefixes={sorted(prefixes)}")
    print(f"literals={len(used)} dynamic_calls={len(dyn)} es={len(es)} en={len(en)}")
    for name, lst in (("missing in es.json", missing), ("stale in es.json", stale_es),
                      ("stale in en.json", stale_en), ("identity in en.json", ident)):
        print(f"{name}: {len(lst)}")
        for k in lst:
            print("  " + json.dumps(k, ensure_ascii=False))
    if "--strict" in sys.argv and (missing or stale_es or stale_en or ident):
        sys.exit(1)

main()
