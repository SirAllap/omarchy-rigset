#!/usr/bin/env python3
"""First run of a stranger: plugin folder io.github.sirallap.rigset, empty HOME, no supported device, no ddcutil / bluez / audio tools on PATH.
Loads the All page (AllHome) offscreen, prints its facts and saves a PNG. The panel itself needs the parent shell, AllHome is the page it opens on.
Usage: python3 -I tests/render_first_run.py OUT.png   (prints "RESULT {json}" and any QML warning as "QMLLOG ...")"""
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
  property var win: null
  property var pg: null
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/AllHome.qml")
    if (c.status !== 1) { console.log("RESULT " + JSON.stringify({ error: c.errorString() })); Qt.quit(); return }
    pg = c.createObject(win.contentItem, { opened: true, active: true, devs: [], st: ({}), width: 1128, height: 692 })
    tm.start()
  }
  function texts(it, out) {
    if (it.text !== undefined && it.visible && String(it.text) !== "") out.push(String(it.text))
    for (var k = 0; k < it.children.length; k++) texts(it.children[k], out)
    return out
  }
  Timer { id: tm; interval: 2500; onTriggered: {
    var t = sr.texts(sr.pg, [])
    win.contentItem.grabToImage(function(r) {
      console.log("RESULT " + JSON.stringify({ saved: r.saveToFile("@@OUT@@"), empty: sr.pg.empty, texts: t })); Qt.quit() }) } }
}
'''


def main():
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.dirname(out), exist_ok=True)
    d = tempfile.mkdtemp(prefix="first-run.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        plug = os.path.join(d, "plugins", "io.github.sirallap.rigset"); os.makedirs(plug)
        for x in ("qml", "js", "assets", "shaders", "i18n", "helpers"):
            os.symlink(os.path.join(ROOT, x), os.path.join(plug, x))
        # the shell loads the plugin by its folder: shell.qml sits in it, the shell dirs next to it
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(plug, x))
        bare = os.path.join(d, "bin"); os.makedirs(bare)
        os.symlink(shutil.which("python3"), os.path.join(bare, "python3"))
        with open(os.path.join(plug, "shell.qml"), "w") as fh:
            fh.write(QML.replace("@@OUT@@", out))
        home = os.path.join(d, "home"); os.makedirs(home)
        run = os.path.join(d, "run"); os.makedirs(run, mode=0o700)
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"), XDG_CACHE_HOME=os.path.join(home, ".cache"),
                     XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_RUNTIME_DIR=run, PATH=bare + ":" + os.path.dirname(shutil.which("quickshell")) , BORNE_FAKE="1", FBP_FAKE="1")
        proc = subprocess.Popen([shutil.which("quickshell"), "-p", os.path.join(plug, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(60, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT " in l:
                    print(re.sub(r".*RESULT ", "RESULT ", l)); break
                if re.search(r"WARN|ERROR|Error|TypeError|ReferenceError|is not a type|not installed", l):
                    print("QMLLOG " + l)
        finally:
            t.cancel(); proc.kill(); proc.wait()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if os.path.exists(out):  # the grab is transparent where the panel is: lay it on the dark panel colour
        from PIL import Image
        im = Image.open(out).convert("RGBA"); bg = Image.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(out)


main()
