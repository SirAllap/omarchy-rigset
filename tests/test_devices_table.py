"""The one device table (helpers/devices.json): every helper reads it, none keeps its own copy."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from helpers_load import HELPERS, load  # noqa: E402

sys.path.insert(0, HELPERS)
import common  # noqa: E402


def src(rel):
    with open(os.path.join(HELPERS, rel)) as f:
        return f.read()


class DevicesTable(unittest.TestCase):
    def test_table_loads_and_has_no_serial(self):
        t = common.devices()
        for k in ("logitech", "keychron_q3", "yeti", "audio"):
            self.assertIn(k, t)
        self.assertNotRegex(json.dumps(t), r"serial|[0-9A-F]{8,}", "ids only, no serial number")

    def test_helpers_read_the_table(self):
        t = common.devices()
        logi = load("logi-ctl")
        self.assertEqual(logi.DEVICES["master"]["pid"], int(t["logitech"]["master"]["pid"], 16))
        self.assertEqual(logi.DEVICES["keys"]["pid"], int(t["logitech"]["keys"]["pid"], 16))
        q3 = load("q3-ctl")
        self.assertEqual((q3.VID, q3.PID), (int(t["keychron_q3"]["vid"], 16), int(t["keychron_q3"]["hid_pid"], 16)))
        from yeti import core, knob
        self.assertEqual(core.CARD, t["yeti"]["card"])
        self.assertEqual(knob.KNOB_DEV, t["yeti"]["knob_name"])
        self.assertIn("devices()", src("audio-ctl"))

    def test_no_hardcoded_ids_left(self):
        for rel in ("logi-ctl", "q3-ctl", "yeti/core.py", "yeti/knob.py", "audio-ctl"):
            s = src(rel)
            self.assertNotRegex(s, r"0xB023|0xB36A|0x3434|Yeti Nano Consumer|alsa_output\.pci-", rel)

    def test_qml_reads_the_table(self):
        with open(os.path.join(HELPERS, "..", "qml", "Devices.qml")) as f:
            q = f.read()
        self.assertIn("devices.json", q)
        self.assertNotRegex(q, r'"3434"|"046d"|"0121"')


if __name__ == "__main__":
    unittest.main()
