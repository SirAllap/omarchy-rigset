"""The device tab strip stops before the speaker and gear buttons: full tabs, then icon-only for the
unselected ones, then a horizontal scroll with a soft fade. The selected tab always keeps its name."""
import json
import os
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def read(*p):
    with open(os.path.join(ROOT, *p)) as f:
        return f.read()


class RailFit(unittest.TestCase):
    def test_fit_steps(self):
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "railfit_check.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual((o["few"]["compact"], o["few"]["scroll"]), (False, False))
        self.assertEqual((o["many"]["compact"], o["many"]["scroll"]), (True, False))
        self.assertLessEqual(o["many"]["total"], 700)
        self.assertEqual((o["huge"]["compact"], o["huge"]["scroll"]), (True, True))

    def test_qml_wiring(self):
        q = read("qml", "DevRail.qml")
        self.assertIn("railfit.js", q)
        self.assertIn("Flickable", q)
        self.assertIn("clip: true", q)
        self.assertIn("stripW", q)
        self.assertIn("on || !rail.compact", q)  # selected tab keeps its name
        self.assertIn("ToolTip", q)  # icon-only tabs name themselves in a tooltip


if __name__ == "__main__":
    unittest.main()
