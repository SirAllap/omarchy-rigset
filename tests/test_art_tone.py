"""The stipple art and its frosted body take the colour of the device's current mode (the page's chip / glow tone),
never the PRO X profile colour (Th.pc). A device with no mode (neutral tone) draws in the theme accent."""
import os
import re
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    with open(os.path.join(QML, n)) as f:
        return f.read()


class ArtTone(unittest.TestCase):
    def test_neutral_falls_back_to_the_accent(self):
        self.assertIn("function artTone(t) { return Qt.colorEqual(t, neutral) ? c : t }", read("Th.qml"))

    def test_devart_draws_in_its_own_tone(self):
        s = read("DevArt.qml")
        self.assertIn("readonly property color artTone: Th.artTone(tone)", s)
        self.assertNotIn("tint: Th.pc", s)
        self.assertEqual(len(re.findall(r"tint: (?:a\.isArt \? )?a\.artTone", s)), 4)   # photo, turn frame, warm cache, PRO X grain
        self.assertNotRegex(s, r"(FrostedBody|GrainArt) \{[^\n]*tone: a\.tone\b")
        self.assertIn("onArtToneChanged", s)                                           # the reflection repaints

    def test_big_keys_photo_matches_the_stage(self):
        s = read("DeviceFrame.qml")
        self.assertIn("tint: stageArt.isArt ? stageArt.artTone", s)
        self.assertIn("mask: bigSil; backdrop: bgStack; tone: stageArt.artTone", s)

    def test_no_art_takes_the_prox_profile_colour(self):
        for n in ("DevArt.qml", "DeviceFrame.qml", "SystemAudioPage.qml", "TipCard.qml"):
            self.assertNotRegex(read(n), r"tint:[^\n;]*Th\.pc", n)


if __name__ == "__main__":
    unittest.main()
