#!/usr/bin/env python3
"""Fresh user, no devices: the panel is run offscreen (quickshell) with every device source faked empty.
Fails if any device tab or tile appears, or if QML logs a warning or an error.
Second case: one generic USB mouse (not a supported device) must not appear either.
Fake input only: no hidraw, no Bluetooth, no ddcutil, no real state dir (HOME and XDG_STATE_HOME are temp dirs).
Run: python3 tests/test_fresh_user.py            (needs quickshell + /usr/share/omarchy/shell)
Render the empty All page: python3 tests/test_fresh_user.py --png OUT.png"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, sys, tempfile, threading, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

# /proc/bus/input/devices of a laptop with nothing of ours: power button, keyboard, touchpad (no Logitech, no Keychron)
BASE_INPUT = """I: Bus=0019 Vendor=0000 Product=0001 Version=0000
N: Name="Power Button"
P: Phys=PNP0C0C/button/input0
H: Handlers=kbd event0

I: Bus=0011 Vendor=0001 Product=0001 Version=ab41
N: Name="AT Translated Set 2 keyboard"
P: Phys=isa0060/serio0/input0
H: Handlers=sysrq kbd event3 leds
"""
# a G PRO X behind its receiver: the kernel lists it whether the mouse is on or off
PROX_RECEIVER = """
I: Bus=0003 Vendor=046d Product=c54d Version=0111
N: Name="Logitech PRO X Wireless"
P: Phys=usb-0000:00:14.0-3/input1:1
H: Handlers=mouse1 event7
"""
GENERIC_MOUSE = """
I: Bus=0003 Vendor=1234 Product=5678 Version=0111
N: Name="Acme USB Optical Mouse"
P: Phys=usb-0000:00:14.0-2/input0
H: Handlers=mouse0 event5
"""
# wpctl status with only a generic analog sink and source, and a generic analog default source
WPCTL = """Audio
 ├─ Sinks:
 │  *   40. Built-in Audio Analog Stereo [vol: 0.40]
 ├─ Sources:
 │  *   41. Built-in Audio Analog Stereo [vol: 1.00]
 └─ Filters:
DEFSRC=alsa_input.pci-0000_00_1f.3.analog-stereo"""

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var win: null
  Devices { id: devs }
  function run() {
    const parts = [@@INPUT@@, @@WPCTL@@, "", @@XM4DEVS@@, @@REGDEVS@@, @@MONITOR@@, ""]
    devs.table = @@TABLE@@   // the FileView loads it a moment after start; the scan runs on a loaded table
    devs.proxOn = @@PROXON@@
    devs.list = devs.parseDevices(parts.join("\n@@@\n"))
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    const bg = Qt.createQmlObject('import QtQuick; Rectangle { width: 1128; height: 804; color: "#1b1b22" }', win.contentItem, "bg")
    const st = Qt.createQmlObject('import QtQuick; QtObject { property bool hasData: false; property bool connected: false; property bool asleep: false; property int battery: -1; property bool charging: false; property int cur: -1; property bool auto: false; property bool autoLive: false; property var apps: []; property string perm: "ok" }', sr, "st")
    const rc = Qt.createComponent("qml/DevRail.qml"), hc = Qt.createComponent("qml/AllHome.qml")
    if (rc.status !== 1 || hc.status !== 1) { console.log("RESULT " + JSON.stringify({ error: rc.errorString() + hc.errorString() })); Qt.quit(); return }
    const rail = rc.createObject(bg, { width: 1128, devs: devs.live, cur: "all", st: st })
    const home = hc.createObject(bg, { y: 56, opened: true, st: st, devs: devs.live, visible: true })
    tm.rail = rail; tm.home = home; tm.start()
  }
  Timer {
    id: tm; interval: 1500
    property var rail: null
    property var home: null
    onTriggered: {
      console.log("RESULT " + JSON.stringify({ rail: rail.items.filter(i => !i.sep).map(i => i.id), list: devs.live.map(e => e.id),
        empty: home.empty, railText: rail.items.map(i => i.label || "").join("|"), topText: home.topList.map(t => [t.label, t.big, t.sub].join(" ")).join("|"), hand: home.topList.some(t => t.slot === "hand"),
        outId: home.outId, railOut: rail.outId, outs: home.gridDevs.map(t => ({ id: t.id, here: home.outId === t.id })), tones: home.gridDevs.map(t => ({ id: t.id, name: t.name, tone: String(home.toneOf(t)) })),
        empty: home.empty, tiles: home.tiles.filter(t => !t.top).map(t => t.id), gridDevs: home.gridDevs.map(t => t.id) }))
      const png = "@@PNG@@"
      if (png) home.parent.grabToImage(function(res) { res.saveToFile(png); console.log("RESULT DONE"); Qt.quit() })
      else { console.log("RESULT DONE"); Qt.quit() }
    }
  }
  Component.onCompleted: run()
}
'''


def run_panel(input_text, png="", prox_on=False, xm4devs='{"ok":true,"devices":[]}', regdevs='{"ok":true,"devices":[]}', stubs=None, monitor='{"ok":true,"found":false,"usb":false}'):
    """-> (result dict, list of warning/error log lines)"""
    d = tempfile.mkdtemp(prefix="fresh.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        # qml is copied so that Th.helper() (../helpers from qml/) lands on stub helpers: no helper reads this machine
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        os.makedirs(os.path.join(d, "helpers"))
        shutil.copy(os.path.join(ROOT, "helpers", "devices.json"), os.path.join(d, "helpers", "devices.json"))
        helpers = dict((("rigset-ctl", '{"ok":true,"devices":[],"registered":[],"ignored":[]}'), ("xm4-ctl", '{"ok":true,"devices":[]}'),
                       ("monitor-ctl", '{"ok":true,"found":false,"usb":false}'), ("audio-ctl", "{}"), ("logi-ctl", "{}"), ("yeti-ctl", "{}"), ("q3-ctl", "{}"), ("power.sh", ""), ("sink-level", "")))
        helpers.update(stubs or {})
        for h, out in helpers.items():
            with open(os.path.join(d, "helpers", h), "w") as f:
                f.write("#!/bin/sh\necho '%s'\n" % out)
            os.chmod(os.path.join(d, "helpers", h), 0o755)
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@INPUT@@", json.dumps(input_text)).replace("@@WPCTL@@", json.dumps(WPCTL)).replace("@@XM4DEVS@@", json.dumps(xm4devs)).replace("@@REGDEVS@@", json.dumps(regdevs)).replace("@@MONITOR@@", json.dumps(monitor)).replace("@@PNG@@", png).replace("@@TABLE@@", open(os.path.join(ROOT, "helpers", "devices.json")).read()).replace("@@PROXON@@", "true" if prox_on else "false"))
        home = os.path.join(d, "home")
        os.makedirs(home)
        bindir = os.path.join(d, "bin")  # fake tools: every device source answers "nothing here"
        os.makedirs(bindir)
        for t in ("ddcutil", "bluetoothctl", "upower", "udevadm", "wpctl", "pactl", "hidraw"):
            with open(os.path.join(bindir, t), "w") as f:
                f.write("#!/bin/sh\nexit 0\n")
            os.chmod(os.path.join(bindir, t), 0o755)
        env = qs_env(HOME=home, XDG_STATE_HOME=os.path.join(d, "state"),
                   XDG_CONFIG_HOME=os.path.join(home, ".config"), XDG_CACHE_HOME=os.path.join(home, ".cache"),
                   PATH=bindir + ":" + os.environ.get("PATH", ""))
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(60, proc.kill)
        t.start()
        res, bad = {}, []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "RESULT " in l:
                    v = re.sub(r".*RESULT ", "", l).strip()
                    if v == "DONE":
                        break
                    res = json.loads(v)
                elif re.search(r"QFSFileEngine::open: No file name|HYPRLAND_INSTANCE_SIGNATURE|qtengine.configwatcher", l):
                    continue  # the offscreen harness has no Hyprland and no Qt config file: not the panel's
                elif re.search(r"\b(WARN|ERROR|FATAL)\b|ReferenceError|TypeError|is not defined|Cannot read|Unable to assign", l):
                    bad.append(l)
        finally:
            t.cancel()
            proc.kill()
            proc.wait()
        return res, bad
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the omarchy shell is not installed")
class FreshUser(unittest.TestCase):
    def check(self, input_text):
        res, bad = run_panel(input_text)
        self.assertNotIn("error", res, res)
        self.assertEqual(res.get("rail"), ["all"], "a device tab appeared: %s" % res)
        self.assertEqual(res.get("list"), [], "the device list is not empty: %s" % res)
        self.assertEqual(res.get("tiles"), [], "a device tile appeared: %s" % res)
        self.assertNotIn("PRO X", res.get("railText", ""), "a PRO X tab text is in the tab row: %s" % res)
        self.assertNotIn("No mouse", res.get("topText", ""), "a placeholder mouse tile is shown: %s" % res)
        self.assertNotIn("Connect or wake", res.get("topText", ""), res)
        self.assertFalse(res.get("hand"), "the In your hand slot exists with no mouse answering: %s" % res)
        self.assertTrue(res.get("empty"), "the empty state (No supported devices yet) is not shown: %s" % res)
        self.assertEqual(bad, [], "QML logged warnings or errors")

    def test_fresh_user_no_devices(self):
        self.check(BASE_INPUT)

    def test_prox_behind_receiver_hidden_while_it_does_not_answer(self):
        self.check(BASE_INPUT + PROX_RECEIVER)

    def test_prox_shows_once_it_answers(self):
        res, _ = run_panel(BASE_INPUT + PROX_RECEIVER, prox_on=True)  # warnings ignored: the stub store has no mouse fields
        self.assertEqual(res.get("rail"), ["all", "prox"], res)

    def test_one_generic_usb_mouse_does_not_appear(self):
        self.check(BASE_INPUT + GENERIC_MOUSE)


if __name__ == "__main__":
    if "--png" in sys.argv:
        out = os.path.abspath(sys.argv[sys.argv.index("--png") + 1])
        res, bad = run_panel(BASE_INPUT, out)
        print(res, bad)
    else:
        unittest.main()
