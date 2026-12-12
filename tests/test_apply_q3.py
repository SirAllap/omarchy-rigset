"""Keychron Q3 page and its Macros tab: a click shows the applying state in the same JS turn (same frame) and the new value at once
(a key, a lighting field, the keymap after Restore, a macro slot after Save); the answer says saved; a failed write puts the old value
back at the answer and says Not saved. The theme colour goes down the same warm lane as the page's own writes.

Loads the real pages in quickshell (offscreen) with a FAKE q3-ctl (no HID, no real keyboard): every call sleeps 300 ms.
Run it against the old code with  APPLY_ROOT=<git archive HEAD dir>  to see it fail (no ApplyState, value only after the answer).
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_common as C

ROOT = os.environ.get("APPLY_ROOT") or C.ROOT
S = C.step
FAKE_MS = 300
PICK = "o.lyr = 0; o.selR = 1; o.selC = 2; "
CELL = "o.keymap ? o.keymap[0][1][2] : -1"
CELL2 = "o.keymap ? o.keymap[0][2][3] : -1"

PAGE = [
    S("key", "key:0,1,2", PICK + "o.assign(30)", CELL),
    S("reset", "key:0,1,2", "o.resetKey()", CELL),
    S("brightness", "brightness", "o.setLight('brightness', [100], 'brightness')", "o.light.brightness"),
    S("speed", "speed", "o.setLight('speed', [40], 'speed')", "o.light.speed"),
    S("effect", "eff", "o.setLight('effect', [3], 'eff')", "o.light.effect"),
    S("plus", "plus", "o.stepEffect(1, 'plus')", "o.light.effect"),
    S("swatch", "swatch", "o.setLight('color', [85, 255], 'swatch')", "o.light.hue"),
    S("hue", "hue", "o.setLight('color', [128, 200], 'hue')", "o.light.hue"),
    S("sat", "sat", "o.setLight('color', [128, 90], 'sat')", "o.light.sat"),
    S("save", "save", "o.saveLight()", "1"),
    S("key2", "key:0,2,3", "o.selR = 2; o.selC = 3; o.assign(31)", CELL2),
    S("restore", "restore", "o.restoreAll()", CELL2),
    S("bright_fast", "brightness", "o.setLight('brightness', [10], 'brightness'); o.setLight('brightness', [20], 'brightness')", "o.light.brightness", dur=2600),
]
THEME = [S("follow", "follow", "o.setFollow(true)", "o.light.hue", dur=2600), S("themesat", "sat", "o.setThemeSat(90)", "o.light.sat", dur=2600)]
FAILING = [S("key", "key:0,1,2", PICK + "o.assign(30)", CELL), S("brightness", "brightness", "o.setLight('brightness', [100], 'brightness')", "o.light.brightness"),
           S("save", "save", "o.saveLight()", "1")]
MACROS = [
    S("draft", "draft", "o.addAction({ t: 'text', v: 'hi' })", "o.dirty", dur=100),
    S("msave", "save", "o.save()", "o.macros[0] ? o.macros[0].actions : null"),
    S("revert", "revert", "o.revertBackup(); o.revertBackup()", "1"),
]
FAILING_MACROS = [S("draft", "draft", "o.addAction({ t: 'text', v: 'hi' })", "o.dirty", dur=100),
                  S("msave", "save", "o.save()", "o.macros[0] ? o.macros[0].actions : null")]
PROPS = "({ e: { id: 'q3', vid: '3434', pid: '0130' } })"


def go(page, steps, ready, fail="", props=PROPS):
    lines, wl, out = C.run(ROOT, page, steps, ready, props=props, helpers=("q3-ctl",), fake_ms=FAKE_MS, fail=fail)
    return C.parse(lines), wl, out


def rows(root):
    """Numbers for the docs (see apply_common.summary): [(device, step, change, applying, saved)]."""
    global ROOT
    old, ROOT = ROOT, root
    try:
        a = C.summary(*go("Q3Page", PAGE, "o.loaded")[:2])
        b = C.summary(*go("Q3Macros", MACROS, "o.loaded", props="({})")[:2])
    finally:
        ROOT = old
    return [("Q3", ) + x for x in a] + [("Q3 Macros", ) + x for x in b if x[0] != "draft"]


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.wl, cls.raw = go("Q3Page", PAGE, "o.loaded")
        cls.f, cls.fwl, cls.fraw = go("Q3Page", FAILING, "o.loaded", fail="key,light,light-save")

    def test_ran(self):
        self.assertEqual(len(self.r), len(PAGE), self.raw[-1500:])

    def test_applying_in_the_click_turn(self):
        for k, v in self.r.items():
            self.assertEqual(v["applying0"], "applying", "%s: the control is not in the applying state at the click (no ApplyState?)" % k)

    def test_value_changes_in_the_click_turn(self):
        for k, v in self.r.items():
            if k != "save":
                self.assertEqual(v["changedAt"], 0, "%s: the value waited for the keyboard (%s ms)" % (k, v["changedAt"]))

    def test_saved_at_the_answer_without_a_second_read(self):
        for k, v in self.r.items():
            if k != "bright_fast":
                self.assertGreaterEqual(v["saved"], FAKE_MS - 20, "%s: %s" % (k, v))
                self.assertLess(v["saved"], FAKE_MS + 200, "%s: %s" % (k, v))

    def test_no_flicker_after_a_good_write(self):
        for k, v in self.r.items():
            if k != "save":
                self.assertEqual(len(v["evs"]), 1, "%s moved again after the click: %s" % (k, v["evs"]))

    def test_two_quick_writes_end_on_the_second_and_save_once(self):
        v = self.r["bright_fast"]
        self.assertEqual(v["final"], "20", v)
        self.assertGreaterEqual(v["saved"], 2 * FAKE_MS - 40, v)

    def test_restore_puts_the_keymap_back_at_the_click(self):
        self.assertEqual(self.r["restore"]["final"], self.r["restore"]["evs"][0][1])
        self.assertNotEqual(self.r["restore"]["evs"][0][1], self.r["key2"]["evs"][0][1])

    def test_failed_write_reverts_at_the_answer_and_says_so(self):
        for k, orig in (("key", "26"), ("brightness", "200")):
            v = self.f[k]
            self.assertEqual(v["evs"][0], (0, "30" if k == "key" else "100"), v)
            self.assertEqual(v["final"], orig, "%s did not go back: %s" % (k, v))
            self.assertLess(v["evs"][-1][0], FAKE_MS + 120, v)
            self.assertEqual((v["state"], v["msg"]), ("failed", "write failed"), v)
        self.assertEqual((self.f["save"]["state"], self.f["save"]["msg"]), ("failed", "write failed"), self.f["save"])


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Theme(unittest.TestCase):
    def test_follow_and_saturation_show_applying_and_saved_on_the_shared_lane(self):
        r, wl, raw = go("Q3Page", THEME, "o.loaded")
        for k in ("follow", "themesat"):
            v = r[k]
            self.assertEqual(v["applying0"], "applying", "%s: %s" % (k, raw[-800:]))
            self.assertGreaterEqual(v["saved"], FAKE_MS - 20, v)
            self.assertLess(v["saved"], FAKE_MS + 200, v)
        self.assertEqual(len([w for w in wl if "light color" in w[1]]), 2, wl)


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Macros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.wl, cls.raw = go("Q3Macros", MACROS, "o.loaded", props="({})")
        cls.f, cls.fwl, cls.fraw = go("Q3Macros", FAILING_MACROS, "o.loaded", fail="macros-set", props="({})")

    def test_save_shows_applying_and_the_slot_at_the_click(self):
        v = self.r["msave"]
        self.assertEqual(v["applying0"], "applying", self.raw[-800:])
        self.assertEqual(v["changedAt"], 0, v)
        self.assertEqual(v["final"], '[{"t":"text","v":"hi"}]', v)
        self.assertGreaterEqual(v["saved"], FAKE_MS - 20, v)
        self.assertLess(v["saved"], FAKE_MS + 200, v)

    def test_revert_shows_applying(self):
        self.assertEqual(self.r["revert"]["applying0"], "applying")

    def test_failed_save_puts_the_slot_back_and_keeps_the_draft(self):
        v = self.f["msave"]
        self.assertEqual(v["evs"][0], (0, '[{"t":"text","v":"hi"}]'), v)
        self.assertEqual(v["final"], "[]", v)
        self.assertLess(v["evs"][-1][0], FAKE_MS + 120, v)
        self.assertEqual((v["state"], v["msg"]), ("failed", "write failed"), v)


if __name__ == "__main__":
    unittest.main()
