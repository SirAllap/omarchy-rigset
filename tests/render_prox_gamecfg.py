#!/usr/bin/env python3
"""Render the per-game editor (PRO X > Profiles & Games > Acme Arena) with a fake rigset-ctl (no HID, no device):
the full card at 1128 x 748 with the editor open (header below the tabs, own chip active in the left strip), 600 DPI default stage, side buttons F and E, the action picker open on button 4, scrolled to the end.
Usage: tests/render_prox_gamecfg.py OUT.png"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, stat, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import test_prox_gamecfg as t  # noqa: E402

ROOT = os.path.realpath(os.path.join(HERE, ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var st: null
  property var cv: null
  property var ed: null
  property int sel0: -2
  property var win: null
  function find(it, prop) {
    if (it[prop] !== undefined && it.children !== undefined && it.children.length >= 0 && it.toString().indexOf(prop === "editRule" ? "ProfilesPage" : "RuleEditor") === 0) return it
    for (var k = 0; k < it.children.length; k++) { var r = find(it.children[k], prop); if (r) return r }
    return null
  }
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.source !== undefined && /dither|glow|halo|refl|shadow/.test(String(c.source)) && c.fragmentShader === undefined) { c.visible = false; continue }
      if (c.fragmentShader !== undefined && c.source && c.source.source !== undefined && String(c.source.source).indexOf("assets") >= 0) {
        c.visible = false
        Qt.createQmlObject('import QtQuick; Image { smooth: true; mipmap: true }', c.parent, "img")
        var im = c.parent.children[c.parent.children.length - 1]
        im.x = c.x; im.y = c.y; im.width = c.width; im.height = c.height; im.z = c.z; im.source = c.source.source
      } else { var ts = c.toString(); if (c.blurEnabled !== undefined || c.fragmentShader !== undefined || ts.indexOf("Glow") === 0 || ts.indexOf("DeviceFx") === 0 || ts.indexOf("ShaderEffect") >= 0) c.visible = false; else plain(c) } }
  }
  function walk(it, f) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; f(c); walk(c, f) } }
  function shown(c, root) { for (var a = c; a && a !== root; a = a.parent) if (!a.visible || a.opacity < 0.05) return false; return true }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: @@W@@; height: @@H@@; color: "#14141a" }', sr, "win")
    st = Qt.createComponent("qml/Store.qml").createObject(win.contentItem, { hasData: true, deviceName: "G PRO X SUPERLIGHT", battery: 80, dpi: 800, rate: 1, onboard: false, cur: 0, dpiMin: 100, dpiMax: 25600, perm: "ok", spec: { model: "G PRO X SUPERLIGHT" } })
    st.refreshAll()
    tm.start()
  }
  Timer { id: tm; interval: 1500; onTriggered: {
    st.apps = [{ name: "Acme Arena", match: "acmearena", cls: "acmearena", by: "class", icon: "", enabled: true, dpi: 0, rate: 0, slot: 4, cfg: st.fullCfg(null) }]
    st.ruleEdit(0, { dpi: [400, 600, 1600, 3200, 6400], stage: 1 })
    st.ruleEdit(0, { button: { index: 3, act: { kind: "key", mod: 0, key: 9 } } })
    st.ruleEdit(0, { button: { index: 4, act: { kind: "key", mod: 0, key: 8 } } })
    cv = Qt.createComponent("qml/CardView.qml").createObject(win.contentItem, { st: st, width: @@W@@, height: @@H@@, receiverPresent: true, tab: 2 })
    tm2.start() } }
  Timer { id: tm2; interval: 700; onTriggered: {
    var pg = find(cv, "editRule")
    pg.editRule = 0
    tm3.start() } }
  Timer { id: tm3; interval: 700; onTriggered: {
    ed = find(cv, "bodyBottom")
    // nothing clicked: the editor opens on button 4 with the picker already shown
    tm3b.start() } }
  Timer { id: tm3b; interval: 500; onTriggered: {
    var pk = null
    sr.walk(ed, function(c) { if (c.reset !== undefined && c.assigned !== undefined) pk = c })
    var cat = "@@CAT@@"
    sr.sel0 = ed.sel
    if (cat === "key") { pk.cat = "key"; pk.capUsage = 8; pk.capLabel = "E" } else pk.cat = cat
    tm4.start() } }
  Timer { id: tm4; interval: 900; onTriggered: {
    var flick = null, picker = null
    sr.walk(ed, function(c) { if (c.contentY !== undefined && c.contentHeight !== undefined && !flick) flick = c; if (c.reset !== undefined && c.assigned !== undefined) picker = c })
    flick.contentY = Math.max(0, flick.contentHeight - flick.height)
    tm5.start() } }
  Timer { id: tm5; interval: 500; onTriggered: {
    var flick = null, picker = null, back = null, bad = []
    sr.walk(ed, function(c) { if (c.contentY !== undefined && c.contentHeight !== undefined && !flick) flick = c; if (c.reset !== undefined && c.assigned !== undefined) picker = c })
    var root = win.contentItem
    var fb = flick.mapToItem(root, 0, 0), pb = picker.mapToItem(root, 0, 0), eb = ed.mapToItem(root, 0, 0)
    var top = 1e9
    sr.walk(ed, function(c) {
      if (!sr.shown(c, root) || c.width <= 0) return
      var isText = c.truncated !== undefined && c.text !== undefined && c.text !== ""
      if (isText && c.truncated && String(c.text).indexOf("\u2026") < 0) bad.push("elided:" + String(c.text).substring(0, 20))
    })
    var out = []
    var pr = { x: pb.x, y: pb.y, r: pb.x + picker.width, b: pb.y + picker.height }
    sr.walk(picker, function(c) {
      if (!sr.shown(c, root) || c.width <= 0 || c.height <= 0) return
      if (c.parent === picker && c.width === picker.width && c.height === picker.height && c.color !== undefined && c.children.length === 0) return   // Surf's drop shadow
      for (var a = c.parent; a && a !== picker; a = a.parent) if (a.clip) return
      var m = c.mapToItem(root, 0, 0)
      if (m.x < pr.x - 0.5 || m.y < pr.y - 0.5 || m.x + c.width > pr.r + 0.5 || m.y + c.height > pr.b + 0.5) out.push(String(c).split("(")[0] + "@" + Math.round(m.x - pr.x) + "," + Math.round(m.y - pr.y) + " " + Math.round(c.width) + "x" + Math.round(c.height))
    })
    var hdr = null
    sr.walk(ed, function(c) { if (c.text === "Back" && c.primary !== undefined) hdr = c })
    var hb = hdr ? hdr.mapToItem(root, 0, 0) : { y: -1 }
    console.log("RESULT METRICS " + JSON.stringify({ headerY: hb.y, flickTop: fb.y, flickBottom: fb.y + flick.height, pickerBottom: pb.y + picker.height, pickerTop: pb.y,
      contentH: flick.contentHeight, flickH: flick.height, pickerShown: picker.visible, sel0: sr.sel0, capturing: picker.capturing, cat: picker.cat, outside: out, pickerH: picker.height, bad: bad, footerY: @@H@@ - 22 - 17 }))
    plain(cv)
    root.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) } }
}
'''
out = os.path.abspath(sys.argv[1])
W, H = os.environ.get("CARD_W", "1128"), os.environ.get("CARD_H", "748")
CAT = sys.argv[2] if len(sys.argv) > 2 else "key"
d = tempfile.mkdtemp(prefix="prox-gamecfg.", dir="/dev/shm")
for x in ("Commons", "Ui", "services"):
    os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
for x in ("qml", "js", "assets", "shaders", "i18n"):
    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
os.mkdir(os.path.join(d, "helpers"))
fake = os.path.join(d, "helpers", "rigset-ctl")
open(fake, "w").write(t.FAKE)
os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@W@@", W).replace("@@H@@", H).replace("@@OUT@@", out).replace("@@CAT@@", CAT))
env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"),
           FAKE_STATE=os.path.join(d, "state.json"), FAKE_INIT=json.dumps(t.INIT), REAL_CTL=os.path.join(ROOT, "helpers", "rigset-ctl"))
os.makedirs(env["HOME"])
r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
text = r.stdout + r.stderr
for l in text.splitlines():
    if "RESULT METRICS" in l:
        print(l.split("RESULT ", 1)[1])
print("DONE" if "RESULT DONE" in text else text[-800:])
