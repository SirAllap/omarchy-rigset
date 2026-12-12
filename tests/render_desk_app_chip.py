#!/usr/bin/env python3
"""Render the All desk with a fake app profile live (AcmeArena focused): no 'Live / Auto DPI' tile, the PRO X card chip shows the app icon + name,
the MX Master chip shows its live per-app rule, and the freed slot is filled (no hole). Fake helpers and files only: no device is read or written.
Usage: python3 -I tests/render_desk_app_chip.py OUTDIR   -> OUTDIR/desk-app-chip.png, prints RESULT lines (tests/test_desk_app_chip.py reads them)"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from render_settings import STUB, ROOT, SHELL  # noqa: E402

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var home: null
  property var fst: null
  property var real: null
  Component.onCompleted: {
    var devs = [
      { id: "prox", kind: "mouse", name: "Logitech PRO X", short: "PRO X", detected: true, link: "wireless", power: { pct: 80, level: "", state: "battery" } },
      { id: "mxm", kind: "mouse", name: "Logitech MX Master 3", short: "MX Master", detected: true, link: "bluetooth", power: { pct: 74, level: "", state: "battery" } },
      { id: "xm4", kind: "headphones", name: "WH-1000XM4", detected: true, link: "bluetooth", power: { pct: 88, level: "", state: "battery" } },
      { id: "q3", kind: "keyboard", name: "Keychron Q3", detected: true, link: "usb" } ]
    // the real Store computes the accent from the icon (cyan with a white and a dark mark); the desk reads a fake mouse state that delegates accentOf to it
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 804; color: "#14141a" }', sr, "win")
    var sc = Qt.createComponent("qml/Store.qml")
    if (sc.status !== 1) { console.log("RESULT ERR " + sc.errorString()); Qt.quit(); return }
    sr.real = sc.createObject(win.contentItem, { apps: [{ name: "AcmeArena", match: "acmearena", enabled: true, icon: "@@ICON@@" }] })
    var st = fst = Qt.createQmlObject('import QtQuick; QtObject { property var real: null; property bool hasData: true; property bool connected: true; property bool asleep: false; property int battery: 80; property bool charging: false; property int cur: 1; property bool auto: true; property bool autoLive: true; property int liveApp: 0; property var apps: real.apps; property string perm: "ok"; property bool micMuted: false; function accentOf(i) { return real.accentOf(i) } function profileName(i) { return "" } function lastDpi() { return 800 } function lastHz() { return 1000 } }', sr, "st")
    st.real = sr.real
    var c = Qt.createComponent("qml/AllHome.qml")
    if (c.status !== 1) { console.log("RESULT ERR " + c.errorString()); Qt.quit(); return }
    home = c.createObject(win.contentItem, { y: 56, opened: true, st: st, devs: devs, visible: true })
    t1.start()
  }
  Timer { id: t1; interval: 2500; onTriggered: {
      var ids = home.tiles.map(function(t) { return t.id }).join(",")
      var labels = home.topList.map(function(m) { return m.label }).join("|")
      var px = home.info(home.devs[0], "L").mode, mx = home.info(home.devs[1], "L").mode
      var cells = 0; var sz = { S: 1, W: 2, T: 2, L: 4, F: 4 }
      for (var i = 0; i < home.shownIds.length; i++) cells += sz[home.sizesEff[home.shownIds[i]]]
      console.log("RESULT tiles=" + ids + " labels=" + labels + " prox=" + (px ? px.text : "-") + " proximg=" + (px ? px.img : "-") + " tone=" + home.info(home.devs[0], "L").tone + " mx=" + (mx ? mx.text : "-") + " cells=" + cells + " rows=" + home.packed.rows + " cols=" + home.cols)
      win.contentItem.grabToImage(function(r) { console.log("RESULT saved " + r.saveToFile("@@OUT@@/desk-app-chip.png")); sr.fst.autoLive = false; t2.start() })
  } }
  Timer { id: t2; interval: 600; onTriggered: { var m = home.info(home.devs[0], "L").mode; console.log("RESULT idle prox=" + (m ? m.text : "-")); console.log("RESULT DONE"); Qt.quit() } }
}
'''

def main():
    out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
    d = tempfile.mkdtemp(prefix="desk-app-chip.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.makedirs(os.path.join(d, "helpers")); os.makedirs(os.path.join(d, "bin")); os.makedirs(os.path.join(d, "stub"))
        for x in os.listdir(os.path.join(ROOT, "helpers")):
            p = os.path.join(d, "helpers", x)
            if x.endswith(".json"):
                os.symlink(os.path.join(ROOT, "helpers", x), p)
            else:
                open(p, "w").write(STUB if x == "rigset-ctl" else "#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        for x in ("wpctl", "pw-dump", "pactl", "bluetoothctl", "ddcutil", "udevadm"):
            p = os.path.join(d, "bin", x); open(p, "w").write("#!/bin/sh\nexit 0\n"); os.chmod(p, 0o755)
        home = os.path.join(d, "home"); os.makedirs(os.path.join(home, ".local/state/io.github.sirallap.rigset"))
        from PIL import Image as _I
        icon = os.path.join(d, "acmearena.png")
        from PIL import ImageDraw as _D
        _im = _I.new("RGBA", (64, 64), (0, 190, 230, 255)); _dr = _D.Draw(_im)
        _dr.ellipse((12, 12, 52, 52), fill=(255, 255, 255, 255)); _dr.rectangle((0, 0, 64, 8), fill=(10, 10, 20, 255)); _im.save(icon)
        if os.environ.get("REAL_ICON"): shutil.copy(os.environ["REAL_ICON"], icon)  # a real cached app icon (read-only lookup) instead of the fake one
        sd = os.path.join(home, ".local/state/io.github.sirallap.rigset")
        open(os.path.join(sd, "appwatch-status.json"), "w").write('{"running": true, "devices": {"mx-master": {"present": true, "rule": "Kitty", "last": null}}}')
        open(os.path.join(sd, "apps.json"), "w").write('{"mx-master": [{"name": "Kitty", "match": "^kitty$", "by": "class", "enabled": true, "icon": "%s"}]}' % icon)
        open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@OUT@@", out).replace("@@ICON@@", icon))
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"), STUB_DIR=os.path.join(d, "stub"), PATH=os.path.join(d, "bin") + ":" + os.environ["PATH"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT" in l or "Error" in l:
                    print(l[-300:])
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        f = os.path.join(out, "desk-app-chip.png")
        if os.path.exists(f):
            im = _I.open(f).convert("RGBA"); bg = _I.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(f)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
