"""The panel never changes page on its own once a page was drawn: a gone device keeps its page and
shows the empty state. Source check of RigsetPanel.qml (the real panel needs the whole shell)."""
import os
import re
import unittest

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qml", "RigsetPanel.qml")).read()


class PanelNoJump(unittest.TestCase):
    def test_every_jump_to_all_is_only_for_the_page_restored_at_open(self):
        jumps = [l for l in SRC.splitlines() if re.search(r'\bdev = "all"', l) and "store.lastDev" not in l]
        self.assertTrue(jumps)
        for l in jumps:
            self.assertIn("pickPending", l, l)

    def test_pick_pending_ends_at_the_first_scan(self):
        self.assertRegex(SRC, r"onScanned:[^\n]*leaveIfGone\(\);\s*root\.pickPending = false")

    def test_gone_device_has_an_empty_state(self):
        self.assertRegex(SRC, r"visible: root\.devGone")
        self.assertIn("Not connected", SRC)


if __name__ == "__main__":
    unittest.main()
