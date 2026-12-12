"""Shared test harness of the wiring kits (templates/<kind>/test_template.py).

Runs the page in quickshell offscreen against the fake stub, twice: device on, device off (STUB_OFF=1).
Checks: it loads (the hero numeral reel is not compared: only texts from the body down); no scroll; no overlapping or cut text; the kicker sits at FrameMetrics.eyebrowY on every tab;
nothing is written on open (only detect/read reach the stub, an early ask() is ignored); one user ask() writes once;
a device that is off is not present, and a write is refused.
Needs quickshell and /usr/share/omarchy/shell; skipped without them. Fake devices only."""
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", ".."))
SHELL = "/usr/share/omarchy/shell"
HAVE = bool(shutil.which("quickshell")) and os.path.isdir(SHELL)

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var spec: @@SPEC@@
  property var pg: null
  property var host: null
  property var win: null
  property int step: 0
  function frames(it, out) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; if (c.bodyBar !== undefined) out.push(c); frames(c, out) }
    return out
  }
  function texts(root, out) {
    for (var k = 0; k < root.children.length; k++) {
      var c = root.children[k]
      if (!c.visible || c.opacity === 0) continue
      if (c.truncated !== undefined && c.text !== undefined && c.text !== "" && c.width > 0 && c.height > 0) {
        var p = c.mapToItem(pg, 0, 0)
        out.push({ t: c.text.substring(0, 22).replace(/[ ,]/g, "_"), x: p.x, y: p.y, w: c.contentWidth !== undefined ? Math.min(c.width, c.contentWidth) : c.width, h: c.height, cut: c.truncated || (c.elide !== Text.ElideNone && c.implicitWidth > c.width + 0.5 && c.wrapMode === Text.NoWrap), px: c.px })
      }
      texts(c, out)
    }
    return out
  }
  function report(t) {
    var f = frames(pg, [])
    if (!f.length) { console.log("RESULT tab" + t + " noframe"); return }
    var fr = f[0], v = fr.bodyView, a = texts(pg, []), ov = [], cut = [], kick = -1
    for (var i = 0; i < a.length; i++) {
      if (a[i].cut) cut.push(a[i].t)
      if (fr.eyebrow !== "" && a[i].t === fr.eyebrow.substring(0, 22).replace(/[ ,]/g, "_") && a[i].px === FrameMetrics.eyebrowPx) kick = a[i].y
      for (var j = i + 1; j < a.length; j++) {
        var ox = Math.min(a[i].x + a[i].w, a[j].x + a[j].w) - Math.max(a[i].x, a[j].x), oy = Math.min(a[i].y + a[i].h, a[j].y + a[j].h) - Math.max(a[i].y, a[j].y)
        if (a[i].t !== a[j].t && a[i].y >= fr.bodyY - 1 && a[j].y >= fr.bodyY - 1 && ox > 3 && oy > 5) ov.push(a[i].t + "/" + a[j].t)
      }
    }
    console.log("RESULT tab" + t + " over=" + (v.contentHeight > v.height + 1) + " bar=" + fr.bodyBar.visible + " inter=" + v.interactive + " cut=[" + cut.join(",") + "] ov=[" + ov.join(",") + "] kick=" + Math.round(kick) + " eyeY=" + FrameMetrics.eyebrowY + " texts=" + a.length)
  }
  Component.onCompleted: {
    var c = Qt.createComponent("qml/TemplatePage.qml")
    console.log("RESULT load status=" + c.status + " " + (c.status === 3 ? c.errorString().replace(/\n/g, " | ") : ""))
    if (c.status !== 1) { Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 810; color: "#14141a" }', sr, "win")
    host = win.contentItem
    pg = c.createObject(host, { e: { id: "acme-" + spec.kit, kind: spec.rk, name: "Acme Fixture", link: "usb" }, helper: "@@STUB@@" })
    pg.active = true                                            // like the panel: the page exists first, then it is opened
    var k = Qt.createQmlObject('import QtQuick; Timer { interval: 250; repeat: true; running: true }', sr)
    k.triggered.connect(function() {
      step++
      var r0 = spec.rows[0]
      if (step === 1) { var early = pg.ask(r0.verb, r0.value); pg.key("1"); console.log("RESULT early ask=" + early) }   // too early (and not read yet): ignored
      if (step === 7) console.log("RESULT state present=" + pg.present + " loaded=" + pg.loaded + " dkeys=" + Object.keys(pg.d).length + " num=" + pg.d[spec.num])
      // every tab in turn: set it, wait for the frame's cross-fade, read it
      var t0 = 8, per = 8, n = spec.tabs
      for (var i = 0; i < n; i++) {
        if (step === t0 + i * per) pg.tab = i
        if (step === t0 + i * per + 6) report(i)
      }
      var tw = t0 + n * per
      if (step === tw) pg.tab = 0
      if (step === tw + 6) { var ok = pg.ask(r0.verb, r0.value); console.log("RESULT user ask=" + ok) }     // a real user action, later
      if (step === tw + 12) { console.log("RESULT after " + r0.verb + "=" + pg.d[r0.verb] + " present=" + pg.present); console.log("RESULT DONE"); Qt.quit() }
    })
  }
}
'''


def _run(page, stub, spec, off, log):
    d = tempfile.mkdtemp(prefix="kit.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "qml"))
        for f in os.listdir(os.path.join(ROOT, "qml")):          # the real components, plus the page under test
            os.symlink(os.path.join(ROOT, "qml", f), os.path.join(d, "qml", f))
        os.symlink(page, os.path.join(d, "qml", "TemplatePage.qml"))
        import json
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@SPEC@@", json.dumps(spec)).replace("@@STUB@@", stub))
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", STUB_LOG=log, XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
        if off:
            env["STUB_OFF"] = "1"
        os.makedirs(env["HOME"])
        open(log, "w").close()
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(90, proc.kill)
        timer.start()
        lines = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("KIT_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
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
        with open(log) as f:
            calls = f.read().splitlines()
        return lines, calls
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(HAVE, "needs quickshell + the omarchy shell")
class Kit(unittest.TestCase):
    """Subclass sets page, stub, spec. Everything runs on the stub."""
    page = stub = spec = None
    __test__ = True

    @classmethod
    def start(cls, pool):
        """Queue this kit's on and off passes on a thread pool now; setUpClass then only collects them."""
        tmp = tempfile.mkdtemp(dir="/dev/shm")
        cls._pre = {"tmp": tmp,
                    "on": pool.submit(_run, cls.page, cls.stub, cls.spec, False, os.path.join(tmp, "on.log")),
                    "off": pool.submit(_run, cls.page, cls.stub, cls.spec, True, os.path.join(tmp, "off.log"))}

    @classmethod
    def setUpClass(cls):
        if cls.page is None:
            raise unittest.SkipTest("base class")
        pre = cls.__dict__.get("_pre")          # tests/test_wiring_kits.py starts every kit's two passes in one pool first
        if pre:
            cls._tmp = pre["tmp"]
            cls.on, cls.on_calls = pre["on"].result()
            cls.off, cls.off_calls = pre["off"].result()
            return
        tmp = tempfile.mkdtemp(dir="/dev/shm")
        cls._tmp = tmp
        res = {}
        def go(off):   # the on and off passes are independent: run them side by side
            res[off] = _run(cls.page, cls.stub, cls.spec, off, os.path.join(tmp, ("off" if off else "on") + ".log"))
        th = [threading.Thread(target=go, args=(o,)) for o in (False, True)]
        for t in th:
            t.start()
        for t in th:
            t.join()
        cls.on, cls.on_calls = res[False]
        cls.off, cls.off_calls = res[True]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(getattr(cls, "_tmp", ""), ignore_errors=True)

    def find(self, lines, prefix):
        return [l for l in lines if l.startswith(prefix)]

    def test_loads_without_errors(self):
        self.assertTrue(self.find(self.on, "load status=1"), self.on)
        self.assertFalse(self.find(self.on, "RUNTIME"), self.on)
        self.assertTrue(self.find(self.on, "state present=true"), self.on)

    def test_no_scroll_no_overlap_no_cut_kicker_y(self):
        tabs = self.find(self.on, "tab")
        self.assertEqual(len(tabs), self.spec["tabs"], self.on)
        for l in tabs:
            self.assertIn("over=false bar=false inter=false", l, l)
            self.assertIn("cut=[]", l, l)
            self.assertIn("ov=[]", l, l)
            m = re.search(r"kick=(-?\d+) eyeY=(\d+)", l)
            self.assertEqual(m.group(1), m.group(2), "kicker not at FrameMetrics.eyebrowY: " + l)

    def test_no_write_on_open(self):
        i = self.on_calls.index("read") if "read" in self.on_calls else -1
        self.assertGreaterEqual(i, 0, "the page never read the device: %s" % self.on)
        early = [c for c in self.on_calls[:i + 1] if c.startswith("set")]
        self.assertEqual(early, [], "a write happened before any user action")
        self.assertIn("early ask=false", self.find(self.on, "early")[0])
        sets = [c for c in self.on_calls if c.startswith("set")]
        r0 = self.spec["rows"][0]
        self.assertEqual(sets, ["set %s %s" % (r0["verb"], r0["value"])], self.on_calls)          # positive control: one user ask, one write
        self.assertTrue(any("after %s=%s" % (r0["verb"], r0["value"]) in l for l in self.on), self.on)   # the read-back landed in the page

    def test_absent_when_off(self):
        self.assertTrue(self.find(self.off, "load status=1"), self.off)
        st = self.find(self.off, "state present=")
        self.assertTrue(st and "present=false" in st[0], self.off)
        self.assertEqual([c for c in self.off_calls if c.startswith("set")], [], "wrote to a device that is off")
        self.assertIn("user ask=false", " ".join(self.off), self.off)
