"""Yeti page: values changed outside the page must show on it. Real YetiPage.qml in offscreen quickshell, fake yeti-ctl
(no device, no ALSA, no PipeWire write). Run: python3 -I tests/test_yeti_external_changes.py
Covers: mute made elsewhere (monitor line alsa.on), key A while an auto switch is pending, auto unit stopped elsewhere,
values re-read on a tab change, unplug (read fails -> the page stops showing the old gain)."""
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
  property int step: 0
  property int before: -1
  function line(on) { return JSON.stringify({ ok: true, peak_db: -20, rms_db: -30, hold_db: -20, noise_floor_db: null, clip_total: 0, verdict: "good", alsa: { val: 18, db: 18, on: on } }) }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 760 }', sr, "win")
    o = Qt.createComponent("qml/YetiPage.qml").createObject(win.contentItem, { tab: 0, e: { id: "yeti", kind: "mic", name: "Yeti Nano" } })
    o.active = true
    tm.start()
  }
  Timer { id: tm; interval: 1200; repeat: true; onTriggered: {
    step++
    if (step === 1) {
      o.onLevel(sr.line(false)); console.log("T mute-elsewhere " + o.micMuted)
      o.onLevel(sr.line(true)); console.log("T unmute-elsewhere " + o.micMuted)
      o.want = { mic_on: false }; o.onLevel(sr.line(true)); console.log("T mute-pending " + o.micMuted + " " + o.st.mic.on); o.want = ({})
      o.setAuto(true); o.key("a"); console.log("T key-a " + o.want.auto)
    } else if (step === 2) {
      o.want = ({}); o.autoOn = true; o.stale = true
    } else if (step === 3) {
      console.log("T auto-unit-stopped " + o.autoOn)
      before = o.gain; o.tab = 1
    } else if (step === 4) {
      console.log("T tab-reread " + (o.gain !== before) + " " + before + " " + o.gain)
      o.tab = 4
    } else {
      console.log("T unplug " + o.gain + " " + (o.err !== ""))
      Qt.quit()
    }
  } }
}
'''
# read #1 activation, #2 auto unit stopped (stale), #3 tab change, #4+ = unplugged
FAKE = '''#!/usr/bin/python3
import json, os, sys
D = %r
a = sys.argv[1:]
n = 0
try:
    n = int(open(D + "/reads").read())
except OSError:
    pass
if a[:1] == ["read"]:
    n += 1
    open(D + "/reads", "w").write(str(n))
    if n >= 4:
        print(json.dumps({"ok": False, "mic": None, "pcm": None, "error": "ALSA card not found", "profiles": [], "unit": None, "auto": {"active": False}}))
    else:
        print(json.dumps({"ok": True, "mic": {"min": 0, "max": 33, "val": 18 + 2 * (n - 1), "db": 18, "on": True}, "pcm": {"min": 0, "max": 96, "val": 80, "on": True},
                          "profiles": [], "unit": {"file": False, "enabled": False}, "auto": {"active": False}, "knob": {"mode": "volume", "file": ""}, "usb": {}}))
elif a[:1] == ["auto"]:
    print(json.dumps({"ok": True, "active": a[1] == "on"}))
else:
    print(json.dumps({"ok": False, "error": "fake"}))
'''


class YetiExternalChanges(unittest.TestCase):
    @unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the Omarchy shell not installed")
    def test_outside_changes_show_on_the_page(self):
        d = tempfile.mkdtemp(prefix="yeti-ext.", dir="/dev/shm")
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
                f.write(FAKE % d)
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
            with open(os.path.join(d, "shell.qml"), "w") as f:
                f.write(QML)
            env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
            os.makedirs(env["HOME"])
            r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            got = {}
            for l in (r.stdout + r.stderr).splitlines():
                if "T " in l:
                    k, _, v = l.split("T ", 1)[1].strip().partition(" ")
                    got[k] = v
            why = "\n" + str(got) + "\n" + r.stdout[-500:] + r.stderr[-500:]
            self.assertEqual(got.get("mute-elsewhere"), "true", why)
            self.assertEqual(got.get("unmute-elsewhere"), "false", why)
            self.assertEqual(got.get("mute-pending"), "true true", why)       # own pending write wins over the monitor
            self.assertEqual(got.get("key-a"), "false", why)                  # A twice in a row: the second press undoes the first
            self.assertEqual(got.get("auto-unit-stopped"), "false", why)
            self.assertTrue(got.get("tab-reread", "").startswith("true"), why)
            self.assertEqual(got.get("unplug"), "-1 true", why)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
