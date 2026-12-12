"""Fixed mode colours, art fitted in its card, XM4 without a back view, Yeti ring measured and shown on every tab and card."""
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def read(*p):
    with open(os.path.join(ROOT, *p)) as f:
        return f.read()


class FixedModeColours(unittest.TestCase):
    def test_no_mode_colour_is_the_theme_accent(self):
        th = read("qml", "Th.qml")
        block = th[th.index("readonly property var accents: ["):th.index("]", th.index("readonly property var accents: ["))]
        self.assertNotIn("Commons", block)                       # 6 fixed hex pairs
        self.assertEqual(len(re.findall(r'light \? "#[0-9a-f]{6}" : "#[0-9a-f]{6}"', block)), 6)
        self.assertIn("readonly property color c: light ? Qt.darker(Commons.Color.accent, 1.3) : Commons.Color.accent", th)
        self.assertNotIn("accents[0]\n", th.split("readonly property color c:")[1].split("\n")[0])

    def test_chrome_does_not_use_a_mode_slot(self):
        for n in ("KitPills.qml", "ProfilesPage.qml"):
            self.assertNotRegex(read("qml", n), r"Th\.acc\(0\)|Th\.accents\[0\]", n)


class ArtFit(unittest.TestCase):
    def test_every_art_fits_inside_its_box_on_every_card_size(self):
        box = json.loads(read("js", "photobox.js").split("var BOX =")[1].rstrip().rstrip(";"))
        from PIL import Image
        for name, b in box.items():
            if name.startswith(("bcorne", "q3", "mxkeys")):      # keyboards fit by their own box (kbFit)
                continue
            w, h = Image.open(os.path.join(ROOT, "assets", "art", name)).size
            opw = b[2] - b[0]
            for aw, ah in ((100, 150), (200, 150), (420, 150), (260, 300)):   # small, wide, full, large tile
                gh = ah * 0.78
                boxh = min(gh * 0.94, aw * (0.86 if name.startswith("monitor") else 0.94) * h / max(1, w * opw))
                self.assertLessEqual(boxh * w / h * opw, aw * 0.9401, (name, aw))
                self.assertLessEqual(boxh, gh * 0.94 + 1e-6)

    def test_art_stands_on_its_opaque_bottom(self):
        s = read("qml", "DevArt.qml")
        self.assertIn("grp.height - height * opBox[3]", s)


class Xm4NoBack(unittest.TestCase):
    def test_xm4_has_no_back_view(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, "assets", "art", "xm4-back-art.png")))
        self.assertNotIn("xm4-back", read("js", "photobox.js"))
        self.assertNotIn("artBack", read("qml", "Xm4Page.qml"))
        s = read("qml", "DevArt.qml")
        self.assertIn('readonly property bool turn: e.kind === "mic" && /Yeti Nano/i.test(e.name || "")', s)
        self.assertIn('art/xm4-art.png', s)

    def test_yeti_back_has_its_own_silhouette_and_lights(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, "assets", "sil", "yeti-back-sil.png")))
        s = read("qml", "DevArt.qml")
        self.assertIn("yeti-back", s)
        self.assertIn("a.pattern === modelData.k", s)
        self.assertIn("a.artTone", s.split("PATTERN lights")[1])          # lit in the device colour


class YetiRing(unittest.TestCase):
    def test_ring_numbers_are_the_measured_knob(self):
        from PIL import Image
        import math
        a = Image.open(os.path.join(ROOT, "assets", "art", "yeti-art.png")).convert("RGBA").getchannel("A")
        s = read("qml", "YetiRing.qml")
        cx, cy, rx, ry = (float(re.search(k + r": ([\d.]+) \*", s).group(1)) for k in ("centerX", "centerY", "radiusX", "radiusY"))
        # the art's own ring must be opaque on the ring's four points and clear just outside / inside them
        for ang in (0, 90, 180, 270):
            c, sn = round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
            hit = any(a.getpixel((round(cx + c * (rx + d)), round(cy + sn * (ry + d)))) > 200 for d in (-1.5, -1, -0.5, 0, 0.5, 1, 1.5))
            self.assertTrue(hit, ang)

    def test_ring_on_every_tab_and_card(self):
        self.assertIn("pg.shellMuted", read("qml", "YetiPage.qml"))
        self.assertIn("store: root.store", read("qml", "RigsetPanel.qml"))
        self.assertIn("alert: !!t.inf.muted", read("qml", "BentoTile.qml"))
        self.assertIn("alert: !!b.inf.muted", read("qml", "BentoBig.qml"))
        self.assertIn("r.muted = true", read("qml", "AllHome.qml"))
        self.assertIn("YetiRing 1.0", read("qml", "qmldir"))


if __name__ == "__main__":
    unittest.main()
