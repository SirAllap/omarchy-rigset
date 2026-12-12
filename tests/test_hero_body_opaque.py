import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


class HeroBody(unittest.TestCase):
    """The PRO X body is frosted glass: a blurred copy of the page cut to the silhouette, under a mostly solid tint. Nothing behind shows sharp."""

    def test_blurred_backdrop_is_cut_to_the_silhouette(self):
        h = read("qml/FrostedBody.qml")
        self.assertIn("backdrop: bgStack", read("qml/CardView.qml"))
        self.assertIn("backdrop: h.backdrop", read("qml/Hero.qml"))
        self.assertIn("sourceItem: f.backdrop", h)
        eff = re.search(r"MultiEffect \{[^{}]*source: bdSrc[^{}]*\}", h).group(0)
        for k in ("blurEnabled: true", "maskSource: f.mask"):
            self.assertIn(k, eff)
        # the blur layer stays fully opaque, else the sharp page shows through it
        self.assertNotRegex(eff, r"opacity\s*:")

    def test_fill_is_a_little_transparent(self):
        h = read("qml/FrostedBody.qml")
        eff = re.search(r"MultiEffect \{[^{}]*source: bodyFill[^{}]*\}", h).group(0)
        self.assertIn("maskSource: f.mask", eff)
        self.assertIn("opacity: f.glass ? f.fillOpacity : 1", eff)
        o = float(re.search(r"property real fillOpacity: ([\d.]+)", h).group(1))
        self.assertTrue(0.7 <= o <= 0.8, o)
        self.assertLess(h.index("source: bdSrc"), h.index("source: bodyFill"))

    def test_fill_sits_under_the_art_and_above_the_halo(self):
        h = read("qml/Hero.qml")
        order = [h.index(k) for k in ("id: grp", "FrostedBody {", "GrainArt {")]
        self.assertEqual(order, sorted(order))
        self.assertLess(h.index("Glow {"), h.index("FrostedBody {"))
        self.assertIn("mask: silImg", h)

    def test_no_rim_or_top_highlight_layers(self):
        # MultiEffect colorization keeps luminance: the "white" rim of the black photo rendered dark grey just outside the outline
        h = re.sub(r"//.*", "", read("qml/Hero.qml"))
        for k in ("rimIn", "topIn", "maskInverted"):
            self.assertNotIn(k, h)

    def test_grain_canvas_wipes_its_last_pixels(self):
        g = read("qml/GrainArt.qml")
        self.assertIn("Math.floor(cv.width)", g)
        self.assertRegex(g, r"clearRect\(width - 2, 0, \d+, cv\.height \+ \d+\)")
        self.assertRegex(g, r"clearRect\(0, height - 2, cv\.width \+ \d+, \d+\)")


if __name__ == "__main__":
    unittest.main()
