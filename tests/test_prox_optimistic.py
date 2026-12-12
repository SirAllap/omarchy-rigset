"""PRO X page: a click shows its result in the same frame, and never flickers back while the helper runs.

Loads the real Store.qml in quickshell (offscreen) with a FAKE rigset-ctl (no HID, no real device): every call
sleeps FAKE_MS, like a slow write, and keeps its state in a file. A click (stage, +/- nudge, profile, report rate)
must change the value at t=0 ms (same JS turn as the click, so the same frame) and the value must hold until
the fake write is read back. A failing write must revert and set an error. The Saving note shows at once and
turns Saved after read-back.  Skipped when quickshell or the shell's Commons are absent."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

FAKE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
S = os.environ["FAKE_STATE"]
def load():
    try: return json.load(open(S))
    except Exception: return {"cur": 1, "dpi": 800, "rate": 1, "slots": [{"rate": 1, "stage": 1, "shift": 0, "dpi": [400, 800, 1600, 3200, 6400], "buttons": []} for _ in range(4)]}
def save(s): json.dump(s, open(S, "w"))
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a[:1]) + " " + str(time.time()) + "\n")
if a[0] == "watch":   # presence rule: the mouse answers now, and the watch stays open
    print(json.dumps({"ok": True, "online": True, "perm": True}), flush=True)
    time.sleep(3600)
    sys.exit(0)
if a[0] in ("load", "save"):
    os.execv(os.environ["REAL_CTL"], [os.environ["REAL_CTL"]] + a)
time.sleep(int(os.environ.get("FAKE_MS", "300")) / 1000.0)
s = load()
fail = os.environ.get("FAKE_FAIL", "")
def out(o): print(json.dumps(o))
if a[0] == "status":
    deaf = os.environ.get("FAKE_DEAF")   # every write says ok, the mouse never changes (the false Saved of a live click)
    out({"ok": True, "name": "G PRO X", "dpi": 800 if deaf else s["dpi"], "rate": 1 if deaf else s["rate"], "onboard": True, "min": 100, "max": 25600, "rates": [1, 2, 4, 8], "battery": 80, "status": "discharging", "wpid": "4093"})
elif a[0] == "onboard-read":
    out({"ok": True, "info": {"count": 4, "size": 255}, "slots": s["slots"], "mode": 1})
elif a[0] == "onboard-slot":
    if fail and a[0] in fail.split(","): out({"ok": False, "error": "write failed"}); sys.exit(0)
    r = json.loads(a[1]); sl = s["slots"][r["slot"]]
    if "stage" in r: sl["stage"] = r["stage"]
    if "dpi" in r: sl["dpi"][r["stageIndex"]] = r["dpi"]
    if "rate" in r: sl["rate"] = r["rate"]
    save(s); out({"ok": True, "slot": r["slot"], "parsed": sl})
elif a[0] == "onboard-apply":
    # like the real mouse: selecting a profile back-to-onboard keeps the DPI index it runs on; only --stage moves it
    av = a[1:]
    if "--stage" in av:
        i = av.index("--stage"); s["idx"] = int(av[i + 1]); av = av[:i] + av[i + 2:]
    s["cur"] = int(av[0]); sl = s["slots"][s["cur"]]; s["dpi"] = sl["dpi"][s.get("idx", sl["stage"])]; s["rate"] = sl["rate"]; save(s); out({"ok": True})
elif a[0] == "apply":
    if fail and "apply" in fail.split(","): out({"ok": False, "error": "write failed"}); sys.exit(0)
    s["dpi"] = int(a[a.index("--dpi") + 1]); s["rate"] = int(a[a.index("--rate") + 1]); save(s); out({"ok": True})
else:
    out({"ok": True})
'''

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/Store.qml")
  if (c.status !== 1) { console.log("RESULT error " + c.errorString()); Qt.quit(); return }
  var st = c.createObject(null, {})
  var t0 = 0, label = "", watch = [], last = {}, log = []
  function snap() { return { stage: st.stage, dpi: st.dpi, cur: st.cur, rate: st.rate, save: st.dpiSave, err: st.lastError, lock: st.writeShown, aStage: st.ap.state("stage"), aRate: st.ap.state("rate"), aProf: st.ap.state("profile") } }
  function click(name, fn) { label = name; last = snap(); fn(); t0 = Date.now(); var n = snap(); log.push(name + " t=0 " + JSON.stringify(n)); last = n }
  var steps = [
    function() { st.refreshAll() },
    function() { click("stage3", function() { st.setStage(3) }) },
    function() { click("nudge+50", function() { st.nudge(50) }) },
    function() { click("profile3", function() { st.selectProfile(2) }) },
    function() { click("rate2", function() { st.setRate(2) }) },
    function() { click("stage0_then_stage4", function() { st.setStage(0); st.setStage(4) }) },
    function() { }, function() { }
  ]
  var i = 0
  var clk = Qt.createQmlObject('import QtQuick; Timer { interval: 25; repeat: true; running: true }', st)
  var tick = 0
  clk.triggered.connect(function() {
    tick++
    var n = snap()
    for (var k in n) if (n[k] !== last[k]) { log.push(label + " t=" + (Date.now() - t0) + " " + k + ": " + last[k] + " -> " + n[k]); last[k] = n[k] }
    if (tick % 130 === 1 && i < steps.length) { steps[i](); i++ }
    if (tick > 130 * steps.length + 20) { for (var j = 0; j < log.length; j++) console.log("RESULT " + log[j]); console.log("RESULT done"); Qt.quit() }
  })
} }
'''


def run_scenario(fake_ms="300", fail="", only=None, extra_env=None, want_state=False):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "helpers"))
        fake = os.path.join(d, "helpers", "rigset-ctl")
        open(fake, "w").write(FAKE)
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
        qml = QML
        if only:   # keep the first refresh and only the named clicks
            head, rest = qml.split("  var steps = [\n", 1)
            body, tail = rest.split("\n    function() { }, function() { }", 1)
            keep = [l for l in body.split("\n") if "refreshAll" in l or any('click("%s"' % o in l for o in only)]
            qml = head + "  var steps = [\n" + "\n".join(keep) + "\n    function() { }, function() { }" + tail
        open(os.path.join(d, "shell.qml"), "w").write(qml)
        env = qs_env(FAKE_STATE=os.path.join(d, "state.json"), FAKE_LOG=os.path.join(d, "calls.log"),
                   REAL_CTL=os.path.join(ROOT, "helpers", "rigset-ctl"), FAKE_MS=fake_ms, FAKE_FAIL=fail,
                   XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"), **(extra_env or {}))
        os.makedirs(env["HOME"])
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=120)
        out = p.stdout + p.stderr
        lines = [l.split("RESULT ", 1)[1] for l in out.splitlines() if "RESULT " in l]
        if want_state:
            try: return lines, out, json.load(open(os.path.join(d, "state.json")))
            except Exception: return lines, out, None
        return lines, out


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class Optimistic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines, cls.raw = run_scenario()

    def events(self, label):
        return [l for l in self.lines if l.startswith(label + " ")]

    def t0(self, label):
        e = self.events(label)
        self.assertTrue(e, "no events for %s: %s" % (label, self.raw[-800:]))
        return e[0]

    def test_ran(self):
        self.assertIn("done", self.lines, self.raw[-1500:])

    def test_value_is_new_at_t0(self):
        self.assertIn('"stage": 3', self.t0("stage3").replace('"stage":3', '"stage": 3'))
        self.assertIn('"dpi":3200', self.t0("stage3"))
        self.assertIn('"dpi":3250', self.t0("nudge+50"))
        self.assertIn('"cur":2', self.t0("profile3"))
        self.assertIn('"rate":2', self.t0("rate2"))

    def test_saving_shows_at_t0(self):
        self.assertIn('"save":"saving"', self.t0("stage3"))
        self.assertIn('"save":"saving"', self.t0("nudge+50"))
        self.assertIn('"save":"saving"', self.t0("rate2"))
        self.assertIn('"save":"saving"', self.t0("profile3"))

    def test_clicked_control_applies_at_t0_then_saved_and_gone(self):
        for label, key in (("stage3", "aStage"), ("rate2", "aRate"), ("profile3", "aProf")):
            self.assertIn('"%s":"applying"' % key, self.t0(label))
            ev = self.events(label)
            saved = [int(re.search(r" t=(\d+) ", l).group(1)) for l in ev if "%s: applying -> saved" % key in l]
            gone = [int(re.search(r" t=(\d+) ", l).group(1)) for l in ev if "%s: saved -> " % key in l]
            self.assertTrue(saved and gone, ev)
            self.assertLess(saved[0], 1700, "%s saved too late" % label)    # debounce 150 + slot write + select + status read-back, 300 ms each
            self.assertLess(gone[0] - saved[0], 1700, "%s check stays too long" % label)   # ApplyState.savedMs 1500 + 120 ms sweep

    def test_no_modal_lock(self):
        self.assertFalse([l for l in self.lines if "lock: false -> true" in l], "a rate/stage/profile write must not lock the page")

    def test_no_flicker_back(self):
        for label, keys in (("stage3", ("stage", "dpi")), ("nudge+50", ("stage", "dpi")), ("profile3", ("cur",)), ("rate2", ("rate",)),
                            ("stage0_then_stage4", ("stage", "dpi"))):
            moved = [l for l in self.events(label)[1:] if re.search(r" (%s): " % "|".join(keys), l)]
            self.assertEqual(moved, [], "%s changed again after the click: %s" % (label, moved))



@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class FailedWrite(unittest.TestCase):
    def test_failed_rate_write_reverts_and_says_so(self):
        lines, raw = run_scenario("150", "apply,onboard-slot")
        r = [l for l in lines if l.startswith("rate2 ")]
        self.assertIn('"rate":2', r[0], raw[-800:])
        self.assertTrue(any("rate: 2 -> 1" in l for l in r), "rate did not go back after the failed write: %s" % r)
        self.assertTrue(any("save: saving -> failed" in l for l in r), r)
        self.assertTrue(any("write failed" in l for l in r), r)
        self.assertTrue(any("aRate: applying -> failed" in l for l in r), "the rate control must show the failure: %s" % r)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class SavedMeansTheMouseHasIt(unittest.TestCase):
    def test_deaf_mouse_never_shows_saved(self):
        """every write answers ok but the status read-back never shows the new value: Not saved, never Saved"""
        lines, raw = run_scenario("100", only=["stage3"], extra_env={"FAKE_DEAF": "1"})
        ev = [l for l in lines if l.startswith("stage3 ")]
        self.assertTrue(any("aStage: applying -> failed" in l for l in ev), "must fail: %s %s" % (ev, raw[-600:]))
        self.assertFalse(any("-> saved" in l for l in ev), "false Saved: %s" % ev)

    def test_saved_only_after_status_matches(self):
        lines, raw = run_scenario("100", only=["stage3"])
        ev = [l for l in lines if l.startswith("stage3 ")]
        self.assertTrue(any("aStage: applying -> saved" in l for l in ev), "%s %s" % (ev, raw[-600:]))
        self.assertFalse(any("-> failed" in l for l in ev), ev)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class SlotDiff(unittest.TestCase):
    def test_stage_then_rate_click_change_only_those_bytes(self):
        lines, raw, state = run_scenario("100", only=["stage3", "rate2"], want_state=True)
        self.assertIsNotNone(state, raw[-600:])
        base = {"rate": 1, "stage": 1, "shift": 0, "dpi": [400, 800, 1600, 3200, 6400], "buttons": []}
        for i, sl in enumerate(state["slots"]):
            want = dict(base)
            if i == state["cur"]:
                want.update(stage=3, rate=2)
            self.assertEqual(sl, want, "slot %d changed more than the clicked fields" % i)


if __name__ == "__main__":
    unittest.main()
