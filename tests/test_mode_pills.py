"""Every mode switcher (PRO X profiles included) is the one ModePills component: no page builds its own pill row."""
import glob
import os
import re
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(p):
    with open(p) as f:
        return f.read()


class ModePills(unittest.TestCase):
    def test_no_page_builds_its_own_pill_row(self):
        bad = []
        for p in sorted(glob.glob(os.path.join(QML, "*.qml"))):
            n = os.path.basename(p)
            if n == "ModePills.qml":
                continue
            s = read(p)
            if re.search(r"\bid:\s*pillRow\b|FrameMetrics\.swPillH|FrameMetrics\.swPillRadius", s):
                bad.append(n)
        self.assertEqual(bad, [], "own pill code outside ModePills.qml")

    def test_prox_and_device_frame_use_the_shared_component(self):
        for n in ("CardView.qml", "DeviceFrame.qml"):
            self.assertRegex(read(os.path.join(QML, n)), r"(^|[^A-Za-z])ModePills\s*\{", n)

    def test_prox_pills_take_the_shared_palette_by_index(self):
        s = read(os.path.join(QML, "CardView.qml"))
        self.assertIn("tc: Th.mode(i)", s)


if __name__ == "__main__":
    unittest.main()
