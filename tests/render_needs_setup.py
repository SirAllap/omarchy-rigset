#!/usr/bin/env python3
"""Render the "Needs setup" strip (SetupNote) offscreen with fake data only: no helper runs, no click, no pkexec, no device.
Four rows: needs setup with the plan line (one button) | running (progress on the button) | failed (one sentence + Retry) | no automatic fix (AUR).
Usage: python3 -I tests/render_needs_setup.py OUT.png"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from render_settings import ROOT, SHELL  # noqa: E402

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 760; height: 520; color: "#14141a" }', sr, "win")
    function T(en, es) { return { en: en, es: es } }
    var lsp = { id: "pkg-lsp-lv2", what: T("Voice effects package (lsp-plugins-lv2)", "x"), level: "optional", ok: false, kind: "pkg", does: T("install lsp-plugins-lv2", "x"), degrades: T("voice effects are off", "x"), logged: false }
    var rnn = { id: "ladspa-rnnoise", what: T("Noise reduction plugin (RNNoise)", "x"), level: "optional", ok: false, kind: "user", does: T("download librnnoise_ladspa.so (no password)", "x"), degrades: T("noise reduction is off", "x"), logged: false }
    var rows = [
      { info: { device: "yeti", name: "Blue Yeti Nano", ok: false, steps: [
          { id: "udev-yeti", what: T("Permission to use the microphone knob and controls", "x"), level: "required", ok: false, kind: "file", does: T("give Rigset access to the Blue Yeti Nano", "x"), logged: false }, lsp, rnn ] }, st: "" },
      { info: { device: "mx-master", name: "Logitech MX Master 3", ok: false, steps: [
          { id: "udev-mx-master", what: T("Permission to talk to the mouse", "x"), level: "required", ok: false, kind: "file", does: T("give Rigset access to the Logitech MX Master 3", "x"), logged: false } ] }, st: "applying" },
      { info: { device: "yeti", name: "Blue Yeti Nano", ok: false, steps: [ lsp ] }, st: "failed", msg: "Cancelled. Nothing was changed." },
      { info: { device: "prox", name: "Logitech PRO X", ok: false, steps: [
          { id: "pkg-gpro-control", what: T("PRO X driver package (gpro-control, from the AUR)", "x"), level: "required", ok: false, kind: "manual", command: "yay -S gpro-control", logged: false } ] }, st: "" } ]
    var c = Qt.createComponent("qml/SetupNote.qml")
    if (c.status !== 1) { console.log("RESULT ERR " + c.errorString()); Qt.quit(); return }
    for (var i = 0; i < rows.length; i++) {
      var holder = Qt.createQmlObject('import QtQuick; Rectangle { color: "#1b1b24"; radius: 12 }', win.contentItem, "h" + i)
      holder.x = 10; holder.y = 10 + i * 126; holder.width = 740; holder.height = 116
      var o = c.createObject(holder, { info: rows[i].info, active: true })
      if (rows[i].st) { o.state = rows[i].st; o.msg = rows[i].msg || "" }
    }
    t1.start()
  }
  Timer { id: t1; interval: 1200; onTriggered: win.contentItem.grabToImage(function(r) { console.log("RESULT saved " + r.saveToFile("@@OUT@@")); Qt.quit() }) }
}
'''

def main():
    out = os.path.abspath(sys.argv[1]); os.makedirs(os.path.dirname(out), exist_ok=True)
    d = tempfile.mkdtemp(prefix="needs-setup.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "helpers"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        home = os.path.join(d, "home"); os.makedirs(os.path.join(home, ".local/state/io.github.sirallap.rigset"))
        with open(os.path.join(d, "shell.qml"), "w") as fh:
            fh.write(QML.replace("@@OUT@@", out))
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"))
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(60, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT" in l or "Error" in l or "ERROR" in l:
                    print(l[-300:])
                if "RESULT saved" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        from PIL import Image
        im = Image.open(out).convert("RGBA"); bg = Image.new("RGBA", im.size, (20, 20, 26, 255)); bg.alpha_composite(im); bg.convert("RGB").save(out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
main()
