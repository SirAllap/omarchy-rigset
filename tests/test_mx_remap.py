"""MX Master 3 > Buttons remap, on a fake logi-ctl (tests/fake/logi-ctl): no device is touched.

Quickshell offscreen loads the real MxMasterPage with the fake helper.  Opening the tab must leave the shared
action picker visible with the first remappable row (Middle) selected and write nothing; a pick in the picker
sends exactly one `master remap CID ACTION` (positive control); Restore sends `restore`; a Fixed row is not selectable."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MxMasterPage.qml")
  var o = c.createObject(null, { tab: 0, logiHelper: "@@FAKE@@", remapHelper: "", e: { id: "mxm", kind: "mouse", name: "MX Master 3", link: "bluetooth" } })
  o.active = true
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2500; running: true }', o)
  var step = 0
  t.triggered.connect(function() {
    var pg = o
    if (step === 0) {
      pg.tab = 1
      console.log("RESULT open controls=" + pg.controls.length + " sel=" + pg.sel + " picker=" + (pg.remapPicker.visible && pg.remapPicker.height === 306))
      pg.sel = 0   // a Fixed row: click handler guards it; the page itself only follows reprogrammable rows
      pg.ensureSel()
      console.log("RESULT fixed sel=" + pg.sel)
      pg.remapTo({ kind: "mouse", name: "back" }); step = 1; t.interval = 1200; t.restart()
    } else if (step === 1) {
      console.log("RESULT after-mouse")
      pg.remapTo({ kind: "key", mod: 1, key: 6 }); pg.remapTo({ kind: "media", code: 0xcd }); pg.remapRestore(2); step = 2; t.restart()
    } else { Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class MxRemap(unittest.TestCase):
    def test_remap_pick_restore_and_open_writes_nothing(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            log = os.path.join(d, "calls.log")
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/logi-ctl")))
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"), FAKE_LOG=log)
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            out = p.stdout + p.stderr
            self.assertIn("RESULT open controls=8 sel=2 picker=true", out, out[-1500:])
            self.assertIn("RESULT fixed sel=2", out, out[-800:])
            calls = open(log).read().split("\n") if os.path.exists(log) else []
            calls = [c for c in calls if c]
            self.assertEqual(calls[0], "master remap 0x0052 mouse:back")
            self.assertEqual(calls[1:], ["master remap 0x0052 key:1:6", "master remap 0x0052 media:205", "master remap 0x0052 restore"])


if __name__ == "__main__":
    unittest.main()
