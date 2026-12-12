"""System audio > Output: every art on the big card and in the 'Switch output' rows keeps the aspect ratio of its file (no stretching),
is drawn by an image item that IS the painted rectangle (the effect samples it, so a letterboxed item would be squeezed), is
centred in one fixed box and reads about the same size across devices. HUAWEI FreeBuds Pro has its art (no icon-in-a-circle).
Loads the page offscreen (quickshell) with fake outputs; skipped without quickshell. Also checks the PRO X All-card grain is one pass."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from qs_env import qs_env  # noqa: E402

SHELL = "/usr/share/omarchy/shell"
HAVE = bool(shutil.which("quickshell")) and os.path.isdir(SHELL)

SINKS = [
    {"name": "alsa_output.pci-0000_00_1f.3.analog-stereo", "label": "PC audio", "default": False},
    {"name": "alsa_output.usb-Blue_Microphones_Yeti_Nano-00.analog-stereo", "label": "Yeti Nano", "default": False},
    {"name": "bluez_output.AA_BB_CC_00_00_01.1", "label": "HUAWEI FreeBuds Pro", "default": False},
    {"name": "bluez_output.AA_BB_CC_00_00_02.1", "label": "WH-1000XM4", "default": False},
    {"name": "bluez_output.AA_BB_CC_00_00_03.1", "label": "ATH-M50xBT2", "default": False},
]
ART = {"Yeti Nano": "yeti-art.png", "HUAWEI FreeBuds Pro": "huawei-art.png", "WH-1000XM4": "xm4-art.png", "ATH-M50xBT2": "ath-art.png"}

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var sinks: @@SINKS@@
  property int ci: 0
  property var win: null
  property var pg: null
  function walk(it, f) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; f(c); walk(c, f) } }
  function shown(c) { for (var p = c; p; p = p.parent) if (p.visible === false) return false; return true }
  function snap(tag) {
    var out = []
    walk(pg, function(c) {
      if ((c.objectName === "bigArt" || c.objectName === "thumbArt") && shown(c)) {
        var fx = null
        walk(c, function(d) { if (d.colorizationColor !== undefined && d.source) fx = d })
        out.push({ tag: tag, kind: c.objectName, src: String(c.source).split("/").pop(), iw: c.implicitWidth, ih: c.implicitHeight, w: c.width, h: c.height, x: c.x, y: c.y,
                   pw: c.parent.width, ph: c.parent.height, op: c.opBox, fxw: fx ? fx.width : -1, fxh: fx ? fx.height : -1, srcw: fx ? fx.source.width : -1, srch: fx ? fx.source.height : -1 })
      }
    })
    var icons = 0
    walk(pg, function(c) { if (c.name !== undefined && c.size === 120 && shown(c)) icons++ })
    console.log("RESULT " + JSON.stringify({ tag: tag, arts: out, bigIcons: icons }))
  }
  Timer { id: tm; interval: 900; onTriggered: { snap(sinks[ci].label); ci++; next() } }
  function next() {
    if (ci >= sinks.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var st = { ok: true, default: sinks[ci].name, sinks: sinks.map(function(s, i) { return { name: s.name, label: s.label, default: i === ci, vol: 50, mute: false, ports: [], active_port: "", alc: false } }), chain: null }
    pg.st = st
    tm.start()
  }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    var comp = Qt.createComponent("qml/SystemAudioPage.qml", Component.PreferSynchronous)
    for (var t = 0; comp.status === 3 && t < 12; t++) comp = Qt.createComponent("qml/SystemAudioPage.qml", Component.PreferSynchronous)
    if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ error: comp.errorString() })); Qt.quit(); return }
    pg = comp.createObject(win.contentItem, {})
    next()
  }
}
'''


def run():
    d = tempfile.mkdtemp(prefix="sysart.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@SINKS@@", json.dumps(SINKS)))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, proc.kill)
        t.start()
        res, out = {}, []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
                out.append(l)
                m = re.search(r"RESULT (\{.*\})", l)
                if m:
                    o = json.loads(m.group(1))
                    res[o.get("tag", "error")] = o
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel()
            proc.kill()
        return res, out
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(HAVE, "needs quickshell and /usr/share/omarchy/shell")
class SysAudioArtAspect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.out = run()

    def test_every_art_keeps_its_aspect_and_fits_the_box(self):
        from PIL import Image
        seen = set()
        areas = {}
        for label, art in ART.items():
            o = self.res.get(label)
            self.assertIsNotNone(o, (label, [l for l in self.out if "RESULT" in l or "rror" in l][-5:]))
            big = [a for a in o["arts"] if a["kind"] == "bigArt"]
            self.assertEqual(len(big), 1, (label, "no big art"))
            iw, ih = Image.open(os.path.join(ROOT, "assets", "art", art)).size
            for a in o["arts"]:
                if a["src"] == art:
                    seen.add((label, a["kind"]))
                    aspect = iw / ih
                    self.assertGreater(a["w"], 1, a)
                    self.assertAlmostEqual(a["w"] / a["h"], aspect, delta=aspect * 0.01, msg=("stretched", a))
                    self.assertAlmostEqual(a["iw"] / a["ih"], aspect, delta=aspect * 0.01, msg=("decoded stretched", a))
                    # the drawn effect and the image item it samples are the same rectangle: no second fit
                    self.assertAlmostEqual(a["fxw"], a["w"], delta=1.0, msg=a)
                    self.assertAlmostEqual(a["fxh"], a["h"], delta=1.0, msg=a)
                    self.assertAlmostEqual(a["srcw"], a["fxw"], delta=1.0, msg=("letterboxed source", a))
                    self.assertAlmostEqual(a["srch"], a["fxh"], delta=1.0, msg=("letterboxed source", a))
                    # the opaque part stays inside its box
                    ox0, oy0, ox1, oy1 = a["op"]
                    self.assertGreaterEqual(a["x"] + a["w"] * ox0, -0.5, a)
                    self.assertLessEqual(a["x"] + a["w"] * ox1, a["pw"] + 0.5, a)
                    self.assertGreaterEqual(a["y"] + a["h"] * oy0, -0.5, a)
                    self.assertLessEqual(a["y"] + a["h"] * oy1, a["ph"] + 0.5, a)
                    if a["kind"] == "bigArt":
                        areas[label] = a["w"] * (ox1 - ox0) * a["h"] * (oy1 - oy0)
        self.assertEqual(len(seen), 8, seen)            # 4 devices x (big card + row thumbnail)
        self.assertLess(max(areas.values()) / min(areas.values()), 2.2, areas)   # about the same visual size

    def test_prox_card_grain_is_one_device_pixel_pass(self):
        s = open(os.path.join(ROOT, "qml", "DevArt.qml")).read()
        self.assertEqual(s.count("art/prox-art.png"), 1)
        self.assertNotIn("hero-grain.png", s)
        self.assertNotIn("GrainArt {", s)
        self.assertNotIn("pic.width < 250", s)


if __name__ == "__main__":
    unittest.main()
