"""Sony WH-1000XM4 page: a click shows the applying state in the same JS turn (same frame) with the value as asked; the headset's
ACK says saved (no wait for the confirming state line); a value the headset refuses goes back and says Not saved.

Loads the real page in quickshell (offscreen) with a FAKE xm4-ctl `watch` (no Bluetooth, no real headset): a write is acknowledged
after 300 ms and confirmed by a state line 200 ms later, like the real one.
Run it against the old code with  APPLY_ROOT=<git archive HEAD dir>  to see it fail (no ApplyState).
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_common as C

ROOT = os.environ.get("APPLY_ROOT") or C.ROOT
S = C.step
FAKE_MS = 300

STEPS = [
    S("mode", "mode", "o.setMode('ambient')", "o.modeNow"),
    S("level", "level", "o.slideEnd('level', 'set level 15', { level: 15, mode: 'ambient' })", "o.level"),
    S("voice", "voice", "o.setVoice(true)", "o.voice"),
    S("dsee", "dsee", "o.setKey('dsee', 'on')", "o.st ? o.st.dsee : null"),
    S("preset", "eq-preset", "o.setKey('eq-preset', 'bass')", "o.eq ? o.eq.preset : ''"),
    S("sens", "stc-sens", "o.setKey('stc-sens', 'high')", "o.st ? o.st.stc_sens : ''"),
    S("band", "band1", "if (o.bandLocal) o.bandLocal(1, 4); o.slideEnd('band1', 'set eq-band 1 4')", "o.eq ? o.eq.bands[0] : null"),
]
FAILING = [S("mode", "mode", "o.setMode('ambient')", "o.modeNow"), S("dsee", "dsee", "o.setKey('dsee', 'on')", "o.st ? o.st.dsee : null")]
PROPS = "({ e: { address: '00:11:22:33:44:55', name: 'WH-1000XM4' } })"


def go(steps, fail=""):
    lines, wl, out = C.run(ROOT, "Xm4Page", steps, "o.linked", props=PROPS, helpers=("xm4-ctl",), fake_ms=FAKE_MS, fail=fail)
    return C.parse(lines), wl, out


def rows(root):
    """Numbers for the docs (see apply_common.summary): [(device, step, change, applying, saved)]."""
    global ROOT
    old, ROOT = ROOT, root
    try:
        a = C.summary(*go(STEPS)[:2])
    finally:
        ROOT = old
    return [("XM4", ) + x for x in a]


@unittest.skipUnless(C.HAVE, "quickshell or the shell Commons are missing")
class Xm4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.wl, cls.raw = go(STEPS)
        cls.f, cls.fwl, cls.fraw = go(FAILING, fail="mode,dsee")

    def test_ran(self):
        self.assertEqual(len(self.r), len(STEPS), self.raw[-1500:])

    def test_applying_in_the_click_turn(self):
        for k, v in self.r.items():
            self.assertEqual(v["applying0"], "applying", "%s: the control is not in the applying state at the click (no ApplyState?)" % k)

    def test_value_changes_in_the_click_turn(self):
        for k, v in self.r.items():
            self.assertEqual(v["changedAt"], 0, "%s: the value waited for the headset (%s ms)" % (k, v["changedAt"]))

    def test_saved_at_the_ack(self):
        for k, v in self.r.items():
            self.assertGreaterEqual(v["saved"], FAKE_MS - 20, "%s: %s" % (k, v))
            self.assertLess(v["saved"], FAKE_MS + 150, "%s waited for the state line: %s" % (k, v))

    def test_no_flicker_when_the_state_line_comes(self):
        for k, v in self.r.items():
            self.assertEqual(len(v["evs"]), 1, "%s moved again: %s" % (k, v["evs"]))

    def test_refused_value_goes_back_and_says_so(self):
        for k, orig in (("mode", '"anc"'), ("dsee", "false")):
            v = self.f[k]
            self.assertEqual(v["final"], orig, "%s did not go back: %s" % (k, v))
            self.assertEqual((v["state"], v["msg"]), ("failed", "The headphones did not take " + k), v)
            self.assertLess(v["failed"], FAKE_MS + 150, v)


if __name__ == "__main__":
    unittest.main()
