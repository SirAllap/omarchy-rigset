"""Xm4Page: a pick made while a write is unconfirmed is held per control (latest wins) and sent after the state line."""
import os
import re
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml", "Xm4Page.qml")


class Xm4Queue(unittest.TestCase):
    def setUp(self):
        with open(QML) as f:
            self.s = f.read()

    def test_every_control_goes_through_put(self):
        for fn in ("setMode", "setLevel", "setVoice", "setKey"):
            m = re.search(r"function %s\([^)]*\)\s*\{[^\n]*" % fn, self.s)
            self.assertTrue(m and "put(" in m.group(0), fn)
            self.assertNotIn("send(", m.group(0), fn)

    def test_held_pick_replayed_on_state_and_reject(self):
        self.assertIn("held[id] = {", self.s)
        self.assertEqual(self.s.count("pg.release()"), 3)  # state line, rejected line, safety timer
        self.assertIn("flight[id]", self.s)

    def test_held_pick_shows_on_chip(self):
        m = re.search(r"function put\(.*?\n  \}\n", self.s, re.S)
        self.assertLess(m.group(0).index("localApply"), m.group(0).index("if (flight[id])"))


    def test_stc_note_says_headphones_detect(self):
        self.assertIn("Detection is done by the headphones", self.s)


if __name__ == "__main__":
    unittest.main()
