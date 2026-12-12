#!/usr/bin/env python3
"""Render the Yeti Nano Voice tab in Custom (profile edited by hand): accent kept, gain rows without switch.
Usage: tests/render_yeti_custom_voice.py OUT.png. Fake helper, no device."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, stat, subprocess, sys, tempfile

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
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 760; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/YetiPage.qml")
    o = c.createObject(win.contentItem, { tab: 2, e: { id: "yeti", kind: "mic", name: "Yeti Nano" } })
    o.active = true
    Qt.callLater(function() { o.tab = 2; o.keyWant = "custom" })
    tm.start()
  }
  Timer { id: tm; interval: 2500; onTriggered: win.contentItem.grabToImage(function(res) { console.log("TONE " + o.tone + " effKey " + o.effKey); res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) }
}
'''
out = os.path.abspath(sys.argv[1])
d = tempfile.mkdtemp(prefix="yeti-voice.", dir="/dev/shm")
for x in ("Commons", "Ui", "services"):
    os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
for x in ("qml", "js", "assets", "shaders", "i18n"):
    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
# helpers: the real ones, except yeti-ctl, a fake that always answers the same Custom voice chain (no device, no write)
os.makedirs(os.path.join(d, "helpers"))
for x in os.listdir(os.path.join(ROOT, "helpers")):
    if x != "yeti-ctl":
        os.symlink(os.path.join(ROOT, "helpers", x), os.path.join(d, "helpers", x))
VS = {"ok": True, "active": True, "preset": "Custom", "presets": ["Voice", "Gaming", "Streaming", "Natural"], "lv2": {"present": True},
      "params": {"in_gain": 0, "out_gain": -0.04, "hpf_on": True, "hpf_freq": 80, "nr_on": True, "nr_vad": 60, "gate_on": True, "gate_thr": -50, "gate_release": 200,
                 "deess_on": True, "deess_freq": 6000, "deess_amt": 3, "comp_on": True, "comp_thr": -20, "comp_ratio": 3, "comp_makeup": 4, "comp_release": 200,
                 "lim_on": True, "lim_ceil": -1, "eq_on": True, "eq0": 2, "eq1": 0, "eq2": -1.5, "eq3": 3, "eq4": 1}}
p = os.path.join(d, "helpers", "yeti-ctl")
with open(p, "w") as f:
    f.write("#!/usr/bin/python3\nimport json\nprint(json.dumps(%r))\n" % (VS,))
os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
with open(os.path.join(d, "shell.qml"), "w") as f:
    f.write(QML.replace("@@OUT@@", out).replace("@@DIR@@", d))
env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
os.makedirs(env["HOME"])
r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
print("DONE" if "RESULT DONE" in r.stdout + r.stderr else (r.stdout + r.stderr)[-800:]); print([l for l in (r.stdout + r.stderr).splitlines() if "TONE" in l])
