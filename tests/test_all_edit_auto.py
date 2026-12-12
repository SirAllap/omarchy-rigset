"""All page: Edit layout then Done (or Escape) with no change keeps Auto and writes nothing; a real move/size/hide turns Auto off.
Fake devices, fake tools, offscreen quickshell: no real device is read or written."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, tempfile, threading, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var home: null
  property int step: 0
  Component.onCompleted: {
    var devs = [
      { id: "mxm", kind: "mouse", name: "Logitech MX Master 3", short: "MX Master", detected: true, link: "bluetooth", power: { pct: 74, level: "", state: "battery" } },
      { id: "mxk", kind: "keyboard", name: "Logitech MX Keys Mini", short: "MX Keys Mini", detected: true, link: "bluetooth", power: { pct: 61, level: "", state: "battery" } },
      { id: "xm4", kind: "headphones", name: "WH-1000XM4", detected: true, link: "bluetooth", power: { pct: 88, level: "", state: "battery" } } ]
    var st = Qt.createQmlObject('import QtQuick; QtObject { property bool hasData: false; property bool connected: false; property bool asleep: false; property int battery: -1; property bool charging: false; property int cur: -1; property bool auto: false; property bool autoLive: false; property var apps: []; property string perm: "ok"; property bool micMuted: false; function profileName(i) { return "" } function lastDpi() { return 0 } function lastHz() { return 0 } }', sr, "st")
    var win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 804; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/AllHome.qml")
    if (c.status !== 1) { console.log("RESULT ERR " + c.errorString()); Qt.quit(); return }
    home = c.createObject(win.contentItem, { y: 56, opened: true, st: st, devs: devs, visible: true })
    tm.start()
  }
  function say(k) { console.log("RESULT " + k + " auto=" + home.auto + " dirty=" + home.dirty + " editing=" + home.editing) }
  Timer { id: tm; interval: 1500; repeat: true; onTriggered: {
      step++
      if (step === 1) { say("start") }
      else if (step === 2) { home.toggleEdit() }
      else if (step === 3) { say("entered") }
      else if (step === 4) { home.done() }
      else if (step === 5) { say("done-nochange") }
      else if (step === 6) { home.toggleEdit() }
      else if (step === 7) { home.setSize("mxm", "L") }
      else if (step === 8) { home.done() }
      else if (step === 9) { say("done-resized") }
      else if (step === 10) { console.log("RESULT END"); Qt.quit() }
  } }
}
'''

@unittest.skipUnless(shutil.which("quickshell"), "quickshell not installed")
class AllEditAuto(unittest.TestCase):
    def test_done_without_change_keeps_auto(self):
        d = tempfile.mkdtemp(prefix="all-edit-auto.", dir="/dev/shm")
        try:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            os.makedirs(os.path.join(d, "helpers")); os.makedirs(os.path.join(d, "bin"))
            for x in os.listdir(os.path.join(ROOT, "helpers")):
                p = os.path.join(d, "helpers", x)
                if x.endswith(".json"):
                    os.symlink(os.path.join(ROOT, "helpers", x), p)
                else:
                    open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
            for x in ("wpctl", "pw-dump", "pactl", "bluetoothctl", "ddcutil", "python3", "udevadm"):
                p = os.path.join(d, "bin", x); open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
            home = os.path.join(d, "home"); sd = os.path.join(home, ".local/state/io.github.sirallap.rigset"); os.makedirs(sd)
            f = os.path.join(sd, "bento.json")
            open(os.path.join(d, "shell.qml"), "w").write(QML)
            env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"), PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"])
            proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            t = threading.Timer(60, proc.kill); t.start()
            lines, wrote = [], {}
            try:
                for raw in proc.stdout:
                    l = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
                    if "RESULT" in l:
                        lines.append(l[l.index("RESULT"):])
                        if "done-nochange" in l: wrote["nochange"] = os.path.exists(f)
            finally:
                t.cancel(); proc.kill(); proc.wait()
            out = "\n".join(lines)
            self.assertIn("RESULT start auto=true", out, out)
            self.assertIn("RESULT entered auto=true dirty=false editing=true", out, out)       # entering Edit alone keeps Auto
            self.assertIn("RESULT done-nochange auto=true dirty=false editing=false", out, out)
            self.assertFalse(wrote.get("nochange", True), "Done with no change wrote bento.json")
            self.assertIn("RESULT done-resized auto=false", out, out)                        # a real size change turns Auto off
            self.assertTrue(os.path.exists(f))
            self.assertIn('"auto": false', open(f).read())
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
