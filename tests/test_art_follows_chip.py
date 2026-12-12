"""Every page and the All card draw the device art, its frosted body and its grain in the colour of the device's current mode:
the colour the mode chip uses (Th.mode(i)), live. Loads each page offscreen (quickshell) with a fake device in a non-default
mode and compares the art tone (DevArt.artTone, every FrostedBody / GrainArt tone) with the active chip's colour; the
All tile of the same mode gets the same colour. Fake devices only. Skipped without quickshell."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.realpath(os.path.join(HERE, ".."))
import sys  # noqa: E402
sys.path.insert(0, HERE)
from qs_env import qs_env  # noqa: E402

SHELL = "/usr/share/omarchy/shell"
HAVE = bool(shutil.which("quickshell")) and os.path.isdir(SHELL)

ATM_ADDR = "AA:BB:CC:11:22:33"
ATM_SINK = "bluez_output.AA_BB_CC_11_22_33.1"
CASES = [
    # n: name, c: page, e: fake device, p: props, post: JS run on the page (pg), idx: expected mode index (Th.mode(idx)); idx -1: the chip colour itself
    {"n": "xm4", "c": "Xm4Page", "e": {"id": "xm4", "kind": "headphones", "name": "WH-1000XM4", "link": "bluetooth"}, "p": {"st": {"ok": True, "mode": "off", "battery": 80}}, "idx": 2},
    {"n": "huawei", "c": "HuaweiFreeBudsProPage", "e": {"id": "huawei-freebuds-pro", "kind": "headphones", "name": "HUAWEI FreeBuds Pro", "link": "bluetooth"},
     "post": "pg.d = ({ mode: 'ambient', battery: 57, features: ['mode'] }); pg.loaded = true", "idx": 1},
    {"n": "huawei-anc", "c": "HuaweiFreeBudsProPage", "e": {"id": "huawei-freebuds-pro", "kind": "headphones", "name": "HUAWEI FreeBuds Pro", "link": "bluetooth"},
     "post": "pg.d = ({ mode: 'anc', battery: 57, features: ['mode'] }); pg.loaded = true", "idx": 0},
    {"n": "ath", "c": "Atm50Page", "e": {"id": "ath", "kind": "headphones", "name": "ATH-M50xBT2", "link": "bluetooth", "address": ATM_ADDR},
     "p": {"st": {"ok": True, "sinks": [{"name": ATM_SINK}], "chain": {"active": True, "default": True, "target": ATM_SINK, "preset": "music",
                                                                          "presets": ["flat", "gaming", "music", "movie", "voice_clarity"]}}}, "idx": 2},
    {"n": "yeti", "c": "YetiPage", "e": {"id": "yeti", "kind": "mic", "name": "Yeti Nano", "link": "usb"}, "post": "pg.keyWant = 'stream'", "idx": 2},
    {"n": "q3", "c": "Q3Page", "e": {"id": "q3", "kind": "keyboard", "name": "Keychron Q3", "link": "usb"}, "p": {"lyr": 2}, "idx": 2},
    {"n": "bcorne", "c": "Dh747BcornePage", "e": {"id": "dh747-bcorne", "kind": "keyboard", "name": "DH747 BCORNE", "link": "usb"},
     "post": "FxState.bcGame = false; Dh747Theme.follow = false; Dh747Theme.hue = 85; Dh747Theme.nSat = 255; pg.loaded = true; pg.d = ({ effect_id: 2, hue: 85, sat: 255, brightness: 80, layers: 6, map: [[]] })", "idx": -2, "wantJs": "Th.bcNormal"},
    {"n": "bcorne-follow", "c": "Dh747BcornePage", "e": {"id": "dh747-bcorne", "kind": "keyboard", "name": "DH747 BCORNE", "link": "usb"},
     "post": "FxState.bcGame = false; Dh747Theme.follow = true; pg.loaded = true; pg.d = ({ effect_id: 2, hue: 85, sat: 255, brightness: 80, layers: 6, map: [[]] })", "idx": -2, "wantJs": "Th.c"},
    {"n": "bcorne-gaming", "c": "Dh747BcornePage", "e": {"id": "dh747-bcorne", "kind": "keyboard", "name": "DH747 BCORNE", "link": "usb"},
     "post": "FxState.bcGame = true; pg.loaded = true; pg.d = ({ effect_id: 2, hue: 12, sat: 200, brightness: 80, layers: 6, map: [[]] })", "idx": -2, "wantJs": "Th.rainbowNow", "rainbow": True},
    {"n": "monitor", "c": "MonitorPage", "e": {"id": "mon", "kind": "monitor", "name": "MPG321UX OLED", "link": "display"},
     "post": "pg.st = ({ ok: true, mode: pg.modes[2].v, info: ({}) })", "idx": 2},
    {"n": "mxm", "c": "MxMasterPage", "e": {"id": "mxm", "kind": "mouse", "name": "MX Master 3", "link": "bluetooth"},
     "post": "var l = sr.find(pg, 'helperPath'); l.info = ({ ok: true, hosts: ({ current: 1, count: 3 }) }); l.loaded = true", "idx": 1},
    {"n": "mxk", "c": "MxKeysPage", "e": {"id": "mxk", "kind": "keyboard", "name": "MX Keys Mini", "link": "bluetooth"},
     "post": "var l = sr.find(pg, 'helperPath'); l.info = ({ ok: true, hosts: ({ current: 2, count: 3 }) }); l.loaded = true", "idx": 2},
    {"n": "basic", "c": "DevPage", "e": {"id": "kb", "kind": "keyboard", "name": "Acme Board", "link": "usb"}, "idx": -1},
    {"n": "sysaudio", "c": "SystemAudioPage", "e": {"id": "sysaudio", "kind": "system", "name": "System audio", "link": "internal"}, "idx": -1},
]
# the All tile of the same mode (FxState.mode = the index the page publishes)
TILES = [
    {"n": "huawei", "e": {"id": "huawei-freebuds-pro", "kind": "headphones", "name": "HUAWEI FreeBuds Pro", "link": "bluetooth", "detected": True}, "idx": 1},
    {"n": "xm4", "e": {"id": "xm4", "kind": "headphones", "name": "WH-1000XM4", "link": "bluetooth", "detected": True}, "idx": 2},
    {"n": "mxm", "e": {"id": "mxm", "kind": "mouse", "name": "MX Master 3", "link": "bluetooth", "detected": True}, "idx": 1},
    {"n": "monitor", "e": {"id": "mon", "kind": "monitor", "name": "MPG321UX OLED", "link": "display", "detected": True}, "idx": 2},
    {"n": "bcorne", "e": {"id": "dh747-bcorne", "kind": "keyboard", "name": "DH747 BCORNE", "link": "usb", "detected": True}, "idx": -2, "wantJs": "Th.rainbowNow", "rainbow": True},   # FxState.bcGame is still true
]

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: @@CASES@@
  property var tiles: @@TILES@@
  property int ci: 0
  property var win: null
  property var pg: null
  function find(it, prop) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c[prop] !== undefined) return c
      var r = find(c, prop); if (r) return r }
    return null
  }
  function walk(it, f) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; f(c); walk(c, f) } }
  function hex(c) { c = Qt.color(c); return String(Qt.rgba(c.r, c.g, c.b, 1)) }
  function shown(c) { var v = true; for (var p = c; p; p = p.parent) if (p.visible === false) { v = false; break }; return v }
  function report(n, idx, wj) {
    var art = [], body = [], grain = [], chip = ""
    walk(pg, function(c) {
      if (c.picRect !== undefined && c.artTone !== undefined && shown(c)) art.push(hex(c.artTone))
      else if (c.mask !== undefined && c.tone !== undefined && c.backdrop !== undefined && shown(c)) body.push(hex(c.tone))
      else if (c.on !== undefined && c.ready !== undefined && c.tone !== undefined && shown(c)) grain.push(hex(c.tone))
    })
    var mp = find(pg, "chrome")
    if (mp) { chip = hex(mp.tone); for (var i = 0; i < mp.model.length; i++) if (mp.model[i].on && mp.model[i].tc !== undefined) chip = hex(mp.model[i].tc) }
    var rb = 0
    walk(pg, function(c) { if (c.alt !== undefined && c.running !== undefined && c.mask !== undefined && shown(c)) rb++ })
    console.log("RESULT " + JSON.stringify({ n: n, art: art, body: body, grain: grain, chip: chip, rainbow: rb, want: idx >= 0 ? hex(Th.mode(idx)) : (idx === -2 ? hex(eval(wj)) : ""), artWant: chip !== "" ? hex(Th.artTone(chip)) : "" }))
  }
  Timer { id: tm; interval: 1000; onTriggered: sr.shot() }
  function next() {
    if (pg) { pg.destroy(); pg = null }
    if (ci >= cases.length + tiles.length) { console.log("RESULT DONE"); Qt.quit(); return }
    if (!win) win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    if (ci < cases.length) {
      var cs = cases[ci]
      var comp = Qt.createComponent("qml/" + cs.c + ".qml", Component.PreferSynchronous)
      for (var t = 0; comp.status === 3 && t < 12; t++) comp = Qt.createComponent("qml/" + cs.c + ".qml", Component.PreferSynchronous)
      if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ n: cs.n, error: comp.errorString() })); ci++; next(); return }
      var p = cs.p || {}; p.e = cs.e
      pg = comp.createObject(win.contentItem, p)
      if (cs.post) eval(cs.post)
    } else {
      var tl = tiles[ci - cases.length]
      FxState.merge(tl.e.id, { mode: tl.idx })
      FxState.bcGame = tl.n === "bcorne"
      var comp2 = Qt.createComponent("qml/AllHome.qml", Component.PreferSynchronous)
      for (var u = 0; comp2.status === 3 && u < 12; u++) comp2 = Qt.createComponent("qml/AllHome.qml", Component.PreferSynchronous)
      if (comp2.status !== 1) { console.log("RESULT " + JSON.stringify({ n: "tile-" + tl.n, error: comp2.errorString() })); ci++; next(); return }
      pg = comp2.createObject(win.contentItem, { st: ({}), devs: [tl.e] })
      FxState.bcGame = tl.n === "bcorne"      // after creating: the state file does not exist here and its failed load resets it
    }
    tm.start()
  }
  function shot() {
    var tl = ci >= cases.length ? tiles[ci - cases.length] : null
    report(tl ? "tile-" + tl.n : cases[ci].n, tl ? tl.idx : cases[ci].idx, tl ? (tl.wantJs || "") : (cases[ci].wantJs || ""))
    ci++; next()
  }
  Component.onCompleted: { FxState.bcFile.path = ""; FxState.bcWait.running = false; next() }      // the test sets bcGame itself; a failed load of the missing state file must not reset it
}
'''


def run():
    d = tempfile.mkdtemp(prefix="artchip.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@CASES@@", json.dumps(CASES)).replace("@@TILES@@", json.dumps(TILES)))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(150, proc.kill)
        t.start()
        out, res = [], {}
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
                out.append(l)
                m = re.search(r"RESULT (\{.*\})", l)
                if m:
                    o = json.loads(m.group(1))
                    res[o["n"]] = o
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel()
            proc.kill()
        return res, out
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(HAVE, "needs quickshell and /usr/share/omarchy/shell")
class ArtFollowsChip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.out = run()

    def one(self, n):
        o = self.res.get(n)
        self.assertIsNotNone(o, (n, [l for l in self.out if "RESULT" in l or "rror" in l][-6:]))
        self.assertNotIn("error", o, o)
        return o

    def test_every_page_art_body_and_grain_use_the_chip_colour(self):
        for c in CASES:
            o = self.one(c["n"])
            self.assertTrue(o["art"], (c["n"], "no art drawn"))
            self.assertTrue(o["chip"], (c["n"], "no chip"))
            for k in ("art", "body", "grain"):
                for v in o[k]:
                    self.assertEqual(v, o["artWant"], (c["n"], k, o))   # a device with no mode: neutral chip, the theme accent for the art
            if o["want"]:
                self.assertEqual(o["chip"], o["want"], (c["n"], "the chip is not the colour of its mode", o))
            if c["n"].startswith("bcorne"):          # Normal: no rainbow anywhere; Gaming: the art and its body are rainbow
                self.assertEqual(o["rainbow"] >= 2, bool(c.get("rainbow")), (c["n"], o))

    def test_every_all_tile_art_uses_its_mode_colour(self):
        for t in TILES:
            o = self.one("tile-" + t["n"])
            self.assertTrue(o["art"], (t["n"], "no art on the tile"))
            if t.get("rainbow"):
                self.assertGreaterEqual(o["rainbow"], 2, (t["n"], o))
            for k in ("art", "body", "grain"):
                for v in o[k]:
                    if not t.get("rainbow"):                  # the rainbow moves: its single colours are checked on the page, here the gradient exists
                        self.assertEqual(v, o["want"], (t["n"], k, o))


if __name__ == "__main__":
    unittest.main()
