"""Every device page draws the shared animated backdrop (qml/ModeBackdrop.qml, the PRO X look) behind its art, with the
look of the mode in use (desktop | gaming | precision | speed), and it costs nothing while hidden: a hidden page keeps no
instance, a closed panel stops its clock, a muted mic freezes it. Fake devices only. Skipped without quickshell.
The pure mapping (mode name, else nearest hue) is also checked in node against js/modetone.js."""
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

ATM_ADDR = "AA:BB:CC:11:22:33"
ATM_SINK = "bluez_output.AA_BB_CC_11_22_33.1"
def ath(preset):
    return {"ok": True, "sinks": [{"name": ATM_SINK}], "chain": {"active": True, "default": True, "target": ATM_SINK, "preset": preset,
                                                                  "presets": ["flat", "gaming", "music", "movie", "voice_clarity"]}}
FBP = {"id": "huawei-freebuds-pro", "kind": "headphones", "name": "HUAWEI FreeBuds Pro", "link": "bluetooth"}
BC = {"id": "dh747-bcorne", "kind": "keyboard", "name": "DH747 BCORNE", "link": "usb"}
BCD = "pg.loaded = true; pg.d = ({ effect_id: 2, hue: 85, sat: 255, brightness: 80, layers: 6, map: [[]] })"
# n: name, c: page, e: fake device, p: props, post: JS on the page, kind: expected backdrop kind (None: any of the four, a device with no mode)
CASES = [
    {"n": "xm4-off", "c": "Xm4Page", "e": {"id": "xm4", "kind": "headphones", "name": "WH-1000XM4", "link": "bluetooth"}, "p": {"st": {"ok": True, "mode": "off", "battery": 80}}, "kind": "precision"},
    {"n": "xm4-anc", "c": "Xm4Page", "e": {"id": "xm4", "kind": "headphones", "name": "WH-1000XM4", "link": "bluetooth"}, "p": {"st": {"ok": True, "mode": "anc", "battery": 80}}, "kind": "desktop"},
    {"n": "huawei-ambient", "c": "HuaweiFreeBudsProPage", "e": FBP, "post": "pg.d = ({ mode: 'ambient', battery: 57, features: ['mode'] }); pg.loaded = true", "kind": "gaming"},
    {"n": "ath-gaming", "c": "Atm50Page", "e": {"id": "ath", "kind": "headphones", "name": "ATH-M50xBT2", "link": "bluetooth", "address": ATM_ADDR}, "p": {"st": ath("gaming")}, "kind": "gaming"},
    {"n": "ath-music", "c": "Atm50Page", "e": {"id": "ath", "kind": "headphones", "name": "ATH-M50xBT2", "link": "bluetooth", "address": ATM_ADDR}, "p": {"st": ath("music")}, "kind": "precision"},
    {"n": "yeti-juego", "c": "YetiPage", "e": {"id": "yeti", "kind": "mic", "name": "Yeti Nano", "link": "usb"}, "post": "pg.keyWant = 'juego'", "kind": "gaming"},
    {"n": "yeti-muted", "c": "YetiPage", "e": {"id": "yeti", "kind": "mic", "name": "Yeti Nano", "link": "usb"}, "p": {"store": {"micMuted": True}}, "post": "pg.keyWant = 'stream'", "kind": "precision", "still": True},
    {"n": "q3-base", "c": "Q3Page", "e": {"id": "q3", "kind": "keyboard", "name": "Keychron Q3", "link": "usb"}, "p": {"lyr": 2}, "kind": "desktop"},
    {"n": "q3-linux-fn", "c": "Q3Page", "e": {"id": "q3", "kind": "keyboard", "name": "Keychron Q3", "link": "usb"}, "p": {"lyr": 3}, "kind": "speed"},
    {"n": "bcorne-normal", "c": "Dh747BcornePage", "e": BC, "post": "FxState.bcGame = false; " + BCD, "kind": "desktop"},
    {"n": "bcorne-gaming", "c": "Dh747BcornePage", "e": BC, "post": "FxState.bcGame = true; " + BCD, "kind": "gaming"},
    {"n": "monitor-mixed", "c": "MonitorPage", "e": {"id": "mon", "kind": "monitor", "name": "MPG321UX OLED", "link": "display"}, "post": "pg.st = ({ ok: true, mode: pg.modes[2].v, info: ({}) })", "kind": "precision"},
    {"n": "mxm-host2", "c": "MxMasterPage", "e": {"id": "mxm", "kind": "mouse", "name": "MX Master 3", "link": "bluetooth"},
     "post": "var l = sr.find(pg, 'helperPath'); l.info = ({ ok: true, hosts: ({ current: 1, count: 3 }) }); l.loaded = true", "kind": "gaming"},
    {"n": "mxk-host3", "c": "MxKeysPage", "e": {"id": "mxk", "kind": "keyboard", "name": "MX Keys Mini", "link": "bluetooth"},
     "post": "var l = sr.find(pg, 'helperPath'); l.info = ({ ok: true, hosts: ({ current: 2, count: 3 }) }); l.loaded = true", "kind": "precision"},
    {"n": "basic", "c": "DevPage", "e": {"id": "kb", "kind": "keyboard", "name": "Acme Board", "link": "usb"}, "kind": None},
    {"n": "sysaudio", "c": "SystemAudioPage", "e": {"id": "sysaudio", "kind": "system", "name": "System audio", "link": "internal"}, "kind": None},
]

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: @@CASES@@
  property int ci: 0
  property var win: null
  property var pg: null
  function find(it, prop) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c[prop] !== undefined) return c
      var r = find(c, prop); if (r) return r }
    return null
  }
  // the backdrop Loader of the frame: the Loader with objectName modeBackdrop
  function loader(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.objectName === "modeBackdrop") return c
      var r = loader(c); if (r) return r }
    return null
  }
  function count(it, prop) { var n = 0; for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; if (c[prop] !== undefined && c.sourceComponent === undefined) n++; n += count(c, prop) } return n }
  function report() {
    var cs = cases[ci], ld = loader(pg), it = ld ? ld.item : null, o = { n: cs.n, loader: !!ld, kind: it ? it.kind : "", running: it ? it.running : false, still: it ? it.still : false, copies: count(pg, "prof") }
    pg.visible = false
    o.hiddenItem = ld ? !!ld.item : false
    pg.visible = true
    it = ld ? ld.item : null
    o.backAgain = !!it
    win.visible = false
    o.closedRunning = it ? it.running : false
    win.visible = true
    console.log("RESULT " + JSON.stringify(o))
  }
  Timer { id: tm; interval: 1000; onTriggered: { sr.report(); sr.ci++; sr.next() } }
  function next() {
    if (pg) { pg.destroy(); pg = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    if (!win) win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    var cs = cases[ci]
    var comp = Qt.createComponent("qml/" + cs.c + ".qml", Component.PreferSynchronous)
    for (var t = 0; comp.status === 3 && t < 12; t++) comp = Qt.createComponent("qml/" + cs.c + ".qml", Component.PreferSynchronous)
    if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ n: cs.n, error: comp.errorString() })); ci++; next(); return }
    var p = cs.p || {}; p.e = cs.e; p.active = true
    pg = comp.createObject(win.contentItem, p)
    if (cs.post) eval(cs.post)
    tm.start()
  }
  Component.onCompleted: { FxState.bcFile.path = ""; FxState.bcWait.running = false; next() }
}
'''


def run():
    d = tempfile.mkdtemp(prefix="modebd.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@CASES@@", json.dumps(CASES)))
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


class BackdropKindMapping(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_name_first_then_nearest_hue(self):
        src = open(os.path.join(ROOT, "js", "modetone.js")).read().replace(".pragma library", "")
        js = src + ";const A=[['gaming',0,0,0],['Speed',0,0,0],['fast',0,0,0],['Precision',0,0,0],['aim',0,0,0],['studio',0,0,0],['Desktop',0,0,0],['Mac base',0,0,0],['normal',0,0,0],['default',0,0,0]," \
                   "['',0.30,0.55,1],['',0.66,0.44,1],['',0.24,0.88,1],['',1,0.85,0.29],['',0.5,0.5,0.5],['anc',0.3,0.88,0.34]];" \
                   "console.log(JSON.stringify(A.map(a=>backdropKind(a[0],a[1],a[2],a[3]))))"
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), ["gaming", "speed", "speed", "precision", "precision", "precision", "desktop", "desktop", "desktop", "desktop",
                                                 "desktop", "gaming", "precision", "speed", "desktop", "precision"])


@unittest.skipUnless(HAVE, "needs quickshell and /usr/share/omarchy/shell")
class ModeBackdrop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.out = run()

    def one(self, n):
        o = self.res.get(n)
        self.assertIsNotNone(o, (n, [l for l in self.out if "RESULT" in l or "rror" in l][-6:]))
        self.assertNotIn("error", o, o)
        return o

    def test_every_page_has_the_backdrop_with_the_kind_of_its_mode(self):
        for c in CASES:
            o = self.one(c["n"])
            self.assertTrue(o["loader"] and o["kind"] != "", (c["n"], "no backdrop", o))
            self.assertEqual(o["copies"], 1, (c["n"], "one backdrop per page", o))
            if c["kind"]:
                self.assertEqual(o["kind"], c["kind"], (c["n"], o))
            else:
                self.assertIn(o["kind"], ("desktop", "gaming", "precision", "speed"), (c["n"], o))

    def test_it_runs_only_while_shown_and_the_panel_is_open(self):
        for c in CASES:
            o = self.one(c["n"])
            self.assertEqual(o["running"], not c.get("still", False), (c["n"], "runs while visible (frozen only when muted)", o))
            self.assertFalse(o["hiddenItem"], (c["n"], "a hidden page keeps no backdrop", o))
            self.assertTrue(o["backAgain"], (c["n"], "back when shown again", o))
            self.assertFalse(o["closedRunning"], (c["n"], "panel closed: the clock stops", o))

    def test_muted_mic_is_frozen(self):
        self.assertTrue(self.one("yeti-muted")["still"])
        self.assertFalse(self.one("yeti-juego")["still"])


if __name__ == "__main__":
    unittest.main()
