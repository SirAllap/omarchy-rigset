"""MX Master 3 and MX Keys Mini pages: a click shows its applying state in the same JS turn (same frame), the value is the new one
at once, the answer says saved, a failed write puts the value back at the answer (not after a re-read) and says Not saved.

Loads the real pages in quickshell (offscreen) with FAKE logi-ctl tools (no HID, no real device): every call sleeps 300 ms.
Run it against the old code with  APPLY_ROOT=<git archive HEAD dir>  to see it fail (no ApplyState).
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_common as C

ROOT = os.environ.get("APPLY_ROOT") or C.ROOT
S = C.step
FAKE_MS = 300

MASTER = [
    S("dpi", "dpi", "o.setDpi(1600)", "o.dpi ? o.dpi.cur : -1"),
    S("preset", "dpi", "o.setDpi(400, 400)", "o.dpi ? o.dpi.cur : -1"),
    S("mode", "mode", "o.setMode(true)", "o.ss ? o.ss.mode : ''"),
    S("thr", "thr", "o.setThreshold(30)", "o.ss ? o.ss.threshold : -1"),
    S("hires", "hires", "o.setBool('hires', true, 'Smooth')", "o.wh ? o.wh.hires : null"),
    S("invert", "wheel-invert", "o.setBool('wheel-invert', true, 'Invert')", "o.wh ? o.wh.invert : null"),
    S("thumb", "thumb-invert", "o.setBool('thumb-invert', true, 'Thumb')", "o.th ? o.th.invert : null"),
    S("restore", "restore", "o.logi.restore('restore')", "1"),
    S("dpi_fast", "dpi", "o.setDpi(1000); o.setDpi(2000)", "o.dpi ? o.dpi.cur : -1", dur=2600),
]
KEYS = [
    S("level", "level", "o.setLevel(5)", "o.bl ? o.bl.level : -1"),
    S("stay", "stay", "o.setStay(30)", "o.bl ? o.bl.dho : -1"),
    S("mode", "mode", "o.setMode('auto')", "o.bl ? o.bl.mode : ''"),
    S("fn", "fn", "o.setFn(true)", "o.fn ? o.fn.on : null"),
    S("restore", "restore", "o.logi.restore('restore')", "1"),
]
FAILING_MASTER = [S("dpi", "dpi", "o.setDpi(1600)", "o.dpi ? o.dpi.cur : -1"), S("hires", "hires", "o.setBool('hires', true, 'Smooth')", "o.wh ? o.wh.hires : null")]
FAILING_KEYS = [S("level", "level", "o.setLevel(5)", "o.bl ? o.bl.level : -1"), S("fn", "fn", "o.setFn(true)", "o.fn ? o.fn.on : null")]


def go(page, steps, ready, fail=""):
    lines, wl, out = C.run(ROOT, page, steps, ready, props="({ e: { id: 'x', name: 'x' } })", helpers=("logi-ctl",), fake_ms=FAKE_MS, fail=fail)
    return C.parse(lines), wl, out


def rows(root, page, steps, ready):
    """Numbers for the docs (see apply_common.summary)."""
    global ROOT
    old, ROOT = ROOT, root
    try:
        r, wl, out = go(page, steps, ready)
    finally:
        ROOT = old
    return C.summary(r, wl)


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Master(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.wl, cls.raw = go("MxMasterPage", MASTER, "o.dpi !== null")
        cls.f, cls.fwl, cls.fraw = go("MxMasterPage", FAILING_MASTER, "o.dpi !== null", fail="dpi,hires")

    def test_ran(self):
        self.assertEqual(len(self.r), len(MASTER), self.raw[-1500:])

    def test_applying_in_the_click_turn(self):
        for k, v in self.r.items():
            self.assertEqual(v["applying0"], "applying", "%s: the control is not in the applying state at the click (no ApplyState?)" % k)

    def test_value_changes_in_the_click_turn(self):
        for k in ("dpi", "preset", "mode", "thr", "hires", "invert", "thumb"):
            self.assertEqual(self.r[k]["changedAt"], 0, "%s: the value did not change at the click" % k)

    def test_saved_at_the_answer(self):
        for k, v in self.r.items():
            if k == "dpi_fast":
                continue
            self.assertGreaterEqual(v["saved"], FAKE_MS - 20, "%s saved before the helper answered: %s" % (k, v))
            self.assertLess(v["saved"], FAKE_MS + 200, "%s: no read-back wait before saved: %s" % (k, v))

    def test_two_quick_clicks_one_saved_no_flicker_back(self):
        v = self.r["dpi_fast"]
        self.assertEqual(v["final"], "2000")
        self.assertEqual([e[1] for e in v["evs"]], ["2000"], v["evs"])   # 2000 at the click, then never back to 1000 (the first write's read-back) or 800
        self.assertGreaterEqual(v["saved"], 2 * FAKE_MS - 40, "saved before the second write answered: %s" % v)

    def test_no_flicker_after_a_good_write(self):
        for k, v in self.r.items():
            if k not in ("restore", "dpi_fast"):
                self.assertEqual(len(v["evs"]), 1, "%s: the value moved again after the click: %s" % (k, v["evs"]))

    def test_failed_write_reverts_at_the_answer_and_says_so(self):
        for k, orig in (("dpi", "800"), ("hires", "false")):
            v = self.f[k]
            self.assertEqual(v["final"], orig, "%s did not go back: %s" % (k, v))
            self.assertLess(v["evs"][-1][0], FAKE_MS + 120, "%s went back only after a re-read (%s ms)" % (k, v["evs"][-1][0]))
            self.assertGreaterEqual(v["failed"], FAKE_MS - 20, v)
            self.assertEqual(v["state"], "failed", v)
            self.assertEqual(v["msg"], "write failed", v)       # the full error, not "Not saved"


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Keys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.wl, cls.raw = go("MxKeysPage", KEYS, "o.bl !== null")
        cls.f, cls.fwl, cls.fraw = go("MxKeysPage", FAILING_KEYS, "o.bl !== null", fail="backlight-level,fn-invert")

    def test_ran(self):
        self.assertEqual(len(self.r), len(KEYS), self.raw[-1500:])

    def test_applying_value_and_saved(self):
        for k, v in self.r.items():
            self.assertEqual(v["applying0"], "applying", "%s: not applying at the click (no ApplyState?)" % k)
            if k != "restore":
                self.assertEqual(v["changedAt"], 0, "%s: value not changed at the click" % k)
                self.assertEqual(len(v["evs"]), 1, "%s flickered: %s" % (k, v["evs"]))
            self.assertGreaterEqual(v["saved"], FAKE_MS - 20, "%s: %s" % (k, v))
            self.assertLess(v["saved"], FAKE_MS + 200, "%s: %s" % (k, v))

    def test_failed_write_reverts_at_the_answer_and_says_so(self):
        for k, orig in (("level", "2"), ("fn", "false")):
            v = self.f[k]
            self.assertEqual(v["final"], orig, v)
            self.assertLess(v["evs"][-1][0], FAKE_MS + 120, "%s went back only after a re-read" % k)
            self.assertEqual((v["state"], v["msg"]), ("failed", "write failed"), v)


if __name__ == "__main__":
    unittest.main()
