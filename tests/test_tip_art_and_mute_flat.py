"""Bar tip card: every row's thumbnail is the stipple art (PRO X included) in the device's mode colour, in one fixed box with its own
aspect ratio; no 'Right click: change profile' hint (the bar has no right-click profile change). Muted Yeti: its level backdrop
lies flat and stops (DeviceFx.flat), and the All tile label does not say LIVE; both resume when unmuted.
Loads DeviceFx and AllHome offscreen (quickshell); skipped without it."""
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


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class TipCardSource(unittest.TestCase):
    def test_no_right_click_hint_and_no_right_click_profile(self):
        t = read("qml", "TipCard.qml")
        self.assertNotIn("Right click", t)
        self.assertIn("Click: open rigset", t)
        self.assertNotIn("Right click: change profile", read("i18n", "es.json"))
        self.assertNotRegex(read("BarWidget.qml"), r"RightButton[^\n]*(selectProfile|cycle)")

    def test_every_row_is_art_in_the_mode_colour_in_one_box(self):
        t = read("qml", "TipCard.qml")
        self.assertIn('Th.asset("art/prox-art.png")', t)           # PRO X: the stipple art, not the product photo
        self.assertNotIn('"hero.png"', t)
        self.assertIn("tint: row.modelData.art", t)                  # always tinted (no photo path, no status colour)
        self.assertIn("color: Qt.alpha(row.modelData.art || row.modelData.tone, 0.13)", t)
        self.assertIn("art: Th.artTone(appAcc ||", t)                # PRO X row colour = its profile colour
        self.assertIn("Math.min(44 / (implicitWidth", t)             # one fixed box, aspect kept
        self.assertNotRegex(t, r"DevicePhoto \{[^}]*width: 48; height: 42")


QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  property var fx: null
  property var home: null
  property int step: 0
  function walk(it, f) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; f(c); walk(c, f) } }
  function stage() { var s = null; walk(fx, function(c) { if (c.lvEff !== undefined) s = c }); return s }
  function barH() { var h = []; walk(fx, function(c) { if (c.env !== undefined && c.amp !== undefined) h.push(Math.round(c.height * 10)) }); return h }
  function labels() { var l = []; walk(home, function(c) { if (c.text !== undefined && /YETI/i.test(String(c.text)) && c.visible) l.push(String(c.text)) }); return l }
  function mk(file, props) {
    var comp = Qt.createComponent("qml/" + file, Component.PreferSynchronous)
    for (var t = 0; comp.status === 3 && t < 12; t++) comp = Qt.createComponent("qml/" + file, Component.PreferSynchronous)
    if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ error: file + comp.errorString() })); Qt.quit(); return null }
    return comp.createObject(win.contentItem, props)
  }
  Component.onCompleted: {
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    fx = mk("DeviceFx.qml", { kind: "level", level: 0.8, width: 300, height: 200, flat: true })
    var y = { id: "yeti", kind: "mic", name: "Yeti Nano", link: "usb", detected: true, isDefault: true }
    home = mk("AllHome.qml", { st: ({ micMuted: true }), devs: [y] })
    var k = Qt.createQmlObject('import QtQuick; Timer { interval: 400; repeat: true; running: true }', sr)
    k.triggered.connect(function() {
      step++
      if (step === 2) { var s = stage(); console.log("RESULT " + JSON.stringify({ n: "flat", lv: s.lvEff, running: fx.running, bars: barH(), t0: fx.t })) }
      if (step === 3) console.log("RESULT " + JSON.stringify({ n: "flat2", t1: fx.t, labels: labels() }))
      if (step === 4) { fx.flat = false; home.st = ({ micMuted: false }) }
      if (step === 6) { var s2 = stage(); console.log("RESULT " + JSON.stringify({ n: "live", lv: s2.lvEff, running: fx.running, t: fx.t, labels: labels() })) }
      if (step === 7) { console.log("RESULT DONE"); Qt.quit() }
    })
  }
}
'''


def run():
    d = tempfile.mkdtemp(prefix="muteflat.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "tests"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML)
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(60, proc.kill)
        t.start()
        res, out = {}, []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
                out.append(l)
                m = re.search(r"RESULT (\{.*\})", l)
                if m:
                    o = json.loads(m.group(1))
                    res[o.get("n", "error")] = o
                if "RESULT DONE" in l:
                    break
        finally:
            t.cancel()
            proc.kill()
        return res, out
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(HAVE, "needs quickshell and /usr/share/omarchy/shell")
class MutedYetiLiesFlat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res, cls.out = run()

    def test_muted_is_flat_stopped_and_not_live(self):
        r, r2 = self.res.get("flat"), self.res.get("flat2")
        self.assertIsNotNone(r, [l for l in self.out if "RESULT" in l or "rror" in l][-4:])
        self.assertEqual(r["lv"], 0)
        self.assertFalse(r["running"])
        self.assertEqual(len(set(r["bars"])), 1, r)                  # every bar the same height: flat
        self.assertEqual(r["t0"], r2["t1"])                          # time did not advance: nothing moves
        self.assertTrue(r2["labels"], r2)
        for l in r2["labels"]:
            self.assertNotIn("LIVE", l.upper())

    def test_unmuted_moves_and_says_live(self):
        r = self.res.get("live")
        self.assertIsNotNone(r)
        self.assertGreater(r["lv"], 0)
        self.assertTrue(r["running"])
        self.assertGreater(r["t"], self.res["flat2"]["t1"])
        self.assertTrue(any("LIVE" in l.upper() for l in r["labels"]), r)


if __name__ == "__main__":
    unittest.main()
