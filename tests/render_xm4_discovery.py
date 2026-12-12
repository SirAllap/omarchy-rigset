#!/usr/bin/env python3
"""Xm4Page Sound tab for a fresh install (offscreen, quickshell): three states the page gets from xm4-ctl on a headset
with no xm4-verified.json: checking (first probe running), absent (headset did not answer) and ready (answered).
Usage: tests/render_xm4_discovery.py OUT_DIR   Needs quickshell."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/xm4-discovery"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var e: ({ id: "xm4", kind: "headphones", name: "WH-1000XM4", detected: true, link: "bluetooth" })
  property var base: ({ ok: true, mode: "anc", battery: 80, ambient_level: 10, connected: true })
  property var eq: ({ preset: "off", bass: 0, bands: [0, 0, 0, 0, 0] })
  property var cases: [
    { n: "1-checking", tab: 0, st: Object.assign({}, base, { verified: ["mode", "level", "voice"], checking: ["dsee", "eq", "stc"], absent: [] }) },
    { n: "2-absent", tab: 0, st: Object.assign({}, base, { verified: ["mode", "level", "voice"], checking: [], absent: ["dsee", "eq"] }) },
    { n: "3-ready", tab: 0, st: Object.assign({}, base, { verified: ["mode", "level", "voice", "dsee", "eq", "eq_bands"], checking: [], absent: [], dsee: true, eq: eq }) },
    { n: "4-controls-checking", tab: 1, st: ctl },
    { n: "5-controls-absent", tab: 1, st: Object.assign({}, ctl, { checking: [], absent: ["stc", "stc_cfg", "wear"] }) } ]
  property var ctl: Object.assign({}, base, { verified: ["mode", "level", "voice"], checking: ["stc", "stc_cfg", "wear", "apo", "pressure", "optimizer", "touch", "vguide"], absent: [] })
  property int ci: 0
  property var win: null
  property var pg: null
  Timer { id: tm; interval: 900; onTriggered: sr.shot() }
  function nextCase() {
    if (pg) { pg.destroy(); win.destroy(); pg = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var comp = Qt.createComponent("qml/Xm4Page.qml")
    if (comp.status !== 1) { console.log("RESULT load " + comp.errorString()); Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 810; color: "#14141a" }', sr, "win")
    pg = comp.createObject(win.contentItem, { e: e, st: cases[ci].st, tab: cases[ci].tab })
    pg.width = 1144; pg.height = 810
    tm.start()
  }
  function shot() {
    win.contentItem.grabToImage(function(res) { res.saveToFile("@@DIR@@/" + cases[ci].n + ".png"); ci++; nextCase() })
  }
  Component.onCompleted: nextCase()
}
'''


def main():
    d = tempfile.mkdtemp(prefix="xm4disc.", dir="/dev/shm")
    os.makedirs(OUT, exist_ok=True)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@DIR@@", OUT))
        os.makedirs(os.path.join(d, "state"))
        env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "state"))
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(90, proc.kill); timer.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if "RESULT " in l:
                    print(re.sub(r".*RESULT ", "", l).strip())
                    if "DONE" in l or "load" in l: break
        finally:
            timer.cancel(); proc.kill(); proc.wait()
    finally:
        shutil.rmtree(d, ignore_errors=True)


main()
