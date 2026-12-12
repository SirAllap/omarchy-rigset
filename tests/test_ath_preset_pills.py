"""ATH page preset pills use the XM4 selected-pill style; the big output card shows the slider's volume."""
import os
import re
import unittest

Q = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml")


def read(n):
    return open(os.path.join(Q, n)).read()


class AthNits(unittest.TestCase):
    def test_pills_use_xm4_selected_style(self):
        a = read("Atm50Page.qml")
        self.assertNotIn("Seg {\n        id: presetSeg", a)
        self.assertIn("Qt.alpha(pg.tone, 0.2)", a)
        self.assertIn("Qt.alpha(pg.tone, 0.7)", a)

    def test_big_card_volume_is_slider_volume(self):
        s = read("SystemAudioPage.qml")
        self.assertRegex(s, r"function bigVol\(s\) \{ return cur \? cur\.vol : s\.vol \}")
        self.assertNotRegex(s, r'big \? " · " \+ s\.vol')
        self.assertIn("value: pg.cur ? pg.cur.vol : 0", s)

    def test_codec_controls_are_the_shared_component_and_footer_follows_codec_on_every_tab(self):
        a, c = read("Atm50Page.qml"), read("BtCodecRow.qml")
        self.assertIn("BtCodecRow { id: codecRow;", a)
        self.assertNotIn("Seg {", a.split("===== Connection")[1].split("===== Device")[0])   # no copy of the rows on the page
        self.assertRegex(c, r'Line \{ label: "LDAC"; visible: !!row\.bt && !!row\.bt\.ldac && row\.bt\.ldac\.offered\s')   # no `active === ldac` in the visible test
        self.assertIn('locked: !row.ldacNow', c)
        self.assertIn("Timer { running: row.active", c)   # codec re-read on every tab, not only Connection/Device
        self.assertIn("onTabChanged: if (active) load()", a)


if __name__ == "__main__":
    unittest.main()
