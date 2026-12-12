import glob
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


class FrostedEveryArt(unittest.TestCase):
    """Every device art (page stage, Keys tab, All card) sits on the one FrostedBody glass, masked by the art's own silhouette."""

    def test_one_shared_component_registered(self):
        self.assertIn("FrostedBody 1.0 FrostedBody.qml", read("qml/qmldir"))
        self.assertTrue(re.search(r"FrostedBody \{", read("qml/Hero.qml")))
        self.assertTrue(re.search(r"FrostedBody \{", read("qml/DevArt.qml")))
        self.assertTrue(re.search(r"FrostedBody \{", read("qml/DeviceFrame.qml")))

    def test_devart_glass_sits_under_the_art(self):
        d = read("qml/DevArt.qml")
        self.assertLess(d.index("FrostedBody {"), d.index("id: pic"))
        self.assertLess(d.index("FrostedBody {"), d.index("DevicePhoto { id: gr"))
        self.assertIn("mask: sil", d)
        self.assertNotIn("colorizationColor: a.tone", d)

    def test_pages_hand_the_backdrop_down(self):
        self.assertIn("backdrop: bgStack", read("qml/DeviceFrame.qml"))
        self.assertIn("backdrop: fr.backdrop", read("qml/MonitorPage.qml"))

    def test_every_art_has_a_silhouette_of_the_same_frame(self):
        from PIL import Image
        arts = sorted(glob.glob(os.path.join(ROOT, "assets", "art", "*-art.png")))
        self.assertGreaterEqual(len(arts), 10)
        for a in arts:
            s = os.path.join(ROOT, "assets", "sil", os.path.basename(a).replace("-art.png", "-sil.png"))
            self.assertTrue(os.path.exists(s), s)
            ia, isl = Image.open(a), Image.open(s)
            self.assertEqual(ia.size, isl.size, a)
            alpha = isl.convert("RGBA").getchannel("A")
            filled = sum(alpha.histogram()[128:]) / (isl.width * isl.height)
            self.assertGreater(filled, 0.3, s)

    def test_prox_keeps_the_art_ratio_and_density(self):
        d = read("qml/DevArt.qml")
        self.assertIn("height * 440 / 852", d)
        self.assertIn('Th.asset("art/prox-art.png")', d)   # tracked art (grain + inner contours), same DevicePhoto art path as every card, full-size mipmapped texture
        self.assertNotIn("GrainArt", d)   # no sourceSize-decoded canvas, no second pass


if __name__ == "__main__":
    unittest.main()
