"""The real helpers/*.requirements.json files and udev fragments: shape, names, shared keys, rule syntax, and a full fake cycle."""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import test_rigset_setup as T
from helpers_load import HELPERS, load

rs = load("rigset-setup")
import requirements_schema as schema  # noqa: E402
DEVICES = {"dh747-bcorne", "mx-master", "yeti", "prox", "sysaudio", "monitor", "keychron-q3", "xm4", "ath-m50x", "huawei-freebuds-pro"}
EMPTY = set()      # no device ships an empty list any more: the Bluetooth ones need bluez-utils


def real(t, fake=None):
    """The real manifests copied into the temp dir (so a test may pin its own fake download), everything else faked and inside t."""
    fake = fake or T.Fake()
    mdir = os.path.join(t, "helpers")
    shutil.copytree(HELPERS, mdir, ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(os.path.join(t, "etc/udev/rules.d"), exist_ok=True)
    s = rs.Setup(manifests=mdir, state_dir=os.path.join(t, "state"), root=t, run=fake.run, elevate=fake.elevate,
                 sysfs=os.path.join(t, "sys"), devdir=os.path.join(t, "dev"), user="tester", fetch=fake.fetch,
                 sleep=lambda x: None, home=os.path.join(t, "home"))
    fake.setup = s
    return s, fake


class Manifests(unittest.TestCase):
    def test_every_device_has_a_valid_manifest(self):
        ms = rs.Setup(manifests=HELPERS).load()
        self.assertEqual(set(ms), DEVICES)
        for did in EMPTY:
            self.assertEqual(ms[did]["requirements"], [], did)
        for p in glob.glob(os.path.join(HELPERS, "*.requirements.json")):
            with open(p) as fh:
                self.assertEqual(schema.validate(json.load(fh), os.path.basename(p)[:-len(".requirements.json")]), [], p)
        for p in glob.glob(os.path.join(HELPERS, "*.requirements.json")):
            self.assertIn(os.path.basename(p)[:-len(".requirements.json")], DEVICES)

    def test_one_udev_fragment_per_device_and_names_pass_the_root_whitelist(self):
        ms = rs.Setup(manifests=HELPERS).load()
        seen = {}
        for did, m in ms.items():
            for s in m["requirements"]:
                for f in s["apply"].get("files", []):
                    name = os.path.basename(f["dest"])
                    self.assertRegex(name, rs.RULE_NAME)
                    self.assertTrue(os.path.exists(os.path.join(HELPERS, f["source"])), f["source"])
                    if f["dest"] in seen:
                        self.assertTrue(s.get("shared_key"), "two devices write one fragment only as a shared requirement")
                    seen[f["dest"]] = did
        self.assertEqual(sorted(os.path.basename(x) for x in seen),
                         ["60-sirallap-uinput.rules", "61-sirallap-rigset-dh747-bcorne.rules", "61-sirallap-rigset-keychron-q3.rules", "61-sirallap-rigset-mx-master.rules", "61-sirallap-rigset-prox.rules", "61-sirallap-rigset-yeti.rules"])
        legacy = {s["apply"]["legacy"]["path"] for m in ms.values() for s in m["requirements"] if "legacy" in s["apply"]}
        self.assertEqual(legacy, {"/etc/udev/rules.d/61-serallap-rigset.rules"})
        for m in ms.values():
            for s in m["requirements"]:
                for lg in [s["apply"].get("legacy")] if s["apply"].get("legacy") else []:
                    self.assertTrue(set(lg["after_all"]) <= set(seen))

    def test_shared_keys_agree(self):
        ms = rs.Setup(manifests=HELPERS).load()
        by = {}
        for m in ms.values():
            for s in m["requirements"]:
                if s.get("shared_key"):
                    by.setdefault(s["shared_key"], []).append(json.dumps([s["check"], s["apply"]], sort_keys=True))
        self.assertEqual(set(by), {"pkg:lsp-plugins-lv2", "pkg:alsa-utils", "udev:uinput", "pkg:bluez-utils", "pkg:pipewire-audio"})
        for k, v in by.items():
            self.assertEqual(len(set(v)), 1, k + ": every device must run the same step")
        self.assertGreater(len(by["pkg:lsp-plugins-lv2"]), 1)

    def test_ble_rule_matches_the_zero_ids_by_name(self):
        with open(os.path.join(HELPERS, "udev/61-sirallap-rigset-mx-master.rules")) as fh:
            t = fh.read()
        self.assertRegex(t, r'KERNELS=="0005:0000:0000\.\*".*HID_NAME.*MX Master 3')

    @unittest.skipUnless(shutil.which("udevadm"), "no udevadm")
    def test_rules_pass_udevadm_verify(self):
        r = subprocess.run(["udevadm", "verify"] + glob.glob(os.path.join(HELPERS, "udev/*.rules")), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_manifest_applies_anything_but_whitelisted_kinds(self):
        for m in rs.Setup(manifests=HELPERS).load().values():
            for s in m["requirements"]:
                a = s["apply"]
                if a["kind"] == "pkg":
                    for p in a["pkgs"]:
                        self.assertRegex(p, rs.PKG_NAME)
                if a["kind"] == "manual":
                    self.assertEqual(s["undo"], "none")


class FakeHost(unittest.TestCase):
    """A host with nothing set up: every apply runs through the fake pkexec / fake download, no real command."""

    def host(self):
        t = tempfile.mkdtemp()
        s, f = real(t)
        etc = os.path.join(t, "etc/udev/rules.d")
        has = lambda n: os.path.exists(os.path.join(etc, n))
        owner = {"amixer": "alsa-utils", "wpctl": "wireplumber", "pactl": "libpulse", "ddcutil": "ddcutil", "lsusb": "usbutils",
                 "pw-cli": "pipewire", "pw-dump": "pipewire", "bluetoothctl": "bluez-utils"}
        dest = os.path.join(t, "home/.local/lib/ladspa/librnnoise_ladspa.so")
        s.p_pkg = lambda n: n in f.installed
        s.p_which = lambda n: owner.get(n) in f.installed
        s.p_file = lambda p: os.path.exists(dest) if "rnnoise" in p else False
        s.p_writable = lambda p: has("60-sirallap-uinput.rules")
        s.p_hidraw_writable = lambda ids: has("61-sirallap-rigset-%s.rules" % ("prox" if "C094" in ids else ("yeti" if "0AB1" in ids else "mx-master")))
        s.p_hidraw_ble_writable = lambda n: has("61-sirallap-rigset-mx-master.rules")
        s.p_hidraw_any_writable = lambda ids, n: has("61-sirallap-rigset-mx-master.rules")
        s.p_input_readable = lambda n: has("61-sirallap-rigset-yeti.rules")
        z = T.zipped("linux-rnnoise/ladspa/librnnoise_ladspa.so", b"fake plugin")
        f.blob = z
        p = os.path.join(t, "helpers/yeti.requirements.json")      # the copy gets the fake archive's pin; the real pin is checked by Pins
        with open(p) as fh:
            m = json.load(fh)
        next(r for r in m["requirements"] if r["id"] == "ladspa-rnnoise")["apply"]["download"]["sha256"] = hashlib.sha256(z).hexdigest()
        T.put(p, json.dumps(m))
        os.makedirs(s.backup_dir)
        return t, s, f, dest

    def test_yeti_is_one_click_one_prompt_and_needs_no_login(self):
        t, s, f, dest = self.host()
        c = {d["device"]: d for d in s.check()["devices"]}
        self.assertFalse(c["yeti"]["ok"], "udev-yeti and alsa-utils are required")
        lv = {x["id"]: x["level"] for x in c["yeti"]["steps"]}
        self.assertEqual(lv, {"udev-yeti": "required", "pkg-alsa-utils": "required", "pkg-lsp-lv2": "optional", "ladspa-rnnoise": "optional"})
        r = s.apply("yeti")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(f.pkexec), 1, "the rule, alsa-utils and lsp-plugins-lv2 under ONE password")
        self.assertEqual(f.pkexec[0][-1], "udev-yeti,pkg-alsa-utils,pkg-lsp-lv2")
        self.assertTrue(os.path.exists(dest), "RNNoise: user-level download, no prompt")
        self.assertFalse(any(x.get("relogin") for x in r["steps"]), "nothing needs a new login")
        self.assertFalse(any(cmd[0] in ("usermod", "gpasswd") for cmd in f.cmds), "no group change anywhere")
        c = {d["device"]: d for d in s.check()["devices"]}
        self.assertTrue(c["yeti"]["ok"] and all(x["ok"] for x in c["yeti"]["steps"]), "the card re-checks to normal")

    def test_shared_packages_are_asked_once_across_devices(self):
        t, s, f, dest = self.host()
        self.assertTrue(s.apply("yeti")["ok"])
        n = len(f.pkexec)
        r = s.apply("sysaudio")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(f.pkexec), n + 1)
        self.assertEqual(f.pkexec[-1][-1], "pkg-pipewire,pkg-pipewire-tools", "lsp and alsa were done by the Yeti")

    def test_mx_master_one_prompt_for_receiver_ble_and_uinput(self):
        t, s, f, dest = self.host()
        self.assertTrue(s.apply("mx-master")["ok"])
        self.assertEqual(len(f.pkexec), 1)
        self.assertTrue(os.path.exists(os.path.join(t, "etc/udev/rules.d/61-sirallap-rigset-mx-master.rules")))
        self.assertTrue(os.path.exists(os.path.join(t, "etc/udev/rules.d/60-sirallap-uinput.rules")))

    def test_prox_has_no_package_step_only_the_udev_rule(self):
        t, s, f, dest = self.host()
        r = s.apply("prox")
        self.assertEqual([x["id"] for x in r["steps"]], ["udev-prox"])
        self.assertEqual(len(f.pkexec), 1)
        self.assertEqual(f.pkexec[0][-1], "udev-prox")

    def test_undo_yeti_one_prompt_shared_stay_while_sysaudio_is_here(self):
        t, s, f, dest = self.host()
        s.apply("yeti")
        n = len(f.pkexec)
        u = s.undo("yeti", detected=["yeti", "sysaudio"])
        self.assertEqual(len(f.pkexec), n + 1, "one prompt to undo")
        codes = {x["id"]: x.get("code") for x in u["steps"]}
        self.assertEqual((codes["pkg-lsp-lv2"], codes["pkg-alsa-utils"]), ("shared_in_use", "shared_in_use"))
        self.assertFalse(os.path.exists(os.path.join(t, "etc/udev/rules.d/61-sirallap-rigset-yeti.rules")))
        self.assertFalse(os.path.exists(dest))

    def test_devices_with_no_needs_have_nothing_to_do(self):
        t, s, f, dest = self.host()
        for d in EMPTY:
            self.assertEqual(s.apply(d)["steps"], [])
        self.assertEqual(f.pkexec, [])


class Pins(unittest.TestCase):
    def test_the_download_is_https_pinned_and_user_level(self):
        d = next(r for r in rs.Setup(manifests=HELPERS).load()["yeti"]["requirements"] if r["id"] == "ladspa-rnnoise")
        dl = d["apply"]["download"]
        self.assertTrue(dl["url"].startswith("https://"))
        self.assertRegex(dl["sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(dl["dest"].startswith("~/"))

    def test_no_manifest_uses_a_group(self):
        for did, m in rs.Setup(manifests=HELPERS).load().items():
            for r in m["requirements"]:
                self.assertNotEqual(r["apply"]["kind"], "group", "%s/%s: prefer a uaccess udev rule, a group needs a new login" % (did, r["id"]))


if __name__ == "__main__":
    unittest.main()
