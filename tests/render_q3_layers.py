#!/usr/bin/env python3
"""Render the Q3 Keys tab on layer 1 (Mac) and layer 2 (Mac Fn) with a FAKE keymap set on the page (no helper, no device):
no cut labels (MO1, NKRO), no layer-1 legends behind the transparent keys, hover label above its key.
Usage: tests/render_q3_layers.py OUT.png   Needs quickshell. Prints RESULT lines from the QML check."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, subprocess, sys, tempfile

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
import "js/q3keys.js" as QK
ShellRoot {
  id: sr
  property var win: null
  property var pgs: []
  function fake() {
    var km = [[], [], [], []]
    for (var l = 0; l < 4; l++) for (var r = 0; r < 6; r++) { km[l].push([]); for (var c = 0; c < 17; c++) km[l][r].push(l === 0 || l === 2 ? 0x04 + (r * 17 + c) % 26 : 1) }
    km[0][0][0] = 0x29; km[0][5][8] = 0x5101; km[0][5][9] = 0x5101
    km[1][5][8] = 0x5101; km[1][5][9] = 0x5101; km[1][0][2] = 0x5C14; km[1][0][3] = 0x5F80; km[1][1][1] = 0x5CC2; km[1][2][4] = 0x5F83
    return km
  }
  function find(it, prop) {
    for (var k = 0; k < it.children.length; k++) { var x = it.children[k]; if (x[prop] !== undefined) return x; var r = find(x, prop); if (r) return r }
    return null
  }
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.fragmentShader !== undefined && c.source && c.source.source !== undefined && String(c.source.source).indexOf("assets") >= 0) {
        c.visible = false
        Qt.createQmlObject('import QtQuick; Image { smooth: true; mipmap: true }', c.parent, "img")
        var im = c.parent.children[c.parent.children.length - 1]
        im.x = c.x; im.y = c.y; im.width = c.width; im.height = c.height; im.z = c.z; im.source = c.source.source }
      else { if (c.fragmentShader !== undefined) c.visible = false; plain(c) } }
  }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 1640; color: "#14141a" }', sr, "win")
    var comp = Qt.createComponent("qml/Q3Page.qml")
    for (var i = 0; i < 2; i++) {
      var o = comp.createObject(win.contentItem, { y: i * 820, width: 1144, height: 810, e: { id: "q3", kind: "keyboard", name: "Keychron Q3", detected: true, link: "usb" } })
      o.keymap = fake(); o.lyr = i; o.loaded = true; pgs.push(o)
    }
    tm.start()
  }
  function all(it, out) { for (var k = 0; k < it.children.length; k++) { out.push(it.children[k]); all(it.children[k], out) } return out }
  // the floating key labels (chip of the selected key, tooltip of the hovered one): radius 9, one Text child
  function labels(pg) { return all(pg, []).filter(x => x.visible && x.radius === 9 && x.height <= 26 && x.children.length === 1 && x.children[0].text !== undefined) }
  function check(name, ok, got) { console.log("RESULT " + (ok ? "OK " : "FAIL ") + name + " " + got) }
  function one(name, want) {
    var l = labels(pgs[1]), lg = find(pgs[1], "ownHov")
    check(name + " one label", l.length === 1 && l[0].children[0].text === want, JSON.stringify(l.map(x => x.children[0].text)))
    for (var i = 0; i < l.length; i++) { var p = l[i].mapToItem(lg, 0, 0)
      check(name + " inside frame", p.x >= -4 && p.y >= -4 && p.x + l[i].width <= lg.width + 4 && p.y + l[i].height <= lg.height + 4, Math.round(p.x) + "," + Math.round(p.y)) }
  }
  Timer { id: tm; interval: 1500; onTriggered: {
    for (var i = 0; i < 2; i++) { plain(pgs[i]); find(pgs[i], "hovKey").hovKey = i === 0 ? "0,0" : "0,2" }
    ta.start() } }
  Timer { id: ta; interval: 400; onTriggered: {
    one("hover other key", QK.legend(0x5C14).full)
    find(pgs[1], "hovKey").hovKey = ""; tb.start() } }
  Timer { id: tb; interval: 400; onTriggered: {
    one("selected only", "Transparent · same as base layer")
    // every piece of every key (the ISO enter has two) carries a legend
    var lg = find(pgs[1], "ownHov")
    var empty = all(lg, []).filter(x => x.elide === Text.ElideNone && x.scale !== undefined && x.text !== undefined && (!x.visible || x.text === ""))
    check("no key without legend", empty.length === 0, empty.length)
    find(pgs[1], "hovKey").hovKey = "0,0"; t2.start() } }
  Timer { id: t2; interval: 600; onTriggered: win.contentItem.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) }
}
'''
out = os.path.abspath(sys.argv[1])
d = tempfile.mkdtemp(prefix="q3-layers.", dir="/dev/shm")
for x in ("Commons", "Ui", "services"):
    os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
with open(os.path.join(d, "shell.qml"), "w") as f:
    f.write(QML.replace("@@OUT@@", out))
env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
os.makedirs(env["HOME"])
r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
o = r.stdout + r.stderr
lines = [l[l.index("RESULT"):] for l in o.splitlines() if "RESULT" in l]
print("\n".join(lines) if lines else o[-1500:])
sys.exit(0 if "RESULT DONE" in lines and not any("FAIL" in l for l in lines) else 1)
