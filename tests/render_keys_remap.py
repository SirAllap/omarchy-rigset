#!/usr/bin/env python3
"""Render the MX Keys Mini Keys tab with a fake logi-ctl (tests/fake/logi-ctl, no device): F7 Emoji selected, shared action picker open.
Usage: tests/render_keys_remap.py OUT.png [key-id] [--hover] [--combo]"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, subprocess, sys, tempfile

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var pg: null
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
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 770; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/MxKeysPage.qml")
    pg = c.createObject(win.contentItem, { tab: 0, logiHelper: "@@FAKE@@", hyprCmd: ["@@HYPR@@", "-j", "binds"], remapHelper: "", e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } })
    pg.active = true
    tm.start()
  }
  Timer { id: tm; interval: 2500; onTriggered: { pg.selId = "@@KEY@@"; if (@@COMBO@@) pg.remapPicker.cat = "combo"; if (@@HOVER@@) pg.hovId = "@@KEY@@"; tm2.start() } }
  Timer { id: tm2; interval: 700; onTriggered: { plain(pg); win.contentItem.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) } }
}
'''
out = os.path.abspath(sys.argv[1])
key = next((a for a in sys.argv[2:] if not a.startswith("--")), "emo")
d = tempfile.mkdtemp(prefix="keys-remap.", dir="/dev/shm")
for x in ("Commons", "Ui", "services"):
    os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
with open(os.path.join(d, "shell.qml"), "w") as f:
    f.write(QML.replace("@@OUT@@", out).replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/logi-ctl")).replace("@@HYPR@@", os.path.join(ROOT, "tests/fake/hyprctl")).replace("@@COMBO@@", "true" if "--combo" in sys.argv else "false").replace("@@KEY@@", key).replace("@@HOVER@@", "true" if "--hover" in sys.argv else "false"))
env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"), FAKE_LOG=os.path.join(d, "calls.log"))
os.makedirs(env["HOME"])
r = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
print("DONE" if "RESULT DONE" in r.stdout + r.stderr else (r.stdout + r.stderr)[-800:])
