"""BtCodecRow two-device swap on a fake bt-ctl (tests/fake/bt-ctl): no device is touched.
A codec another device holds stays clickable; the click opens an inline confirm and writes nothing; Cancel writes nothing;
Move and switch sends one `swap ADDR ID`; the other device moves first; a failed swap leaves the other device where it was."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"
A, B = "11:22:33:44:55:66", "AA:BB:CC:00:11:22"

QML = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/BtCodecRow.qml")
  var o = c.createObject(null, { address: "@@A@@", helperPath: "@@FAKE@@", active: true })
  o.updated.connect(function(r) { o.bt = r })
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 2000; running: true }', o)
  var step = 0
  function idx(id) { return o.codecs.findIndex(function(x) { return x.id === id }) }
  t.triggered.connect(function() {
    if (step === 0) {
      var i = idx("aac")
      console.log("RESULT open help=" + o.help + " held=" + o.held.length + " holder=" + o.codecs[i].holder + " best=" + o.codecs[i].holder_best)
      o.setCodec(i)
      console.log("RESULT clicked confirm=" + o.confirmIdx + " busy=" + o.busy + " text=" + (o.confirmCodec ? o.confirmCodec.label : ""))
      o.confirmIdx = -1; o.setCodec(i); step = 1; t.interval = 300; t.restart()
    } else if (step === 1) {
      console.log("RESULT reopened confirm=" + o.confirmIdx)
      o.confirmSwitch(); console.log("RESULT sent applying=" + o.busy); step = 2; t.interval = 2500; t.restart()
    } else {
      console.log("RESULT after active=" + o.bt.active + " apstate=" + o.codecState + " confirm=" + o.confirmIdx)
      Qt.quit()
    }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class Swap(unittest.TestCase):
    def run_qml(self, fail):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n", "tests"):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@FAKE@@", os.path.join(ROOT, "tests/fake/bt-ctl")).replace("@@A@@", A))
            log, st = os.path.join(d, "calls.log"), os.path.join(d, "state.json")
            env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"),
                       FAKE_LOG=log, FAKE_STATE=st, FAKE_FAIL="1" if fail else "0")
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=60)
            calls = [c for c in open(log).read().split("\n") if c and not c.startswith("status")] if os.path.exists(log) else []
            return p.stdout + p.stderr, calls, json.load(open(st))

    def test_swap_moves_the_other_first_and_takes_the_codec(self):
        out, calls, st = self.run_qml(False)
        self.assertIn("RESULT open help=SBC: lowest delay · AAC: steady held=1 holder=Acme Buds best=SBC-XQ", out, out[-1500:])   # no LDAC on this device
        self.assertIn("RESULT clicked confirm=2 busy=false text=AAC", out, out[-800:])   # the click wrote nothing
        self.assertIn("RESULT sent applying=true", out)
        self.assertEqual(calls, ["swap %s aac" % A])   # one write; cancel and the first click wrote none
        self.assertEqual((st[A]["active"], st[B]["active"]), ("aac", "sbc_xq"))
        self.assertIn("RESULT after active=aac apstate=", out, out[-800:])

    def test_failed_swap_leaves_the_other_device_on_its_codec(self):
        out, calls, st = self.run_qml(True)
        self.assertEqual(calls, ["swap %s aac" % A])
        self.assertEqual((st[A]["active"], st[B]["active"]), ("sbc", "aac"))
        self.assertIn("RESULT after active=sbc apstate=failed", out, out[-800:])


if __name__ == "__main__":
    unittest.main()
