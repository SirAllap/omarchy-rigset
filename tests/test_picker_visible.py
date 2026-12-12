"""The Buttons page shows its action picker as soon as it opens, with a row selected, and opening writes nothing.

Loads tests/fixtures/qml/MockButtonsPage.qml (ButtonsPage on a fake store that counts writes) in quickshell, offscreen.
Opening must leave sel = 0 and the picker visible with zero writes; a pick in the picker writes exactly once
(positive control).  Skipped when quickshell or the shell's Commons are absent."""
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
  var c = Qt.createComponent("tests/fixtures/qml/MockButtonsPage.qml")
  console.log("RESULT status=" + c.status + " " + (c.status === 3 ? c.errorString() : ""))
  var o = c.createObject(null, { active: true })
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 600; running: true }', o)
  t.triggered.connect(function() {
    var pg = o.page
    console.log("RESULT open sel=" + pg.sel + " picker=" + pg.children.some(function(x) { return x.visible && x.height === 306 }) + " writes=" + o.writes)
    pg.assign({ kind: "mouse", name: "left" })
    console.log("RESULT pick writes=" + o.writes)
    pg.active = false; pg.active = true
    console.log("RESULT reopen sel=" + pg.sel + " writes=" + o.writes)
    Qt.quit()
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class PickerVisible(unittest.TestCase):
    def test_picker_on_open_zero_writes(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            open(os.path.join(d, "shell.qml"), "w").write(QML)
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            out = p.stdout + p.stderr
            self.assertIn("RESULT open sel=0 picker=true writes=0", out, out[-1500:])
            self.assertIn("RESULT pick writes=1", out, out[-800:])
            self.assertIn("RESULT reopen sel=0 writes=1", out, out[-800:])


if __name__ == "__main__":
    unittest.main()
