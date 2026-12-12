"""A bad HID++ read never reaches the UI: js/logivalid.js drops bad hosts/battery (never a default, never an old value)."""
import json
import os
import subprocess
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))


class LogiValid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(subprocess.check_output(["node", os.path.join(HERE, "logivalid_check.js")], text=True))

    def test_good_values_pass(self):
        self.assertEqual(self.r["hostsOk"], [True] * 3)
        self.assertEqual(self.r["batOk"], [True] * 3)

    def test_bad_values_refused(self):
        self.assertEqual(self.r["hostsBad"], [False] * 6)   # 8 hosts, 0 hosts, current out of range, not a number
        self.assertEqual(self.r["batBad"], [False] * 6)     # >100, <0, fraction, "Low" at 100 %, unknown word

    def test_bad_later_read_dropped_not_last_good(self):
        k = self.r["keepLast"]
        self.assertNotIn("hosts", k)
        self.assertNotIn("battery", k)
        self.assertEqual(k["dpi"], {"cur": 1000})   # the rest of the read still lands

    def test_bad_first_read_dropped(self):
        self.assertEqual(self.r["dropFirst"], {"ok": True})

    def test_good_read_replaces_and_absent_stays_absent(self):
        self.assertEqual(self.r["takeGood"]["hosts"], {"count": 3, "current": 2})
        self.assertEqual(self.r["absent"], ["ok", "dpi"])

    def test_failed_write_takes_patch_back(self):
        a, b, c = self.r["revert"]
        self.assertEqual(a["fn"], {"on": False})          # no_device: toggle goes back
        self.assertEqual(b["fn"], {"on": True})           # the helper answered for it: its value stays
        self.assertNotIn("fn", c)                         # there was nothing before: gone

    def test_failed_state_is_wired(self):
        q = os.path.join(HERE, "..", "qml")
        src = open(os.path.join(q, "LogiCtl.qml")).read()
        self.assertIn("LV.revert(", src)
        self.assertIn('"no_device"', src)                 # a write that nobody answered = failed state
        self.assertIn("error = Th.err(r, c.what); failed = true", src)   # a failed read too, even with cached values
        for page in ("MxKeysPage.qml", "MxMasterPage.qml"):
            self.assertIn("ctl.loaded && !ctl.failed", open(os.path.join(q, page)).read(), page)

    def test_every_logitech_page_reads_through_it(self):
        src = open(os.path.join(HERE, "..", "qml", "LogiCtl.qml")).read()
        self.assertIn("LV.clean(info, r)", src)
        self.assertIn("LV.clean(info, d)", src)
        self.assertIn("LV.clean(null,", src)   # the cached last read too


if __name__ == "__main__":
    unittest.main()
