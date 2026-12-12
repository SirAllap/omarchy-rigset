"""Yeti Nano page: slider keyboard focus, Custom keeps the accent, no -0.0, Discord button tone, no half-on switch."""
import os
import unittest

Q = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    return open(os.path.join(Q, n)).read()


class YetiNits4(unittest.TestCase):
    def test_slider_eats_arrows_and_escape_gives_focus_back(self):
        s = read("YetiVSlider.qml")
        for k in ("onLeftPressed", "onRightPressed", "onEscapePressed", "forceActiveFocus", "activeFocusOnTab: true"):
            self.assertIn(k, s)
        self.assertIn("e.accepted = true", s)

    def test_custom_keeps_the_accent(self):
        p = read("YetiPage.qml")
        self.assertIn("modeIdx >= 0 ? Th.modeTone(modeIdx) : Th.acc(0)", p)
        self.assertNotIn("neutral", p)

    def test_no_negative_zero(self):
        p = read("YetiPage.qml")
        self.assertIn('n === "0.0" ? "" : "-"', p)
        self.assertIn("-0", read("YetiVRow.qml"))

    def test_playing_clip_uses_page_tone(self):
        self.assertIn("tone: ytab.pg.tone", read("YetiCheckTab.qml").split("primary: ytab.pg.ckPlaying === modelData.n")[1].split("\n")[0])

    def test_gain_rows_have_no_dead_switch(self):
        r = read("YetiVRow.qml")
        self.assertIn('visible: vr.dep === "" && vr.tk !== ""', r)
        self.assertNotIn("opacity: vr.tk", r)


if __name__ == "__main__":
    unittest.main()
