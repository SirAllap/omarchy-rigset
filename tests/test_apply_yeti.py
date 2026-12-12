"""Blue Yeti Nano page: every control shows "applying" in the click's own turn, its new value at once, then Saved; a failed write reverts.

Loads qml/YetiPage.qml in quickshell (offscreen) with a FAKE yeti-ctl (no HID, no ALSA, no PipeWire) that sleeps FAKE_MS per call and keeps
its state in a file. APPLY_ROOT=<tree> runs the same steps on another tree (the baseline) and prints the numbers: python3 tests/test_apply_yeti.py -v
Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_harness as H

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
D = os.environ["FAKE_DIR"]; S = os.path.join(D, "yeti.json")
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + " " + str(time.time()) + "\n")
if a[:1] in (["monitor"], ["watch"], ["guard"], ["listen"]) or a[:2] == ["pattern", "watch"]:
    time.sleep(25); sys.exit(0)
time.sleep(int(os.environ.get("FAKE_MS", "300")) / 1000.0)
def load():
    try: return json.load(open(S))
    except Exception:
        return {"ok": True, "mic": {"val": 10, "db": 10, "min": 0, "max": 33, "on": True}, "pcm": {"val": 50, "min": 0, "max": 96, "on": True},
                "profiles": [], "unit": {"file": True, "enabled": False}, "hpout": {"ok": True, "default": False}, "auto": {"active": False},
                "knob": {"mode": "volume", "file": ""}, "usb": {}, "voice": {"ok": True, "active": True, "preset": "Voice", "presets": ["Voice", "Gaming", "Streaming", "Natural"],
                "params": {"hpf_on": True, "hpf_freq": 80, "eq_on": False, "eq0": 0, "eq1": 0, "eq2": 0, "eq3": 0, "eq4": 0, "nr_on": True, "nr_vad": 50, "gate_on": False, "gate_thr": -50, "gate_release": 100, "comp_on": False, "deess_on": False, "lim_on": True, "lim_ceil": -3, "out_gain": 0, "in_gain": 0}, "lv2": {"present": True}}}
s = load()
def save(): json.dump(s, open(S, "w"))
def out(o): print(json.dumps(o)); sys.exit(0)
fail = os.environ.get("FAKE_FAIL", "").split(",")
if a and a[0] in fail or (len(a) > 1 and (a[0] + " " + a[1]) in fail):
    out({"ok": False, "error": "write failed"})
c = a[0] if a else "read"
if c == "read": out(s)
if c == "gain": s["mic"]["val"] = s["mic"]["db"] = int(a[1]); save(); out(s)
if c == "mute": s["mic"]["on"] = a[1] == "off"; save(); out(s)
if c == "hp": s["pcm"]["val"] = int(a[1]); save(); out(s)
if c == "hpmute": s["pcm"]["on"] = a[1] == "off"; save(); out(s)
if c == "autostart": s["unit"]["enabled"] = a[1] == "on"; save(); out(s)
if c == "knob": s["knob"]["mode"] = a[1]; save(); out(s)
if c == "hpout": s["hpout"]["default"] = a[1] == "on"; save(); out(dict(s["hpout"]))
if c == "auto": s["auto"]["active"] = a[1] == "on"; save(); out({"ok": True, "active": s["auto"]["active"]})
if c == "voice":
    v = s["voice"]
    if a[1] == "status": out(v)
    if a[1] == "preset": v["preset"] = a[2]; save(); out(v)
    if a[1] == "default": out({"ok": True})
    if a[1] in ("on", "off"): v["active"] = a[1] == "on"; save(); out(v)
    if a[1] == "apply":
        for kv in a[2:]:
            k, x = kv.split("=", 1); v["params"][k] = (x == "on") if x in ("on", "off") else float(x)
        save(); out(v)
if c == "check" and a[1] == "last": out({"ok": False})
if c == "pattern": out({"ok": True, "pattern": a[1]})
out({"ok": True})
'''

WPCTL = '''#!/bin/sh
case "$1" in inspect) echo '  * node.name = "alsa_input.usb-Blue_Yeti_Nano-00.analog-stereo"';; esac
exit 0
'''

PROPS = '{ e: { id: "yeti", kind: "mic", name: "Yeti Nano" }, active: true }'

STEPS = [
    dict(name="gain", key="gain", click='o.setGain(20)', fb='o.gain === 20', sv_old='o.st.mic.val === 20', sv_new='stamp("gain").saved > 0'),
    dict(name="mute", key="mute", click='o.toggleMute()', fb='o.micMuted', sv_old='!o.st.mic.on', sv_new='stamp("mute").saved > 0'),
    dict(name="hp", key="hp", click='o.setHp(40)', fb='o.hp === 40', sv_old='o.st.pcm.val === 40', sv_new='stamp("hp").saved > 0'),
    dict(name="hpmute", key="hpmute", click='o.toggleHpMute()', fb='o.hpMuted', sv_old='!o.st.pcm.on', sv_new='stamp("hpmute").saved > 0'),
    dict(name="hpout", key="hpout", click='o.setHpOut(true)', fb='o.hpOut', sv_old='!o.hpOutPending', sv_new='stamp("hpout").saved > 0'),
    dict(name="auto", key="auto", click='o.setAuto(true)', fb='(hasAp ? o.autoShown : (o.autoWant === null ? o.autoOn : o.autoWant))', sv_old='o.autoOn', sv_new='stamp("auto").saved > 0'),
    dict(name="knob", key="knob", click='o.setKnob(true)', fb='(hasAp ? o.knobEff : o.knobMode) === "gain"', sv_old='o.knobMode === "gain"', sv_new='stamp("knob").saved > 0'),
    dict(name="autostart", key="autostart", click='o.toggleAutostart()', fb='o.autostart', sv_old='o.autostart', sv_new='stamp("autostart").saved > 0'),
    dict(name="profile", key="profile", click='o.useProfile(o.profs[1])', fb='o.effKey === "juego"', sv_old='o.presetWant === "" && o.vs.preset === "Gaming"', sv_new='stamp("profile").saved > 0'),
    dict(name="voice_toggle", key="voice", click='o.voiceToggle()', fb='!o.voiceOn', sv_old='!o.vs.active', sv_new='stamp("voice").saved > 0'),
    dict(name="voice_hpf_toggle", key="v:hpf_on", click='o.vset("hpf_on", false, true)', fb='!o.vv("hpf_on")', sv_old='!o.vBusy && o.vs.params.hpf_on === false', sv_new='stamp("v:hpf_on").saved > 0'),
    dict(name="voice_hpf_slider", key="v:hpf_freq", click='o.vset("hpf_freq", 120, true)', fb='o.vv("hpf_freq") === 120', sv_old='!o.vBusy && o.vs.params.hpf_freq === 120', sv_new='stamp("v:hpf_freq").saved > 0'),
]
# the control of one page element is "applying" in the click's own turn; names above map to the Input / Profiles / Voice tabs


def run(fail="", steps=None):
    return H.run_scenario("YetiPage.qml", PROPS, steps or STEPS, {"yeti-ctl": FAKE}, env={"FAKE_FAIL": fail, "FAKE_MS": "300"}, bins={"wpctl": WPCTL})


@H.skip_unless_shell
class YetiApply(H.ApplyCase):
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

    def test_one_write_per_click(self):
        calls = [l.split()[0] + " " + (l.split()[1] if len(l.split()) > 2 else "") for l in self.log.splitlines()]
        for first in ("gain", "mute", "hp", "hpmute", "autostart", "knob"):
            self.assertEqual(sum(1 for c in calls if c.split()[0] == first), 1, self.log)


@H.skip_unless_shell
class YetiFailed(H.ApplyCase):
    def test_failed_write_reverts_and_says_so(self):
        steps = [
            dict(name="gain", key="gain", click='o.setGain(20)', fb='o.gain === 20', sv_old='o.gain === 10', sv_new='o.gain === 10 && key("gain") === "failed"',
                 failed='key("gain") === "failed"', wantFailed=True, before='o.want = ({})'),
            dict(name="mute", key="mute", click='o.toggleMute()', fb='o.micMuted', sv_old='!o.micMuted', sv_new='!o.micMuted && key("mute") === "failed"',
                 failed='key("mute") === "failed"', wantFailed=True),
        ]
        rows, raw, _ = H.run_scenario("YetiPage.qml", PROPS, steps, {"yeti-ctl": FAKE}, env={"FAKE_FAIL": "gain,mute", "FAKE_MS": "150"}, bins={"wpctl": WPCTL})
        r = H.by_name(rows)
        for n in ("gain", "mute"):
            self.assertIn(n, r, raw[-600:])
            self.assertEqual(r[n]["applying"], "applying")
            self.assertTrue(0 <= r[n]["fb"] <= self.FB_MAX, r[n])
            self.assertGreater(r[n]["failed"], 0, "no failed state: %s" % r[n])
            self.assertGreater(r[n]["saved"], 0, "value did not go back: %s" % r[n])

    def test_retry_runs_the_write_again(self):
        steps = [dict(name="gain", key="gain", click='o.setGain(20)', fb='o.gain === 20', sv_old='true',
                      sv_new='key("gain") === "failed"', failed='key("gain") === "failed"', wantFailed=True)]
        rows, raw, log = H.run_scenario("YetiPage.qml", PROPS, steps, {"yeti-ctl": FAKE}, env={"FAKE_FAIL": "gain", "FAKE_MS": "100"}, bins={"wpctl": WPCTL},
                                        pre='var tm0 = Qt.createQmlObject("import QtQuick; Timer { interval: 3000; running: true; repeat: false }", o); tm0.triggered.connect(function() { o.applier.retry("gain") })')
        n = sum(1 for l in log.splitlines() if l.startswith("gain "))
        self.assertEqual(n, 2, "retry did not send the write again: %s" % log)


if __name__ == "__main__":
    unittest.main()
