"""MX Keys Mini > Keys tab remap, on a fake logi-ctl (tests/fake/logi-ctl): no device is touched.

Pinning F7 Emoji (programmable) opens the shared ActionPicker (no Mouse category); a pick sends exactly one
`keys remap 0x0108 ACTION`, Restore sends `restore` (the key's own CID). Easy-Switch F1 (0x00D1) is never editable
and never sends, even if the keyboard reports it programmable. Opening and pinning write nothing."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MxKeysPage.qml")
  var o = c.createObject(null, { tab: 0, logiHelper: "@@FAKE@@", hyprCmd: ["@@HYPR@@", "-j", "binds"], remapHelper: "", e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } })
  o.active = true
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2500; running: true }', o)
  var step = 0
  t.triggered.connect(function() {
    var pg = o
    if (step === 0) {
      pg.selId = "bt1"
      console.log("RESULT es editing=" + pg.editing + " picker=" + pg.remapPicker.visible)
      pg.remapTo({ kind: "key", mod: 1, key: 6 })   // refused: nothing to send for Easy-Switch
      pg.selId = "emo"
      console.log("RESULT emo editing=" + pg.editing + " cats=" + pg.remapPicker.cats.length + " cat=" + pg.remapPicker.cat)
      console.log("RESULT sends=" + pg.sendsText(pg.selKey))
      pg.remapPicker.cat = "combo"
      var em = pg.sysItems.filter(function(i) { return i.label === "Emojis" })[0]
      console.log("RESULT sys=" + pg.sysItems.map(function(i) { return i.label }).join("|") + " emojis=" + em.mod + ":" + em.usage)
      pg.remapTo({ kind: "key", mod: em.mod, key: em.usage })
      pg.remapTo({ kind: "media", code: 0xcd }); step = 1; t.interval = 1200; t.restart()
    } else if (step === 1) {
      console.log("RESULT mark=" + (pg.remapPicker.parent ? "ok" : "none"))
      pg.remapRestore(); step = 2; t.restart()
    } else { Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class KeysRemap(unittest.TestCase):
    def test_pick_restore_and_easy_switch_never(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            log = os.path.join(d, "calls.log")
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/logi-ctl")).replace("@@HYPR@@", os.path.join(ROOT, "tests/fake/hyprctl")))
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"), FAKE_LOG=log)
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            out = p.stdout + p.stderr
            self.assertIn("RESULT es editing=false picker=false", out, out[-1500:])
            self.assertIn("RESULT emo editing=true cats=3 cat=media", out, out[-800:])
            calls = [c for c in (open(log).read().split("\n") if os.path.exists(log) else []) if c]
            self.assertIn("RESULT sends=Sends Ctrl+Super+Space \u00b7 here: Background switcher", out, out[-800:])
            self.assertIn("RESULT sys=Background switcher|Close window|Emojis|Show key bindings|Terminal emojis=9:8", out, out[-800:])
            self.assertEqual(calls, ["keys remap 0x0108 key:9:8", "keys remap 0x0108 media:205", "keys remap 0x0108 restore"])


if __name__ == "__main__":
    unittest.main()
