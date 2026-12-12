"""BarWidget.qml never writes to a device on a click, right click or wheel.
Right click does nothing; wheel does nothing. Only the IPC `function profile` may call selectProfile.
Run: python3 -I tests/test_bar_no_device_write.py"""
import os, re, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
WRITES = re.compile(r"\.(selectProfile|setDpi|nudge|setStage|setRate|setLast|apply\w*|write\w*)\s*\(")


def code():
    with open(os.path.join(HERE, "..", "BarWidget.qml"), encoding="utf-8") as fh:
        return [(i, re.sub(r"//.*", "", l)) for i, l in enumerate(fh, 1)]


class BarNoWrite(unittest.TestCase):
    def test_no_device_write_outside_ipc(self):
        bad = [(i, l.strip()) for i, l in code() if WRITES.search(l) and "function profile(" not in l and "function device(" not in l]
        self.assertEqual(bad, [])

    def test_no_wheel_handler_writes(self):
        bad = [(i, l.strip()) for i, l in code() if "onWheelMoved" in l and WRITES.search(l)]
        self.assertEqual(bad, [])

    def test_right_button_branch_absent(self):
        bad = [(i, l.strip()) for i, l in code() if "RightButton" in l and WRITES.search(l)]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
