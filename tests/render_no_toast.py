"""Render two pages with a FAILED write shown on the clicked control (no floating bubble), offscreen, fixture data.
Usage: python3 -I tests/render_no_toast.py OUT.png -> one image, two pages side by side:
  left  = System audio > Sound, the Rigset Output switch failed (full error inline + Retry)
  right = ATH-M50xBT2 > Connection, the Codec pick failed (full error inline + Retry), AAC dimmed with its reason.
Fake helpers only (every helper in the plugin is replaced by a stub that answers an error); no device is touched."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
QML = r'''
import QtQuick
import QtQuick.Window
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var pset: ({ pre: 0, bass: 3, eq_on: true, eq0: 1.5, eq1: -1, eq2: -1.5, eq3: 1, eq4: 3, lim_on: true, lim_ceil: -1, bal: 0 })
  property var sinks: [
    { name: "alsa_output.analog", label: "Desk speakers", desc: "Desk speakers", vol: 40, mute: false, ports: [], active_port: "" },
    { name: "rigset_output", label: "Rigset Output", desc: "Rigset Output", chain: true, default: false, vol: 40, mute: false, ports: [], active_port: "" } ]
  property var stSound: ({ ok: true, default: "alsa_output.analog", sinks: sinks, jack: { plugged: false }, autoswitch: { active: false },
    chain: { active: false, default: false, preset: "music", presets: ["flat", "gaming", "music"], target: "alsa_output.analog", params: pset, preset_params: ({ music: pset }), lv2: { present: true },
      lock: { device: "alsa_output.analog", bluetooth: false, shape: false, locked: false } } })
  property var btFix: ({ ok: true, address: "AA:BB:CC:DD:EE:FF", connected: true, name: "Headphones", battery: 80, card: "bluez_card.x", active: "ldac", active_label: "LDAC",
    codecs: [{ id: "sbc", label: "SBC", active: false }, { id: "ldac", label: "LDAC", active: true }], missing: [{ id: "aac", label: "AAC", reason: "AAC is not offered by this Bluetooth link" }],
    ldac: { offered: true, quality: "auto", options: ["auto", "hq", "sq", "mq"], readback: false }, lowlat: { target: "sbc", on: false, restore: "" }, latency_ms: 120, services: [], service_names: [], firmware: "" })
  property var win: null
  property var bgA: null
  property var bgB: null
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 2272; height: 748; visible: true; color: "#14151c" }', sr, "w")
    bgA = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { width: 1128; height: 748; color: Th.bg1 }', win.contentItem, "a")
    bgB = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { x: 1144; width: 1128; height: 748; color: Th.bg1 }', win.contentItem, "b")
    var ca = Qt.createComponent("qml/SystemAudioPage.qml"), cb = Qt.createComponent("qml/Atm50Page.qml")
    if (ca.status !== 1 || cb.status !== 1) { console.log("RESULT load " + ca.errorString() + cb.errorString()); Qt.quit(); return }
    var a = ca.createObject(bgA, { xm4Id: "", y: 0, st: stSound })
    a.tab = 1
    var b = cb.createObject(bgB, { y: 0, active: false, e: { id: "ath", kind: "headphones", name: "ATH-M50xBT2", short: "ATH-M50xBT2", address: "AA:BB:CC:DD:EE:FF" }, bt: btFix })
    b.tab = 1
    fail.pa = a; fail.pb = b
    fail.start()
  }
  Timer { id: fail; interval: 500; property var pa; property var pb
    onTriggered: {
      pa.applier.failMs = 600000; pb.applier.failMs = 600000
      pa.applier.begin("chain", function() {}); pa.applier.fail("chain", "Sound server did not answer (pactl timed out after 5 s)")
      pb.applier.begin("codec", function() {}); pb.applier.fail("codec", "LDAC is in use by WH-1000XM4. Disconnect it or pick another codec.")
      shot.start()
    } }
  Timer { id: shot; interval: 900; onTriggered: win.contentItem.grabToImage(function(r) { console.log("RESULT saved=" + r.saveToFile("@OUT@")); console.log("RESULT DONE"); Qt.quit() }) }
}
'''


def main(out):
    out = os.path.abspath(out)
    d = tempfile.mkdtemp(prefix="no-toast.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        os.mkdir(os.path.join(d, "helpers"))
        for f in os.listdir(os.path.join(ROOT, "helpers")):      # every helper is a stub: nothing reaches a device
            p = os.path.join(d, "helpers", f)
            if os.path.isfile(os.path.join(ROOT, "helpers", f)):
                with open(p, "w") as fh:
                    fh.write('#!/bin/sh\necho \'{"ok": false, "error": "fake helper"}\'\n')
                os.chmod(p, 0o755)
        # the software offscreen backend has no ShaderEffect: the photo is drawn plain
        with open(os.path.join(d, "qml", "DevicePhoto.qml"), "w") as fh:
            fh.write("import QtQuick\nItem { id: p\n property url source\n property real tone: 0\n property bool blend: true\n property bool rainbow: false\n readonly property var opBox: [0, 0, 1, 1]\n readonly property real opW: 1\n readonly property real opH: 1\n property color tint: \"transparent\"\n property int fillMode: Image.PreserveAspectFit\n property bool asynchronous: false\n property int sourceWidth: 0\n property int sourceHeight: 0\n readonly property alias status: img.status\n readonly property alias paintedWidth: img.paintedWidth\n readonly property alias paintedHeight: img.paintedHeight\n implicitWidth: img.implicitWidth\n implicitHeight: img.implicitHeight\n default property alias content: over.data\n Image { id: img; anchors.fill: parent; source: p.source; fillMode: p.fillMode; smooth: true; opacity: 0.9; sourceSize.height: p.sourceHeight }\n Item { id: over; anchors.fill: parent } }\n")
        with open(os.path.join(d, "shell.qml"), "w") as fh:
            fh.write(QML.replace("@OUT@", out))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(120, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT " in l or "ReferenceError" in l or "TypeError" in l or "Error" in l:
                    print(l)
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/dev/shm/no-toast.png")
