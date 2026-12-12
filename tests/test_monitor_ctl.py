import os
import shutil
import tempfile
import unittest

from helpers_load import load

mc = load("monitor-ctl")

DETECT = """Display 1
   I2C bus:          /dev/i2c-8
   DRM connector:    card1-DP-3
   drm_connector_id: 540
   Monitor:          MSI:MPG321UX OLED:
"""

DETECT_VERBOSE = """Display 1
   I2C bus:  /dev/i2c-8
   DRM_connector:           card1-DP-3
   EDID synopsis:
      Mfg id:               ACM - Acme
      Model:                MPG321UX OLED
"""


class DetectShapes(unittest.TestCase):
    def test_both_shapes(self):
        for t in (DETECT, DETECT_VERBOSE):
            d = mc.parse_detect(t)
            self.assertEqual((d[0]["bus"], d[0]["model"], d[0]["connector"]), (8, "MPG321UX OLED", "card1-DP-3"))


WRITE_TO_READ = {4: 6, 5: 5, 6: 10, 7: 1, 8: 4, 10: 11, 11: 7}   # measured on the real monitor


class Fake:
    """A fake ddcutil: a dict of VCP code -> [current, max]. Records every call."""

    def __init__(self, vcp=None, refuse=(), usb=False):
        self.vcp = vcp if vcp is not None else {0x10: [100, 100], 0x12: [70, 100], 0x14: [5, None], 0xDC: [2, None], 0x60: [0x0F, None]}
        self.refuse, self.calls, self.writes = set(refuse), [], []
        self.spent = 0.0                 # seconds the real ddcutil would take, from live measurements

    COST = {"detect": 5.5, "getvcp": 2.4, "setvcp": 0.6}

    def __call__(self, args, timeout=15):
        self.calls.append(list(args))
        self.spent += self.COST["detect" if args[0] == "detect" else "getvcp" if "getvcp" in args else "setvcp"]
        if args[0] == "detect":
            return 0, DETECT
        if "getvcp" in args:
            lines = []
            for a in args[args.index("getvcp") + 1:]:
                code = int(a, 16)
                if code not in self.vcp:
                    lines.append("Unsupported feature code")
                    continue
                cur, mx = self.vcp[code]
                lines.append(("VCP %02X C %d %d" % (code, cur, mx)) if mx else ("VCP %02X SNC x%02x" % (code, cur)))
            return 0, "\n".join(lines) + "\n"
        if "setvcp" in args:
            i = args.index("setvcp")
            code, val = int(args[i + 1], 16), int(args[i + 2])
            self.writes.append((code, val))
            if code not in self.vcp:
                return 1, "Unsupported feature code"
            if code == 0x14 and val in WRITE_TO_READ:
                self.vcp[code][0] = WRITE_TO_READ[val]      # the real monitor: write codes differ from read codes
            elif code not in self.refuse and code != 0xDC:  # display mode never takes over the display cable
                self.vcp[code][0] = val
            return 0, ""
        return 1, "?"


class Base(unittest.TestCase):
    def setUp(self):
        self.f = Fake()
        mc.RUN = self.f
        self.slept = []
        mc.SLEEP = self.slept.append
        mc.usb_upstream = lambda: False
        mc.stamp = lambda: None
        mc.LAST_WRITE = "/nonexistent/none"
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        mc.CACHE = os.path.join(self.tmp, "cache.json")
        mc.NEG_CACHE = os.path.join(self.tmp, "none.json")
        mc.POS_CACHE = os.path.join(self.tmp, "found.json")
        mc.have_ddcutil = lambda: True
        mc.hw_signature = lambda: ["card1-DP-3=connected", "i2c-8"]


EXTRA = {0x62: [70, 100], 0x8D: [2, None], 0x16: [50, 100], 0x18: [50, 100], 0x1A: [50, 100], 0x6C: [50, 100], 0x6E: [50, 100], 0x70: [50, 100],
         0xAE: [23970, 65535], 0xC0: [1559, 65535], 0xC9: [0, 0], 0xC8: [0x12, None], 0xB2: [1, None], 0xDF: [0x0201, 0]}


class Extras(Base):
    def setUp(self):
        super().setUp()
        self.f.vcp.update({k: list(v) for k, v in EXTRA.items()})

    def test_read_sound_colour_and_info(self):
        r = mc.dispatch(["read"])
        for n in ("volume", "mute", "gain_r", "gain_g", "gain_b", "black_r", "black_g", "black_b"):
            self.assertIn(n, r["writable"])
        self.assertEqual((r["volume"], r["mute"], r["gain_r"]), (70, 2, 50))
        self.assertEqual(r["info"], {"refresh": "239.7 Hz", "usage": "1559 h", "firmware": "0.0", "controller": "Novatek",
                                      "panel": "RGB vertical stripe", "vcp_version": "2.1"})
        self.assertEqual(self.f.writes, [])

    def test_info_only_what_answers(self):
        r = mc.dispatch(["read"])
        del self.f.vcp[0xC0]
        self.assertNotIn("usage", mc.dispatch(["read"])["info"])
        self.assertIn("usage", r["info"])

    def test_volume_and_mute(self):
        r = mc.dispatch(["set", "volume", "30"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.f.writes, [(0x62, 30)])
        r = mc.dispatch(["set", "mute", "1"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.f.writes[-1], (0x8D, 1))
        self.assertFalse(mc.dispatch(["set", "mute", "7"])["ok"])
        self.assertFalse(mc.dispatch(["set", "volume", "101"])["ok"])

    def test_reset50_writes_only_the_six_colour_codes(self):
        for c in (0x16, 0x18, 0x1A, 0x6C, 0x6E, 0x70):
            self.f.vcp[c][0] = 80
        r = mc.dispatch(["set", "reset50", "50"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(sorted(self.f.writes), [(c, 50) for c in (0x16, 0x18, 0x1A, 0x6C, 0x6E, 0x70)])
        self.assertTrue(all(r[n] == 50 for n in mc.RESET50))
        for c in mc.NEVER:
            self.assertNotIn(c, [w[0] for w in self.f.writes])

    def test_reset50_is_six_writes_and_one_readback(self):
        mc.dispatch(["read"])
        self.f.calls.clear()
        r = mc.dispatch(["set", "reset50", "50"])
        self.assertTrue(r["ok"], r)
        kinds = [("get" if "getvcp" in c else "set") for c in self.f.calls]
        self.assertEqual(kinds, ["set"] * 6 + ["get"])

    def test_reset50_fails_on_a_failed_readback(self):
        for c in (0x16, 0x18, 0x1A, 0x6C, 0x6E, 0x70):
            self.f.vcp[c][0] = 80
        self.f.refuse = {0x18}
        r = mc.dispatch(["set", "reset50", "50"])
        self.assertFalse(r["ok"])
        self.assertIn("gain_g", r["error"])

    def test_factory_reset_codes_are_never_writable(self):
        for c in (0x04, 0x05, 0x06, 0x08, 0x60, 0xD6):
            with self.assertRaises(ValueError):
                mc.write(8, c, 1)
        self.assertEqual(self.f.writes, [])


class Parse(unittest.TestCase):
    def test_vcp(self):
        self.assertEqual(mc.parse_vcp("VCP 10 C 100 100\n"), {"cur": 100, "max": 100})
        self.assertEqual(mc.parse_vcp("VCP 14 SNC x05"), {"cur": 5, "max": None})
        self.assertIsNone(mc.parse_vcp("VCP 10 ERR"))

    def test_detect(self):
        self.assertEqual(mc.parse_detect(DETECT)[0]["bus"], 8)


class Read(Base):
    def test_read_names(self):
        r = mc.dispatch(["read"])
        self.assertTrue(r["ok"])
        self.assertEqual((r["brightness"], r["contrast"], r["preset_name"], r["mode_name"], r["input_name"]), (100, 70, "Normal", "Mixed", "DisplayPort 1"))
        self.assertEqual(r["supported"], ["brightness", "contrast", "preset", "mode"])
        self.assertFalse(r["usb"])
        self.assertEqual(self.f.writes, [])

    def test_real_monitor_values(self):
        # what `ddcutil --bus 8 getvcp 14 DC` says on the real monitor: 0x14 = 6 "Warm", 0xDC = 2 "Mixed"
        self.f.vcp[0x14] = [6, None]
        r = mc.dispatch(["read"])
        self.assertEqual((r["preset_name"], r["mode_name"]), ("Warm", "Mixed"))

    def test_value_tables_are_the_capabilities_list(self):
        self.assertEqual(mc.PRESETS, {4: "Cool", 5: "Normal", 6: "Warm", 7: "Customization"})   # the 4 OSD options, nothing else
        self.assertEqual(mc.PRESET_WRITE, {4: 8, 5: 5, 6: 4, 7: 11})
        self.assertEqual(sorted(mc.MODES), [0, 1, 2, 3, 4])

    def test_other_read_values_are_other_osd_never_a_temperature(self):
        for v in (1, 10, 11):
            self.f.vcp[0x14] = [v, None]
            r = mc.dispatch(["read"])
            self.assertEqual(r["preset_name"], "Other (OSD)", (v, r))
            self.assertFalse(mc.dispatch(["set", "preset", str(v)])["ok"])   # read only: never written
        self.assertEqual(self.f.writes, [])

    def test_open_reads_never_writes(self):
        for args in (["detect"], ["read"], ["read", "--bus", "8"]):
            mc.dispatch(args)
        self.assertEqual(self.f.writes, [])
        self.assertFalse([c for c in self.f.calls if "setvcp" in c])

    def test_unanswered_code_is_not_offered(self):
        del self.f.vcp[0xDC]
        r = mc.dispatch(["read"])
        self.assertNotIn("mode", r["supported"])
        self.assertNotIn("mode", r)

    def test_no_monitor(self):
        mc.RUN = lambda a, timeout=15: (0, "")
        r = mc.dispatch(["read"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], "no_device")

    def test_detect(self):
        r = mc.dispatch(["detect"])
        self.assertEqual((r["found"], r["bus"]), (True, 8))


class DetectProbe(Base):
    """`ddcutil detect` is slow: never when ddcutil is absent, remembered when nothing is found, not repeated when found."""

    def detects(self):
        return [c for c in self.f.calls if c[0] == "detect"]

    def test_no_ddcutil_runs_nothing(self):
        mc.have_ddcutil = lambda: False
        r = mc.dispatch(["detect"])
        self.assertEqual((r["ok"], r["found"]), (True, False))
        self.assertEqual(self.f.calls, [])

    def test_negative_result_is_cached(self):
        mc.RUN = self.f = Fake()
        none = lambda a, timeout=15: (self.f.calls.append(list(a)) or (0, ""))
        mc.RUN = none
        for _ in range(3):
            self.assertFalse(mc.dispatch(["detect"])["found"])
        self.assertEqual(len(self.detects()), 1)

    def test_negative_result_expires_and_follows_hotplug(self):
        none = lambda a, timeout=15: (self.f.calls.append(list(a)) or (0, ""))
        mc.RUN = none
        mc.dispatch(["detect"])
        mc.hw_signature = lambda: ["card1-DP-3=connected", "card1-DP-4=connected", "i2c-8"]   # a display was plugged
        mc.dispatch(["detect"])
        self.assertEqual(len(self.detects()), 2)
        mc.NEG_TTL = 0                                                                         # ten minutes later
        try:
            mc.dispatch(["detect"])
        finally:
            mc.NEG_TTL = 600
        self.assertEqual(len(self.detects()), 3)

    def test_found_monitor_is_not_detected_twice(self):
        self.assertTrue(mc.dispatch(["detect"])["found"])
        self.assertTrue(mc.dispatch(["detect"])["found"])
        self.assertEqual(len(self.detects()), 1)


class Batch(Extras):
    def test_read_is_one_getvcp_call(self):
        mc.dispatch(["read", "--bus", "8"])
        gets = [c for c in self.f.calls if "getvcp" in c]
        self.assertEqual(len(gets), 1, gets)
        self.assertEqual(self.f.writes, [])

    def test_device_info_complete(self):
        r = mc.dispatch(["read"])
        for k, v in (("refresh", "239.7 Hz"), ("usage", "1559 h"), ("firmware", "0.0"), ("controller", "Novatek"), ("vcp_version", "2.1")):
            self.assertEqual(r["info"][k], v)

    def test_cache_written_then_served_without_ddcutil(self):
        self.assertFalse(mc.dispatch(["read", "--cached"])["ok"])
        r = mc.dispatch(["read"])
        n = len(self.f.calls)
        c = mc.dispatch(["read", "--cached"])
        self.assertEqual(len(self.f.calls), n)
        self.assertTrue(c["ok"] and c["cached"])
        self.assertEqual((c["brightness"], c["info"], c["bus"]), (r["brightness"], r["info"], r["bus"]))

    def test_cached_bus_skips_detect(self):
        mc.dispatch(["read"])
        self.f.calls.clear()
        mc.dispatch(["read"])
        self.assertFalse([c for c in self.f.calls if c[0] == "detect"])

    def test_stale_cached_bus_falls_back_to_detect(self):
        mc.dispatch(["read"])
        c = mc.load_cache()
        c["bus"] = 99
        mc.save_cache(c)
        fake = self.f
        mc.RUN = lambda a, timeout=15: (0, "") if "99" in a else fake(a, timeout)
        r = mc.dispatch(["read"])
        self.assertEqual(r["bus"], 8)


class MuteToggle(Extras):
    def test_mute_both_ways_with_readback(self):
        self.assertEqual(mc.dispatch(["read"])["mute"], 2)
        r = mc.dispatch(["set", "mute", "1"])
        self.assertTrue(r["ok"] and r["mute"] == 1, r)
        r = mc.dispatch(["set", "mute", "2"])
        self.assertTrue(r["ok"] and r["mute"] == 2, r)
        self.assertEqual([w for w in self.f.writes if w[0] == 0x8D], [(0x8D, 1), (0x8D, 2)])

    def test_slow_mute_flip_is_waited_for(self):
        fake, n = self.f, {"8D": 0}
        def slow(args, timeout=15):          # the first read-back still shows the old value
            rc, t = fake(args, timeout)
            if "getvcp" in args and args[-1] == "8D":
                n["8D"] += 1
                if n["8D"] == 2:
                    return 0, "VCP 8D SNC x02\n"
            return rc, t
        mc.RUN = slow
        r = mc.dispatch(["set", "mute", "1"])
        self.assertTrue(r["ok"] and r["mute"] == 1, r)


class Set(Base):
    def test_brightness_writes_then_reads_back_only_that_code(self):
        mc.dispatch(["read"])
        self.f.calls.clear()
        r = mc.dispatch(["set", "brightness", "40"])
        self.assertTrue(r["ok"])
        self.assertEqual(r["brightness"], 40)
        self.assertEqual(self.f.writes, [(0x10, 40)])
        self.assertEqual(self.f.calls[1][-2:], ["getvcp", "10"])

    def test_set_preset_is_two_ddcutil_calls_and_about_3_seconds(self):
        mc.dispatch(["read"])                         # the page's own read: bus now cached
        self.f.calls.clear()
        self.f.spent = 0
        r = mc.dispatch(["set", "preset", "5"])       # Normal
        self.assertTrue(r["ok"], r)
        kinds = [("detect" if c[0] == "detect" else "get" if "getvcp" in c else "set") for c in self.f.calls]
        self.assertEqual(kinds, ["set", "get"])      # no detect, no pre-read, no full re-read
        self.assertLess(self.f.spent, 3.5)            # was 5.5 + 2.4 + 0.6 + 2.4 + 8.8 = 19.7 s
        self.assertEqual((r["preset"], r["preset_name"]), (5, "Normal"))

    def test_first_set_ever_pays_one_detect(self):
        r = mc.dispatch(["set", "preset", "5"])
        self.assertTrue(r["ok"], r)
        kinds = [("detect" if c[0] == "detect" else "get" if "getvcp" in c else "set") for c in self.f.calls]
        self.assertEqual(kinds, ["detect", "set", "get"])

    def test_set_never_passes_noverify_and_slows_ddc_less(self):
        seen = []
        real = common_run = mc.common.run
        mc.common.run = lambda cmd, timeout=10, **k: (seen.append(cmd), (0, "VCP 10 C 40 100\n"))[1]
        try:
            mc.ddc(["--bus", "8", "setvcp", "10", "40"])
        finally:
            mc.common.run = real
        self.assertNotIn("--noverify", seen[0])
        self.assertEqual(seen[0][seen[0].index("--sleep-multiplier") + 1], "0.3")

    def test_set_does_not_read_before_writing(self):
        mc.dispatch(["read", "--bus", "8"])
        self.f.calls.clear()
        mc.dispatch(["set", "brightness", "100", "--bus", "8"])
        self.assertIn("setvcp", self.f.calls[0])

    def test_readback_mismatch_fails(self):
        self.f.refuse = {0x10}
        r = mc.dispatch(["set", "brightness", "40"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], "readback_mismatch")

    def test_out_of_range(self):
        self.assertFalse(mc.dispatch(["set", "brightness", "101"])["ok"])
        self.assertFalse(mc.dispatch(["set", "preset", "8"])["ok"])   # not an OSD option
        self.assertEqual(self.f.writes, [])

    def test_unsupported_code_is_refused(self):
        del self.f.vcp[0x12]
        mc.dispatch(["read"])
        r = mc.dispatch(["set", "contrast", "50"])
        self.assertEqual(r["code"], "unsupported")
        self.assertEqual(self.f.writes, [])

    def test_preset_and_mode(self):
        r = mc.dispatch(["set", "preset", "4"])      # read value 4 "Cool" is written as code 8
        self.assertTrue(r["ok"])
        self.assertEqual((r["preset"], r["preset_name"]), (4, "Cool"))
        self.assertEqual(self.f.writes, [(0x14, 8)])

    def test_display_mode_is_read_only(self):
        r = mc.dispatch(["set", "mode", "3"])
        self.assertFalse(r["ok"])
        self.assertEqual(self.f.writes, [])
        self.assertNotIn("mode", mc.dispatch(["read"])["writable"])
        with self.assertRaises(ValueError):
            mc.write(8, 0xDC, 3)


class Never(Base):
    def test_forbidden_names_are_refused(self):
        for name in ("input", "power", "reset", "factory", "0x60", "0xD6"):
            r = mc.dispatch(["set", name, "1"])
            self.assertFalse(r["ok"], name)
        self.assertEqual(self.f.writes, [])

    def test_write_guard_blocks_forbidden_codes(self):
        for code in (0x04, 0x05, 0x06, 0x08, 0x60, 0xD6):
            with self.assertRaises(ValueError):
                mc.write(8, code, 1)
        self.assertEqual(self.f.writes, [])

    def test_no_setting_maps_to_a_forbidden_code(self):
        self.assertFalse({s["vcp"] for s in mc.SETTINGS.values()} & mc.NEVER)


class Rate(Base):
    def test_writes_wait_150ms(self):
        import time
        mc.LAST_WRITE = "/dev/shm/monitor-ctl-test-%d" % id(self)
        try:
            with open(mc.LAST_WRITE, "w") as fh:
                fh.write(repr(time.time()))
            mc.throttle()
            self.assertEqual(len(self.slept), 1)
            self.assertTrue(0 < self.slept[0] <= 0.15)
            self.slept.clear()
            with open(mc.LAST_WRITE, "w") as fh:
                fh.write(repr(time.time() - 1))
            mc.throttle()
            self.assertEqual(self.slept, [])
        finally:
            import os
            os.unlink(mc.LAST_WRITE)


if __name__ == "__main__":
    unittest.main()
