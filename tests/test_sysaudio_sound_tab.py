"""System audio > Sound tab: no PRO X colour or name anywhere, toast clear of the controls, active preset marked by values,
Flat puts back every field another preset set."""
import os
import unittest

from helpers_load import load

Q = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    return open(os.path.join(Q, n)).read()


class SaSound2(unittest.TestCase):
    def test_page_accent_is_its_own_not_a_profile_colour(self):
        p = read("SystemAudioPage.qml")
        self.assertIn("readonly property color tone: Th.sysBase", p)
        self.assertNotIn("Th.modeTone(modeIdx)", p)
        t = read("Th.qml")
        self.assertIn("readonly property color sysBase:", t)
        self.assertIn('e.id === "sysaudio"', t)

    def test_the_page_has_no_toast_and_keeps_its_own_accent(self):
        p = read("SystemAudioPage.qml")
        self.assertNotIn("toast", p.lower())
        self.assertIn('short: "System audio"', p)

    def test_active_preset_marked_by_values_with_kit_selected_state(self):
        p = read("SystemAudioPage.qml")
        self.assertIn("readonly property int valIdx", p)
        self.assertIn("chain.preset_params", p)
        self.assertNotIn("readonly property bool sel: (pg.routing || pg.presetWant", p)
        self.assertIn("border.width: sel ? 2 : 1", p)

    def test_flat_puts_back_every_field_a_preset_set(self):
        a = load("audio-ctl")
        flat = dict(a.defaults(), **a.APRESETS["Flat"])
        touched = {k for v in a.APRESETS.values() for k in v}
        for k in touched:
            self.assertEqual(flat[k], a.defaults()[k], k)
        self.assertFalse(flat["lim_on"])
        gaming = dict(a.defaults(), **a.APRESETS["Gaming"])
        self.assertTrue(gaming["lim_on"])
        after = dict(gaming, **dict(a.defaults(), **a.APRESETS["Flat"]))
        self.assertEqual(after, flat)


if __name__ == "__main__":
    unittest.main()
