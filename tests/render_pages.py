#!/usr/bin/env python3
"""Render pages offscreen (quickshell) at the real panel size, one PNG per case.
Usage: tests/render_pages.py OUT_DIR CASES.json
CASES = [{"n": name, "c": "qml/Foo.qml" or "tests/fixtures/qml/Foo.qml", "p": {props}, "tab": 0}]
Plain Image instead of the photo shader, backdrop shaders hidden (no GPU offscreen). Needs quickshell."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: @@CASES@@
  property int ci: 0
  property var host: null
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
  Timer { id: tm; interval: 1200; onTriggered: sr.shot() }
  function nextCase() {
    if (pg) { pg.destroy(); win.destroy(); pg = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var cs = cases[ci]
    var comp = Qt.createComponent(cs.c, Component.PreferSynchronous)
    // sibling types of a mock resolve lazily over qs:@ - a first attempt may say "not a type": retry before giving up
    for (var tries = 0; comp.status === 3 && tries < 12; tries++) comp = Qt.createComponent(cs.c, Component.PreferSynchronous)
    if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ n: cs.n, error: comp.errorString() })); ci++; nextCase(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    host = win.contentItem
    var p = cs.p || {}
    p.active = true
    pg = comp.createObject(host, p)
    if (cs.tab !== undefined) pg.tab = cs.tab
    tm.start()
  }
  function shot() {
    plain(pg)
    host.grabToImage(function(res) { res.saveToFile("@@DIR@@/" + cases[ci].n + ".png"); console.log("RESULT " + JSON.stringify({ n: cases[ci].n, ok: true })); ci++; nextCase() })
  }
  Component.onCompleted: nextCase()
}
'''


def main():
    out_dir, cases = os.path.abspath(sys.argv[1]), json.load(open(sys.argv[2]))
    os.makedirs(out_dir, exist_ok=True)
    d = tempfile.mkdtemp(prefix="pages.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@CASES@@", json.dumps(cases)).replace("@@DIR@@", out_dir))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(120, proc.kill)
        t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).strip()
                    print(l)
                    if l == "DONE":
                        break
        finally:
            t.cancel()
            proc.kill()
            proc.wait()
        # the grab is transparent where the panel is: lay it on the dark panel colour so the PNG reads like the screen
        from PIL import Image
        for c in cases:
            f = os.path.join(out_dir, c["n"] + ".png")
            if os.path.exists(f):
                im = Image.open(f).convert("RGBA")
                bg = Image.new("RGBA", im.size, (20, 20, 26, 255))
                bg.alpha_composite(im)
                bg.convert("RGB").save(f)
    finally:
        shutil.rmtree(d, ignore_errors=True)


main()
