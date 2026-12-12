"""Rigset Output is the master switch of the chain (System audio Sound tab and the Audio-Technica Sound tab).
Output OFF: a preset click, a key 1-5, an EQ point and every slider change nothing and write nothing (no `chain preset`, no `chain set`).
Output ON: the same clicks work. Fake audio-ctl (tests/apply_fakes.py); never a real device.
Skipped when quickshell or the shell's Commons are absent."""
import unittest

import apply_fakes as F
import apply_harness as H

FAKES = {"audio-ctl": F.AUDIO}
NEVER = dict(fb="false", sv_old="false", sv_new="false")
OFF_CLICKS = 'o.voicePreset("gaming"); o.vset("eq0", 3, true); o.vset("pre", 2, true); o.vset("lim_on", true, true)'


def steps(extra_off=""):
    return [
        dict(name="off_clicks", key="", click=OFF_CLICKS + extra_off, **NEVER),
        dict(name="off_state", key="", click='', fb='!o.routing && o.vv("eq0") !== 3 && o.vv("pre") !== 2 && o.presetIdx !== 1', sv_old='true', sv_new='true'),
        dict(name="turn_on", key="chain", click='o.chainToggle()', fb='o.routing', sv_old='o.routing', sv_new='stamp("chain").saved > 0'),
        dict(name="on_preset", key="preset", click='o.voicePreset("gaming")', fb='o.presetIdx === 1', sv_old='o.chain.preset === "gaming"', sv_new='stamp("preset").saved > 0'),
        dict(name="on_eq", key="v:eq0", click='o.vset("eq0", 3, true)', fb='o.vv("eq0") === 3', sv_old='o.chain.params.eq0 === 3', sv_new='stamp("v:eq0").saved > 0'),
    ]


def calls(log):
    return [" ".join(l.split()[:2]) for l in log.splitlines()]


class ChainOffMixin:
    page = ""
    props = "{ active: true }"
    extra_off = ""
    on_cmd = "chain on"

    @classmethod
    def setUpClass(cls):
        rows, cls.raw, cls.log = H.run_scenario(cls.page, cls.props, steps(cls.extra_off), FAKES, env={"FAKE_MS": "100"}, limit=900)
        cls.rows = H.by_name(rows)
        cls.calls = calls(cls.log)

    def test_off_writes_nothing(self):
        i = next(n for n, c in enumerate(self.calls) if c == self.on_cmd)
        before = self.calls[:i]
        self.assertNotIn("chain preset", before, self.calls)
        self.assertNotIn("chain set", before, self.calls)
        self.assertTrue(self.rows["off_state"]["fb"] >= 0, "a control changed while Rigset Output was off: %s" % self.raw[-500:])

    def test_on_works(self):
        for n in ("on_preset", "on_eq"):
            self.assertGreater(self.rows[n]["saved"], 0, "%s: %s" % (n, self.rows.get(n)))
        self.assertIn("chain preset", self.calls)
        self.assertIn("chain set", self.calls)


@H.skip_unless_shell
class SystemAudioChainOff(ChainOffMixin, H.ApplyCase):
    page = "SystemAudioPage.qml"
    extra_off = '; o.key("2"); o.key("3")'


@H.skip_unless_shell
class AthChainOff(ChainOffMixin, H.ApplyCase):
    page = "Atm50Page.qml"
    props = '{ e: { id: "ath", kind: "headphones", name: "ATH-M50xBT2", address: "AA:BB:CC:DD:EE:FF" }, active: true }'


if __name__ == "__main__":
    unittest.main()
