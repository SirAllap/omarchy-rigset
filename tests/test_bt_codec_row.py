"""BtCodecRow: one generic component for the codec controls of any Bluetooth headphones, used by the ATH and the XM4 pages."""
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def read(*p):
    return open(os.path.join(ROOT, *p)).read()


class BtCodecRow(unittest.TestCase):
    def setUp(self):
        self.c = read("qml", "BtCodecRow.qml")

    def test_no_device_name_inside(self):
        for w in ("ATH", "M50", "XM4", "Sony", "Audio-Technica", "WH-1000"):
            self.assertNotIn(w, self.c)

    def test_both_pages_use_it_and_no_page_keeps_a_copy(self):
        for page, n in (("Atm50Page.qml", 1), ("Xm4Page.qml", 1)):
            t = read("qml", page)
            self.assertEqual(len(re.findall(r"BtCodecRow \{ id: codecRow;", t)), n, page)
            self.assertNotIn('"lowlat"', t)
            self.assertNotIn("bq.run", t)
        self.assertIn('"Connection"', read("qml", "Xm4Page.qml").split("readonly property var tabs")[1].split("\n")[0])

    def test_held_codec_stays_clickable_with_a_mark_and_an_inline_confirm_never_a_toast(self):
        self.assertIn("marked: row.heldIdx", self.c)
        self.assertNotIn("dimmed:", self.c)   # a held chip is not dead
        self.assertIn('Th.t("%1: used by %2")', self.c)
        self.assertIn('"swap"', self.c)
        self.assertIn("Move and switch", self.c)
        self.assertNotRegex(self.c, r"toast\(|Toast")
        self.assertIn("s.marked.indexOf(parent.index) >= 0", read("qml", "Seg.qml"))
        # the held line and the help line start at the same left edge (the label column), not under the chips
        self.assertRegex(self.c, r"x: 0; y: 60; width: 580")
        # the help line lists only the codecs the device offers
        self.assertNotIn("LDAC: best quality · AAC", self.c)
        self.assertIn("for (const c of codecs)", self.c)

    def test_states_are_the_shared_kit_ones(self):
        self.assertIn("ApplyState { id: ap }", self.c)
        for k in ("codec", "ldac", "lowlat"):
            self.assertIn('applyState: ap.state("%s")' % k, self.c)
            self.assertIn('onRetry: ap.retry("%s")' % k, self.c)
        self.assertIn("ap.fail(key,", self.c)

    def test_helper_is_bt_ctl_and_strings_are_translated(self):
        self.assertIn('Th.helper("bt-ctl")', self.c)
        es = json.loads(read("i18n", "es.json"))
        for k in ("%1: in use by %2", "%1: used by %2", "Move and switch", "Codec and delay", "Applying…", "Saved", "Failed", "kept the old codec"):
            self.assertIn(k, es)

    def test_headphone_wiring_templates_hold_it(self):
        for kit in ("headphones-anc", "headphones-plain"):
            t = read("templates", kit, "TemplatePage.qml")
            self.assertEqual(len(re.findall(r"BtCodecRow \{", t)), 1, kit)
            self.assertNotIn('"lowlat"', t)
            self.assertIn("Connection", t)
        self.assertIn("BtCodecRow", read("docs", "wiring.md"))
        self.assertNotIn("BtCodecRow", read("templates", "mouse-gaming", "TemplatePage.qml"))


if __name__ == "__main__":
    unittest.main()
