#!/usr/bin/env python3
"""Accent scope: switching the PRO X profile (Th.prof) must not recolour the panel. Renders the rail, an Auto toggle, a primary button and a PRO X swatch
with Speed (yellow) active, and prints the fixed accent Th.c before and after the switch. Fake only. Usage: python3 -I tests/render_accent_scope.py OUTDIR"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from render_settings import STUB, ROOT, SHELL  # noqa: E402

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property string before: ""
  Component.onCompleted: { Th.prof = 1; t1.start() }
  Timer { id: t1; interval: 600; onTriggered: { sr.before = "" + Th.c + "," + Th.pc; Th.prof = 3; t2.start() } }
  // the scene is built AFTER the switch (Speed active): the panel pieces must still wear the fixed accent, only the swatch the PRO X tone
  Timer { id: t2; interval: 900; onTriggered: {
      console.log("RESULT before=" + sr.before + " after=" + Th.c + "," + Th.pc)
      win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 520; height: 240; color: "#14141a" }', sr, "win")
      var devs = [{ id: "prox", kind: "mouse", name: "Logitech PRO X", short: "PRO X", detected: true, link: "wireless" }]
      var st = Qt.createQmlObject('import QtQuick; QtObject { property bool hasData: true; property int cur: 3 }', sr, "st")
      var rc = Qt.createComponent("qml/DevRail.qml")
      if (rc.status !== 1) { console.log("RESULT ERR " + rc.errorString()); Qt.quit(); return }
      rc.createObject(win.contentItem, { x: 0, y: 0, width: 520, devs: devs, cur: "sysaudio", st: st })
      Qt.createQmlObject('import QtQuick; import "qml"; Row { x: 24; y: 90; spacing: 18; Component.onCompleted: Th.prof = 3; Tog { on: true } Btn { primary: true; text: "Request support" } Rectangle { width: 150; height: 28; radius: 8; color: Th.pc; Text { anchors.centerIn: parent; text: "PRO X: Speed"; color: "#000" } } }', win.contentItem, "row")
      t3.start()
  } }
  Timer { id: t3; interval: 700; onTriggered: {
      win.contentItem.grabToImage(function(r) { console.log("RESULT saved " + r.saveToFile("@@OUT@@/accent-scope.png")); console.log("RESULT DONE"); Qt.quit() })
  } }
}
'''

def main():
    out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
    d = tempfile.mkdtemp(prefix="accent-scope.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.makedirs(os.path.join(d, "helpers")); os.makedirs(os.path.join(d, "bin")); os.makedirs(os.path.join(d, "stub"))
        for x in os.listdir(os.path.join(ROOT, "helpers")):
            p = os.path.join(d, "helpers", x)
            if x.endswith(".json"):
                os.symlink(os.path.join(ROOT, "helpers", x), p)
            else:
                open(p, "w").write(STUB if x == "rigset-ctl" else "#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        for x in ("wpctl", "pw-dump", "pactl", "bluetoothctl", "ddcutil", "udevadm"):
            p = os.path.join(d, "bin", x); open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        home = os.path.join(d, "home"); os.makedirs(os.path.join(home, ".local/state/io.github.sirallap.rigset"))
        from PIL import Image as _I
        icon = os.path.join(d, "acmearena.png")
        from PIL import ImageDraw as _D
        _im = _I.new("RGBA", (64, 64), (0, 190, 230, 255)); _dr = _D.Draw(_im)
        _dr.ellipse((12, 12, 52, 52), fill=(255, 255, 255, 255)); _dr.rectangle((0, 0, 64, 8), fill=(10, 10, 20, 255)); _im.save(icon)
        if os.environ.get("REAL_ICON"): shutil.copy(os.environ["REAL_ICON"], icon)  # a real cached app icon (read-only lookup) instead of the fake one
        sd = os.path.join(home, ".local/state/io.github.sirallap.rigset")
        open(os.path.join(sd, "appwatch-status.json"), "w").write('{"running": true, "devices": {"mx-master": {"present": true, "rule": "Kitty", "last": null}}}')
        open(os.path.join(sd, "apps.json"), "w").write('{"mx-master": [{"name": "Kitty", "match": "^kitty$", "by": "class", "enabled": true, "icon": "%s"}]}' % icon)
        open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@OUT@@", out))
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"), STUB_DIR=os.path.join(d, "stub"), PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT" in l or "Error" in l:
                    print(l[-300:])
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        f = os.path.join(out, "accent-scope.png")
        if os.path.exists(f):
            im = _I.open(f).convert("RGBA"); bg = _I.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(f)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
