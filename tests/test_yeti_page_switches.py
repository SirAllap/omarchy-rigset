"""Yeti Nano page: Mic switch ON = live, knob-mode switch makes no empty bubble, Raw source wraps."""
import os
import unittest

Q = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    return open(os.path.join(Q, n)).read()


class YetiNits3(unittest.TestCase):
    def test_mic_switch_on_means_live(self):
        g = read("YetiGainTab.qml")
        self.assertIn('Th.t("Mic on")', g)
        self.assertIn("on: !(ytab.pg.micMuted || ytab.pg.knobMuted); tone: Th.good", g)
        self.assertNotIn("on: ytab.pg.micMuted || ytab.pg.knobMuted", g)

    def test_knob_mode_switch_has_no_toast_on_success(self):
        p = read("YetiPage.qml")
        line = [l for l in p.splitlines() if l.strip().startswith("function setKnob(")][0]
        self.assertNotIn("toast", line)
        self.assertNotIn("Knob = mic gain", p)

    def test_raw_source_wraps_never_elides(self):
        i = read("YetiInfoTab.qml")
        self.assertNotIn("ElideMiddle", i)
        self.assertIn("Text.WrapAnywhere", i)


if __name__ == "__main__":
    unittest.main()
