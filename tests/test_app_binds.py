"""A per-app rule brings the whole profile: it selects the onboard slot (its buttons follow), never lays host-mode
DPI/rate on top; closing the game selects the previous slot back. Real Store offscreen against a FAKE rigset-ctl
(no hardware, no device write). The row shows the profile's default stage, same as the profile card."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
SHELL = "/usr/share/omarchy/shell"

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
d = os.environ["RIG_FAKE"]
cmd = sys.argv[1] if len(sys.argv) > 1 else ""
with open(os.path.join(d, "log"), "a") as f:
    f.write("CMD " + " ".join(sys.argv[1:]) + "\n")
def out(o):
    print(json.dumps(o), flush=True)
if cmd == "watch":
    print(json.dumps({"ok": True, "online": True, "perm": False}), flush=True)
    while True:
        time.sleep(1)
elif cmd == "status":
    out({"ok": True, "online": True, "name": "PRO X SUPERLIGHT", "model": "PRO X SUPERLIGHT", "spec": {"model": "PRO X SUPERLIGHT", "link": "LIGHTSPEED"},
         "battery": 80, "status": "discharging", "dpi": 800, "min": 100, "max": 25600, "step": 50, "onboard": True, "rates": [1, 2, 4, 8], "rate": 1})
elif cmd == "onboard-read":
    sls = []
    for i in range(5):
        btn = [{"kind": "mouse", "name": "slot%d-b%d" % (i, b)} for b in range(5)]
        sls.append({"rate": 1, "stage": 1 if i == 2 else 0, "shift": 0, "dpi": [400, 800, 1600, 3200, 6400] if i == 2 else [800, 1600, 3200, 6400, 12800], "buttons": btn})
    out({"ok": True, "slots": sls, "info": {"count": 5}, "mode": 1, "current": "0001"})
elif cmd == "load":
    out({"profiles": [{"id": "p%d" % i, "name": "P%d" % i, "icon": "desk", "dpi": 800, "rate": 1} for i in range(4)], "auto": True, "autoProfile": "game",
         "autoMatch": "", "apps": [{"name": "Acme Arena", "match": "acmearena", "cls": "acmearena", "by": "class", "enabled": True, "profile": 2, "dpi": 400, "rate": 0}],
         "after": {"mode": "previous", "wait": 1, "fsOnly": False}, "cur": 0, "lastDev": "all", "lastTab": 0})
elif cmd == "onboard-apply":
    out({"ok": True, "current": "00%02x" % (int(sys.argv[2]) + 1)})
elif cmd == "ping":
    out({"ok": True, "online": True, "perm": False, "ms": 5})
elif cmd == "perm":
    out({"ok": True, "perm": "ok"})
else:
    out({"ok": True})
'''

SHELL_QML = r'''
import QtQuick
import Quickshell
import Quickshell.Io
import "qml"
ShellRoot {
  id: root
  property string dir: Quickshell.env("RIG_FAKE")
  Store { id: st }
  Devices { id: devs; proxOn: st.shown; proxName: "Logitech PRO X" }
  function res(s) { console.log("RESULT " + s) }
  Process { id: sh }
  function mark(n) { sh.command = ["sh", "-c", "echo MARK " + n + " >> " + dir + "/log"]; sh.running = true }
  property int step: 0
  property int waited: 0
  Timer {
    interval: 25; running: true; repeat: true
    onTriggered: {
      root.waited += 25
      const to = root.waited > 6000
      switch (root.step) {
      case 0:
        if (st.live && st.hasData && st.settingsLoaded && st.slots.length === 5) {
          root.res("start dpi_row=" + st.profiles[2].dpi + " override=" + st.apps[0].dpi); root.mark("A"); root.noteTo("acmearena"); root.step = 1; root.waited = 0 }
        else if (to) { root.res("start TIMEOUT live=" + st.live + " hasData=" + st.hasData); root.step = 99 }
        break
      case 1:
        if (st.autoLive && root.waited > 800) { root.res("live cur=" + st.cur); root.mark("B"); root.noteTo("kitty"); root.step = 2; root.waited = 0 }
        else if (to) { root.res("live TIMEOUT"); root.step = 99 }
        break
      case 2:
        if (!st.autoLive && root.waited > 1500) { root.res("back cur=" + st.cur); root.res("done"); root.step = 99 }
        else if (to) { root.res("back TIMEOUT"); root.step = 99 }
        break
      case 99: Qt.quit(); break
      }
    }
  }
  function noteTo(t) { st.noteWindow(t) }
}
'''


def segments(log):
    seg, cur = {"": []}, ""
    for l in log.splitlines():
        if l.startswith("MARK "):
            cur = l[5:]
            seg[cur] = []
        else:
            seg.setdefault(cur, []).append(l[4:])
    return seg


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the omarchy shell is missing")
class AppBinds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="appbinds-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        d, fake = cls.tmp, os.path.join(cls.tmp, "ctl")
        os.makedirs(fake)
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "i18n"):
            shutil.copytree(os.path.join(ROOT, x), os.path.join(d, x))
        os.makedirs(os.path.join(d, "helpers"))
        shutil.copy(os.path.join(ROOT, "helpers", "devices.json"), os.path.join(d, "helpers", "devices.json"))
        p = os.path.join(d, "helpers", "rigset-ctl")
        with open(p, "w") as f:
            f.write(FAKE)
        os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(SHELL_QML)
        env = dict(os.environ, RIG_FAKE=fake, QT_QPA_PLATFORM="offscreen")
        o = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
        txt = o.stdout + o.stderr
        cls.raw = txt
        cls.res = {}
        for l in txt.splitlines():
            if "RESULT " in l:
                k, _, v = l.split("RESULT ", 1)[1].partition(" ")
                cls.res[k] = v
        with open(os.path.join(fake, "log")) as f:
            cls.seg = segments(f.read())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_it_ran(self):
        self.assertIn("done", self.res, self.raw[-1500:])

    def test_row_and_card_show_the_profile_default_stage(self):
        self.assertIn("dpi_row=800", self.res["start"])      # slot 2: stage 1 of [400, 800, ...]
        self.assertIn("override=0", self.res["start"])       # the old saved 400 override is gone

    def test_rule_selects_the_slot_and_never_forces_host_mode(self):
        cmds = self.seg["A"]
        self.assertTrue([c for c in cmds if c.startswith("onboard-apply 4 ")], cmds)                  # the game's own slot (5) runs; no DPI/rate written on top
        self.assertFalse([c for c in cmds if c.startswith("onboard-apply 2")], cmds)                  # never the named profile's slot
        self.assertFalse([c for c in cmds if c.startswith("apply")], cmds)
        self.assertIn("cur=-1", self.res["live"])                                                    # no named profile is active

    def test_closing_the_game_selects_the_previous_slot_back(self):
        self.assertTrue([c for c in self.seg["B"] if c.startswith("onboard-apply 0 ")], self.seg["B"])
        self.assertFalse([c for c in self.seg["B"] if c.startswith("apply")], self.seg["B"])
        self.assertIn("cur=0", self.res["back"])


if __name__ == "__main__":
    unittest.main()
