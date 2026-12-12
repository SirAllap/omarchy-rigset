"""ATH-M50xBT2 page: preset, Rigset Output, EQ and preamp show "applying" in the click's own turn with their new value,
then Saved; a failed write reverts. A second EQ edit while one is in flight goes out at the answer, not after a 450 ms pause.
Fake audio-ctl and bt-ctl (tests/apply_fakes.py), 300 ms per call. APPLY_ROOT=<tree> runs the same steps on another tree (the baseline).
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_fakes as F
import apply_harness as H

PROPS = '{ e: { id: "ath", kind: "headphones", name: "ATH-M50xBT2", address: "AA:BB:CC:DD:EE:FF" }, active: true }'
LANE = 'tab: 0'
STEPS = [
    dict(name="chain_toggle", key="chain", click='o.chainToggle()', fb='o.routing', sv_old='o.routing', sv_new='stamp("chain").saved > 0'),
    dict(name="preset", key="preset", click='o.voicePreset("gaming")', fb='o.presetIdx === 1', sv_old='o.presetWant === "" && o.chain.preset === "gaming"', sv_new='stamp("preset").saved > 0'),
    dict(name="eq_band", key="v:eq0", click='o.vset("eq0", 3, true)', fb='o.vv("eq0") === 3', sv_old='!o.vBusy && o.chain.params.eq0 === 3', sv_new='stamp("v:eq0").saved > 0'),
    dict(name="preamp", key="v:pre", click='o.vset("pre", 2, true)', fb='o.vv("pre") === 2', sv_old='!o.vBusy && o.chain.params.pre === 2', sv_new='stamp("v:pre").saved > 0'),
    dict(name="eq_two_edits", key="v:eq2", click='o.vset("eq1", 2, true); o.vset("eq2", 2, true)', fb='o.vv("eq2") === 2',
         sv_old='!o.vBusy && Object.keys(o.vPend).length === 0 && o.chain.params.eq2 === 2', sv_new='stamp("v:eq2").saved > 0'),
]
FAKES = {"audio-ctl": F.AUDIO, "bt-ctl": F.BT}


def run(steps=None, fail="", ms="300"):
    return H.run_scenario("Atm50Page.qml", PROPS, steps or STEPS, FAKES, env={"FAKE_FAIL": fail, "FAKE_MS": ms})


@H.skip_unless_shell
class AthApply(H.ApplyCase):
    @classmethod
    def setUpClass(cls):
        rows, cls.raw, cls.log = run()
        cls.rows = H.by_name(rows)
        if os.environ.get("APPLY_PRINT"):
            for r in rows:
                print("RESULT_ROW", r["name"], r["fb"], r["saved"])

    def test_every_click_applies_at_once_and_saves(self):
        for s in STEPS:
            with self.subTest(s["name"]):
                self.check_fast(s["name"])

    def test_second_edit_goes_out_at_the_answer(self):
        r = self.rows["eq_two_edits"]
        self.assertLess(r["saved"], 750, "the second edit waited for a debounce: %s" % r)

    def test_no_status_read_between_chain_writes(self):
        # the codec poll (bt-ctl "status <address>", every 6 s whatever the tab) is not an audio read: leave it out
        calls = [" ".join(l.split()[:2]) for l in self.log.splitlines() if not l.startswith("status AA:BB")]
        i = calls.index("chain preset")
        self.assertNotEqual(calls[i + 1], "status", "a status read followed the preset write: %s" % calls)
        sets = [n for n, c in enumerate(calls) if c == "chain set"]
        self.assertEqual(sets, list(range(sets[0], sets[0] + len(sets))), "a read sits between the EQ writes: %s" % calls)


@H.skip_unless_shell
class AthFailed(H.ApplyCase):
    def test_failed_write_reverts_and_says_so(self):
        steps = [
            dict(name="chain_on", key="chain", click='o.chainToggle()', fb='o.routing', sv_old='o.routing', sv_new='stamp("chain").saved > 0'),   # a preset needs Rigset Output on
            dict(name="preset", key="preset", click='o.voicePreset("gaming")', fb='o.presetIdx === 1', sv_old='true', sv_new='o.presetIdx === 0 && key("preset") === "failed"',
                 failed='key("preset") === "failed"', wantFailed=True),
        ]
        rows, raw, _ = run(steps, fail="chain preset", ms="150")
        r = H.by_name(rows)
        for n in ("preset",):
            self.assertIn(n, r, raw[-600:])
            self.assertEqual(r[n]["applying"], "applying")
            self.assertGreater(r[n]["failed"], 0, r[n])
            self.assertGreater(r[n]["saved"], 0, "value did not go back: %s" % r[n])


if __name__ == "__main__":
    unittest.main()
