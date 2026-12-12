"""The shared controls, loaded for real (Quickshell offscreen): each exposes a role and a name, takes Tab focus, shows a
focus ring, and a keyboard press (Hit.clicked with no mouse) reaches the same handler as a click. No device is touched."""
import os
import shutil
import subprocess
import tempfile
import unittest

from qs_env import qs_env

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property int hits: 0
  function hitOf(it) { for (var i = 0; i < it.children.length; i++) { var c = it.children[i]; if (c.toString().indexOf("Hit") === 0) return c } return null }
  function ringOf(h) { for (var i = 0; i < h.children.length; i++) if (h.children[i].border !== undefined) return h.children[i]; return null }
  function say(tag, h) {
    h.forceActiveFocus()
    console.log("RESULT " + tag + " name=" + Accessible.name + "|" + h.name + " role=" + h.role + " tab=" + h.activeFocusOnTab + " ring=" + ringOf(h).visible)
  }
  Component.onCompleted: {
    var win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 400; height: 300; color: "#14141a" }', sr, "win")
    var b = Qt.createComponent("qml/Btn.qml").createObject(win.contentItem, { text: "Save", x: 0, y: 0 })
    b.clicked.connect(function() { sr.hits++ })
    var ib = Qt.createComponent("qml/Btn.qml").createObject(win.contentItem, { icon: "plus", accName: "Raise", x: 0, y: 40 })
    var t = Qt.createComponent("qml/Tog.qml").createObject(win.contentItem, { accName: "Mute", x: 0, y: 80 })
    t.toggled.connect(function() { sr.hits += 10 })
    var s = Qt.createComponent("qml/Seg.qml").createObject(win.contentItem, { accName: "Mode", model: ["Auto", "Manual"], x: 0, y: 120 })
    var nb = Qt.createComponent("qml/Btn.qml").createObject(win.contentItem, { icon: "plus", x: 0, y: 200 })
    say("btn", hitOf(b)); say("iconbtn", hitOf(ib)); say("tog", hitOf(t)); say("nameless", hitOf(nb))
    hitOf(b).clicked(null); hitOf(t).clicked(null)
    console.log("RESULT hits=" + sr.hits)
    Qt.callLater(function() { Qt.quit() })
  }
}
'''


class SharedControls(unittest.TestCase):
    @unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the Omarchy shell not installed")
    def test_controls_have_role_name_focus_ring_and_keyboard_press(self):
        d = tempfile.mkdtemp(prefix="a11y.", dir="/dev/shm")
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML)
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
        out = [ln.split("RESULT ", 1)[1] for ln in (r.stdout + r.stderr).splitlines() if "RESULT " in ln]
        by = {ln.split()[0]: ln for ln in out}
        self.assertIn("|Save", by["btn"], out)
        self.assertIn("|Raise", by["iconbtn"], out)
        self.assertIn("|Mute", by["tog"], out)
        for k in ("btn", "iconbtn", "tog"):
            self.assertIn("tab=true", by[k], out)
            self.assertIn("ring=true", by[k], out)
        self.assertIn("tab=false", by["nameless"], "a control with no name must not take Tab focus: %s" % out)
        self.assertTrue(any(ln == "hits=11" for ln in out), "Enter / Space must reach the click handler: %s" % out)


if __name__ == "__main__":
    unittest.main()
