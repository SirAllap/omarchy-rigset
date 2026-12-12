import os
import unittest

from helpers_load import load

lg = load("logi-ctl")


class Whitelist(unittest.TestCase):
    def test_write_ok_exact(self):
        self.assertEqual(lg.WRITE_OK, {(0x2201, 3), (0x2110, 1), (0x2121, 2), (0x2150, 2), (0x1982, 1), (0x40A3, 1), (0x1B04, 3), (0x4531, 3)})

    def test_dangerous_features_never_whitelisted(self):
        banned = {0x00C2, 0x00C3, 0x1814}
        for fid, _fn in lg.WRITE_OK | lg.READ_OK:
            if fid in banned:
                # 0x1814 is read-only (fn 0); change host is fn 1
                self.assertEqual((fid, _fn), (0x1814, 0))

    def test_change_host_not_writable(self):
        self.assertNotIn((0x1814, 1), lg.WRITE_OK)
        self.assertNotIn((0x1814, 1), lg.READ_OK)
        self.assertNotIn((0x1B04, 3), lg.READ_OK)

    def test_write_ok_not_readable_set(self):
        self.assertFalse(lg.WRITE_OK & lg.READ_OK)


class FakeDev:
    """call() answers reads from `state`, records writes."""
    def __init__(self, reads):
        self.reads, self.writes, self.nreads = reads, [], 0

    def call(self, fid, fn, params=b"", write=False):
        if write:
            self.writes.append((fid, fn, bytes(params)))
            return b""
        self.nreads += 1
        return self.reads[(fid, fn)]


class Throttle(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "applied.json")
        self.now = [1000.0]
        self.slept = []
        self.dpi_reply = bytes([0, 0x03, 0x20, 0, 0])   # 800

    def guard(self):
        return lg.WriteGuard(self.path, "mx-master", clock=lambda: self.now[0],
                             sleep=lambda s: (self.slept.append(s), self.now.__setitem__(0, self.now[0] + s)))

    def out(self, reads=None):
        d = FakeDev(reads if reads is not None else {(0x2201, 2): self.dpi_reply})
        return d, lg.Out(d, False, self.guard())

    def test_first_write_goes_out_and_is_recorded(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.assertEqual(len(d.writes), 1)
        self.assertTrue(self.guard().same_as_record(0x2201, 3, bytes([0, 3, 0x20])))

    def test_same_value_confirmed_by_read_is_skipped(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.now[0] += 5
        d2, o2 = self.out()
        o2.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.assertEqual(d2.writes, [])
        self.assertEqual(len(o2.skipped), 1)
        self.assertEqual(d2.nreads, 1)

    def test_same_value_but_device_differs_writes(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.now[0] += 5
        d2, o2 = self.out({(0x2201, 2): bytes([0, 0x06, 0x40, 0, 0])})   # device reset to 1600
        o2.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.assertEqual(len(d2.writes), 1)
        self.assertEqual(o2.skipped, [])

    def test_changed_value_writes_without_reading(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.now[0] += 5
        d2, o2 = self.out()
        o2.write(0x2201, 3, bytes([0, 6, 0x40]))
        self.assertEqual(len(d2.writes), 1)
        self.assertEqual(d2.nreads, 0)

    def test_burst_is_spaced_not_dropped(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.now[0] += 0.1
        d2, o2 = self.out()
        o2.write(0x2201, 3, bytes([0, 6, 0x40]))
        self.assertEqual(len(d2.writes), 1)
        self.assertEqual(len(self.slept), 1)
        self.assertAlmostEqual(self.slept[0], 0.2, places=3)

    def test_no_wait_after_interval(self):
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.now[0] += 0.5
        d2, o2 = self.out()
        o2.write(0x2201, 3, bytes([0, 6, 0x40]))
        self.assertEqual(self.slept, [])

    def test_features_do_not_throttle_each_other(self):
        d, o = self.out({(0x2201, 2): self.dpi_reply})
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        d2, o2 = self.out()
        o2.write(0x2150, 2, bytes([0, 1]))
        self.assertEqual(self.slept, [])

    def test_blocked_write_still_blocked(self):
        d, o = self.out()
        with self.assertRaises(lg.Fail):
            o.write(0x1814, 1, b"\x01")
        self.assertEqual(d.writes, [])

    def test_dry_run_never_sends_or_reads(self):
        d = FakeDev({})
        o = lg.Out(d, True, self.guard())
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.assertEqual((d.writes, d.nreads, len(o.sent)), ([], 0, 1))

    def test_corrupt_state_file_is_ignored(self):
        with open(self.path, "w") as f:
            f.write("not json")
        d, o = self.out()
        o.write(0x2201, 3, bytes([0, 3, 0x20]))
        self.assertEqual(len(d.writes), 1)

    def test_fn_invert_confirm(self):
        d, o = self.out({(0x40A3, 0): bytes([1, 1])})
        o.write(0x40A3, 1, bytes([1, 1]))
        self.now[0] += 5
        d2, o2 = self.out({(0x40A3, 0): bytes([1, 1])})
        o2.write(0x40A3, 1, bytes([1, 1]))
        self.assertEqual(d2.writes, [])


class OsMode(unittest.TestCase):
    # fake keyboard: 2 descriptors (0 = macOS mask 0x0020, 1 = Windows family 0x0140), the host holds index `cur`
    class D:
        def __init__(self, cur, has=True):
            self.cur, self.writes = cur, []
        def has(self, fid):
            return True
        def call(self, fid, fn, params=b"", write=False):
            if write:
                self.writes.append((fid, fn, bytes(params)))
                self.cur = params[1]
                return b""
            if fid == 0x1814:
                return bytes([3, 1]) + bytes(14)
            assert fid == 0x4531
            if fn == 0:
                return bytes([3, 0, 2, 2, 3, 1]) + bytes(10)
            if fn == 1:
                return {0: bytes([0, 0x00, 0x20]), 1: bytes([1, 0x01, 0x40])}[params[0]] + bytes(13)
            if fn == 2:
                assert params == b"\x01", "host index, not 0xFF"
                return bytes([1, 1, self.cur, 3]) + bytes(12)   # host, flag (always 1), platform index

    def test_read_names_the_current_mode(self):
        self.assertEqual(lg.read_platform(self.D(0))["os"], "mac")
        self.assertEqual(lg.read_platform(self.D(1))["os"], "windows")

    def test_set_windows_writes_the_windows_index_to_the_current_host(self):
        d = self.D(0)
        st = {"platform": lg.read_platform(d)}
        o = lg.Out(d, False)
        self.assertEqual(lg.keys_set(d, o, st, ["os", "windows"]), ["platform"])
        self.assertEqual(d.writes, [(0x4531, 3, bytes([1, 1]))])
        self.assertEqual(lg.read_platform(d)["os"], "windows")
        self.assertTrue(lg.verify("os", ["os", "windows"], {"platform": lg.read_platform(d)}))

    def test_linux_uses_windows_and_mac_writes_mac(self):
        d = self.D(1)
        st = {"platform": lg.read_platform(d)}
        lg.keys_set(d, lg.Out(d, False), st, ["os", "linux"])
        lg.keys_set(d, lg.Out(d, False), st, ["os", "mac"])
        self.assertEqual(d.writes, [(0x4531, 3, bytes([1, 1])), (0x4531, 3, bytes([1, 0]))])

    def test_bad_value_and_missing_mode_refused(self):
        d = self.D(0)
        st = {"platform": lg.read_platform(d)}
        with self.assertRaises(lg.Fail):
            lg.keys_set(d, lg.Out(d, False), st, ["os", "dos"])
        with self.assertRaises(lg.Fail):
            lg.keys_set(d, lg.Out(d, False), {}, ["os", "mac"])
        self.assertEqual(d.writes, [])

    def test_only_the_user_setting_is_writable(self):
        self.assertIn((0x4531, 3), lg.WRITE_OK)
        self.assertNotIn((0x4531, 3), lg.READ_OK)
        self.assertEqual({fn for f, fn in lg.WRITE_OK if f == 0x4531}, {3})


class BacklightManualLevel(unittest.TestCase):
    class O:
        def __init__(self): self.w = []
        def write(self, fid, fn, data): self.w.append((fid, fn, data))

    def bl(self):  # auto mode: the device reports level 0
        return {"backlight": {"options": 0x08, "enabled": True, "level": 0, "levels": 8, "dho": 1, "dhi": 1, "dpow": 1, "mode": "auto"}}

    def test_manual_with_remembered_level(self):
        o = self.O()
        lg.keys_set(None, o, self.bl(), ["backlight-mode", "manual", "2"])
        self.assertEqual(o.w[0][2][3], 2)

    def test_manual_without_level_keeps_device_level(self):
        o = self.O()
        lg.keys_set(None, o, self.bl(), ["backlight-mode", "manual"])
        self.assertEqual(o.w[0][2][3], 0)

    def test_level_out_of_range_refused(self):
        with self.assertRaises(lg.Fail):
            lg.keys_set(None, self.O(), self.bl(), ["backlight-mode", "manual", "9"])


if __name__ == "__main__":
    unittest.main()


class BatteryCommand(unittest.TestCase):
    def test_master_battery_gives_percent_the_kernel_lacks(self):
        d = FakeDev({(0x1000, 0): bytes([73, 70, 0])})
        r = lg.read_battery_master(d)
        self.assertEqual((r["pct"], r["level"], r["charging"]), (73, "High", False))

    def test_battery_command_reads_only_battery_features(self):
        self.assertIn((0x1000, 0), lg.READ_OK)
        self.assertIn((0x1004, 1), lg.READ_OK)
        src = open(lg.__file__).read()
        self.assertIn('if cmd == "battery":', src)


class FindNodes(unittest.TestCase):
    """Fake /sys/class/hidraw trees: a BLE mouse that hid-generic owns has HID_ID 0005:00000000:00000000."""
    def tree(self, nodes):
        import tempfile
        root = tempfile.mkdtemp()
        for name, hid_id, hid_name in nodes:
            d = os.path.join(root, name, "device")
            os.makedirs(d)
            with open(os.path.join(d, "uevent"), "w") as f:
                f.write("DRIVER=x\nHID_ID=%s\nHID_NAME=%s\nHID_PHYS=p\n" % (hid_id, hid_name))
        return root

    BLE_ZERO = ("hidraw11", "0005:00000000:00000000", "MX Master 3")
    BLE_IDS = ("hidraw12", "0005:0000046D:0000B023", "MX Master 3")
    RECEIVER = ("hidraw15", "0003:0000046D:00004082", "Logitech MX Master 3")
    OTHER_BLE = ("hidraw10", "0005:0000046D:0000B36A", "MX Keys M Mac")
    PROX = ("hidraw13", "0003:0000046D:00004093", "Logitech PRO X")

    def find(self, nodes, kind="master"):
        return lg.find_nodes(lg.DEVICES[kind], self.tree(nodes), ids=lambda mac: None)

    def test_ble_with_zero_ids_matches_by_name(self):
        self.assertEqual(self.find([self.OTHER_BLE, self.BLE_ZERO, self.PROX]), ["/dev/hidraw11"])

    def test_ble_with_real_ids_still_matches(self):
        self.assertEqual(self.find([self.BLE_IDS]), ["/dev/hidraw12"])

    def test_receiver_only(self):
        self.assertEqual(self.find([self.RECEIVER, self.PROX]), ["/dev/hidraw15"])

    def test_both_paths_ble_first(self):
        self.assertEqual(self.find([self.BLE_ZERO, self.RECEIVER]), ["/dev/hidraw11", "/dev/hidraw15"])

    def test_neither_is_no_device(self):
        with self.assertRaises(lg.Fail):
            self.find([self.PROX, self.OTHER_BLE])

    def test_keys_never_takes_the_mouse(self):
        self.assertEqual(self.find([self.BLE_ZERO, self.OTHER_BLE], "keys"), ["/dev/hidraw10"])

    def zero(self, node, name, uniq="AA:BB:CC:00:11:44"):
        root = self.tree([(node, "0005:00000000:00000000", name)])
        with open(os.path.join(root, node, "device", "uevent"), "a") as f:
            f.write("HID_UNIQ=%s\n" % uniq)
        return root

    def test_keys_any_variant_name(self):
        for i, name in enumerate(("MX Keys M Mac", "MX Keys Mini", "MX Keys S", "MX Keys for Business")):
            self.assertEqual(lg.find_nodes(lg.DEVICES["keys"], self.zero("hidraw2%d" % i, name), ids=lambda m: None), ["/dev/hidraw2%d" % i], name)

    def test_keys_by_bluez_product_id_whatever_the_name(self):
        seen = []
        ids = lambda mac: seen.append(mac) or (0x046D, 0xB36A)
        self.assertEqual(lg.find_nodes(lg.DEVICES["keys"], self.zero("hidraw30", "My Typewriter"), ids=ids), ["/dev/hidraw30"])
        self.assertEqual(seen, ["AA:BB:CC:00:11:44"])   # asked by the node's HID_UNIQ (BT address)
        with self.assertRaises(lg.Fail):   # the same node is not the mouse
            lg.find_nodes(lg.DEVICES["master"], self.zero("hidraw30", "My Typewriter"), ids=ids)

    def test_master_any_variant_name_and_never_the_keys(self):
        self.assertEqual(lg.find_nodes(lg.DEVICES["master"], self.zero("hidraw31", "MX Master 3S"), ids=lambda m: None), ["/dev/hidraw31"])
        with self.assertRaises(lg.Fail):
            lg.find_nodes(lg.DEVICES["master"], self.zero("hidraw32", "MX Keys S"), ids=lambda m: None)

    def test_bluez_modalias_parsed(self):
        import subprocess
        import types
        real = lg.common.subprocess.run
        lg.common._bt_ids.clear()
        lg.common.subprocess.run = lambda *a, **k: types.SimpleNamespace(stdout="Name: MX Keys M Mac\n\tModalias: usb:v046DpB36Ad0016\n")
        try:
            self.assertEqual(lg.common.bluez_ids("AA:BB:CC:00:11:44"), (0x046D, 0xB36A))
        finally:
            lg.common.subprocess.run = real
            lg.common._bt_ids.clear()

    def test_dev_uses_first_node_that_answers(self):
        calls = []
        orig_find, orig_open, orig_xfer = lg.find_nodes, lg.os.open, lg.Dev._xfer
        lg.find_nodes = lambda spec: ["/dev/a", "/dev/b"]
        lg.os.open = lambda p, fl: calls.append(p) or len(calls) + 100
        orig_close = lg.os.close
        lg.os.close = lambda fd: None
        lg.Dev._xfer = lambda self, idx, fn, params, t, expect_reply=True: b"\x04\x05Z" if self.path == "/dev/b" else None
        try:
            self.assertEqual(lg.Dev(lg.DEVICES["master"]).path, "/dev/b")
        finally:
            lg.find_nodes, lg.os.open, lg.Dev._xfer = orig_find, orig_open, orig_xfer
            lg.os.close = orig_close


    def test_node_kept_but_no_answer_is_offline_not_a_plain_failure(self):
        orig_find, orig_open, orig_xfer, orig_close = lg.find_nodes, lg.os.open, lg.Dev._xfer, lg.os.close
        lg.find_nodes = lambda spec: ["/dev/a"]
        lg.os.open = lambda p, fl: 101
        lg.os.close = lambda fd: None
        lg.Dev._xfer = lambda self, idx, fn, params, t, expect_reply=True: None
        try:
            with self.assertRaises(lg.Offline) as cm:
                lg.Dev(lg.DEVICES["master"])
            r = lg.fail_obj(cm.exception)
            self.assertEqual((r["ok"], r["online"], r["code"]), (False, False, "offline"))
        finally:
            lg.find_nodes, lg.os.open, lg.Dev._xfer, lg.os.close = orig_find, orig_open, orig_xfer, orig_close

    def test_slow_first_answer_is_not_a_failure(self):
        """A BLE keyboard that sleeps answers the open ping 3 s late: the open must wait for it, not report offline."""
        orig_find, orig_open, orig_xfer, orig_close = lg.find_nodes, lg.os.open, lg.Dev._xfer, lg.os.close
        waits = []
        lg.find_nodes = lambda spec: ["/dev/a"]
        lg.os.open = lambda p, fl: 101
        lg.os.close = lambda fd: None
        def slow(self, idx, fn, params, t, expect_reply=True):
            waits.append(t)
            return b"\x04\x05Z" if t >= 3.0 else None   # the reply comes 3 s after the packet
        lg.Dev._xfer = slow
        try:
            self.assertEqual(lg.Dev(lg.DEVICES["keys"]).path, "/dev/a")
            self.assertGreaterEqual(max(waits), 3.0)
        finally:
            lg.find_nodes, lg.os.open, lg.Dev._xfer, lg.os.close = orig_find, orig_open, orig_xfer, orig_close

    def test_no_node_at_all_is_not_marked_offline(self):
        self.assertNotIn("online", lg.fail_obj(lg.Fail("device not connected over Bluetooth or a Logitech receiver to this PC")))


class SaneReads(unittest.TestCase):
    def test_bad_hosts_and_battery_left_out(self):
        out = lg.sane({"hosts": {"count": 8, "current": 1}, "fn": {"host": 1, "on": True}, "battery": {"pct": 100, "level": "Low"}})
        self.assertNotIn("hosts", out)
        self.assertNotIn("fn", out)
        self.assertIn("battery", out)
        self.assertNotIn("battery", lg.sane({"battery": {"pct": 300}}))
        self.assertNotIn("hosts", lg.sane({"hosts": {"count": 3, "current": 3}}))

    def test_good_read_untouched(self):
        good = {"hosts": {"count": 3, "current": 0}, "battery": {"pct": 100, "level": "Full"}}
        self.assertEqual(lg.sane(dict(good)), good)
