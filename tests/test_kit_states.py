"""The shared control kit (qml/Kit*.qml): ONE state model for every device: idle / applying / saved / failed(+Retry) / disabled / absent.
 - behaviour (quickshell offscreen, fake write functions, no device): every control walks idle -> applying -> saved -> idle,
   applying -> failed -> retry -> applying, refuses writes while disabled or absent, clears the mark when the page refuses a write;
 - no device name lives in the kit; the kit reuses ApplyState / ApplyMark (not forked);
 - every wiring kit page is built only from the kit: no raw Seg / Tog / ASlider / MxSlider / EqBox, one `set`, states through ApplyState."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"
KIT = ("KitRow", "KitSegRow", "KitPills", "KitToggleRow", "KitSliderRow", "KitRuler", "KitStagePicker", "KitEq")

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var comps: [
    { n: "KitSegRow", p: { model: ["A", "B", "C"], values: [1, 2, 3], value: 1 }, v: 2 },
    { n: "KitPills", p: { model: ["A", "B", "C"], values: [1, 2, 3], value: 1 }, v: 2 },
    { n: "KitToggleRow", p: { value: 0 }, v: 1 },
    { n: "KitSliderRow", p: { from: 0, to: 100, step: 1, value: 10 }, v: 40 },
    { n: "KitRuler", p: { from: 100, to: 1000, step: 50, value: 200, ticks: [] }, v: 400 },
    { n: "KitStagePicker", p: { values: [1, 2, 3], value: 1 }, v: 2 },
    { n: "KitEq", p: { bands: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }], gains: [0, 0, 0, 0, 0], eqOn: 1, prefix: "eq" }, v: 3 }
  ]
  property int ci: 0
  property var win: null
  property var ap: null
  property var calls: []
  property var pending: null
  function log(t) { console.log("RESULT " + t) }
  function next() {
    if (ci >= comps.length) { log("DONE"); Qt.quit(); return }
    var c = comps[ci++], cs = Qt.createComponent("qml/" + c.n + ".qml")
    if (cs.status !== 1) { log(c.n + " load " + cs.errorString().replace(/\n/g, " | ")); next(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 700; height: 400; color: "#14141a" }', sr, "win")
    ap = Qt.createComponent("qml/ApplyState.qml").createObject(win.contentItem, { savedMs: 150 })
    calls = []; pending = null; var refuse = false
    var p = Object.assign({ key: "k", ap: ap, label: "Row", write: function(name, v, done) { calls.push(name + "=" + v); pending = done; return refuse ? false : true } }, c.p)
    var o = cs.createObject(win.contentItem, p)
    var st = function(t) { log(c.n + " " + t + " state=" + o.state + " calls=" + calls.length + " vis=" + o.visible) }
    st("idle")
    o.send(c.v); st("clicked")                                    // applying at once, in the same frame
    pending(true, ""); st("answered-ok")                         // saved
    var t = Qt.createQmlObject('import QtQuick; Timer { interval: 400 }', win.contentItem)
    t.triggered.connect(function() {
      st("faded")                                                   // back to idle by itself
      o.send(c.v); pending(false, "boom"); log(c.n + " failed state=" + o.state + " msg=" + o.markMsg)
      o.retry(); log(c.n + " retried state=" + o.state + " calls=" + calls.length)   // the same write again
      pending(true, "")
      o.disabled = true; var n = calls.length; var r1 = o.send(c.v); log(c.n + " disabled state=" + o.state + " sent=" + r1 + " moreCalls=" + (calls.length - n))
      o.disabled = false; o.absent = true; var r2 = o.send(c.v); log(c.n + " absent state=" + o.state + " sent=" + r2 + " vis=" + o.visible)
      o.absent = false; refuse = true; ap.clear("k"); var r3 = o.send(c.v); log(c.n + " refused state=" + o.state + " sent=" + r3)
      win.destroy(); sr.next()
    })
    t.start()
  }
  Component.onCompleted: next()
}
'''


def run():
    d = tempfile.mkdtemp(prefix="kit-states.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML)
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(90, proc.kill)
        timer.start()
        lines = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if re.search(r"ReferenceError|TypeError", l):
                    lines.append("RUNTIME " + l.strip())
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).rstrip()
                    if l == "DONE":
                        break
                    lines.append(l)
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
        return lines
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "needs quickshell + the omarchy shell")
class KitStates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = run()

    def get(self, comp, what):
        m = [l for l in self.lines if l.startswith(comp + " " + what + " ")]
        self.assertEqual(len(m), 1, (comp, what, self.lines))
        return m[0]

    def test_every_control_has_the_same_states(self):
        self.assertFalse([l for l in self.lines if l.startswith("RUNTIME") or " load " in l], self.lines)
        for comp in ("KitSegRow", "KitPills", "KitToggleRow", "KitSliderRow", "KitRuler", "KitStagePicker", "KitEq"):
            self.assertIn("state=idle calls=0", self.get(comp, "idle"), comp)
            self.assertIn("state=applying calls=1", self.get(comp, "clicked"), comp)
            self.assertIn("state=saved", self.get(comp, "answered-ok"), comp)
            self.assertIn("state=idle", self.get(comp, "faded"), comp)
            self.assertIn("state=failed msg=boom", self.get(comp, "failed"), comp)
            self.assertIn("state=applying calls=3", self.get(comp, "retried"), comp)       # retry = the same write again
            self.assertIn("state=disabled sent=false moreCalls=0", self.get(comp, "disabled"), comp)
            self.assertIn("state=absent sent=false vis=false", self.get(comp, "absent"), comp)
            self.assertIn("state=idle sent=false", self.get(comp, "refused"), comp)        # the page refused: nothing happened, no mark left

    def test_no_device_name_in_the_kit(self):
        bad = re.compile(r"(?i)MX Master|PRO X|Yeti|Keychron|WH-1000|MPG ?321|ATH-M50|Logitech|Sony|Audio-Technica|Blue Micro|\bXM4\b|\bQ3\b|\bMSI\b")
        for n in KIT + ("kitflow",):
            path = os.path.join(ROOT, "js" if n == "kitflow" else "qml", n + (".js" if n == "kitflow" else ".qml"))
            self.assertIsNone(bad.search(open(path).read()), n)

    def test_kit_reuses_apply_state_not_a_fork(self):
        qml = os.path.join(ROOT, "qml")
        self.assertTrue(os.path.exists(os.path.join(qml, "ApplyState.qml")) and os.path.exists(os.path.join(qml, "ApplyMark.qml")))
        for n in KIT[1:]:
            self.assertNotRegex(open(os.path.join(qml, n + ".qml")).read(), r"QtObject\s*\{[^}]*function begin", n)
        flow = open(os.path.join(ROOT, "js", "kitflow.js")).read()
        for call in ("ap.begin(", "ap.ok(", "ap.fail(", "ap.clear("):
            self.assertIn(call, flow)
        self.assertNotIn("Date.now", flow)                       # timing lives in ApplyState only

    def test_templates_are_built_only_from_the_kit(self):
        tpl = os.path.join(ROOT, "templates")
        for kit in sorted(os.listdir(tpl)):
            page_path = os.path.join(tpl, kit, "TemplatePage.qml")
            if not os.path.exists(page_path):
                continue
            page = open(page_path).read()
            for raw in ("Seg {", "Tog {", "ASlider {", "MxSlider {", "EqBox {", "Rectangle {"):
                self.assertNotIn(raw, page, "%s draws %s by itself: use the kit" % (kit, raw))
            self.assertIn("ApplyState {", page, kit)
            self.assertEqual(len(re.findall(r'\["set"', page)), 1, kit)       # one place sends a write: put()
            self.assertIn("write: pg.put", page, kit)
            self.assertNotIn("toast", page, kit)                              # the marks are the feedback, one look everywhere

    def test_a_template_looks_like_its_source(self):
        """Rule: a page made from a template looks identical to the page it came from. The gaming mouse Performance tab is the PRO X
        page's own component (PerfControls), not a re-drawn copy; both pages use it. The look itself: tests/render_template_vs_source.py."""
        qml = os.path.join(ROOT, "qml")
        self.assertIn("PerfControls {", open(os.path.join(qml, "PerfPage.qml")).read())
        page = open(os.path.join(ROOT, "templates", "mouse-gaming", "TemplatePage.qml")).read()
        self.assertIn("PerfControls {", page)
        self.assertIn('{ k: "?", t: "all keys" }', page)
        for raw in ("KitRuler {", "KitStagePicker {"):
            self.assertNotIn(raw, page)
        hp = open(os.path.join(ROOT, "templates", "headphones-plain", "TemplatePage.qml")).read()
        for part in ("KitPills {", "inline: true", "readout: true"):
            self.assertIn(part, hp)

    def test_failed_message_is_in_the_flow_never_a_bubble(self):
        mark = open(os.path.join(ROOT, "qml", "ApplyMark.qml")).read()
        note = open(os.path.join(ROOT, "qml", "ApplyNote.qml")).read()
        self.assertNotIn("Th.urgent\n    PText", mark)
        self.assertNotRegex(mark, r"id:\s*fp\b")                          # no floating failed pill any more
        self.assertIn("wrapMode: Text.WordWrap", note)                    # the full error wraps on its own line
        self.assertIn("ElideNone", note)
        self.assertIn("ApplyNote {", open(os.path.join(ROOT, "qml", "KitRow.qml")).read())   # the kit row grows to hold it
        self.assertIn("Qt.alpha(Th.fg, 0.25)", mark)                      # the spinner is a ring with a turning arc, not a bare "C"

if __name__ == "__main__":
    unittest.main()
