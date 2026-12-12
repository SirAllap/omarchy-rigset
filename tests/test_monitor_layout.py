"""Monitor page (layout), every case x tab, rendered offscreen with fixture
readings (quickshell): nothing overlapping or spilling out of its row, the hero value + warm-to-cool bar, Advanced colour
open by default, and the rule "only a control the monitor accepts is shown": no display-mode switcher, no Modes tab, no
chip for a preset that cannot be written, no USB-only control. One live model: hero, chips, sliders, glance and Device
all carry the same reading."""
import os
import shutil
import unittest

from monitor_layouts import run

SHELL = "/usr/share/omarchy/shell"
COLOUR = ["gain_r", "gain_g", "gain_b", "black_r", "black_g", "black_b"]
BASE = {"ok": True, "bus": 8, "supported": ["brightness", "contrast", "preset", "mode", "volume", "mute"] + COLOUR,
        "writable": ["brightness", "contrast", "preset", "volume", "mute"] + COLOUR, "volume": 70, "mute": 2,
        "gain_r": 50, "gain_g": 50, "gain_b": 50, "black_r": 50, "black_g": 50, "black_b": 50,
        "info": {"refresh": "239.7 Hz", "usage": "1559 h", "firmware": "0.0", "controller": "Novatek", "panel": "RGB vertical stripe", "vcp_version": "2.1"},
        "preset_values": [4, 5, 6, 7], "brightness": 80, "contrast": 70, "preset": 7, "preset_name": "Customization", "mode": 2,
        "input": 15, "input_name": "DisplayPort 1", "usb": False}


def st(**kw):
    d = dict(BASE)
    d.update(kw)
    return d


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "needs quickshell + omarchy shell")
class MonitorLayout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = [{"n": "full"}, {"n": "adv-closed", "adv": False}, {"n": "usb", "st": st(usb=True)},
                 {"n": "nopreset", "st": st(writable=["brightness", "contrast"], preset_values=[], supported=["brightness", "contrast", "preset"], info={})},
                 {"n": "brightness-only", "st": st(supported=["brightness"], writable=["brightness"])},
                 {"n": "cool", "st": st(preset=4, preset_name="Cool", brightness=33, contrast=44, volume=55)},
                 {"n": "other", "st": st(preset=10, preset_name="Other (OSD)")}]
        cls.rows, _, log, cls.dir = run(cases, timeout=150)
        cls.log = log
        cls.by = {}
        for r in cls.rows:
            cls.by.setdefault(r.get("n"), []).append(r)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def has(self, texts, t):
        return any(t in x for x in texts)

    def test_every_case_and_tab_rendered(self):
        self.assertEqual(len(self.rows), 14, self.log)          # 7 cases x 2 tabs (Picture, Device)
        self.assertFalse([r for r in self.rows if "error" in r], self.rows)

    def test_no_overlap_no_spill(self):
        for r in self.rows:
            self.assertEqual(r["bad"], [], r)

    def test_two_tabs_only_no_switcher_no_spinner_at_rest(self):
        for r in self.rows:
            self.assertEqual(r["tabs"], 2, r)
            self.assertEqual(r["sw"], 0, r)
            self.assertFalse(r["saving"], r)

    def test_hero_bar_and_live_values(self):
        pic = self.by["full"][0]["texts"]
        for t in ("Customization", "White point", "At a glance", "Brightness", "Contrast", "Sound", "80%", "70%"):
            self.assertTrue(self.has(pic, t), (t, pic))
        cool = self.by["cool"][0]["texts"]                      # every view follows the one reading
        for t in ("Cool", "Warmer", "Cooler", "33%", "44%", "55"):
            self.assertTrue(self.has(cool, t), (t, cool))
        self.assertFalse(self.has(cool, "K\u2009") or any(t.endswith(" K") for t in cool), cool)   # never a Kelvin number

    def test_only_what_the_monitor_accepts_is_shown(self):
        pic = self.by["nopreset"][0]["texts"]
        self.assertNotIn("Colour temperature", pic)
        self.assertIn("Brightness", pic)
        self.assertNotIn("Contrast", self.by["brightness-only"][0]["texts"])
        full = self.by["full"][0]["texts"]
        self.assertTrue({"Brightness", "Contrast", "Colour temperature", "Cool", "Normal", "Warm", "Customization"} <= set(full), full)
        self.assertFalse([t for t in full if t.endswith(" K") or t in ("sRGB", "User 1")], full)   # only the 4 OSD names
        for t in full:
            self.assertNotIn("Crosshair", t)
            self.assertNotIn("Games", t)

    def test_sound_strip_and_advanced_colour(self):
        full = self.by["full"][0]["texts"]
        for t in ("Sound", "Mute", "Advanced colour", "Refresh rate", "239.7 Hz", "Usage", "1559 h", "Gain", "Black", "Reset to 50"):
            self.assertTrue(self.has(full, t), (t, full))
        closed = self.by["adv-closed"][0]["texts"]                 # folded away on request
        self.assertTrue(self.has(closed, "Advanced colour"))
        self.assertFalse(self.has(closed, "Reset to 50") or "Gain" in closed, closed)
        dev = self.by["full"][1]["texts"]
        for t in ("IDENTITY", "SIGNAL", "LINK", "Novatek", "RGB vertical stripe", "2.1", "0.0", "DisplayPort 1", "/dev/i2c-8"):
            self.assertIn(t, dev)
        for tab in self.by["full"]:                                  # 0xDC reads 2 in two different modes: it cannot tell the mode, so no row
            self.assertFalse(self.has(tab["texts"], "Display mode") or self.has(tab["texts"], "Mixed"), tab["texts"])

    def test_gains_only_in_customization_and_other_is_read_only(self):
        cool = self.by["cool"][0]["texts"]                         # Cool: no gains, no Advanced colour
        self.assertFalse(self.has(cool, "Advanced colour") or self.has(cool, "Reset to 50") or "Gain" in cool, cool)
        self.assertTrue(self.has(self.by["full"][0]["texts"], "The colour gains apply in Customization."))
        other = self.by["other"][0]["texts"]                       # read value 10: title says Other (OSD), no temperature, no gains
        self.assertIn("Other (OSD)", other)
        self.assertFalse(self.has(other, "Advanced colour") or any(t.endswith(" K") for t in other), other)

    def test_customization_says_it_once_in_the_description_slot(self):
        pic = self.by["full"][0]["texts"]                          # preset 7 = Customization
        self.assertFalse(self.has(pic, "uses the colour gains below"), pic)
        self.assertEqual([t for t in pic if t.startswith("Your own mix")], ["Your own mix, set with the colour gains in Advanced colour."])

    def test_how_it_works_once_and_kicker_titles(self):
        self.assertFalse(self.has(self.by["full"][0]["texts"], "How it works"), self.by["full"][0]["texts"])   # Picture: no
        dev = self.by["full"][1]["texts"]
        self.assertEqual(sum(1 for t in dev if t == "How it works"), 1, dev)
        for t in ("IDENTITY", "SIGNAL", "LINK"):
            self.assertIn(t, dev)

    def test_device_tab_usb_line_only_without_cable(self):
        no_cable = self.by["full"][1]["texts"]
        cable = self.by["usb"][1]["texts"]
        self.assertTrue(self.has(no_cable, "Connect the USB-B cable for crosshair and game extras"))
        self.assertFalse(self.has(cable, "Connect the USB-B cable for crosshair and game extras"), cable)
        self.assertIn("read only", no_cable)


if __name__ == "__main__":
    unittest.main()
