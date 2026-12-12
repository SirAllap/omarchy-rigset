"""Shared harness of tests/test_apply_*.py: loads a real page in quickshell (offscreen) with FAKE helpers and a fake delay per call,
clicks it from QML, and measures per click:
  fb    ms from the click until the control shows something new (its value, or after the change the applying mark)
  saved ms from the click until the saved indicator (new code: ap.t[key].saved; old code: the state the helper answered)
  failed ms until the control says failed (only when a scenario asks for it)
Never touches a real device: every helper is a fake in a temp dir; real helpers are only symlinked for the pages' other calls.
APPLY_ROOT=<dir> runs the same scenario on another tree (the baseline: git archive HEAD qml js helpers assets shaders i18n)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.environ.get("APPLY_ROOT") or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"
AVAILABLE = bool(shutil.which("quickshell")) and os.path.isdir(SHELL)
skip_unless_shell = unittest.skipUnless(AVAILABLE, "quickshell or the shell Commons are missing")

# the page is instantiated as `o`; steps are run one after the other; every step waits for its own saved (or 4 s)
QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/%(page)s")
  if (c.status !== 1) { console.log("RESULT error " + c.errorString()); Qt.quit(); return }
  var o = c.createObject(null, %(props)s)
  var hasAp = o.applier !== undefined
  var key = function(k) { return hasAp ? o.applier.state(k) : "" }
  var stamp = function(k) { return hasAp && o.applier.t[k] ? o.applier.t[k] : { saved: 0, failed: 0, applying: 0 } }
  %(pre)s
  var steps = [%(steps)s]
  var i = -1, t0 = 0, fb = -1, sv = -1, fl = -1, now0 = 0, applyingAtClick = "", started = Date.now(), cur = null, idleAt = 0
  var tm = Qt.createQmlObject('import QtQuick; Timer { interval: 4; repeat: true; running: true }', o)
  Qt.createQmlObject('import QtQuick; Timer { interval: 60000; running: true; onTriggered: { console.log("RESULT error failsafe"); Qt.quit() } }', o)
  function report() {
    console.log("RESULT " + JSON.stringify({ name: cur.name, key: cur.key, fb: fb, saved: sv, failed: fl, applying: applyingAtClick, hasAp: hasAp }))
    cur = null; idleAt = Date.now()
  }
  tm.triggered.connect(function() {
    var n = Date.now()
    if (cur === null) {
      if (n - started < %(warm)d || n - idleAt < 900) return
      i++
      if (i >= steps.length) { console.log("RESULT done"); Qt.quit(); return }
      cur = steps[i]; fb = -1; sv = -1; fl = -1
      if (cur.before) cur.before()
      t0 = Date.now()
      cur.click()
      applyingAtClick = hasAp && cur.key ? key(cur.key) : ""
      if (cur.fb()) fb = Date.now() - t0
      return
    }
    var d = n - t0
    if (fb < 0 && cur.fb()) fb = d
    if (sv < 0 && (hasAp ? cur.sv_new() : cur.sv_old())) sv = d
    if (fl < 0 && hasAp && cur.failed && cur.failed()) fl = d
    if ((fb >= 0 && sv >= 0 && (!cur.wantFailed || fl >= 0)) || d > %(limit)d) report()
  })
} }
'''


def make_exec(path, text):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


def run_scenario(page, props, steps, fakes, env=None, pre="", warm=2500, limit=4000, bins=None, timeout=150):
    """fakes: {helper name: python source}, placed in <tmp>/helpers (the rest of helpers/ is symlinked). bins: {name: source} on PATH.
    steps: list of dict(name, key, click, fb, sv_old, sv_new, [failed, wantFailed, before]) with JS function bodies as strings.
    Returns (list of per-step dicts, raw output, tmp calls log text)."""
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "helpers"))
        for f in os.listdir(os.path.join(ROOT, "helpers")):
            if f not in fakes and f != "__pycache__":
                os.symlink(os.path.join(ROOT, "helpers", f), os.path.join(d, "helpers", f))
        for name, src in fakes.items():
            make_exec(os.path.join(d, "helpers", name), src)
        bindir = os.path.join(d, "bin")
        os.mkdir(bindir)
        for name, src in (bins or {}).items():
            make_exec(os.path.join(bindir, name), src)
        body = []
        for s in steps:
            body.append("{ name: %s, key: %s, click: function() { %s }, fb: function() { return %s }, sv_old: function() { return %s }, sv_new: function() { return %s }%s%s%s }" % (
                json.dumps(s["name"]), json.dumps(s.get("key", "")), s["click"], s["fb"], s["sv_old"], s["sv_new"],
                (", failed: function() { return %s }" % s["failed"]) if s.get("failed") else "",
                ", wantFailed: true" if s.get("wantFailed") else "",
                (", before: function() { %s }" % s["before"]) if s.get("before") else ""))
        open(os.path.join(d, "shell.qml"), "w").write(QML % dict(page=page, props=props, pre=pre, steps=",\n  ".join(body), warm=warm, limit=limit))
        home = os.path.join(d, "home")
        os.makedirs(home)
        e = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], QT_QPA_PLATFORM="offscreen", FAKE_DIR=d,
                 FAKE_LOG=os.path.join(d, "calls.log"), XDG_STATE_HOME=os.path.join(d, "state"), HOME=home)
        e.update(env or {})
        open(e["FAKE_LOG"], "w").close()
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=e, capture_output=True, text=True, timeout=timeout)
        out = p.stdout + p.stderr
        rows = []
        for l in out.splitlines():
            if "RESULT {" in l:
                rows.append(json.loads(l.split("RESULT ", 1)[1]))
        return rows, out, open(e["FAKE_LOG"]).read()


def by_name(rows):
    return {r["name"]: r for r in rows}


class ApplyCase(unittest.TestCase):
    """Common assertions. fb_max: the control shows the click within this many ms (one frame is ~16 ms; the poll is 4 ms)."""
    rows = {}
    raw = ""
    FB_MAX = 40

    def check_fast(self, name):
        r = self.rows.get(name)
        self.assertIsNotNone(r, "step %s did not run: %s" % (name, self.raw[-700:]))
        self.assertTrue(r["hasAp"], "%s: the page has no ApplyState" % name)
        self.assertEqual(r["applying"], "applying", "%s: the control is not 'applying' in the click's own turn" % name)
        self.assertTrue(0 <= r["fb"] <= self.FB_MAX, "%s: value shown after %s ms" % (name, r["fb"]))
        self.assertGreater(r["saved"], 0, "%s: never saved: %s" % (name, r))
