"""MX Keys Mini page: the failed text names a keyboard (not a mouse), and the failed cover never covers half the photo
(Keys tab: the cover spans the whole page evenly). Fake helpers only: no device is touched."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

QML = '''import QtQuick
import Quickshell
import "qml"
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MxKeysPage.qml")
  function frameOf(it) {
    for (var k = 0; k < it.children.length; k++) { var x = it.children[k]; if (x.bodyBar !== undefined) return x; var r = frameOf(x); if (r) return r }
    return null
  }
  function cover(fr) {
    for (var k = 0; k < fr.children.length; k++) { var x = fr.children[k]; if (x.y === 90 && x.radius === 14 && x.full !== undefined) return x }
    return null
  }
  var pgs = []
  for (var i = 0; i < 2; i++) {
    var o = c.createObject(null, { tab: i, logiHelper: "@@DIR@@/off/logi-ctl", e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } })
    o.active = true
    pgs.push(o)
  }
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2500; running: true }', pgs[0])
  t.triggered.connect(function() {
    for (var i = 0; i < 2; i++) {
      var fr = frameOf(pgs[i]), cv = fr ? cover(fr) : null
      console.log("RESULT tab" + i + " err=" + (fr && fr.error) + " vis=" + (cv && cv.visible) + " x=" + (cv && cv.x) + " w=" + (cv && cv.width) + " fw=" + (fr && fr.width))
    }
    Qt.quit()
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class KeysNits(unittest.TestCase):
    def test_text_names_keyboard_and_cover_stays_off_the_photo(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            os.makedirs(os.path.join(d, "off"))
            p = os.path.join(d, "off", "logi-ctl")
            open(p, "w").write("#!/usr/bin/python3\nimport sys, json\nif sys.argv[1:2] == ['serve']: sys.exit(2)\nprint(json.dumps({'ok': False, 'online': False, 'code': 'offline', 'error': 'fake: asleep'}))\n")
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@DIR@@", d))
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            out = r.stdout + r.stderr
            self.assertIn("RESULT tab0 err=Switch the keyboard on vis=true x=0 w=1128 fw=1128", out, out[-1500:])
            self.assertIn("RESULT tab1 err=Switch the keyboard on vis=true x=484 w=600", out, out[-1500:])


if __name__ == "__main__":
    unittest.main()
