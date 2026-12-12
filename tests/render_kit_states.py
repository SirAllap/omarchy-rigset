#!/usr/bin/env python3
"""Render the shared control kit in its six states (idle / applying / saved / failed / disabled / absent), offscreen, one sheet.
Usage: tests/render_kit_states.py OUT.png. Fake write functions, no device. The same kit rows every page of every device uses."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var states: ["idle", "applying", "saved", "failed", "disabled", "absent"]
  property var win: null
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1960; height: 760; color: "#14141a" }', sr, "win")
    var ap = Qt.createComponent("qml/ApplyState.qml").createObject(win.contentItem, { savedMs: 600000, failMs: 600000 })
    for (var s = 0; s < 6; s++) {
      var st = states[s], x = 20 + (s % 3) * 650, y = 20 + Math.floor(s / 3) * 370
      var col = Qt.createQmlObject('import QtQuick; import "qml"; Column { spacing: 14; width: 620 }', win.contentItem, "col")
      col.x = x; col.y = y
      Qt.createQmlObject('import QtQuick; import "qml"; PText { text: "' + st.toUpperCase() + '"; color: Th.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 2 }', col, "h")
      var defs = [
        ['KitSegRow', '{ label: "Mode"; model: ["A", "B", "C"]; values: [1, 2, 3]; value: 2 }'],
        ['KitToggleRow', '{ label: "Switch"; value: 1 }'],
        ['KitSliderRow', '{ label: "Level"; from: 0; to: 100; value: 40 }'],
        ['KitStagePicker', '{ values: [400, 800, 1600, 3200]; value: 800 }']]
      for (var i = 0; i < defs.length; i++) {
        var key = st + i
        var o = Qt.createQmlObject('import QtQuick; import "qml"; ' + defs[i][0] + ' ' + defs[i][1].replace("{", "{ key: \"" + key + "\"; ap: sr.ap" + s + "; write: function(n, v, d) { return true }; absent: " + (st === "absent") + "; disabled: " + (st === "disabled") + ";"), col, "r")
      }
      if (st === "applying") for (var i2 = 0; i2 < 5; i2++) ap.begin(st + i2)
      if (st === "saved") for (var i3 = 0; i3 < 5; i3++) { ap.begin(st + i3); ap.ok(st + i3) }
      if (st === "failed") for (var i4 = 0; i4 < 5; i4++) { ap.begin(st + i4); ap.fail(st + i4, "Not saved") }
      if (st === "absent") Qt.createQmlObject('import QtQuick; import "qml"; PText { text: "nothing is drawn: the device has no such feature"; color: Th.mu; px: 12.5; font.weight: Font.Normal }', col, "n")
    }
    sr.ap = ap
    tm.start()
  }
  property var ap: null
  property var ap0: ap; property var ap1: ap; property var ap2: ap; property var ap3: ap; property var ap4: ap; property var ap5: ap
  Timer { id: tm; interval: 1500; onTriggered: win.contentItem.grabToImage(function(res) { res.saveToFile("@@OUT@@"); console.log("RESULT DONE"); Qt.quit() }) }
}
'''
def main():
    out = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kit-sheet.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@OUT@@", out))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        from PIL import Image
        im = Image.open(out).convert("RGBA"); bg = Image.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(out)
        print("saved", out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
