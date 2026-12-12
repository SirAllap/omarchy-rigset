#!/usr/bin/env python3
"""Render the All page in Edit layout offscreen (fake devices, fake tools): title clear of the handle, every row whole above
the Hidden bar, size menu as a popover. Usage: tests/render_all_edit.py OUT.png [--menu ID]"""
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
  property var home: null
  Component.onCompleted: {
    var devs = [
      { id: "mxm", kind: "mouse", name: "Logitech MX Master 3", short: "MX Master", detected: true, link: "bluetooth", power: { pct: 74, level: "", state: "battery" } },
      { id: "mxk", kind: "keyboard", name: "Logitech MX Keys Mini", short: "MX Keys Mini", detected: true, link: "bluetooth", power: { pct: 61, level: "", state: "battery" } },
      { id: "xm4", kind: "headphones", name: "WH-1000XM4", detected: true, link: "bluetooth", power: { pct: 88, level: "", state: "battery" } },
      { id: "yeti", kind: "mic", name: "Yeti Nano", detected: true, link: "usb" },
      { id: "q3", kind: "keyboard", name: "Keychron Q3", detected: true, link: "usb" },
      { id: "mon", kind: "monitor", name: "MPG 321UX OLED", short: "MPG 321UX", detected: true, link: "display", brightness: 60 } ]
    var st = Qt.createQmlObject('import QtQuick; QtObject { property bool hasData: false; property bool connected: false; property bool asleep: false; property int battery: -1; property bool charging: false; property int cur: -1; property bool auto: false; property bool autoLive: false; property var apps: []; property string perm: "ok"; property bool micMuted: false; function profileName(i) { return "" } function lastDpi() { return 0 } function lastHz() { return 0 } }', sr, "st")
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 804; color: "#14141a" }', sr, "win")
    var c = Qt.createComponent("qml/AllHome.qml")
    if (c.status !== 1) { console.log("RESULT ERR " + c.errorString()); Qt.quit(); return }
    home = c.createObject(win.contentItem, { y: 56, opened: true, st: st, devs: devs, visible: true })
    tm.start()
  }
  Timer { id: tm; interval: 2500; onTriggered: { sr.home.toggleEdit(); tm2.start() } }
  Timer { id: tm2; interval: 1800; onTriggered: { @@MENU@@; tm3.start() } }
  Timer { id: tm3; interval: 1200; onTriggered: {
      console.log("RESULT INFO ch=" + sr.home.ch + " rows=" + sr.home.packed.rows + " flickH=" + (sr.home.height - sr.home.gridY - sr.home.trayRoom) + " ids=" + JSON.stringify(sr.home.shownIds))
      win.contentItem.grabToImage(function(res) { console.log("RESULT SAVE " + res.saveToFile("@@OUT@@")); console.log("RESULT DONE"); Qt.quit() }) } }
}
'''

def main():
    out = os.path.abspath(sys.argv[1])
    menu = sys.argv[sys.argv.index("--menu") + 1] if "--menu" in sys.argv else ""
    d = tempfile.mkdtemp(prefix="all-edit.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        # fake tools: every helper answers nothing; no real device is read or written
        os.makedirs(os.path.join(d, "helpers")); os.makedirs(os.path.join(d, "bin"))
        for x in os.listdir(os.path.join(ROOT, "helpers")):
            p = os.path.join(d, "helpers", x)
            if x.endswith(".json"):
                os.symlink(os.path.join(ROOT, "helpers", x), p)
            else:
                open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        for x in ("wpctl", "pw-dump", "pactl", "bluetoothctl", "ddcutil", "python3", "udevadm"):
            p = os.path.join(d, "bin", x); open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        home = os.path.join(d, "home"); sd = os.path.join(home, ".local/state/io.github.sirallap.rigset"); os.makedirs(sd)
        lay = {"order": ["top:hand", "top:live", "top:needs", "mxk", "mon", "xm4", "yeti", "q3"], "hidden": ["yeti"], "auto": False,
               "sizes": {"top:hand": "W", "top:live": "S", "mxk": "W", "mon": "F", "xm4": "S", "yeti": "S", "q3": "W"}}
        json.dump(lay, open(os.path.join(sd, "bento.json"), "w"))
        mcode = ("sr.home.menuId = \"%s\"" % menu) if menu else "0"
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@OUT@@", out).replace("@@MENU@@", mcode))
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"), PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
                if "RESULT" in l and "DONE" not in l:
                    print(l.strip()[-300:])
        finally:
            t.cancel(); proc.kill(); proc.wait()
        from PIL import Image
        im = Image.open(out).convert("RGBA"); bg = Image.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(out)
        print("saved", out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
