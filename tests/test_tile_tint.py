"""A tile's tint is the colour of the device's CURRENT mode, the same one its page shows, from the first paint.
Tile and page share js/modetone.js (state -> mode index) and Th.modeTone (index -> colour); no brand/default colour."""
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
QML = os.path.join(ROOT, "qml")


def read(n):
    with open(os.path.join(QML, n)) as f:
        return f.read()


PAGES = {  # page file -> the modetone.js function its modeIdx must come from
    "MxMasterPage.qml": "hostIdx", "MxKeysPage.qml": "hostIdx", "Xm4Page.qml": "xm4Live",
    "SystemAudioPage.qml": "audioIdx", "YetiPage.qml": "yetiIdx",
}


class TileTint(unittest.TestCase):
    def check(self):
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "modetone_check.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_wave_moves_only_on_the_default_sink_that_plays(self):
        o = self.check()
        self.assertEqual(o["sink"], ["AA_BB_CC_11_22_33", ""])
        self.assertEqual(o["wave"], [True, False, False, False, False])
        s = read("DeviceFx.qml")
        self.assertRegex(s, r"running: drawing && \(k !== \"audio\" \|\| audioLive\)")   # no timer for a static headphone
        self.assertIn("fx.audioLive ? 1 : 0.4", s)                                      # static bars are dimmed
        self.assertIn("sink: d.sink", read("BentoTile.qml"))
        self.assertIn("sink: d.sink", read("BentoBig.qml"))
        self.assertIn("sink: MT.sinkKey(fr.e)", read("DeviceFrame.qml"))               # the pages too

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_only_audio_devices_get_the_wave(self):
        d = self.check()["deco"]
        self.assertEqual((d["mic"], d["hp"], d["atm"]), ("level", "audio", "audio"))
        self.assertEqual((d["master"], d["keys"]), ("ratchet", "breathe"))
        self.assertIsNone(d["other"])
        self.assertEqual(set(d["q3"]), {"Off", "Solid"})     # every Keychron effect: glow or nothing, never a wave
        self.assertEqual(d["q3"][0], "Off")
        self.assertEqual(d["q3none"], "Solid")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_ath_tone_is_the_preset_and_probe_equals_page(self):
        o = self.check()
        a = o["ath"]
        self.assertEqual((a["on"], a["voice"], a["want"]), (2, 4, 1))        # music, voice clarity, a pick in flight
        self.assertEqual(a["on"], a["page"])                                # tile (probe) = page, same state
        self.assertEqual((a["off"], a["notdef"], a["other"], a["nosink"]), (-1, -1, -1, -1))   # Output off: base tone
        self.assertEqual(o["names"], ["ATH-M50xBT2", "Other", "WH-1000XM4"])
        th, pg, pr = read("Th.qml"), read("Atm50Page.qml"), read("ModeProbe.qml")
        self.assertIn("athBase", th)
        self.assertRegex(th, r"ATH-M50x.*athBase")                          # off = its own tone, not neutral
        self.assertIn("MT.athIdx(chain, sinkName, presetWant)", pg)
        self.assertIn("Th.athMode(modeIdx) : Th.athBase", pg)
        self.assertIn('k === "atm"', pr)
        self.assertIn("MT.cleanName(h.name, d.table)", read("Devices.qml"))
        self.assertEqual(json.load(open(os.path.join(ROOT, "helpers", "devices.json")))["ath"]["name"], "ATH-M50xBT2")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_sound_here_marker_follows_the_chosen_output(self):
        o = self.check()["out"]
        self.assertEqual((o["xm4"], o["atm"], o["chainoff"]), ("xm4", "atm", "xm4"))   # behind the Rigset chain it is the chain's target
        self.assertEqual((o["yeti"], o["mon"]), ("yeti", "monitor"))
        self.assertEqual((o["pc"], o["nodev"], o["none"]), ("sysaudio", "sysaudio", ""))   # no tile: the System audio button
        self.assertIn('Th.t("Sound here")', read("BentoTile.qml"))
        self.assertIn("outHere ? 1.0", read("BentoTile.qml"))
        self.assertIn("interval: 1000", read("FxState.qml"))                              # live within 1 s
        self.assertIn("sys.here", read("DevRail.qml"))

    def test_oled_monitor_gets_pixels_that_follow_brightness(self):
        o = self.check()["deco"]["oled"]
        self.assertEqual([x["kind"] for x in o], ["pixels"] * 4)
        self.assertEqual([x["level"] for x in o], [0.7, 0.2, 0.5, -1])   # the page's live value wins over the scan-time read
        self.assertIn("pixels", read("DeviceFx.qml"))
        self.assertIn('fxKind: "pixels"', read("MonitorPage.qml"))
        self.assertRegex(read("DeviceFx.qml"), r"Canvas")                 # one Canvas, no per-dot items

    def test_decoration_is_chosen_in_one_place(self):
        a = read("AllHome.qml")
        self.assertIn("MT.decoration(", a)
        self.assertNotIn('kind: "audio"', a)
        self.assertNotIn('kind: "level"', a)
        for n in ("BentoTile.qml", "BentoBig.qml"):
            self.assertNotRegex(read(n), r'kind: "(audio|level)"', n)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_fake_states_give_one_mode_index(self):
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "modetone_check.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual(o["kinds"], ["q3", "yeti", "xm4", "atm", "sys", "mxm", "mxk", "basic"])
        self.assertEqual(o["host"], [2, -1, -1])
        self.assertEqual(o["xm4"], [0, 0, 1, 2, -1])
        self.assertEqual(o["audio"], [2, -1, -1, 1])
        self.assertEqual(o["yeti"], [1, -1, -1])

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_probe_and_page_give_the_same_colour_per_device(self):
        o = self.check()
        for k, (probe, page) in o["same"].items():
            self.assertEqual(probe, page, k)
            self.assertGreaterEqual(probe, 0, k)
        # XM4: the cached status the page paints first never changes the tile's colour
        self.assertEqual(o["xm4stale"], [-1, 2, 0, 1, -1])
        self.assertNotIn("xm4Idx(", read("Xm4Page.qml").split("readonly property color tone")[0].split("modeIdx:")[1])

    def test_page_tone_and_tile_tone_use_the_same_index(self):
        for n, fn in PAGES.items():
            s = read(n)
            if n == "SystemAudioPage.qml":   # own accent: a PRO X profile colour never drives it (the tile returns Th.sysBase too)
                self.assertRegex(s, r"readonly property color tone: Th\.sysBase", n)
                self.assertIn('e && e.id === "sysaudio") return sysBase', read("Th.qml"))
            elif n == "YetiPage.qml":   # Custom (no mode index) keeps the page accent; the tile returns Th.acc(0) too
                self.assertRegex(s, r"readonly property color tone: modeIdx >= 0 \? Th\.modeTone\(modeIdx\) : Th\.acc\(0\)", n)
                self.assertIn('/Yeti/i.test((e && e.name) || "")) return s && s.mode !== undefined && s.mode >= 0 ? modeTone(s.mode) : acc(0)', read("Th.qml"))
            else:
                self.assertRegex(s, r"readonly property color tone: Th\.modeTone\(modeIdx\)", n)
            self.assertRegex(s, r"readonly property int modeIdx: .*MT\." + fn + r"\(", n)
            self.assertRegex(s, r"modeIdx: pg\.modeIdx", n + " must publish its index to the tiles")

    def test_frame_publishes_the_index_not_a_colour(self):
        s = read("DeviceFrame.qml")
        self.assertIn("mode: modeIdx", s)
        self.assertNotIn("tone: String(tone)", s)

    def test_tile_reads_index_through_th(self):
        s = read("Th.qml")
        self.assertIn("function modeTone(i)", s)
        body = s[s.index("function deviceTone"):]
        body = body[:body.index("\n  }\n")]
        self.assertIn("modeTone(", body)
        self.assertNotIn("tuned(", body)      # no per-kind hue offset fallback
        self.assertNotIn("0.45", body)

    def test_probe_reads_state_at_startup(self):
        s = read("ModeProbe.qml")
        self.assertIn("MT.probeIdx(", s)
        for bad in ("MT.hostIdx(", "MT.xm4Idx(", "MT.audioIdx("):
            self.assertNotIn(bad, s)      # the probe maps state to a mode in js/modetone.js only
        self.assertRegex(read("AllHome.qml"), r"ModeProbe\s*\{")

    def test_unknown_mode_is_neutral_and_fades(self):
        self.assertRegex(read("Th.qml"), r"readonly property color neutral: ")
        t = read("BentoTile.qml")
        self.assertRegex(t, r"Behavior on tone \{[^}]*ColorAnimation")
        self.assertNotRegex(t, r"inf\.tone \|\| Th\.c\b")

    def test_no_hard_coded_colour_on_tiles(self):
        for n in ("BentoTile.qml", "BentoBig.qml", "ModeProbe.qml"):
            s = read(n)
            self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", s), n + " has a hex colour")
            self.assertIsNone(re.search(r"Qt\.rgba\(|Qt\.hsla\(|\"(red|orange|brown|blue|green)\"", s), n + " builds a colour")
        a = read("AllHome.qml")
        a = a[a.index("function toneOf"):]
        a = a[:a.index("function hz")]
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b|Qt\.rgba|Qt\.hsla", a))


if __name__ == "__main__":
    unittest.main()
