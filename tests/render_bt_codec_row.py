#!/usr/bin/env python3
"""Render BtCodecRow offscreen on the fake bt-ctl (tests/fake/bt-ctl): the XM4-like device (no LDAC) with AAC held by another device,
first idle (mark + "used by" line), then with the inline confirm open. Usage: tests/render_bt_codec_row.py OUT.png"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  Component.onCompleted: {
    var win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 660; height: 400; color: "#14141a" }', sr, "win")
    var o = Qt.createComponent("qml/BtCodecRow.qml").createObject(win.contentItem, { x: 20, y: 20, address: "11:22:33:44:55:66", helperPath: "@@FAKE@@", active: true })
    o.updated.connect(function(r) { o.bt = r })
    var o2 = Qt.createComponent("qml/BtCodecRow.qml").createObject(win.contentItem, { x: 20, y: 190, address: "11:22:33:44:55:66", helperPath: "@@FAKE@@", active: true })
    o2.updated.connect(function(r) { o2.bt = r })
    tm.start()
    sr.o = o; sr.o2 = o2; sr.win = win
  }
  property var o: null
  property var o2: null
  property var win: null
  Timer { id: tm; interval: 2000; onTriggered: { sr.o2.setCodec(sr.o2.codecs.findIndex(function(x) { return x.id === "aac" })); sg.start() } }
  Timer { id: sg; interval: 600; onTriggered: sr.win.contentItem.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) }
}
'''
def main():
    out = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="bt-row.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "helpers", "tests"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@OUT@@", out).replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/bt-ctl")))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"),
                   FAKE_LOG=os.path.join(d, "log"), FAKE_STATE=os.path.join(d, "st.json"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        from PIL import Image
        im = Image.open(out).convert("RGBA"); bg = Image.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(out)
        print("saved", out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
