"""A number badge on a switcher pill promises that pressing the number selects it."""
import glob
import os
import re
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(p):
    with open(p) as f:
        return f.read()


def key_body(s):
    m = re.search(r"function key\(k\)\s*\{", s)
    if not m:
        return ""
    i, depth = m.end(), 1
    while depth and i < len(s):
        depth += {"{": 1, "}": -1}.get(s[i], 0)
        i += 1
    return s[m.end():i]


class PillKeys(unittest.TestCase):
    def test_numbered_pills_have_digit_keys(self):
        seen = 0
        for p in sorted(glob.glob(os.path.join(QML, "*Page.qml"))):
            s = read(p)
            if not re.search(r"switcher:.*num: i \+ 1", s):
                continue
            seen += 1
            body = key_body(s)
            self.assertRegex(body, r'k >= "1" && k <= "\d"', os.path.basename(p) + ": key(k) ignores the digits its pills show")
            self.assertIn("parseInt(k) - 1", body, os.path.basename(p))
        self.assertGreaterEqual(seen, 3)   # System audio keeps the 1-5 keys but its presets moved into the Sound tab (mockup 13): no pills

    def test_host_pills_have_no_number_and_no_write(self):
        for n in ("MxKeysPage.qml", "MxMasterPage.qml"):
            s = read(os.path.join(QML, n))
            sw = re.search(r"switcher:.*", s).group(0)
            self.assertIn("num: 0", sw, n)
            self.assertNotRegex(sw, r"num: i \+ 1", n)
            self.assertEqual(key_body(s).count("host"), 0, n + ": key(k) must never switch host")


if __name__ == "__main__":
    unittest.main()
