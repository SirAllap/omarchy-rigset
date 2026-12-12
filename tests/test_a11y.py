"""Accessibility gate: every interactive control in qml/ carries a name and a role for a screen reader.

Static (no Quickshell needed): the shared components must declare Accessible.name and Accessible.role, every
clickable area must be a Hit (name, role, Tab focus, focus ring) or say why not with an `a11y:` comment, and every
use of a shared control that has no text of its own (switch, slider, segmented control) must pass `accName`.
Add a new interactive shared component to SHARED and this test fails until it has Accessible.name.
"""
import glob
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
QML = os.path.join(ROOT, "qml")

# shared interactive components -> what each must declare
SHARED = {
    "Hit.qml": ("Accessible.name", "Accessible.role", "activeFocusOnTab", "activeFocus"),
    "Btn.qml": ("Hit {",),          # a shared control either wraps a Hit (name checked below) or declares Accessible.* itself
    "Tog.qml": ("Hit {",),
    "Seg.qml": ("Hit {",),
    "ASlider.qml": ("Hit {",),
    "YetiSlider.qml": ("Hit {",),
    "MxSlider.qml": ("Accessible.name", "Accessible.role", "activeFocus"),
    "YetiVSlider.qml": ("Accessible.name", "Accessible.role", "activeFocus"),
    "KeyOverlay.qml": ("Accessible.name", "Accessible.role", "activeFocus"),
}
# controls with no text of their own: every use sets accName
NEED_NAME = ("Tog", "ASlider", "MxSlider", "YetiSlider", "YetiVSlider")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def block(s, start):
    """The text of the {...} block whose opening brace is the first one at or after start."""
    i = s.index("{", start)
    d = 0
    for j in range(i, len(s)):
        d += {"{": 1, "}": -1}.get(s[j], 0)
        if d == 0:
            return s[i:j + 1]
    return s[i:]


def uses(typ):
    """(file, line, block text) for every `Typ {` in qml/ and BarWidget.qml, other than the type's own file."""
    out = []
    for p in sorted(glob.glob(os.path.join(QML, "*.qml"))) + [os.path.join(ROOT, "BarWidget.qml")]:
        if os.path.basename(p) == typ + ".qml":
            continue
        s = read(p)
        for m in re.finditer(r"(?<![\w.])" + typ + r"\s*\{", s):
            out.append((os.path.basename(p), s.count("\n", 0, m.start()) + 1, block(s, m.start())))
    return out


class SharedComponents(unittest.TestCase):
    def test_shared_components_declare_name_role_focus(self):
        for fn, needs in SHARED.items():
            s = read(os.path.join(QML, fn))
            for n in needs:
                self.assertIn(n, s, "%s has no %s" % (fn, n))
            if "Hit {" in s:    # a wrapper: its Hit must be named
                hits = [block(s, m.start()) for m in re.finditer(r"(?<![\w.])Hit\s*\{", s)]
                self.assertTrue(hits and all(re.search(r"(?<![\w.])name\s*:", h) for h in hits), "%s: a Hit has no name" % fn)

    def test_every_qml_file_is_checked_or_not_interactive(self):
        """A new file with a click area must be a Hit user, not a new raw MouseArea (see ClickAreas)."""
        self.assertTrue(os.path.exists(os.path.join(QML, "Hit.qml")))
        self.assertIn("Hit 1.0 Hit.qml", read(os.path.join(QML, "qmldir")))


class ClickAreas(unittest.TestCase):
    def test_no_raw_click_area_without_a_reason(self):
        bad = []
        for typ in ("MouseArea", "TapHandler"):
            for f, line, b in uses(typ):
                if f == "Hit.qml":
                    continue
                if "a11y:" not in b:
                    bad.append("%s:%d %s" % (f, line, typ))
        self.assertEqual(bad, [], "use Hit {name: ...} or add an `a11y: <why>` comment inside the block")

    def test_every_hit_has_a_name(self):
        bad = []
        for f, line, b in uses("Hit"):
            if not re.search(r"(?<![\w.])name\s*:", b):
                bad.append("%s:%d" % (f, line))
        self.assertEqual(bad, [])

    def test_sliders_have_a_key_step(self):
        bad = []
        for f, line, b in uses("Hit"):
            if "Accessible.Slider" in b and "onStepped" not in b:
                bad.append("%s:%d" % (f, line))
        self.assertEqual(bad, [], "a slider Hit must handle onStepped (arrows)")


class SharedUses(unittest.TestCase):
    def test_unlabelled_controls_get_accName(self):
        bad = []
        for typ in NEED_NAME:
            for f, line, b in uses(typ):
                if not re.search(r"(?<![\w.])accName\s*:", b):
                    bad.append("%s:%d %s" % (f, line, typ))
        self.assertEqual(bad, [])

    def test_btn_without_text_gets_accName(self):
        bad = []
        for f, line, b in uses("Btn"):
            if not re.search(r"(?<![\w.])(accName|text)\s*:", b):
                bad.append("%s:%d" % (f, line))
        self.assertEqual(bad, [])

    def test_segmented_control_gets_accName_or_is_in_a_row(self):
        bad = []
        for f, line, b in uses("Seg"):
            if f in ("KitSegRow.qml",):
                continue
            if not re.search(r"(?<![\w.])accName\s*:", b):
                bad.append("%s:%d" % (f, line))
        self.assertEqual(bad, [])


class Strings(unittest.TestCase):
    def test_new_accessible_names_are_translated(self):
        es = json.loads(read(os.path.join(ROOT, "i18n", "es.json")))
        keys = set()
        for p in glob.glob(os.path.join(QML, "*.qml")):
            for m in re.finditer(r'(?:name|accName|description)\s*:\s*Th\.t\("((?:[^"\\]|\\.)*)"\)', read(p)):
                keys.add(json.loads('"' + m.group(1) + '"'))
        missing = sorted(k for k in keys if k not in es)
        self.assertEqual(missing, [], "add to i18n/es.json")


if __name__ == "__main__":
    unittest.main()
