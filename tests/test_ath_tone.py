"""All with fake sources only: XM4, ATH-M50xBT2, a monitor, a PRO X mouse and a Keychron Q3 side by side.
Each tile has the colour of its current mode; the ATH shows its clean name and its own sea-green base tone (Flat = that green);
only the tile of the chosen sound output (default sink) gets the "Sound here" marker, and an output with no tile
(PC audio) puts it on the System audio button. Writes ath-tone.png to a temp dir (XM4 output above, ATH output below)."""
import atexit
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import test_fresh_user as fu  # noqa: E402

ROOT = fu.ROOT
_TMP = tempfile.mkdtemp(prefix="ath-tone-")      # the picture is a test output, not a tracked file
atexit.register(shutil.rmtree, _TMP, True)
PNG = os.path.join(_TMP, "ath-tone.png")
ATH = "bt-000a45194704"
ATH_SINK = "bluez_output.00_11_22_33_44_55.1"
XM4_SINK = "bluez_output.AA_BB_CC_11_22_33.1"
PC_SINK = "alsa_output.pci-0000_00_1f.3.analog-stereo"
XM4 = {"ok": True, "devices": [{"name": "WH-1000XM4", "address": "AA:BB:CC:11:22:33", "battery": 80}]}
REG = {"ok": True, "devices": [{"id": ATH, "name": "LE_ATH-M50XBT2", "address": "00:11:22:33:44:55", "battery": 70}]}
MON = {"ok": True, "found": True, "model": "MPG321UX OLED", "bus": 5, "brightness": 40, "usb": False}
Q3 = '\nI: Bus=0003 Vendor=3434 Product=0123 Version=0111\nN: Name="Keychron Q3"\nP: Phys=usb-0000:00:14.0-4/input0\nH: Handlers=sysrq kbd event9 leds\n'


def audio(default, chain_on=False, preset="music"):
    chain = {"active": chain_on, "default": chain_on, "preset": preset, "presets": ["flat", "gaming", "music", "movie", "voice_clarity"], "target": ATH_SINK}
    return json.dumps({"ok": True, "default": default, "sinks": [{"name": ATH_SINK}, {"name": XM4_SINK}, {"name": PC_SINK}], "chain": chain})


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(fu.SHELL), "quickshell or the omarchy shell is not installed")
class AthTone(unittest.TestCase):
    def run_all(self, default, chain_on=False, preset="music", png=""):
        stubs = {"xm4-ctl": '{"ok":true,"mode":"anc"}', "audio-ctl": audio(default, chain_on, preset)}
        res, bad = fu.run_panel(fu.BASE_INPUT + Q3, png=png, xm4devs=json.dumps(XM4), regdevs=json.dumps(REG), stubs=stubs, monitor=json.dumps(MON))
        self.assertEqual([b for b in bad if "stub store" in b or "Process failed" in b], [])
        return res, {t["id"]: t for t in res["tones"]}

    def test_names_tones_and_the_marker_on_the_xm4_then_the_ath(self):
        os.makedirs(os.path.dirname(PNG), exist_ok=True)
        a, ta = self.run_all(XM4_SINK, png=PNG + ".xm4.png")
        b, tb = self.run_all(ATH_SINK, chain_on=True, preset="flat", png=PNG + ".ath.png")
        self.assertEqual(ta[ATH]["name"], "ATH-M50xBT2")
        self.assertTrue({"xm4", ATH, "monitor", "keychron-q3"} <= set(ta))
        self.assertEqual(ta["xm4"]["name"], "WH-1000XM4")
        self.assertTrue(all(t["tone"].startswith("#") for t in ta.values()))
        # the marker: exactly the tile of the chosen output, nothing else
        self.assertEqual([o["id"] for o in a["outs"] if o["here"]], ["xm4"])
        self.assertEqual([o["id"] for o in b["outs"] if o["here"]], [ATH])
        self.assertEqual((a["railOut"], b["railOut"]), ("xm4", ATH))
        # Flat = the base green, same on every state; colour is the mode colour, not the output
        self.assertEqual(tb[ATH]["tone"], ta[ATH]["tone"].replace(ta[ATH]["tone"], tb[ATH]["tone"]))
        self.assertEqual(ta["xm4"]["tone"], tb["xm4"]["tone"])
        self.assertNotEqual(tb[ATH]["tone"], tb["xm4"]["tone"])
        self.assertNotEqual(tb[ATH]["tone"], tb["monitor"]["tone"])
        from PIL import Image
        im1, im2 = Image.open(PNG + ".xm4.png"), Image.open(PNG + ".ath.png")
        out = Image.new("RGB", (im1.width, im1.height + im2.height + 8), "#000000")
        out.paste(im1, (0, 0))
        out.paste(im2, (0, im1.height + 8))
        out.save(PNG)
        os.remove(PNG + ".xm4.png")
        os.remove(PNG + ".ath.png")

    def test_pc_audio_marks_the_system_audio_button(self):
        r, _ = self.run_all(PC_SINK)
        self.assertEqual((r["outId"], r["railOut"]), ("sysaudio", "sysaudio"))
        self.assertEqual([o["id"] for o in r["outs"] if o["here"]], [])

    def test_off_chain_ath_base_tone_differs_from_a_preset(self):
        _, flat = self.run_all(ATH_SINK, chain_on=True, preset="flat")
        _, music = self.run_all(ATH_SINK, chain_on=True, preset="music")
        _, off = self.run_all(XM4_SINK)
        self.assertEqual(flat[ATH]["tone"], off[ATH]["tone"])   # Flat = Output off = the base green
        self.assertNotEqual(flat[ATH]["tone"], music[ATH]["tone"])


if __name__ == "__main__":
    unittest.main()
