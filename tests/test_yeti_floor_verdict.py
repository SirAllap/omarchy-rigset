import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "helpers"))
from yeti.autogain import Analyzer, live_verdict  # noqa: E402


def silent_analyzer():
    an = Analyzer()
    for _ in range(5):
        an.feed([0] * 4410)
    return an


class FloorVerdict(unittest.TestCase):
    def test_zeros_at_gain_min_is_floor_not_knob_mute(self):
        an = silent_analyzer()
        self.assertEqual(an.verdict(), "silent")
        self.assertEqual(live_verdict(an, {"min": 0, "max": 33, "val": 0, "on": True}), "floor")

    def test_zeros_with_gain_up_is_knob_mute(self):
        self.assertEqual(live_verdict(silent_analyzer(), {"min": 0, "max": 33, "val": 12, "on": True}), "silent")

    def test_no_alsa_keeps_silent(self):
        self.assertEqual(live_verdict(silent_analyzer(), None), "silent")


if __name__ == "__main__":
    unittest.main()
