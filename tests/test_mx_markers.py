"""MX Master 3 > Buttons: photo markers. The selected or hovered row fills its marker; 4 Back and 5 Forward sit on
the two side buttons under the thumb wheel of mx-art.png."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MxMasterPage.qml")
  var o = c.createObject(null, { tab: 1, logiHelper: "@@FAKE@@", remapHelper: "", e: { id: "mxm", kind: "mouse", name: "MX Master 3", link: "bluetooth" } })
  o.active = true
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2500; running: true }', o)
  t.triggered.connect(function() {
    o.sel = 5; o.hot = -1
    var a = []; for (var i = 0; i < 8; i++) a.push(o.markerOn(i) ? 1 : 0)
    console.log("RESULT sel5 " + a.join(""))
    o.hot = 3
    a = []; for (i = 0; i < 8; i++) a.push(o.markerOn(i) ? 1 : 0)
    console.log("RESULT hot3 " + a.join(""))
    var p = o.markerPos
    console.log("RESULT pos4 " + p[3].join(",") + " pos5 " + p[4].join(","))
    Qt.quit()
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class MxMarkers(unittest.TestCase):
    def test_selected_and_hovered_marker_fill_and_thumb_buttons_below_wheel(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/logi-ctl")))
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            out = p.stdout + p.stderr
            self.assertIn("RESULT sel5 00000100", out, out[-1500:])
            self.assertIn("RESULT hot3 00010100", out, out[-800:])
            line = [l for l in out.splitlines() if "RESULT pos4" in l][0]
            b = [float(v) for v in line.split("pos4 ")[1].replace(" pos5 ", ",").split(",")]
            # mx-art.png: Back and Forward are the two equal slivers on the outer side of the thumb wheel, one behind
            # the other: 5 Forward (front, y 595..706 of 1438) above 4 Back (rear, y 750..862), both near x 237 of 972.
            for x, y, cx, cy in ((b[0], b[1], 239, 806), (b[2], b[3], 236, 651)):
                self.assertAlmostEqual(x * 972, cx, delta=6); self.assertAlmostEqual(y * 1438, cy, delta=10)

if __name__ == "__main__":
    unittest.main()
