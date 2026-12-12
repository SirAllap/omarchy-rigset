"""Yeti page: the auto-gain unit lowers the gain -> the big numeral follows the monitor line; a pending own write is kept.
Real YetiPage.qml in offscreen quickshell, fake yeti-ctl (no device, no write). Run: python3 -I tests/test_yeti_live_gain.py"""
import os, shutil, stat, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from qs_env import qs_env

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var o: null
  function line(v) { return JSON.stringify({ ok: true, peak_db: -20, rms_db: -30, hold_db: -20, clip_total: 0, verdict: "good", alsa: { val: v, db: v, on: true } }) }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 760 }', sr, "win")
    o = Qt.createComponent("qml/YetiPage.qml").createObject(win.contentItem, { tab: 0, e: { id: "yeti", kind: "mic", name: "Yeti Nano" } })
    o.active = true
    tm.start()
  }
  Timer { id: tm; interval: 1500; onTriggered: {
    console.log("T start " + o.gain)
    o.onLevel(sr.line(16)); console.log("T moved " + o.gain + " " + o.st.mic.db)
    o.want = { gain: 25 }
    o.onLevel(sr.line(12)); console.log("T pending " + o.gain + " " + o.st.mic.val)
    Qt.quit() } }
}
'''
ST = {"ok": True, "mic": {"min": 0, "max": 33, "val": 18, "db": 18, "on": True}, "pcm": {"val": 80, "on": True},
      "profiles": [], "unit": {"file": False, "enabled": False}, "usb": {}}


class YetiLiveGain(unittest.TestCase):
    @unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the Omarchy shell not installed")
    def test_monitor_alsa_val_moves_numeral_and_keeps_pending_write(self):
        d = tempfile.mkdtemp(prefix="yeti-live.", dir="/dev/shm")
        try:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "assets", "shaders", "i18n"):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            os.makedirs(os.path.join(d, "helpers"))
            for x in os.listdir(os.path.join(ROOT, "helpers")):
                if x != "yeti-ctl":
                    os.symlink(os.path.join(ROOT, "helpers", x), os.path.join(d, "helpers", x))
            p = os.path.join(d, "helpers", "yeti-ctl")
            with open(p, "w") as f:
                f.write("#!/usr/bin/python3\nimport json\nprint(json.dumps(%r))\n" % (ST,))
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
            with open(os.path.join(d, "shell.qml"), "w") as f:
                f.write(QML)
            env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
            os.makedirs(env["HOME"])
            r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            out = [l.split("T ", 1)[1] for l in (r.stdout + r.stderr).splitlines() if "T " in l and ("start" in l or "moved" in l or "pending" in l)]
            self.assertEqual([o.strip() for o in out], ["start 18", "moved 16 16", "pending 25 16"], r.stdout[-600:] + r.stderr[-600:])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
