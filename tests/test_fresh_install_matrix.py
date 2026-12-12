"""Fresh install matrix: every registered device on a machine with nothing set up (clean HOME, no tools on PATH, no rules, no packages, fake sysfs).
For each device its page must load into one of two states, never an empty or broken page:
  working      every required requirement is met, or
  Needs setup  the strip names what is missing (en + es) and has something to click or a command to run.
Read only: no pkexec, no device write, no real package manager. Report: ~/agx-reports/rigset-fresh-matrix.md (device | gap | fix)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import test_rigset_setup as T
import test_setup_manifests as M
from helpers_load import HELPERS

ROOT = os.path.dirname(HELPERS)
# device (setup id) -> (entry as Devices.qml builds it, page file, the helper and its read-only first command)
MATRIX = {
    "prox": ({"id": "prox"}, "CardView.qml", ("rigset-ctl", ["status"])),
    "keychron-q3": ({"id": "q3", "name": "Keychron Q3", "kind": "keyboard"}, "Q3Page.qml", ("q3-ctl", ["read"])),
    "xm4": ({"id": "xm4", "name": "WH-1000XM4", "kind": "headphones"}, "Xm4Page.qml", ("xm4-ctl", ["detect"])),
    "ath-m50x": ({"id": "ath", "name": "ATH-M50xBT2", "kind": "headphones"}, "Atm50Page.qml", ("bt-ctl", ["status", "00:11:22:33:44:55"])),
    "huawei-freebuds-pro": ({"id": "huawei-freebuds-pro", "name": "HUAWEI FreeBuds Pro", "kind": "headphones"}, "HuaweiFreeBudsProPage.qml",
                            ("huawei-freebuds-pro-ctl", ["detect"])),
    "monitor": ({"id": "mon", "name": "MPG321UX OLED", "kind": "monitor"}, "MonitorPage.qml", ("monitor-ctl", ["detect"])),
    "sysaudio": ({"id": "sysaudio"}, "SystemAudioPage.qml", ("audio-ctl", ["status"])),
    "mx-master": ({"id": "mx", "name": "MX Master 3S", "kind": "mouse"}, "DevPage.qml", ("logi-ctl", ["master", "read"])),
    "dh747-bcorne": ({"id": "dh747-bcorne", "name": "DH747 BCORNE", "kind": "keyboard"}, "Dh747BcornePage.qml", ("dh747-bcorne-ctl", ["detect"])),
    "yeti": ({"id": "yeti", "name": "Yeti Nano", "kind": "mic"}, "YetiPage.qml", None),
}
# external tools a helper starts -> the package that owns them
TOOL_PKG = {"pactl": "libpulse", "pw-cli": "pipewire", "pw-dump": "pipewire", "pw-record": "pipewire", "wpctl": "wireplumber",
            "bluetoothctl": "bluez-utils", "ddcutil": "ddcutil", "lsusb": "usbutils", "amixer": "alsa-utils"}
# helper script -> devices whose page runs it
USERS = {"audio-ctl": ["sysaudio"], "bt-ctl": ["ath-m50x", "xm4"], "xm4-ctl": ["xm4"], "huawei-freebuds-pro-ctl": ["huawei-freebuds-pro"],
         "monitor-ctl": ["monitor"], "sink-level": ["sysaudio"]}


def bare_host():
    t = tempfile.mkdtemp()
    s, f = M.real(t)
    owner = {t_: p_ for t_, p_ in TOOL_PKG.items()}
    s.p_pkg = lambda n: n in f.installed
    s.p_which = lambda n: owner.get(n) in f.installed       # a tool exists once its package is installed
    s.p_file = lambda p: False
    s.p_hidraw_writable = lambda ids: any(os.path.exists(os.path.join(t, "etc/udev/rules.d", n)) for n in os.listdir(os.path.join(t, "etc/udev/rules.d")))
    s.p_hidraw_ble_writable = lambda n: s.p_hidraw_writable("")
    s.p_input_readable = lambda n: s.p_hidraw_writable("")
    s.p_writable = lambda p: s.p_hidraw_writable("")
    return s, f


def run_helper(name, args, home, bin_dir, prox=False):
    path = os.path.join(HELPERS, name)
    env = {"HOME": home, "PATH": bin_dir, "LANG": "C"}      # nothing else: no XDG dirs, no tools, no session bus
    if prox:    # a machine without the AUR driver
        code = "import sys, runpy; sys.modules['gpro_control'] = None; sys.argv = [%r] + sys.argv[1:]; runpy.run_path(%r, run_name='__main__')" % (name, path)
        cmd = [sys.executable, "-c", code] + args
    else:
        cmd = [sys.executable, path] + args
    return subprocess.run(cmd, capture_output=True, text=True, timeout=40, env=env, cwd=home)


class Matrix(unittest.TestCase):
    def setUp(self):
        self.bin = tempfile.mkdtemp()     # empty: no pactl, no ddcutil, no bluetoothctl
        self.s, self.f = bare_host()
        self.check = {d["device"]: d for d in self.s.check()["devices"]}

    def test_every_registered_device_is_in_the_matrix(self):
        self.assertEqual(set(MATRIX), set(M.DEVICES))

    def test_clean_machine_page_is_working_or_needs_setup_never_blank(self):
        for did in MATRIX:
            c = self.check[did]
            self.assertTrue(c["name"], did)
            self.assertTrue(c["steps"], did + ": a device that needs nothing on a bare host is a missing requirement")
            unmet = [x for x in c["steps"] if not x["ok"]]
            self.assertTrue(unmet, did + ": bare host must show 'Needs setup'")
            self.assertEqual(c["ok"], not any(x["level"] == "required" for x in unmet), did)
            for x in unmet:
                for k in ("what", "does"):
                    self.assertTrue(x[k]["en"] and x[k]["es"], (did, x["id"], k))
                if x["level"] == "optional":
                    self.assertTrue(x["degrades"]["en"] and x["degrades"]["es"], (did, x["id"]))
                if x["kind"] == "manual":
                    self.assertTrue(x["command"], (did, x["id"]))

    def test_after_the_click_every_device_is_working(self):
        """Apply every device on the bare host (fake pkexec): the strip goes away; only manual steps (AUR, modprobe) and the pinned download stay, each with its command."""
        for did in MATRIX:
            self.s.apply(did)
        now = {d["device"]: d for d in self.s.check()["devices"]}
        for did, c in now.items():
            for x in c["steps"]:
                if not x["ok"]:
                    self.assertIn(x["kind"], ("manual", "user"), (did, x["id"]))   # user = a pinned download, faked in test_setup_manifests

    def test_every_tool_a_helper_starts_is_covered_by_a_requirement(self):
        ms = self.s.load()
        for helper, devs in USERS.items():
            with open(os.path.join(HELPERS, helper)) as fh:
                src = fh.read()
            used = {t for t in TOOL_PKG if re.search(r'\[\s*"%s"' % re.escape(t), src)}
            self.assertTrue(used, helper)
            for did in devs:
                have = set()
                for r in ms[did]["requirements"]:
                    have.update(r["apply"].get("pkgs", []))
                for t in used:
                    self.assertIn(TOOL_PKG[t], have, "%s runs '%s' (%s) but %s has no requirement for it" % (helper, t, TOOL_PKG[t], did))

    def test_helpers_answer_one_json_line_on_a_clean_home_without_tools(self):
        for did, (entry, page, h) in MATRIX.items():
            if not h:
                continue
            home = tempfile.mkdtemp()
            p = run_helper(h[0], h[1], home, self.bin, prox=(did == "prox"))
            self.assertNotIn("Traceback", p.stderr, (did, p.stderr[-400:]))
            lines = [l for l in p.stdout.splitlines() if l.strip()]
            self.assertTrue(lines, "%s printed nothing: the page would be empty (%s)" % (did, p.stderr[-200:]))
            o = json.loads(lines[-1])
            self.assertIn("ok", o, did)
            if not o["ok"]:
                self.assertTrue(o.get("error") or o.get("code"), "%s failed without saying why: %s" % (did, lines[-1]))
            shutil.rmtree(home, ignore_errors=True)

    def test_every_device_has_a_page_and_the_panel_maps_it_to_its_manifest(self):
        for did, (entry, page, h) in MATRIX.items():
            self.assertTrue(os.path.exists(os.path.join(ROOT, "qml", page)), page)
        node = shutil.which("node")
        if not node:
            self.skipTest("no node")
        with open(os.path.join(ROOT, "qml/Devices.qml")) as fh:
            src = fh.read()
        m = re.search(r"  function setupKey\(e\) \{.*?\n  \}\n", src, re.S)
        self.assertTrue(m)
        js = m.group(0).replace("  function setupKey", "function setupKey", 1)
        prog = js + "\nconst m = %s;\nconsole.log(JSON.stringify(Object.keys(m).map(k => [k, setupKey(m[k])])))" % json.dumps({k: v[0] for k, v in MATRIX.items()})
        out = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        for did, key in json.loads(out.stdout):
            self.assertEqual(key, did, "Devices.qml setupKey maps the %s entry to '%s': its page never shows 'Needs setup'" % (did, key))


if __name__ == "__main__":
    unittest.main()
