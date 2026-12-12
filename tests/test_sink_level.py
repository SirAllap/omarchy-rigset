import math
import unittest

from helpers_load import load

sl = load("sink-level")


def tone(f, amp, n=1024):
    return [int(amp * math.sin(2 * math.pi * f * i / sl.RATE)) for i in range(n)]


class SinkLevel(unittest.TestCase):
    def test_pick_sink(self):
        names = ["alsa_output.pci", "bluez_output.AA_BB.1", "bluez_output.CC_DD.1"]
        self.assertEqual(sl.pick_sink("bluez_output.CC_DD.1", names), "bluez_output.CC_DD.1")
        self.assertEqual(sl.pick_sink("alsa_output.pci", names), "bluez_output.AA_BB.1")
        self.assertEqual(sl.pick_sink("alsa_output.pci", names[:1]), "")

    def test_wave_only_for_the_default_sink_with_a_playing_stream(self):
        short = "1\talsa_output.pci\tx\ts16\tIDLE\n2\tbluez_output.AA_BB.1\tx\ts16\tRUNNING\n3\tbluez_output.CC_DD.1\tx\ts16\tIDLE\n4\trigset_output\tx\ts16\tIDLE\n"
        idx = sl.parse_sinks(short)
        self.assertEqual(idx["bluez_output.CC_DD.1"], 3)
        ins = ("Sink Input #7\n\tSink: 2\n\tCorked: no\nSink Input #8\n\tSink: 3\n\tCorked: yes\nSink Input #9\n\tSink: 4\n\tCorked: no\n")
        pl = sl.parse_inputs(ins)
        self.assertEqual(pl, {2: 1, 4: 1})
        a, c = "bluez_output.AA_BB.1", "bluez_output.CC_DD.1"
        self.assertTrue(sl.is_active(a, a, idx, pl))                 # default and playing
        self.assertFalse(sl.is_active(a, c, idx, pl))                # other headphones: no
        self.assertFalse(sl.is_active(c, c, idx, pl))                # default but its stream is corked
        self.assertFalse(sl.is_active("alsa_output.pci", a, idx, pl))   # a speaker is the default
        self.assertTrue(sl.is_active("rigset_output", a, idx, pl))   # the Rigset chain is the default and plays into them
        self.assertFalse(sl.is_active("rigset_output", a, idx, {2: 1}))  # the chain itself is silent

    def test_level(self):
        self.assertEqual(sl.level_of([]), 0.0)
        self.assertEqual(sl.level_of([0] * 100), 0.0)
        self.assertGreater(sl.level_of(tone(440, 8000)), 0.6)
        self.assertLess(sl.level_of(tone(440, 40)), sl.level_of(tone(440, 8000)))
        self.assertLessEqual(sl.level_of(tone(440, 32767)), 1.0)

    def test_bands_peak_where_the_tone_is(self):
        b = sl.bands_of(tone(1000, 8000))
        self.assertEqual(b.index(max(b)), sl.FREQS.index(1000))
        self.assertEqual(sl.bands_of([0] * 64), [0.0] * len(sl.FREQS))


if __name__ == "__main__":
    unittest.main()
