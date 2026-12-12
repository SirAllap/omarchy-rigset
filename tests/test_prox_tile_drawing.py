"""The PRO X tile with no private photo (every public user) shows the stipple drawing, not the fallback mouse icon."""
import os
import re
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml", "DevArt.qml")


class ProxTileDrawing(unittest.TestCase):
    def setUp(self):
        with open(QML) as f:
            self.s = f.read()

    def test_src_falls_back_to_the_drawing(self):
        m = re.search(r'if \(e\.id === "prox"\) return ([^\n]*)', self.s)
        self.assertIsNotNone(m)
        self.assertIn("proxArt", m.group(1))
        self.assertIn('proxArt: Th.asset("art/prox-art.png")', self.s)   # old code: Th.localArt("hero.png") alone = "" -> mouse icon

    def test_drawing_is_tinted_in_the_card_tone(self):
        self.assertRegex(self.s, r"isArt: \(e\.id !== \"prox\" \|\| proxDrawn\)")

    def test_no_double_draw(self):
        self.assertIn('a.e.id === "prox" && !a.proxDrawn ? a.proxArt', self.s)


if __name__ == "__main__":
    unittest.main()
