"""Autoreg: registry, detection of unknown devices, the kit pick, the request link. Fake devices only."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from helpers_load import HELPERS  # noqa: E402

sys.path.insert(0, HELPERS)
import autoreg  # noqa: E402

MAC = "AA:BB:CC:00:11:22"
BT = "Device %s Acme Buds X2\nDevice 11:22:33:44:55:66 WH-1000XM4\nDevice 66:55:44:33:22:11 MX Master 3\n" % MAC
INFO = "Device %s (public)\n\tName: Acme Buds X2\n\tIcon: audio-headphones\n\tConnected: yes\n\tBattery Percentage: 0x55 (85)\n" % MAC
def _node(head, i, name, desc, bus="", vid="", pid=""):
    p = ""
    if bus:
        p += '\t\tdevice.bus = "%s"\n' % bus
    if vid:
        p += '\t\tdevice.vendor.id = "%s"\n\t\tdevice.product.id = "%s"\n' % (vid, pid)
    return "%s #%d\n\tName: %s\n\tDescription: %s\n\tProperties:\n%s" % (head, i, name, desc, p)


SINKS = (_node("Sink", 1, "bluez_output.AA_BB_CC_00_11_22.1", "Acme Buds X2").replace("\tProperties:", '\t\tapi.bluez5.codec = "aac"\n\tProperties:')
         + _node("Sink", 2, "alsa_output.usb-Acme_Dock_9-00.analog-stereo", "Acme Dock 9 Headset", "usb", "1234", "0001")
         + _node("Sink", 3, "alsa_output.pci-0000_00_1f.3.analog-stereo", "Built-in Audio Analog Stereo", "pci")
         + _node("Sink", 4, "alsa_output.pci-0000_01_00.1.hdmi-stereo", "GPU HDMI Audio", "pci")
         + _node("Sink", 5, "rigset_chain", "Rigset Chain")
         + _node("Sink", 6, "effect_input.eq", "Effect Eq")
         + _node("Sink", 7, "easyeffects_sink", "Easy Effects Sink")
         + _node("Sink", 8, "Cable_Input", "Cable Input"))
SOURCES = (_node("Source", 1, "alsa_input.usb-Acme_Dock_9-00.analog-stereo", "Acme Dock 9 Headset Mic", "usb", "1234", "0001")
           + _node("Source", 2, "alsa_input.pci-0000_00_1f.3.analog-stereo", "Built-in Audio Analog Stereo", "pci")
           + _node("Source", 3, "alsa_input.usb-Acme_Podcast_Mic-00.analog-stereo", "Acme Podcast Mic", "usb", "1234", "0002")
           + _node("Source", 4, "alsa_output.usb-Acme_Dock_9-00.analog-stereo.monitor", "Monitor of Dock", "usb", "1234", "0001"))
USB = [  # sysfs, parsed by parse_usb: a headset (audio + HID buttons), a mouse, a keyboard, a mic, and things that must never show
    {"vid": "1234", "pid": "0001", "manufacturer": "Acme", "product": "Dock 9 Headset", "removable": "removable", "dclass": "00",
     "ifaces": [("01", "00"), ("01", "00"), ("03", "00")]},
    {"vid": "1234", "pid": "0002", "manufacturer": "Acme", "product": "Podcast Mic", "removable": "removable", "dclass": "00", "ifaces": [("01", "00")]},
    {"vid": "1234", "pid": "0003", "manufacturer": "Acme", "product": "Orbit Mouse", "removable": "removable", "dclass": "00", "ifaces": [("03", "02")]},
    {"vid": "1234", "pid": "0004", "manufacturer": "Acme", "product": "Orbit Keys", "removable": "unknown", "dclass": "00", "ifaces": [("03", "01"), ("03", "00")]},
    {"vid": "1234", "pid": "0005", "manufacturer": "Acme", "product": "Orbit Pad", "removable": "removable", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "8888", "pid": "0001", "manufacturer": "Chassis", "product": "Internal Keyboard", "removable": "fixed", "dclass": "00", "ifaces": [("03", "01")]},
    {"vid": "8888", "pid": "0002", "manufacturer": "Chassis", "product": "Internal Touchpad", "removable": "fixed", "dclass": "00", "ifaces": [("03", "02")]},
    {"vid": "8888", "pid": "0003", "manufacturer": "Chassis", "product": "Internal Mic", "removable": "fixed", "dclass": "00", "ifaces": [("01", "00")]},
    {"vid": "1d6b", "pid": "0002", "manufacturer": "Linux", "product": "xHCI Host Controller", "removable": "unknown", "dclass": "09", "ifaces": [("09", "00")]},
    {"vid": "1235", "pid": "0001", "manufacturer": "Micro-Star INT'L CO., LTD.", "product": "MSI MYSTIC LIGHT", "removable": "unknown", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "1235", "pid": "0002", "manufacturer": "ASUSTek", "product": "AURA LED Controller", "removable": "unknown", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "1235", "pid": "0003", "manufacturer": "Gigabyte", "product": "RGB Fusion 2.0", "removable": "unknown", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "1235", "pid": "0004", "manufacturer": "NZXT", "product": "NZXT Hub", "removable": "unknown", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "1235", "pid": "0005", "manufacturer": "Corsair", "product": "Corsair Lighting Node Core", "removable": "unknown", "dclass": "00", "ifaces": [("03", "00")]},
    {"vid": "1235", "pid": "0006", "manufacturer": "Compx", "product": "2.4G Receiver", "removable": "unknown", "dclass": "00", "ifaces": [("03", "01"), ("03", "02"), ("03", "00")]},
    {"vid": "1234", "pid": "0006", "manufacturer": "Acme", "product": "Orbit Cam", "removable": "removable", "dclass": "ef", "ifaces": [("0e", "00"), ("01", "00")]},
]


def found(reg=(), dismissed=(), bt=BT):
    conn = autoreg.parse_bt_devices(bt)
    return autoreg.detect(conn, {MAC: autoreg.parse_bt_info(INFO)}, autoreg.parse_sinks(SINKS), list(reg), dismissed,
                          sources=autoreg.parse_sources(SOURCES), usb=autoreg.parse_usb(USB))


def by_name(rows):
    return {r["name"]: r for r in rows}


class Detect(unittest.TestCase):
    def test_unknown_headphones_found_with_facts(self):
        r = by_name(found())["Acme Buds X2"]
        self.assertEqual((r["kind"], r["link"], r["codec"], r["battery"], r["offer"]), ("headphones", "bluetooth", "aac", 85, True))
        self.assertEqual(r["sink"], "bluez_output.AA_BB_CC_00_11_22.1")

    def test_known_models_never_offered(self):
        names = list(by_name(found()))
        self.assertNotIn("WH-1000XM4", names)
        self.assertNotIn("MX Master 3", names)

    def test_every_external_kind_found(self):
        k = {r["name"]: r["kind"] for r in found()}
        self.assertEqual(k["Acme Dock 9 Headset"], "headphones")
        self.assertEqual(k["Acme Podcast Mic"], "mic")
        self.assertEqual(k["Acme Orbit Mouse"], "mouse")
        self.assertEqual(k["Acme Orbit Keys"], "keyboard")
        self.assertEqual(k["Acme Orbit Pad"], "other")
        self.assertTrue(all(r["offer"] for r in found()))

    def test_usb_headset_is_one_card_with_sink_mic_and_hid(self):
        rows = [r for r in found() if r["id"] == "usb-12340001"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["sink"], rows[0]["source"]), ("alsa_output.usb-Acme_Dock_9-00.analog-stereo", "alsa_input.usb-Acme_Dock_9-00.analog-stereo"))
        self.assertEqual(len([r for r in found() if r["link"] == "usb" and "Dock" in r["name"]]), 1)

    def test_internal_and_virtual_never_offered(self):
        blob = " ".join("%s %s %s" % (r["name"], r["sink"], r["source"]) for r in found()).lower()
        for bad in ("built-in", "hdmi", "pci", "internal", "rigset_", "effect_", "easyeffects", "cable_", "sunshine", "xhci", "cam", ".monitor"):
            self.assertNotIn(bad, blob)
        self.assertEqual(sorted({r["link"] for r in found()}), ["bluetooth", "usb"])

    def test_laptop_builtin_mic_and_internal_keyboard_not_offered(self):
        # pci mic source and a usb-attached (removable=fixed) keyboard/touchpad/mic: nothing comes out
        rows = autoreg.detect([], {}, [], [], sources=autoreg.parse_sources(SOURCES), usb=autoreg.parse_usb(USB[5:8]))
        self.assertEqual(rows, [])
        rows = autoreg.detect([], {}, [], [], sources=autoreg.parse_sources(_node("Source", 1, "alsa_input.pci-0000_00_1f.3.analog-stereo", "Built-in Audio", "pci")))
        self.assertEqual(rows, [])

    def test_board_rgb_controllers_never_offered_receiver_stays(self):
        names = list(by_name(found()))
        for bad in ("MSI MYSTIC LIGHT", "AURA", "RGB Fusion", "NZXT", "Corsair"):
            self.assertFalse([n for n in names if bad.lower() in n.lower()], bad)
        self.assertIn("Compx 2.4G Receiver", names)
        self.assertEqual(by_name(found())["Compx 2.4G Receiver"]["kind"], "dongle")  # keyboard + mouse on one receiver
        # a vendor-specific HID with no input interface and no pad name is never a device
        self.assertEqual(autoreg.detect([], {}, [], [], usb=autoreg.parse_usb([dict(USB[0], ifaces=[("03", "00")], product="Thing")])), [])

    def test_registered_not_offered(self):
        ids = [r["id"] for r in found([{"id": "bt-aabbcc001122"}, {"id": "usb-12340003"}])]
        self.assertNotIn("bt-aabbcc001122", ids)
        self.assertNotIn("usb-12340003", ids)

    def test_registered_headphones_not_offered_and_listed_live(self):
        mac = "AA:BB:CC:00:11:22"
        rows = [{"id": "bt-aabbcc001122", "kind": "headphones", "name": "LE_ATH-M50xBT2"}]
        out = autoreg.detect([(mac, "LE_ATH-M50xBT2")], {mac: {"icon": "audio-headphones", "connected": True, "battery": 70}}, [], rows)
        self.assertEqual(out, [])
        live = autoreg.registry_live(rows, lambda m: "Connected: yes\n\tBattery Percentage: 0x46 (70)")
        self.assertEqual([r["name"] for r in live], ["LE_ATH-M50xBT2"])

    def test_dismissed_hidden_until_reconnect(self):
        self.assertFalse(by_name(found(dismissed=["bt-aabbcc001122"]))["Acme Buds X2"]["offer"])

    def test_ignored_never_offered_even_after_reconnect(self):
        self.assertNotIn("usb-12350006", [r["id"] for r in autoreg.detect([], {}, [], [], usb=autoreg.parse_usb(USB), ignored=["usb-12350006"])])
        self.assertIn("usb-12350006", [r["id"] for r in found()])

    def test_ignore_state_roundtrip_survives_dismiss_prune(self):
        old = autoreg.SETUP_FILE
        with tempfile.TemporaryDirectory() as d:
            autoreg.SETUP_FILE = os.path.join(d, "autoreg.json")
            try:
                self.assertTrue(autoreg.ignore("usb-12350006", "Compx 2.4G Receiver"))
                autoreg.ignore("usb-12350006", "again")
                autoreg.dismiss("x-1")
                autoreg.prune_dismissed(set())  # reconnect cycle clears "Not now", never "ignored"
                self.assertEqual(autoreg.state_read()["ignored"], [{"id": "usb-12350006", "name": "Compx 2.4G Receiver"}])
                autoreg.unignore("usb-12350006")
                self.assertEqual(autoreg.state_read()["ignored"], [])
            finally:
                autoreg.SETUP_FILE = old

    def test_bluetooth_kinds_from_icon(self):
        for icon, kind in (("input-keyboard", "keyboard"), ("input-mouse", "mouse"), ("audio-input-microphone", "mic"), ("input-gaming", "gamepad"), ("input-tablet", "other")):
            info = autoreg.parse_bt_info(INFO.replace("audio-headphones", icon))
            rows = autoreg.detect([(MAC, "Acme Thing")], {MAC: info}, [], [])
            self.assertEqual((rows[0]["kind"], rows[0]["offer"]), (kind, True), icon)


class RegistryLive(unittest.TestCase):
    ROWS = [{"id": "bt-aabbcc001122", "kind": "headphones", "name": "Acme Buds X2"},
            {"id": "bt-aabbcc001133", "kind": "headphones", "name": "Off Buds"},
            {"id": "usb-1", "kind": "headphones", "name": "Wired"},
            {"id": "bt-aabbcc001144", "kind": "mouse", "name": "Mouse"}]

    def test_only_connected_bluetooth_headphones(self):
        info = lambda mac: INFO if mac == MAC else INFO.replace("Connected: yes", "Connected: no")
        self.assertEqual(autoreg.registry_live(self.ROWS, info), [{"id": "bt-aabbcc001122", "name": "Acme Buds X2", "address": MAC, "battery": 85}])

    def test_no_battery_is_minus_one(self):
        info = lambda mac: INFO.split("\tBattery")[0]
        self.assertEqual(autoreg.registry_live(self.ROWS[:1], info)[0]["battery"], -1)


class Registry(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "registry.json")

    def test_add_forget_roundtrip(self):
        e = autoreg.registry_add({"id": "bt-1", "kind": "headphones", "name": "Acme Buds X2"}, self.p)
        self.assertEqual((e["source"], e["kind"]), ("auto", "headphones"))
        self.assertEqual(len(autoreg.registry_read(self.p)), 1)
        self.assertEqual(autoreg.registry_forget("bt-1", self.p), 1)
        self.assertEqual(autoreg.registry_read(self.p), [])

    def test_unknown_kind_is_other(self):
        self.assertEqual(autoreg.registry_add({"id": "x", "kind": "toaster"}, self.p)["kind"], "other")

    def test_corrupt_file_reads_empty(self):
        with open(self.p, "w") as f:
            f.write("{not json")
        self.assertEqual(autoreg.registry_read(self.p), [])
        self.assertIsNotNone(autoreg.registry_add({"id": "bt-2"}, self.p))

    def test_no_temp_file_left(self):
        autoreg.registry_add({"id": "bt-3"}, self.p)
        self.assertEqual(os.listdir(self.d), ["registry.json"])


class FakeRun:
    """Stands in for the command runner: records every call, never starts anything real."""
    def __init__(self, answers=None):
        self.calls, self.answers = [], answers or {}

    def __call__(self, cmd, cwd=None):
        self.calls.append((list(cmd), cwd))
        for k, v in self.answers.items():
            if k in " ".join(cmd):
                return v
        return 0, ""


class Setup(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.old = autoreg.SETUP_FILE
        autoreg.SETUP_FILE = os.path.join(self.d, "autoreg.json")
        self.dev = by_name(found())["Acme Buds X2"]

    def tearDown(self):
        autoreg.SETUP_FILE = self.old

    def test_kit_of_the_kind_and_subkind(self):
        D = lambda kind, name, link="usb", **kw: dict({"id": "x-1", "name": name, "kind": kind, "link": link}, **kw)  # noqa: E731
        want = [(D("mouse", "Acme Pro X Superlight"), "mouse-gaming", "CardView.qml"), (D("mouse", "Acme Anywhere 3", "bluetooth"), "mouse-productivity", "MxMasterPage.qml"),
                (D("keyboard", "Acme Q3 Pro"), "keyboard-mechanical", "Q3Page.qml"), (D("keyboard", "Acme Slim Keys", "bluetooth"), "keyboard-productivity", "MxKeysPage.qml"),
                (D("keyboard", "Acme Slim Keys", via=True), "keyboard-mechanical", "Q3Page.qml"), (D("keyboard", "Acme Q3 Pro", via=False), "keyboard-productivity", "MxKeysPage.qml"),
                (D("headphones", "Acme WH-1000X9", "bluetooth"), "headphones-anc", "Xm4Page.qml"), (D("headphones", "Acme Studio BT", "bluetooth"), "headphones-plain", "Atm50Page.qml"),
                (D("mic", "Acme Mic"), "microphone", "YetiPage.qml"), (D("monitor", "Acme Display"), "monitor", "MonitorPage.qml"),
                (D("speaker", "Acme Speaker", "bluetooth"), "generic", "DevPage.qml"), (D("gamepad", "Acme Pad"), "generic", "DevPage.qml"), (D("other", "Acme Thing"), "generic", "DevPage.qml")]
        kits = {"mouse-gaming", "mouse-productivity", "keyboard-mechanical", "keyboard-productivity", "headphones-anc", "headphones-plain", "microphone", "monitor", "generic"}
        for dev, kit, page in want:
            self.assertEqual(autoreg.kit_for(dev)[0], kit, dev)
            self.assertIn(page, autoreg.KIT_INFO[kit][1], dev)             # the page the kit comes from
            self.assertIn(kit, kits)

    def test_via_probe_reads_the_hid_descriptor(self):
        self.assertTrue(autoreg.descriptor_has_via(b"\x05\x01\x06\x60\xff\x09\x61\xa1\x01"))
        self.assertFalse(autoreg.descriptor_has_via(b"\x05\x01\x09\x06\xa1\x01"))
        with tempfile.TemporaryDirectory() as d:
            def node(n, hid_id, desc):
                os.makedirs(os.path.join(d, n, "device"))
                open(os.path.join(d, n, "device", "uevent"), "w").write("DRIVER=hid-generic\nHID_ID=0003:%s\nHID_NAME=Acme\n" % hid_id)
                open(os.path.join(d, n, "device", "report_descriptor"), "wb").write(desc)
            node("hidraw0", "00001234:00000121", b"\x05\x01\x09\x06")
            node("hidraw1", "00001234:00000121", b"\x06\x60\xff\x09\x61")
            node("hidraw2", "00005678:00000001", b"\x05\x01\x09\x06")
            self.assertIs(autoreg.via_present("1234", "0121", d), True)
            self.assertIs(autoreg.via_present("5678", "0001", d), False)
            self.assertIsNone(autoreg.via_present("9999", "0001", d))            # no such node: the name decides
            self.assertIsNone(autoreg.via_present("", "", d))
        self.assertIsNone(autoreg.via_present("1234", "0121", "/nonexistent-hidraw"))

    def test_every_kit_exists(self):
        for kit in autoreg.KIT_INFO:
            for f in ("TemplatePage.qml", "template-ctl", "all-tile.snippet.js", "TODO.md", "test_template.py", "i18n.en.json", "i18n.es.json"):
                self.assertTrue(os.path.exists(os.path.join(os.path.dirname(HELPERS), "templates", kit, f)), kit + "/" + f)

    def test_qml_wiring(self):
        qml = os.path.join(os.path.dirname(HELPERS), "qml")
        rd = lambda n: open(os.path.join(qml, n)).read()  # noqa: E731
        # the scan signal lives in the panel root: it must not name an id of a nested scope
        self.assertNotIn("newDev", rd("RigsetPanel.qml"))
        self.assertIn("NewDevCard", rd("AllHome.qml"))  # a real tile of the bento, not a floating card
        self.assertNotIn("NewDevCard", rd("RigsetPanel.qml"))
        card = rd("NewDevCard.qml")
        for need in ("newdev-ignore", "Not a device for Rigset", "Not now", "A wireless dongle", "Icon {", "Request support"):
            self.assertIn(need, card, need)
        self.assertIn("newdev-unignore", rd("SettingsPage.qml"))  # "Show again" lives in Settings > Ignored devices
        for banned in ("set up", "install"):
            self.assertNotIn(banned, card, banned)


class RegistrySeed(unittest.TestCase):
    def test_fresh_install_registers_supported_connected_devices(self):
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, "registry.json")
            table = {"supported_bt": ["WH-1000XM[345]"]}
            conn = [("11:22:33:44:55:66", "WH-1000XM4"), (MAC, "Acme Buds X2")]
            self.assertEqual(autoreg.registry_read(path), [])
            self.assertEqual(autoreg.registry_seed(conn, table, path), ["bt-112233445566"])
            self.assertEqual([r["id"] for r in autoreg.registry_read(path)], ["bt-112233445566"])
            self.assertEqual(autoreg.registry_seed(conn, table, path), [])  # idempotent
            self.assertEqual(autoreg.registry_live(autoreg.registry_read(path), lambda m: "Connected: yes\n")[0]["name"], "WH-1000XM4")

    def test_real_table_lists_the_supported_headphones(self):
        pats = autoreg.common.devices()["supported_bt"]
        for n in ("WH-1000XM4", "ATH-M50xBT2", "HUAWEI FreeBuds Pro"):
            self.assertTrue(any(__import__("re").search(p, n, __import__("re").I) for p in pats), n)


class Unsupported(unittest.TestCase):
    """The quiet "Detected, not supported yet" row: input/audio devices with no page, decided by exact ids."""
    IDS = {"3434:0123", "6401:45D4", "046D:C547", "046D:B36A"}
    TABLE = autoreg.common.devices()

    def rows(self, usb, bt="", infos=None):
        conn = autoreg.parse_bt_devices(bt)
        hp = lambda n, v, p: autoreg.has_page(n, v, p, self.TABLE, self.IDS)  # noqa: E731
        return autoreg.unsupported(autoreg.detect(conn, infos or {}, [], [], (), self.TABLE, [], autoreg.parse_usb(usb), (), has_page=hp))

    @staticmethod
    def kb(vid, pid, name):
        return {"vid": vid, "pid": pid, "manufacturer": "", "product": name, "removable": "removable", "dclass": "00", "ifaces": [("03", "01")]}

    def test_exact_ids_have_a_page_other_models_of_the_same_brand_do_not(self):
        rows = self.rows([self.kb("3434", "0123", "Keychron Q3"), self.kb("3434", "0110", "Keychron V1"),
                          self.kb("6401", "45D4".lower(), "DH747 BCORNE"), self.kb("6401", "45d5", "DH747 Other"),
                          self.kb("046d", "c547", "USB Receiver")])
        self.assertEqual([(r["name"], r["vid"], r["pid"]) for r in rows], [("Keychron V1", "3434", "0110"), ("DH747 Other", "6401", "45d5")])

    def test_bluetooth_by_name_and_by_logitech_id(self):
        bt = "Device AA:BB:CC:00:11:22 MX Keys\nDevice AA:BB:CC:00:11:23 MX Keys Mini\nDevice AA:BB:CC:00:11:24 WH-1000XM4\nDevice AA:BB:CC:00:11:25 Acme Phone\n"
        info = lambda pid, icon: autoreg.parse_bt_info("Icon: %s\nConnected: yes\nModalias: usb:v046Dp%sd0001\n" % (icon, pid))  # noqa: E731
        infos = {"AA:BB:CC:00:11:22": info("B35B", "input-keyboard"), "AA:BB:CC:00:11:23": info("B36A", "input-keyboard"),
                 "AA:BB:CC:00:11:24": autoreg.parse_bt_info("Icon: audio-headphones\nConnected: yes\n"),
                 "AA:BB:CC:00:11:25": autoreg.parse_bt_info("Icon: phone\nConnected: yes\n")}
        rows = self.rows([], bt, infos)
        self.assertEqual([(r["name"], r["vid"], r["pid"]) for r in rows], [("MX Keys", "046D", "B35B")])  # phone is not input/audio

    def test_ids_come_from_the_udev_rules_and_no_wildcard(self):
        ids = autoreg.supported_usb_ids()
        for i in ("3434:0121", "3434:0123", "6401:45D4", "046D:0AB1", "046D:B023", "046D:B36A"):
            self.assertIn(i, ids)
        self.assertNotIn("0000:0000", ids)

    def test_scan_all_reports_row_inputs(self):
        row = {"id": "usb-12340003", "name": "Orbit Mouse", "kind": "mouse", "link": "usb", "vid": "1234", "pid": "0003", "x": 1}
        self.assertEqual(autoreg.unsupported([row]), [{k: row[k] for k in ("id", "name", "kind", "link", "vid", "pid")}])

    def test_qml_row_and_strings(self):
        import json
        base = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        qml = open(os.path.join(base, "qml", "AllHome.qml")).read()
        self.assertIn("Detected, not supported yet", qml)
        d = json.load(open(os.path.join(base, "i18n", "es.json")))  # en.json holds no identity entries: the key is the English text
        for k in ("Detected, not supported yet", "Request support"):
            self.assertIn(k, d)


class WiredKitsAreKnown(unittest.TestCase):
    NOT_A_DEVICE = {"sysaudio", "monitor"}  # not found by the new-device scan (system audio page; the monitor comes from DDC)

    def test_every_wired_device_name_matches_builtin_names_or_supported_bt(self):
        import glob, json, re
        t = autoreg.common.devices()
        pats = t.get("builtin_names", []) + t.get("supported_bt", [])
        missing = []
        for f in sorted(glob.glob(os.path.join(os.path.dirname(autoreg.__file__), "*.requirements.json"))):
            dev_id = os.path.basename(f).split(".")[0]
            if dev_id in self.NOT_A_DEVICE:
                continue
            name = json.load(open(f))["name"]
            if not any(re.search(p, name, re.I) for p in pats):
                missing.append("%s (%s)" % (dev_id, name))
        self.assertEqual(missing, [], "add a pattern to builtin_names in helpers/devices.json")


if __name__ == "__main__":
    unittest.main()
