#!/usr/bin/env python3
"""Render KitKeymap and KitKeyPicker offscreen with a fake split keyboard and a fake key catalog (no device).
Usage: tests/render_kit_keymap.py OUTDIR  -> OUTDIR/keymap.png (all), keymap_only.png, picker.png. Exits 1 on any QML error."""
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var km: null
  property var kp: null
  property var kp2: null
  function half(x0, mirror) {
    var out = []
    for (var r = 0; r < 3; r++) for (var c = 0; c < 6; c++) out.push({ x: x0 + c, y: r + (c === 0 ? 0.3 : (c === 5 ? 0.3 : (c === 3 ? -0.15 : 0))), w: 1, h: 1, r: 0, row: r, col: c + (mirror ? 8 : 0), enc: -1, dir: 0 })
    out.push({ x: x0 + 2.5, y: 3.4, w: 1, h: 1, r: 0, row: 3, col: 0, enc: -1, dir: 0 })
    var a1 = mirror ? -15 : 15, a2 = mirror ? -30 : 30
    var tx1 = mirror ? x0 + 1.2 : x0 + 3.8, tx2 = mirror ? x0 - 0.1 : x0 + 5.1
    out.push({ x: tx1, y: 3.5, w: 1, h: 1, r: a1, rx: tx1 + 0.5, ry: 3.5, row: 3, col: 1, enc: -1, dir: 0 })
    out.push({ x: tx2, y: 3.8, w: 1, h: 1.5, r: a2, rx: tx2 + 0.5, ry: 3.8, row: 3, col: 2, enc: -1, dir: 0 })
    return out
  }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; import "qml"; Window { visible: true; width: 1100; height: 1180; color: "#14141a" }', sr, "win")
    Qt.createQmlObject('import QtQuick; Rectangle { anchors.fill: parent; color: "#14141a" }', win.contentItem, "bg")
    var keys = half(0, false).concat(half(8, true))
    keys.push({ x: 6, y: 0.2, w: 1, h: 1, r: 0, row: 0, col: 6, enc: 0, dir: 0 })
    keys.push({ x: 7, y: 0.2, w: 1, h: 1, r: 0, row: 0, col: 7, enc: 0, dir: 1 })
    keys.push({ x: 6, y: 1.6, w: 1, h: 1, r: 0, row: 1, col: 6, enc: 1, dir: 0 })
    keys.push({ x: 7, y: 1.6, w: 1, h: 1, r: 0, row: 1, col: 7, enc: 1, dir: 1 })
    var labels = [], marks = []
    var names = ["Esc", "Q", "W", "E", "R", "T", "Tab", "A", "S", "D", "F", "G", "Shift", "Z", "X", "C", "V", "B", "Ctrl", "Space", "Enter", "Bksp", "Mouse wheel up", "LT 3\nEsc", "MO 1", "LT 2\nSpace", "Vol up"]
    for (var i = 0; i < keys.length; i++) {
      var n = names[i % names.length]
      labels.push(i % 7 === 3 ? "LT 3\n" + n : (i % 11 === 5 ? "Layer\nTransparent" : n))
      marks.push(i === 4 ? "applying" : (i === 9 ? "saved" : (i === 14 ? "failed" : "")))
    }
    var kc = Qt.createComponent("qml/KitKeymap.qml")
    if (kc.status !== 1) console.log("ERROR " + kc.errorString())
    km = kc.createObject(win.contentItem, { x: 20, y: 20, width: 1060, height: 560, keys: keys, labels: labels, marks: marks, selected: 7 })
    km.picked.connect(function (i) { console.log("picked " + i) })
    var cats = [
      { id: "basic", name: "Basic", codes: [] }, { id: "layers", name: "Layers", codes: [] },
      { id: "media", name: "Media", codes: [] }, { id: "mouse", name: "Mouse", codes: [] }, { id: "macro", name: "Macro", codes: [] }]
    for (var c = 4; c < 4 + 40; c++) cats[0].codes.push(c)
    for (var c2 = 100; c2 < 130; c2++) cats[1].codes.push(c2)
    for (var c3 = 200; c3 < 212; c3++) cats[2].codes.push(c3)
    var desc = function (code) {
      if (code < 44) return { s: String.fromCharCode(61 + code), l: "Letter " + String.fromCharCode(61 + code) }
      if (code < 200) return { s: "MO " + (code - 100), l: "Momentary layer " + (code - 100) }
      return { s: code % 2 ? "Vol up" : "Mute", l: "Media key number " + code + " (long name for the hover line)" }
    }
    var p1 = Qt.createComponent("qml/KitKeyPicker.qml")
    if (p1.status !== 1) console.log("ERROR " + p1.errorString())
    kp = p1.createObject(win.contentItem, { x: 20, y: 600, width: 1060, height: 240, cats: cats, describe: desc, current: 8 })
    kp.hoverCode = 205
    kp.chosen.connect(function (c) { console.log("chosen " + c) })
    kp2 = p1.createObject(win.contentItem, { x: 20, y: 860, width: 520, height: 150, cats: cats, describe: desc, current: 110 })
    kp2.tab = 1
    var kp3 = p1.createObject(win.contentItem, { x: 560, y: 860, width: 520, height: 150, cats: cats, describe: desc, current: -1 })
    kp3.query = "mo 1"
    tm.start()
  }
  Timer { id: tm; interval: 1500; onTriggered: win.contentItem.grabToImage(function (res) {
    res.saveToFile("@@OUT@@")
    km.grabToImage(function (r2) { r2.saveToFile("@@DIR@@/keymap_only.png"); kp.grabToImage(function (r3) { r3.saveToFile("@@DIR@@/picker.png"); console.log("RESULT DONE"); Qt.quit() }) })
  }) }
}
'''
def main():
    outdir = os.path.abspath(sys.argv[1]); os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, "keymap.png")
    d = tempfile.mkdtemp(prefix="kit-keymap.", dir="/dev/shm")
    bad = []
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@OUT@@", out).replace("@@DIR@@", outdir))
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        done = False
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if os.environ.get("RENDER_DEBUG"): print(l)
                if re.search(r"ERROR|TypeError|ReferenceError|is not a type|Cannot read|Unable to assign|not installed", l):
                    bad.append(l)
                if "RESULT DONE" in l:
                    done = True; break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        if not done: bad.append("render did not finish")
        if done: print("saved", out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if bad:
        print("\n".join(bad)); sys.exit(1)
main()
