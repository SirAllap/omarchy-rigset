import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def wait(now, last, gap, force=False):
    js = "const m={};(new Function('exports', require('fs').readFileSync('%s','utf8').replace('.pragma library','')+';exports.wait=wait'))(m);" % os.path.join(ROOT, "js", "coalesce.js")
    js += "console.log(m.wait(%d,%d,%d,%s))" % (now, last, gap, "true" if force else "false")
    return int(subprocess.check_output(["node", "-e", js]).decode().strip())


@unittest.skipUnless(shutil.which("node"), "node missing")
class Coalesce(unittest.TestCase):
    def test_first_write_goes_at_once(self):
        self.assertEqual(wait(1000, 0, 120), 0)

    def test_second_write_inside_gap_is_held(self):
        self.assertEqual(wait(1050, 1000, 120), 70)

    def test_write_after_gap_goes(self):
        self.assertEqual(wait(1120, 1000, 120), 0)
        self.assertEqual(wait(5000, 1000, 120), 0)

    def test_release_is_never_held(self):
        self.assertEqual(wait(1010, 1000, 120, True), 0)

    def test_burst_makes_at_most_one_write_per_gap(self):
        sent, last = [], 0
        for t in range(1000, 2000, 10):  # a drag: one move every 10 ms
            if wait(t, last, 120) == 0:
                sent.append(t)
                last = t
        self.assertEqual(sent[0], 1000)
        self.assertTrue(all(b - a >= 120 for a, b in zip(sent, sent[1:])))
        self.assertLessEqual(len(sent), 9)


class StoreWiring(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "qml", "Store.qml")) as f:
            self.q = f.read()

    def test_apply_is_gated_and_release_forces(self):
        self.assertIn("wantApply && applyHold() === 0", self.q)
        self.assertRegex(self.q, r"applyNow = true;.*pump\(\)")

    def test_dpi_persist_has_no_overlay(self):
        # stage, rate and profile writes say Saving inline; only restore-all locks the page
        self.assertIn('if (kind === "persist") dpiSave = "saving"', self.q)
        self.assertNotRegex(self.q, r'kind === "persist"[^\n]*shownDelay')

    def test_presence_comes_from_the_watcher_not_from_polling_a_sleeping_state(self):
        # a mouse that does not answer is absent; one the kernel still lists as online but silent is "asleep" (kept on the page, nothing written), and the watcher (ping + 0x41) says when it is back
        self.assertIn("property bool asleep", self.q)
        self.assertIn("if (asleep || proc.running) return", self.q)
        self.assertIn('command: [st.helper, "watch"]', self.q)

    def test_never_writes_firmware(self):
        self.assertNotRegex(self.q, r"(?i)firmware|easy-?switch")


if __name__ == "__main__":
    unittest.main()
