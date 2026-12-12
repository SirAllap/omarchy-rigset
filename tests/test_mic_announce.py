"""MicMute raises its bubble once per mute EVENT, not on panel opens, page switches or a second analyser re-reading the state.
Fake level samples through js/micannounce.js (node). Run: python3 -I tests/test_mic_announce.py"""
import json, os, subprocess, unittest

R = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


class MicAnnounce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", os.path.join(R, "tests", "micannounce_check.js")], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.o = json.loads(r.stdout)

    def test_mute_once(self):
        self.assertEqual(self.o["once"], [True])

    def test_panel_open_and_three_page_switches_add_no_bubble(self):
        self.assertEqual(self.o["panel_open"], [True])
        self.assertEqual(self.o["pages3"], [True])
        self.assertEqual(self.o["reread"], [True])

    def test_unmute_then_mute_is_two_more(self):
        self.assertEqual(self.o["unmute_mute"], [True, False, True])

    def test_stale_gap_is_not_an_event(self):
        self.assertEqual(self.o["stale_same"], [True])
        self.assertEqual(self.o["stale_live_mute"], [True, True])

    def test_pc_mute_counts(self):
        self.assertEqual(self.o["pc_mute"], [True])

    def test_micmute_uses_it(self):
        q = open(os.path.join(R, "qml", "MicMute.qml")).read()
        self.assertIn('import "../js/micannounce.js" as MA', q)
        self.assertIn("MA.step(ann", q)
        self.assertIn("MA.warmup(o)", q)
        y = open(os.path.join(R, "qml", "YetiPage.qml")).read()
        self.assertNotIn("showMic", y)


if __name__ == "__main__":
    unittest.main()
