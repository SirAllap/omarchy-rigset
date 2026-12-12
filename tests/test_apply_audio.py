"""System audio page: volume, mute, output switch, port, auto-switch, preset, Rigset Output, EQ and sliders show "applying" in the click's
own turn with their new value, then Saved; a failed write reverts. The page does not read again in front of the next click.
Fake audio-ctl (tests/apply_fakes.py), 300 ms per call. APPLY_ROOT=<tree> runs the same steps on another tree (the baseline).
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_fakes as F
import apply_harness as H

PROPS = '{ active: true }'
STEPS = [
    dict(name="volume", key="vol", click='o.setVol(30)', fb='o.cur.vol === 30', sv_old='o.st.sinks[0].vol === 30', sv_new='stamp("vol").saved > 0'),
    dict(name="mute", key="mute", click='o.toggleMute()', fb='o.cur.mute', sv_old='o.st.sinks[0].mute', sv_new='stamp("mute").saved > 0'),
    dict(name="port", key="port", click='o.setPort("analog-output-headphones", "Headphones")', fb='o.alc.active_port === "analog-output-headphones"',
         sv_old='o.st.sinks[0].active_port === "analog-output-headphones"', sv_new='stamp("port").saved > 0'),
    dict(name="auto_switch", key="auto", click='o.toggleAuto()', fb='o.autoSw', sv_old='o.autoSw', sv_new='stamp("auto").saved > 0'),
    dict(name="rigset_output", key="chain", click='o.chainToggle()', fb='o.routing', sv_old='o.routing', sv_new='stamp("chain").saved > 0'),
    dict(name="preset", key="preset", click='o.voicePreset("gaming")', fb='o.presetIdx === 1', sv_old='o.presetWant === "" && o.chain.preset === "gaming"', sv_new='stamp("preset").saved > 0'),
    dict(name="eq_band", key="v:eq0", click='o.vset("eq0", 3, true)', fb='o.vv("eq0") === 3', sv_old='!o.vBusy && o.chain.params.eq0 === 3', sv_new='stamp("v:eq0").saved > 0'),
    dict(name="preamp", key="v:pre", click='o.vset("pre", 2, true)', fb='o.vv("pre") === 2', sv_old='!o.vBusy && o.chain.params.pre === 2', sv_new='stamp("v:pre").saved > 0'),
    dict(name="switch_output", key="use", click='o.useSink(o.sinks[1])', fb='o.cur.name === "usb_sink"', sv_old='o.st.sinks.find(s => s.default).name === "usb_sink"', sv_new='stamp("use").saved > 0'),
]
FAKES = {"audio-ctl": F.AUDIO}


def run(steps=None, fail="", ms="300"):
    return H.run_scenario("SystemAudioPage.qml", PROPS, steps or STEPS, FAKES, env={"FAKE_FAIL": fail, "FAKE_MS": ms})


@H.skip_unless_shell
class AudioApply(H.ApplyCase):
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

    def test_no_status_read_between_writes(self):
        calls = [" ".join(l.split()[:2]) for l in self.log.splitlines()]
        i = calls.index("vol alsa_out")
        j = calls.index("default usb_sink")
        # the sound server's own events right after our write must not queue a read in front of the next click
        self.assertLessEqual(calls[i:j].count("status"), 3, calls)


@H.skip_unless_shell
class AudioFailed(H.ApplyCase):
    def test_failed_write_reverts_and_says_so(self):
        steps = [
            dict(name="volume", key="vol", click='o.setVol(30)', fb='o.cur.vol === 30', sv_old='true', sv_new='o.cur.vol === 60 && key("vol") === "failed"',
                 failed='key("vol") === "failed"', wantFailed=True),
            dict(name="mute", key="mute", click='o.toggleMute()', fb='o.cur.mute', sv_old='true', sv_new='!o.cur.mute && key("mute") === "failed"',
                 failed='key("mute") === "failed"', wantFailed=True),
        ]
        rows, raw, _ = run(steps, fail="vol,mute", ms="150")
        r = H.by_name(rows)
        for n in ("volume", "mute"):
            self.assertIn(n, r, raw[-600:])
            self.assertEqual(r[n]["applying"], "applying")
            self.assertGreater(r[n]["failed"], 0, r[n])
            self.assertGreater(r[n]["saved"], 0, "value did not go back: %s" % r[n])


if __name__ == "__main__":
    unittest.main()
