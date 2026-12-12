"""MX Master 3 page: before the first good read the shared reading state covers the body (no placeholder values as data);
after a failed read the "Cannot read the device" cover reaches the bottom of the body, so no row stays bright under it.
Fake helpers only (a read that never answers, a read that times out): no device is touched."""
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
  var c = Qt.createComponent("qml/MxMasterPage.qml")
  function frameOf(it) {
    for (var k = 0; k < it.children.length; k++) { var x = it.children[k]; if (x.bodyBar !== undefined) return x; var r = frameOf(x); if (r) return r }
    return null
  }
  function cover(fr) {
    for (var k = 0; k < fr.children.length; k++) { var x = fr.children[k]; if (x.y === 90 && x.radius === 14 && x.width === FrameMetrics.colW) return x }
    return null
  }
  var names = ["hang", "fail"], pgs = []
  for (var i = 0; i < 2; i++) {
    var o = c.createObject(null, { tab: 0, logiHelper: "@@DIR@@/" + names[i] + "/logi-ctl", remapHelper: "", e: { id: "mxm", kind: "mouse", name: "MX Master 3", link: "bluetooth" } })
    o.active = true
    pgs.push(o)
  }
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2500; running: true }', pgs[0])
  t.triggered.connect(function() {
    for (var i = 0; i < 2; i++) {
      var fr = frameOf(pgs[i]), cv = fr ? cover(fr) : null
      console.log("RESULT " + names[i] + " loading=" + (fr && fr.loading) + " error=" + (fr && fr.error !== "") + " cover=" + (cv && cv.visible) + " reaches=" + (cv && cv.y + cv.height === FrameMetrics.bodyBottom))
    }
    Qt.quit()
  })
} }
'''

HANG = "#!/usr/bin/python3\nimport sys, time\nif sys.argv[1:2] == ['serve']: sys.exit(2)\ntime.sleep(60)\n"
FAIL = "#!/usr/bin/python3\nimport sys, json\nif sys.argv[1:2] == ['serve']: sys.exit(2)\nprint(json.dumps({'ok': False, 'code': 'timeout', 'error': 'fake: no answer'}))\n"


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class MxLoading(unittest.TestCase):
    def test_loading_then_failed_cover_the_whole_body(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            for n, body in (("hang", HANG), ("fail", FAIL)):
                os.makedirs(os.path.join(d, n))
                p = os.path.join(d, n, "logi-ctl")
                open(p, "w").write(body)
                os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@DIR@@", d))
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            out = r.stdout + r.stderr
            self.assertIn("RESULT hang loading=true error=false cover=true reaches=true", out, out[-1500:])
            self.assertIn("RESULT fail loading=false error=true cover=true reaches=true", out, out[-1500:])


if __name__ == "__main__":
    unittest.main()
