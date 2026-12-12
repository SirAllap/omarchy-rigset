"""Render the four System audio states offscreen (quickshell, fixture data) to PNG files.
Usage: python3 -I tests/render_sysaudio.py OUTDIR   -> OUTDIR/{out-locked,sound-locked,out-open,sound-open}.png (1128 x 748)
Needs quickshell + /usr/share/omarchy/shell. Not a unittest: it makes pictures to compare with the mockups."""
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
  property string outDir: "@OUT@"
  property var presets: ["flat", "gaming", "music", "movie", "voice_clarity"]
  property var pset: ({ pre: 0, bass: 3, eq_on: true, eq0: 1.5, eq1: -1, eq2: -1.5, eq3: 1, eq4: 3, lim_on: true, lim_ceil: -1, bal: 0 })
  property var flatP: ({ pre: 0, bass: 0, eq_on: true, eq0: 0, eq1: 0, eq2: 0, eq3: 0, eq4: 0, lim_on: false, lim_ceil: -1, bal: 0 })
  property var gamingP: ({ pre: 0, bass: 0, eq_on: true, eq0: -3, eq1: -2, eq2: 0, eq3: 3, eq4: 2.5, lim_on: true, lim_ceil: -1, bal: 0 })
  property var presetP: ({ flat: flatP, gaming: gamingP, music: pset })
  property var sinksLocked: [
    { name: "bluez_output.AC.1", label: "WH-1000XM4", desc: "WH-1000XM4", default: true, vol: 62, mute: false, ports: [], active_port: "" },
    { name: "alsa_output.analog", label: "Desk speakers", desc: "Desk speakers", alc: true, vol: 40, mute: false, ports: [{ n: "analog-output-lineout", d: "Line Out · analog" }], active_port: "analog-output-lineout" },
    { name: "alsa_output.usb-Yeti", label: "Yeti X", desc: "Yeti X", vol: 55, mute: false, ports: [], active_port: "" },
    { name: "alsa_output.hdmi", label: "Studio monitor", desc: "Studio monitor", vol: 70, mute: false, ports: [], active_port: "" } ]
  property var sinksOpen: [
    { name: "bluez_output.AC.1", label: "WH-1000XM4", desc: "WH-1000XM4", vol: 62, mute: false, ports: [], active_port: "" },
    { name: "alsa_output.analog", label: "Desk speakers", desc: "Desk speakers", alc: true, vol: 40, mute: false, ports: [{ n: "analog-output-lineout", d: "Line Out · analog" }], active_port: "analog-output-lineout" },
    { name: "alsa_output.usb-Yeti", label: "Yeti X", desc: "Yeti X", vol: 55, mute: false, ports: [], active_port: "" },
    { name: "alsa_output.hdmi", label: "Studio monitor", desc: "Studio monitor", vol: 70, mute: false, ports: [], active_port: "" },
    { name: "rigset_output", label: "Rigset Output", desc: "Rigset Output", chain: true, default: true, vol: 40, mute: false, ports: [], active_port: "" } ]
  property var cases: [
    { n: "out-locked", tab: 0, st: { ok: true, default: "bluez_output.AC.1", sinks: sinksLocked, jack: { plugged: false }, autoswitch: { active: false },
        chain: { active: false, default: false, preset: "flat", presets: presets, target: "bluez_output.AC.1", params: pset, bypassed: true, lv2: { present: true },
          lock: { device: "bluez_output.AC.1", bluetooth: true, shape: false, locked: true } } } },
    { n: "sound-locked", tab: 1, st: null },
    { n: "out-open", tab: 0, st: { ok: true, default: "rigset_output", sinks: sinksOpen, jack: { plugged: false }, autoswitch: { active: false },
        chain: { active: true, default: true, preset: "music", presets: presets, target: "alsa_output.analog", params: pset, lv2: { present: true },
          lock: { device: "alsa_output.analog", bluetooth: false, shape: false, locked: false } } } },
    { n: "sound-open", tab: 1, st: null },
    // chain off, curve flat: the Flat card is marked by its values; then Gaming is clicked (the card is marked by its values, no bubble)
    { n: "sound-flat-off", tab: 1, st: { ok: true, default: "alsa_output.analog", sinks: sinksOpen, jack: { plugged: false }, autoswitch: { active: false },
        chain: { active: false, default: false, preset: "flat", presets: presets, target: "alsa_output.analog", params: flatP, preset_params: presetP, lv2: { present: true },
          lock: { device: "alsa_output.analog", bluetooth: false, shape: false, locked: false } } } },
    { n: "sound-gaming", tab: 1, st: { ok: true, default: "rigset_output", sinks: sinksOpen, jack: { plugged: false }, autoswitch: { active: false },
        chain: { active: true, default: true, preset: "gaming", presets: presets, target: "alsa_output.analog", params: gamingP, preset_params: presetP, lv2: { present: true },
          lock: { device: "alsa_output.analog", bluetooth: false, shape: false, locked: false } } } }
  ]
  property int ci: 0
  property var win: null
  property var pg: null
  property var bg: null
  Timer { id: tm; interval: 700; onTriggered: sr.step() }
  function next() {
    if (win) { win.destroy(); win = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var cs = cases[ci]
    win = Qt.createQmlObject('import QtQuick.Window; Window { width: 1128; height: 748; visible: true; color: "#14151c" }', sr, "w")
    var comp = Qt.createComponent("qml/SystemAudioPage.qml")
    if (comp.status !== 1) { console.log("RESULT load " + comp.errorString()); Qt.quit(); return }
    var base = cs.n.indexOf("locked") >= 0 ? 0 : (cs.n === "sound-open" || cs.n === "out-open" ? 2 : (cs.st ? ci : 2))
    bg = Qt.createQmlObject('import QtQuick; import "qml"; Rectangle { width: 1128; height: 748; color: Th.bg1 }', win.contentItem, "bg")
    pg = comp.createObject(bg, { xm4Id: "xm4", y: 0, st: cases[base].st })
    pg.xm = (base === 0) ? { ok: true, mode: "ambient", codec: "LDAC", stc: false, eq: { preset: "bright", bass: 2, bands: [3, -1, 0, 2.5, 3] } } : null
    pg.tab = cs.tab
    tm.interval = 700
    tm.start()
  }
  function step() {
    var n = cases[ci].n
    bg.grabToImage(function(r) { console.log("RESULT " + n + " saved=" + r.saveToFile(outDir + "/" + n + ".png")); ci++; next() })
  }
  Component.onCompleted: next()
}
'''


def main(out):
    os.makedirs(out, exist_ok=True)
    d = tempfile.mkdtemp(prefix="sa-render.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "helpers"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        # the software offscreen backend has no ShaderEffect: the preview draws the photo plain (no photo-blend shader)
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        # no translator offscreen: the five preset names come from the English catalogue
        th = os.path.join(d, "qml", "Th.qml")
        t = open(th).read().replace("function t(key) {", 'function t(key) { if (key.indexOf("audio.preset.") === 0) { const n = key.slice(13); return n === "voice_clarity" ? "Voice clarity" : n.charAt(0).toUpperCase() + n.slice(1) }', 1)
        open(th, "w").write(t)
        with open(os.path.join(d, "qml", "DevicePhoto.qml"), "w") as f:
            f.write("import QtQuick\nItem { id: p\n property url source\n property real tone: 0\n property bool blend: true\n property bool rainbow: false\n readonly property var opBox: [0, 0, 1, 1]\n readonly property real opW: 1\n readonly property real opH: 1\n property color tint: \"transparent\"\n property int fillMode: Image.PreserveAspectFit\n property bool asynchronous: false\n property int sourceWidth: 0\n property int sourceHeight: 0\n readonly property alias status: img.status\n readonly property alias paintedWidth: img.paintedWidth\n readonly property alias paintedHeight: img.paintedHeight\n implicitWidth: img.implicitWidth\n implicitHeight: img.implicitHeight\n default property alias content: over.data\n Image { id: img; anchors.fill: parent; source: p.source; fillMode: p.fillMode; smooth: true; opacity: 0.9; sourceSize.height: p.sourceHeight }\n Item { id: over; anchors.fill: parent } }\n")
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@OUT@", os.path.realpath(out)))
        env = qs_env(**({"QT_QUICK_BACKEND": os.environ["SA_BACKEND"]} if os.environ.get("SA_BACKEND") else {}))
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(120, proc.kill); t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT " in l or os.environ.get("SA_VERBOSE") or "Error" in l or "ReferenceError" in l or "TypeError" in l:
                    print(l)
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel(); proc.kill(); proc.wait()
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/dev/shm/sa-render")
