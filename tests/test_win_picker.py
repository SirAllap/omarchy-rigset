"""The one window picker (PRO X "Add a game", MX Master and MX Keys "Add an app"), on fakes: no device is touched.

Loads the real ProfilesPage (fake store) and the real MxApps (fake logi-ctl copied into a temp helpers dir), offscreen.
Each page: a tap outside the picker closes it, a tap inside or on the add hint keeps it, Esc closes it, a pick (Add) closes it,
a long app name wraps on two lines and is never cut.  MX: a pick writes exactly one `apps set-rules` to the fake."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

LONG = "Orbit Quarterly Planning Workspace Companion Application"

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: { try {
  var LONG = "@@LONG@@"
  var wins = [ { pid: 1, cls: "orbit.long", name: LONG, sub: "orbit.long", title: "t", ws: 2 }, { pid: 2, cls: "acme", name: "Acme", sub: "acme", title: "t", ws: 1 } ]
  function rows(p) { var out = []; (function walk(it) { if (it.objectName === "winName") out.push(it); for (var i = 0; i < it.children.length; i++) walk(it.children[i]) })(p); return out }
  function find(p, n) { var r = null; (function walk(it) { if (it.objectName === n) r = it; for (var i = 0; i < it.children.length; i++) walk(it.children[i]) })(p); return r }

  function picker(p) { var it = find(p, "winAdd"); while (it && typeof it.tapAt !== "function") it = it.parent; return it }
  // ---- PRO X
  var c1 = Qt.createComponent("tests/fixtures/qml/MockProfilesPage.qml")
  console.log("RESULT p-status " + c1.status + " " + (c1.status === 3 ? c1.errorString() : ""))
  var m1 = c1.createObject(null, { active: true })
  var pg = m1.page, st = m1.store
  st.windows = wins
  pg.rescan()
  var pk = picker(pg)
  var nm = rows(pk)[0]
  console.log("RESULT p-open " + pg.pickOpen + " lines=" + nm.lineCount + " cut=" + nm.truncated + " elide=" + (nm.elide === Text.ElideNone))
  pk.tapAt(pk.mapToItem(pg, 20, 20))     // a point inside the card, in the page's coordinates (the picker lives inside the shared list)
  console.log("RESULT p-tap-inside " + pg.pickOpen)
  pk.tapAt(Qt.point(pk.x + 20, pk.y + pk.height + 300))
  console.log("RESULT p-tap-outside " + pg.pickOpen)
  pg.rescan(); console.log("RESULT p-reopen " + pg.pickOpen)
  console.log("RESULT p-esc " + pg.leave() + " open=" + pg.pickOpen)
  pg.rescan(); pg.addPicked()
  console.log("RESULT p-pick open=" + pg.pickOpen)

  // ---- MX (Master and Keys share MxApps)
  var c2 = Qt.createComponent("qml/MxApps.qml")
  console.log("RESULT m-status " + c2.status + " " + (c2.status === 3 ? c2.errorString() : ""))
  var ap = c2.createObject(null, { devKey: "mx-master", devInfo: {}, active: false, width: 600, height: 400 })
  ap.active = true
  ap.windows = wins
  ap.rescan()
  var pb = picker(ap)
  var nm2 = rows(pb)[0]
  console.log("RESULT m-open " + ap.pickOpen + " lines=" + nm2.lineCount + " cut=" + nm2.truncated + " elide=" + (nm2.elide === Text.ElideNone))
  pb.tapAt(Qt.point(pb.x + 20, pb.y + 20))
  console.log("RESULT m-tap-inside " + ap.pickOpen)
  pb.tapAt(Qt.point(pb.x + 20, pb.y + pb.height + 300))
  console.log("RESULT m-tap-outside " + ap.pickOpen)
  ap.rescan(); console.log("RESULT m-esc " + ap.esc() + " open=" + ap.pickOpen)
  ap.rescan(); ap.pickSel = 1; ap.addPicked()
  console.log("RESULT m-pick open=" + ap.pickOpen)
  ap.rescan(); ap.pickSel = 1; ap.addPicked()   // the same app again: still closes, writes nothing
  console.log("RESULT m-pick-again open=" + ap.pickOpen)
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 1500; running: true }', ap)
  t.triggered.connect(function() { Qt.quit() })
} catch (e) { console.log("RESULT error " + e); Qt.quit() } } }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class WinPicker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="winpicker-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        d = cls.tmp
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "i18n", "tests"):
            shutil.copytree(os.path.join(ROOT, x), os.path.join(d, x), ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(d, "helpers"))
        shutil.copy(os.path.join(ROOT, "helpers", "devices.json"), os.path.join(d, "helpers", "devices.json"))
        h = os.path.join(d, "helpers", "logi-ctl")
        shutil.copy(os.path.join(ROOT, "tests", "fake", "logi-ctl"), h)
        os.chmod(h, os.stat(h).st_mode | stat.S_IEXEC)
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@LONG@@", LONG))
        cls.log = os.path.join(d, "fake.log")
        env = qs_env(FAKE_LOG=cls.log, XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
        os.makedirs(env["HOME"])
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
        cls.out = p.stdout + p.stderr
        cls.res = {}
        for l in cls.out.splitlines():
            if "RESULT " in l:
                k, _, v = l.split("RESULT ", 1)[1].partition(" ")
                cls.res[k] = v

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def r(self, k):
        self.assertIn(k, self.res, self.out[-1500:])
        return self.res[k]

    def test_loads(self):
        self.assertTrue(self.r("p-status").startswith("1"), self.r("p-status"))
        self.assertTrue(self.r("m-status").startswith("1"), self.r("m-status"))

    def test_long_name_wraps_not_cut(self):
        for k in ("p-open", "m-open"):
            self.assertIn("lines=2 cut=false elide=true", self.r(k), k)

    def test_open_then_inside_tap_keeps_it(self):
        self.assertTrue(self.r("p-open").startswith("true"))
        self.assertEqual("true", self.r("p-tap-inside"))
        self.assertEqual("true", self.r("m-tap-inside"))
        self.assertTrue(self.r("m-open").startswith("true"))

    def test_tap_outside_closes(self):
        self.assertEqual("false", self.r("p-tap-outside"))
        self.assertEqual("false", self.r("m-tap-outside"))

    def test_escape_closes(self):
        self.assertEqual("true", self.r("p-reopen"))
        self.assertEqual("true open=false", self.r("p-esc"))
        self.assertEqual("true open=false", self.r("m-esc"))

    def test_pick_closes(self):
        self.assertEqual("open=false", self.r("p-pick"))
        self.assertEqual("open=false", self.r("m-pick"))
        self.assertEqual("open=false", self.r("m-pick-again"))

    def test_mx_pick_writes_once_to_the_fake(self):
        with open(self.log) as f:
            calls = [l for l in f.read().splitlines() if "set-rules" in l]
        self.assertEqual(1, len(calls), calls)


if __name__ == "__main__":
    unittest.main()
