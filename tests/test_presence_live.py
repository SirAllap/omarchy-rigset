"""The real Store + Devices run offscreen against a FAKE rigset-ctl (no hardware, no real device read or write).

Proves, end to end:
 - nothing is listed because it is built in: no watcher answer, or a user without a PRO X (even with its input node in
   /proc/bus/input/devices) never sees a PRO X;
 - the mouse appears only after the watcher says it answers AND status + slots were read from the device;
 - it disappears at once when the watcher says it is off;
 - while it does not answer, nothing is queued: stage/DPI/rate/profile/button calls send no write, now or after it
   comes back; on return the helper is asked to read (status, onboard-read) and never to write.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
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
on = os.path.exists(os.path.join(d, "mouse_on"))
if cmd == "watch":
    pos = 0
    while True:
        try:
            with open(os.path.join(d, "watch")) as f:
                f.seek(pos); chunk = f.read(); pos = f.tell()
        except OSError:
            chunk = ""
        for line in chunk.splitlines():
            print(line, flush=True)
        time.sleep(0.03)
elif cmd == "status":
    out({"ok": True, "online": True, "name": "PRO X SUPERLIGHT", "model": "PRO X SUPERLIGHT", "spec": {"model": "PRO X SUPERLIGHT", "link": "LIGHTSPEED"},
         "battery": 80, "status": "discharging", "dpi": 1500, "min": 100, "max": 25600, "step": 50, "onboard": False, "rates": [1, 2, 4, 8], "rate": 1}) if on else out({"ok": False, "online": False, "error": "no mouse found", "code": "no_device"})
elif cmd == "onboard-read":
    sl = {"rate": 1, "stage": 1, "shift": 0, "dpi": [400, 800, 1600, 3200, 6400], "buttons": []}
    out({"ok": True, "slots": [sl, sl, sl, sl, sl], "info": {"count": 5}}) if on else out({"ok": False, "code": "no_device", "error": "no mouse found"})
elif cmd == "load":
    out({"profiles": [{"id": "p%d" % i, "name": "P%d" % i, "icon": "desk", "dpi": 800, "rate": 1} for i in range(4)], "auto": False, "autoProfile": "game", "autoMatch": "", "apps": [], "after": {"mode": "previous", "wait": 3, "fsOnly": False}, "cur": 1, "lastDev": "all", "lastTab": 0})
elif cmd == "ping":
    out({"ok": True, "online": on, "perm": False, "ms": 5})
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
  Devices { id: devs; proxOn: st.shown; proxName: st.spec.model ? "Logitech " + st.spec.model : "Logitech PRO X" }
  property double t0: 0
  function res(s) { console.log("RESULT " + s) }
  Process { id: sh }
  function run(c) { sh.command = ["sh", "-c", c]; sh.running = true }
  function mark(n) { run("echo MARK " + n + " >> " + dir + "/log") }
  function watch(on) { t0 = Date.now(); run((on ? "touch " : "rm -f ") + dir + "/mouse_on; echo '{\"ok\":true,\"online\":" + on + ",\"perm\":false}' >> " + dir + "/watch") }
  function sleepLine(on, asleep) { t0 = Date.now(); run((on ? "touch " : "rm -f ") + dir + "/mouse_on; echo '{\"ok\":true,\"online\":true,\"asleep\":" + asleep + ",\"perm\":false}' >> " + dir + "/watch") }
  function ids() { return JSON.stringify(devs.list.map(e => e.id)) }
  property int step: 0
  property int waited: 0
  // a 25 ms step machine: each step waits for its condition, then records and moves on
  Timer {
    interval: 25; running: true; repeat: true
    onTriggered: {
      root.waited += 25
      const to = root.waited > 4000
      switch (root.step) {
      case 0:   // settings loaded, devices table loaded
        if (st.settingsLoaded && devs.logiVid !== "") { root.res("start list=" + root.ids() + " shown=" + st.shown); root.mark("A"); root.step = 1; root.waited = 0 }
        break
      case 1:   // no watcher line yet, and a /proc with a PRO X input node but a user "without" it: the list stays empty of prox
        root.res("proc_noprox ids=" + JSON.stringify(devs.parseDevices(root.procText).map(e => e.id)))
        root.watch(true); root.step = 2; root.waited = 0
        break
      case 2:
        if (st.live && devs.list.some(e => e.id === "prox")) { root.res("on ms=" + (Date.now() - root.t0) + " ids=" + root.ids() + " dpi=" + st.dpi); root.mark("B"); root.step = 3; root.waited = 0 }
        else if (to) { root.res("on TIMEOUT shown=" + st.shown + " live=" + st.live); root.step = 99 }
        break
      case 3:   // goes off: gone at once
        root.watch(false); root.step = 4; root.waited = 0
        break
      case 4:
        if (!st.shown && !devs.list.some(e => e.id === "prox")) { root.res("off ms=" + (Date.now() - root.t0) + " ids=" + root.ids() + " hasData=" + st.hasData + " dpi=" + st.dpi); root.mark("C"); root.step = 5; root.waited = 0 }
        else if (to) { root.res("off TIMEOUT"); root.step = 99 }
        break
      case 5:   // a click through "the overlay": every write call while it does not answer
        st.setStage(4); st.previewDpi(1234); st.commitDpi(); st.setRate(2); st.selectProfile(2); st.setMode(true); st.writeButton(0, 1, { action: "x" }); st.nudge(50); st.restoreOriginal()
        root.step = 6; root.waited = 0
        break
      case 6:
        if (root.waited > 1500) { root.mark("D"); root.watch(true); root.step = 7; root.waited = 0 }
        break
      case 7:
        if (st.live) { root.res("back ms=" + (Date.now() - root.t0) + " dpi=" + st.dpi + " stage=" + st.stage + " shown=" + st.shown); root.mark("E"); root.step = 8; root.waited = 0 }
        else if (to) { root.res("back TIMEOUT"); root.step = 99 }
        break
      case 8:   // the panel opens while the mouse went away unnoticed (no watcher line): one fast ping puts it right
        if (root.waited > 1200) { root.run("rm -f " + root.dir + "/mouse_on"); root.t0 = Date.now(); root.waited = 0; root.step = 9 }
        break
      case 9:
        if (root.waited > 300) { st.checkNow(); root.step = 10; root.waited = 0 }   // the watcher stays silent: only the ping can know
        break
      case 10:
        if (!st.shown) { root.res("open_ping ms=" + (Date.now() - root.t0) + " ids=" + root.ids()); root.watch(true); root.step = 11; root.waited = 0 }
        else if (to) { root.res("open_ping TIMEOUT"); root.step = 99 }
        break
      case 11:  // awake again, then it falls asleep: link kept, nothing answers (the watcher says asleep, not off)
        if (st.live) { root.mark("F"); root.sleepLine(false, true); root.step = 12; root.waited = 0 }
        else if (to) { root.res("wake0 TIMEOUT"); root.step = 99 }
        break
      case 12:
        if (st.asleep) { root.waited = 0; root.step = 13 }
        else if (to) { root.res("asleep TIMEOUT shown=" + st.shown); root.step = 99 }
        break
      case 13:  // it stays 1.5 s, with its values; clicks while asleep wait
        if (root.waited > 1500) {
          root.res("asleep shown=" + st.shown + " live=" + st.live + " ids=" + root.ids() + " dpi=" + st.dpi + " hasData=" + st.hasData)
          st.setRate(2); st.nudge(50)
          root.res("waitnow " + st.waiting)
          root.mark("G"); root.step = 14; root.waited = 0
        }
        break
      case 14:
        if (root.waited > 1500) { root.res("still shown=" + st.shown + " asleep=" + st.asleep + " waiting=" + st.waiting); root.mark("H"); root.sleepLine(true, false); root.step = 15; root.waited = 0 }
        break
      case 15:  // wakes: read first of all, then the waiting write goes
        if (!st.asleep && !st.waiting && root.waited > 1500) { root.res("woke asleep=" + st.asleep + " waiting=" + st.waiting + " ids=" + root.ids()); root.res("done"); root.step = 99 }
        else if (to) { root.res("woke TIMEOUT asleep=" + st.asleep + " waiting=" + st.waiting); root.step = 99 }
        break
      case 99:
        Qt.quit()
        break
      }
    }
  }
  readonly property string procText: "I: Bus=0003 Vendor=046d Product=4093 Version=0111\nN: Name=\"Logitech PRO X\"\nP: Phys=usb-0000:00:14.0-2/input2\nH: Handlers=mouse2 event7\n\nI: Bus=0003 Vendor=046d Product=4093 Version=0111\nN: Name=\"Logitech PRO X Keyboard\"\nP: Phys=usb-0000:00:14.0-2/input1\nH: Handlers=sysrq kbd event6\n"
}
'''

WRITES = ("apply", "onboard-apply", "onboard-slot", "onboard-select", "onboard-restore", "onboard", "onboard-button", "onboard-backup")


def segments(log):
    seg, cur = {"": []}, ""
    for l in log.splitlines():
        if l.startswith("MARK "):
            cur = l[5:]
            seg[cur] = []
        else:
            seg.setdefault(cur, []).append(l[4:].split(" ")[0])
    return seg


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the omarchy shell is missing")
class PresenceLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="presence-", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
        d, fake = cls.tmp, os.path.join(cls.tmp, "ctl")
        os.makedirs(fake)
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        shutil.copytree(os.path.join(ROOT, "js"), os.path.join(d, "js"))
        shutil.copytree(os.path.join(ROOT, "i18n"), os.path.join(d, "i18n"))
        os.makedirs(os.path.join(d, "helpers"))
        shutil.copy(os.path.join(ROOT, "helpers", "devices.json"), os.path.join(d, "helpers", "devices.json"))
        p = os.path.join(d, "helpers", "rigset-ctl")
        with open(p, "w") as f:
            f.write(FAKE)
        os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(SHELL_QML)
        env = dict(os.environ, RIG_FAKE=fake, QT_QPA_PLATFORM="offscreen")
        out = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
        txt = (out.stdout + out.stderr)
        cls.res = {}
        for l in txt.splitlines():
            if "RESULT " in l:
                k, _, v = l.split("RESULT ", 1)[1].partition(" ")
                cls.res[k] = v
        cls.raw = txt
        cls.seg = {"": []}
        if not os.path.exists(os.path.join(fake, "log")):
            return
        with open(os.path.join(fake, "log")) as f:
            cls.seg = segments(f.read())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def ms(self, k):
        return int(self.res[k].split("ms=")[1].split()[0])

    def test_it_ran(self):
        self.assertIn("done", self.res, self.raw[-1500:])

    def test_nothing_is_listed_before_the_mouse_answers(self):
        self.assertIn("list=[]", self.res["start"])
        self.assertIn("shown=false", self.res["start"])

    def test_a_pro_x_input_node_alone_never_lists_a_pro_x(self):
        # the /proc node of a switched-off (or absent) PRO X: no tab
        self.assertEqual(self.res["proc_noprox"], "ids=[]")

    def test_it_appears_within_two_seconds_with_fresh_values(self):
        self.assertIn('ids=["prox"]', self.res["on"])
        self.assertLessEqual(self.ms("on"), 2000)
        self.assertIn("dpi=1500", self.res["on"])        # read from the device, not from a cache
        self.assertIn("status", self.seg["A"])
        self.assertIn("onboard-read", self.seg["A"])

    def test_it_disappears_within_two_seconds(self):
        self.assertIn("ids=[]", self.res["off"])
        self.assertLessEqual(self.ms("off"), 2000)
        self.assertIn("hasData=false", self.res["off"])  # nothing cached stays on the page
        self.assertIn("dpi=0", self.res["off"])

    def test_no_write_is_ever_sent_to_a_mouse_that_does_not_answer(self):
        for name in ("A", "C"):                          # before it answers, and the whole time it is off (clicks went through)
            self.assertFalse([c for c in self.seg[name] if c in WRITES], (name, self.seg[name]))

    def test_nothing_waits_for_it_and_fires_when_it_wakes(self):
        # after it came back (D then E): only reads
        after = self.seg["D"] + self.seg["E"]
        self.assertFalse([c for c in after if c in WRITES], after)

    def test_on_return_it_is_read_from_the_device(self):
        self.assertTrue({"status", "onboard-read"} <= set(self.seg["D"] + self.seg["E"]), self.seg)
        self.assertIn("dpi=1500", self.res["back"])      # the device's value, not the 1234 the click tried
        self.assertLessEqual(self.ms("back"), 2000)

    def test_opening_the_panel_corrects_a_stale_tab_at_once(self):
        self.assertIn("ids=[]", self.res["open_ping"])
        self.assertLessEqual(self.ms("open_ping") - 300, 1000)   # minus the 300 ms the test waits before opening

    def test_asleep_stays_with_its_values_and_no_flap(self):
        self.assertIn("shown=true", self.res["asleep"])
        self.assertIn('ids=["prox"]', self.res["asleep"])
        self.assertIn("dpi=1500", self.res["asleep"])    # the cached value stays on the page
        self.assertIn("hasData=true", self.res["asleep"])
        self.assertIn("shown=true", self.res["still"])
        self.assertNotIn("TIMEOUT", self.res.get("asleep", ""))

    def test_writes_wait_while_asleep_and_go_after_it_wakes(self):
        self.assertEqual(self.res["waitnow"], "true")
        self.assertFalse([c for c in self.seg["G"] if c in WRITES], self.seg["G"])   # nothing sent while asleep
        self.assertIn("waiting=true", self.res["still"])
        after = self.seg["H"]
        self.assertTrue({"status", "onboard-read"} <= set(after), after)       # read again on waking
        self.assertTrue([c for c in after if c in WRITES], after)               # then the click that waited goes
        self.assertIn("asleep=false waiting=false", self.res["woke"])
        self.assertIn('ids=["prox"]', self.res["woke"])

    def test_stage_is_the_devices_not_the_click(self):
        self.assertIn("stage=1", self.res["back"])       # the click asked stage 5 (index 4)


if __name__ == "__main__":
    unittest.main()
