#!/usr/bin/env python3
"""Devices.setupKey picks the right setup manifest for a device entry: the Yeti's id is the slug of its input name (never "yeti"),
the Sony XM4 has its own manifest. Fake entries only; quickshell offscreen; no helper runs.
Usage: python3 -I tests/test_setup_key.py (or unittest discover)"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, shutil, subprocess, sys, tempfile, threading, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from render_settings import ROOT, SHELL  # noqa: E402

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  Component.onCompleted: {
    var c = Qt.createComponent("qml/Devices.qml")
    if (c.status !== 1) { console.log("RESULT ERR " + c.errorString()); Qt.quit(); return }
    var o = c.createObject(null, {})
    var cases = [
      [{ id: "blue-microphones-yeti-nano-consumer-control", name: "Blue Microphones Yeti Nano Consumer Control", kind: "mic" }, "yeti"],
      [{ id: "xm4", name: "WH-1000XM4", kind: "headphones" }, "xm4"],
      [{ id: "bt-aabbcc001122", name: "Acme Buds X2", kind: "headphones" }, "xm4"],
      [{ id: "prox", name: "Logitech PRO X", kind: "mouse" }, "prox"],
      [{ id: "monitor", name: "MPG", kind: "monitor" }, "monitor"],
      [{ id: "logitech-mx-master-3", name: "MX Master 3", kind: "mouse" }, "mx-master"],
      [{ id: "acme-desk-mic", name: "Acme Desk Mic", kind: "mic" }, ""]]
    for (var i = 0; i < cases.length; i++) console.log("RESULT " + (o.setupKey(cases[i][0]) === cases[i][1] ? "ok " : "BAD ") + cases[i][0].id + " -> " + o.setupKey(cases[i][0]))
    Qt.quit()
  }
}
'''

def main():
    d = tempfile.mkdtemp(prefix="setupkey.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n", "helpers"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        home = os.path.join(d, "home"); os.makedirs(os.path.join(home, ".local/state/io.github.sirallap.rigset"))
        open(os.path.join(d, "shell.qml"), "w").write(QML)
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(home, ".local/state"))
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(60, proc.kill); t.start()
        res = []
        try:
            for raw in proc.stdout:
                if "RESULT" in raw:
                    res.append(raw.split("RESULT", 1)[1].strip()); print(res[-1])
                    if len(res) == 7:
                        break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        return res
    finally:
        shutil.rmtree(d, ignore_errors=True)

@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the omarchy shell is not installed")
class SetupKey(unittest.TestCase):
    def test_setup_key_per_device(self):
        res = main()
        self.assertEqual(len(res), 7, res)
        self.assertTrue(all(r.startswith("ok") for r in res), res)


if __name__ == "__main__":
    unittest.main()
