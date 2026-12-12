#!/usr/bin/env python3
"""Render the bar hover popup (TipCard) over a light and a dark wallpaper, fake devices only.
Usage: tests/render_bar_popup.py OUT.png  (offscreen quickshell). The popup window is swapped for a plain Item in a temp copy.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var walls: [{ n: "light", c: "#e9e4d8" }, { n: "dark", c: "#0d1117" }]
  property int ci: 0
  property var win: null
  property var devs: [
    { id: "xm4", name: "WH-1000XM4", short: "XM4", kind: "headphones", link: "bluetooth", detected: true, power: { pct: 80, level: "", state: "battery" } },
    { id: "ath", name: "LE_ATH-M50xBT2", short: "M50xBT2", kind: "headphones", link: "bluetooth", detected: true, power: { pct: 55, level: "", state: "battery" } },
    { id: "monitor", name: "MSI MPG 321UX OLED", short: "MPG 321UX", kind: "monitor", link: "display", detected: true, brightness: 40 },
    { id: "gone", name: "Ghost", short: "Ghost", kind: "mouse", link: "usb", detected: false } ]
  function next() {
    if (win) win.destroy()
    if (ci >= walls.length) { console.log("RESULT DONE"); Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; import QtQuick.Window; Window { visible: true; width: 520; height: 440 }', sr, "w")
    var bg = Qt.createQmlObject('import QtQuick; Rectangle { anchors.fill: parent; color: "' + walls[ci].c + '" }', win.contentItem, "bg")
    var comp = Qt.createComponent("qml/TipCard.qml")
    if (comp.status !== 1) { console.log("RESULT load " + comp.errorString()); Qt.quit(); return }
    var t = comp.createObject(bg, { devices: devs, ready: true, shown: true, x: 50, y: 12, position: "top" })
    tm.start()
  }
  Timer { id: tm; interval: 800; onTriggered: win.contentItem.grabToImage(function(r) { console.log("RESULT " + r.saveToFile("@@DIR@@/" + sr.walls[sr.ci].n + ".png")); sr.ci++; sr.next() }) }
  Component.onCompleted: next()
}
'''
def main():
    out = os.path.abspath(sys.argv[1]);
    d = tempfile.mkdtemp(prefix="barpop.", dir="/dev/shm"); fr = os.path.join(d, "frames"); os.makedirs(fr)
    try:
        for x in ("Commons", "Ui", "services"): os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "helpers"): os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        tp = os.path.join(d, "qml", "TipCard.qml"); s = open(tp).read()
        s = s.replace("PopupWindow {\n    id: win\n    visible: tip.shown && tip.ready && tip.target !== null\n    color: \"transparent\"\n    mask: Region {}\n", "Item {\n    id: win\n    x: 0; y: 0\n", 1)
        s = re.sub(r"    readonly property var barWin.*?\n    \}\n\n", "\n", s, count=1, flags=re.S)
        s = s.replace("Item {\n  id: tip", "Item {\n  id: tip\n  width: 520; height: 440", 1) if False else s
        open(tp, "w").write(s)
        with open(os.path.join(d, "qml", "DevicePhoto.qml"), "w") as f:
            f.write("import QtQuick\nItem { id: p\n property url source\n property real tone: 0\n property bool blend: true\n property bool rainbow: false\n readonly property var opBox: [0, 0, 1, 1]\n readonly property real opW: 1\n readonly property real opH: 1\n property color tint: \"transparent\"\n property int fillMode: Image.PreserveAspectFit\n property bool asynchronous: false\n property int sourceWidth: 0\n property int sourceHeight: 0\n readonly property alias status: img.status\n Image { id: img; anchors.fill: parent; source: p.source; fillMode: p.fillMode; smooth: true } }\n")
        with open(os.path.join(d, "shell.qml"), "w") as f: f.write(QML.replace("@@DIR@@", fr))
        env = qs_env()
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if os.environ.get("BP_VERBOSE") or "RESULT " in l or "Error" in l or "TypeError" in l or "ReferenceError" in l : print(l)
                if "RESULT DONE" in l: break
        finally: t.cancel(); proc.kill(); proc.wait()
        from PIL import Image
        a, b = Image.open(os.path.join(fr, "light.png")), Image.open(os.path.join(fr, "dark.png"))
        im = Image.new("RGB", (a.width + b.width, a.height)); im.paste(a, (0, 0)); im.paste(b, (a.width, 0)); im.save(out)
        print("OK", out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
