#!/usr/bin/env python3
"""Render the MX Keys Mini page with a fake helper that says "asleep": Keys tab (cover spans the page) and Backlight tab (cover on the controls column).
Usage: tests/render_keys_asleep.py OUT.png. Fake helper, no device."""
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
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 1520; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/MxKeysPage.qml")
    for (var i = 0; i < 2; i++) {
      var o = c.createObject(win.contentItem, { tab: i, y: i * 770, logiHelper: "@@DIR@@/off/logi-ctl", e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } })
      o.active = true
    }
    tm.start()
  }
  Timer { id: tm; interval: 2500; onTriggered: win.contentItem.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) }
}
'''
out = os.path.abspath(sys.argv[1])
d = tempfile.mkdtemp(prefix="keys-asleep.", dir="/dev/shm")
for x in ("Commons", "Ui", "services"):
    os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
os.makedirs(os.path.join(d, "off"))
p = os.path.join(d, "off", "logi-ctl")
with open(p, "w") as f:
    f.write("#!/usr/bin/python3\nimport sys, json\nif sys.argv[1:2] == ['serve']: sys.exit(2)\nprint(json.dumps({'ok': False, 'online': False, 'code': 'offline', 'error': 'fake: asleep'}))\n")
os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
with open(os.path.join(d, "shell.qml"), "w") as f:
    f.write(QML.replace("@@OUT@@", out).replace("@@DIR@@", d))
env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
os.makedirs(env["HOME"])
r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
print("DONE" if "RESULT DONE" in r.stdout + r.stderr else (r.stdout + r.stderr)[-800:])
