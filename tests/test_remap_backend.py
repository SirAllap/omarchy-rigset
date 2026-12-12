"""logi-ctl remap (HID++ 0x1B04 setCidReporting) and the host side rigset-remap, on fakes: no device, no uinput."""
import json
import os
import tempfile
import unittest

from helpers_load import load

lg = load("logi-ctl")
rr = load("rigset-remap")


class RemapDev:
    """call() answers 0x1B04 reads for 3 controls (Middle/Back reprogrammable, Left fixed) and records writes."""
    CTL = [(0x0050, 0x00), (0x0052, 0x30), (0x0053, 0x30)]

    def __init__(self):
        self.writes, self.idx, self.cur = [], {0x1B04: 5}, 0

    def resolve(self, fids):
        pass

    def has(self, fid):
        return fid in self.idx

    def call(self, fid, fn, params=b"", write=False):
        if write:
            self.writes.append((fid, fn, bytes(params)))
            return b""
        if fn == 0:
            return bytes([len(self.CTL)])
        if fn == 1:
            c, fl = self.CTL[params[0]]
            return bytes([c >> 8, c & 0xFF, c >> 8, c & 0xFF, fl, 0, 0, 0])
        return bytes([params[0], params[1], 0, params[0], params[1]])


class KeysDev(RemapDev):
    """MX Keys Mini controls: F7 Emoji (programmable), F1 Easy-Switch 1 and 0x00C3 (both reported programmable: still never sent)."""
    CTL = [(0x00D1, 0x30), (0x00C3, 0x30), (0x0108, 0x30)]


class Remap(unittest.TestCase):
    def setUp(self):
        self.old = (lg.REMAP_FILE, lg.REMAP_FILE_KEYS, lg.listener_blocker)
        lg.listener_blocker = lambda: ""
        d = tempfile.mkdtemp()
        lg.REMAP_FILE, lg.REMAP_FILE_KEYS = os.path.join(d, "remap.json"), os.path.join(d, "remap-keys.json")

    def tearDown(self):
        lg.REMAP_FILE, lg.REMAP_FILE_KEYS, lg.listener_blocker = self.old

    def test_keys_programmable_key_remaps_and_restores_to_its_own_cid(self):
        d = KeysDev()
        lg.do_remap(d, ["0x0108", "key:1:6"], False, "keys")
        lg.do_remap(d, ["0x0108", "restore"], False, "keys")
        self.assertEqual(d.writes, [(0x1B04, 3, bytes([0x01, 0x08, 0x03, 0x01, 0x08])), (0x1B04, 3, bytes([0x01, 0x08, 0x02, 0x01, 0x08]))])
        self.assertEqual(lg.remap_rules("keys"), {})

    def test_no_listener_possible_means_not_active_and_nothing_saved(self):
        lg.listener_blocker = lambda: "no write access to /dev/uinput"
        d = KeysDev()
        with self.assertRaises(lg.Fail) as cm:
            lg.do_remap(d, ["0x0108", "key:9:8"], False, "keys")
        self.assertEqual(str(cm.exception), "not active: no write access to /dev/uinput")
        self.assertEqual((d.writes, lg.remap_rules("keys")), ([], {}))

    def test_keys_rule_lives_in_its_own_file(self):
        lg.do_remap(KeysDev(), ["0x0108", "media:205"], False, "keys")
        self.assertEqual((lg.remap_rules("keys"), lg.remap_rules()), ({"0x0108": {"kind": "media", "code": 205}}, {}))

    def test_keys_never_easy_switch_dfu_or_mouse_function(self):
        for cid, act in (("0x00D1", "key:1:6"), ("0x00D2", "restore"), ("0x00D3", "media:205"), ("0x00C2", "restore"), ("0x00C3", "key:1:6"), ("0x0108", "mouse:back")):
            d = KeysDev()
            with self.assertRaises(lg.Fail, msg=cid + " " + act):
                lg.do_remap(d, [cid, act], False, "keys")
            self.assertEqual(d.writes, [])
        for cid in (0x00D1, 0x00D2, 0x00D3, 0x00C2):   # the sender itself refuses them, whoever calls it
            with self.assertRaises(lg.Fail):
                lg.reprog_set(KeysDev(), cid, 0x03, cid)

    def test_mouse_function_is_a_temporary_remap(self):
        d = RemapDev()
        r = lg.do_remap(d, ["0x0052", "mouse:back"], False)
        self.assertEqual(d.writes, [(0x1B04, 3, bytes([0x00, 0x52, 0x02, 0x00, 0x53]))])   # flags 0x02: no persistent bit
        self.assertEqual(r["sent"], "1B04 fn3 00 52 02 00 53")
        self.assertEqual(lg.remap_rules(), {})

    def test_key_and_media_divert_and_save_a_host_rule(self):
        d = RemapDev()
        lg.do_remap(d, ["0x0052", "key:1:6"], False)
        lg.do_remap(d, ["0x0053", "media:205"], False)
        self.assertEqual([w[2][2] for w in d.writes], [0x03, 0x03])
        self.assertEqual(lg.remap_rules(), {"0x0052": {"kind": "key", "mod": 1, "key": 6}, "0x0053": {"kind": "media", "code": 205}})

    def test_restore_undoes_divert_and_drops_the_rule(self):
        d = RemapDev()
        lg.do_remap(d, ["0x0052", "key:1:6"], False)
        lg.do_remap(d, ["0x0052", "restore"], False)
        self.assertEqual(d.writes[-1], (0x1B04, 3, bytes([0x00, 0x52, 0x02, 0x00, 0x52])))
        self.assertEqual(lg.remap_rules(), {})

    def test_dry_run_writes_nothing(self):
        d = RemapDev()
        r = lg.do_remap(d, ["0x0052", "key:1:6"], True)
        self.assertEqual((d.writes, lg.remap_rules(), r["dry_run"]), ([], {}, True))

    def test_fixed_control_and_unknown_cid_refused(self):
        for cid in ("0x0050", "0x1234"):
            with self.assertRaises(lg.Fail):
                lg.do_remap(RemapDev(), [cid, "mouse:back"], False)

    def test_never_persistent_never_foreign_target(self):
        d = RemapDev()
        for flags in (0x04, 0x08, 0x0F, 0x10, 0x30):
            with self.assertRaises(lg.Fail):
                lg.reprog_set(d, 0x0052, flags, 0x0052)
        for target in (0x00C2, 0x00C3, 0x1814, 0x00D1):   # firmware, easy-switch
            with self.assertRaises(lg.Fail):
                lg.reprog_set(d, 0x0052, 0x02, target)
        self.assertEqual(d.writes, [])

    def test_bad_action_refused(self):
        for a in ("mouse:nope", "key:99:6", "key:1:1", "media:0", "bogus"):
            with self.assertRaises(lg.Fail):
                lg.parse_action(a)


class HostSide(unittest.TestCase):
    def test_press_and_release_become_key_down_up(self):
        inj = rr.Fake()
        rules = {"0x0052": {"kind": "key", "mod": 1, "key": 6}, "0x0053": {"kind": "media", "code": 0xCD}}
        prev = []
        for now in ([0x52], [0x52, 0x53], [0x53], []):
            rr.handle(inj, rules, prev, now)
            prev = now
        self.assertEqual(inj.log, [(29, True), (46, True), (164, True), (46, False), (29, False), (164, False)])   # Ctrl+C, then Play/Pause

    def test_a_button_without_a_rule_sends_nothing(self):
        inj = rr.Fake()
        rr.handle(inj, {}, [], [0x52])
        self.assertEqual(inj.log, [])

    def test_parse_diverted_buttons_event(self):
        pkt = bytes([0x11, 0xFF, 5, 0x00, 0x00, 0x52, 0x00, 0x53] + [0] * 12)
        self.assertEqual(rr.parse_event(pkt, 5), [0x52, 0x53])
        self.assertIsNone(rr.parse_event(pkt, 6))
        self.assertEqual(rr.parse_event(bytes([0x11, 0xFF, 5, 0x00] + [0] * 16), 5), [])

    def test_fake_events_replay_end_to_end(self):
        import subprocess
        d = tempfile.mkdtemp()
        json.dump({"0x0052": {"kind": "key", "mod": 0, "key": 4}}, open(os.path.join(d, "r.json"), "w"))
        json.dump([[0x52], []], open(os.path.join(d, "e.json"), "w"))
        out = subprocess.run([os.path.join(os.path.dirname(rr.__file__), "rigset-remap"), "run", "--rules", os.path.join(d, "r.json"),
                              "--fake-events", os.path.join(d, "e.json")], capture_output=True, text=True, timeout=20).stdout
        self.assertEqual(json.loads(out)["keys"], [[30, True], [30, False]])   # A down, A up


class FakeLogi:
    """Stands in for logi-ctl inside listen(): a pipe is the device stream; every reprog_set is recorded."""
    Fail = lg.Fail
    DEVICES = {"keys": None}

    def __init__(self, rules_file, rules):
        self.rules_file, self.sets = rules_file, []
        json.dump(rules, open(rules_file, "w"))
        r, self.w = os.pipe()
        me = self

        class Dev:
            def __init__(s, _):
                s.fd, s.idx = r, {}

            def resolve(s, f):
                s.idx[0x1B04] = 5

            def close(s):
                pass
        self.Dev = Dev

    def remap_file(self, dev):
        return self.rules_file

    def remap_rules(self, dev):
        return json.load(open(self.rules_file))

    def reprog_set(self, d, cid, flags, target):
        self.sets.append((cid, flags, target))


class Listener(unittest.TestCase):
    def run_listen(self, rules, events):
        import threading
        rr.write_status = lambda *a: None
        lgf = FakeLogi(os.path.join(tempfile.mkdtemp(), "remap-keys.json"), rules)
        inj, stop = rr.Fake(), threading.Event()
        t = threading.Thread(target=rr.listen, args=(lgf, "keys", inj, stop))
        t.start()
        import time
        time.sleep(0.4)
        for ev in events:
            os.write(lgf.w, bytes([0x11, 0xFF, 5, 0x00] + ev + [0] * (16 - 4 - len(ev))))
            time.sleep(0.2)
        stop.set()
        t.join(5)
        return inj.log, lgf.sets

    def test_diverted_press_emits_one_combo_and_release_lifts_it(self):
        log, sets = self.run_listen({"0x0108": {"kind": "key", "mod": 9, "key": 8}}, [[0x01, 0x08], []])
        self.assertEqual(log, [(29, True), (125, True), (18, True), (18, False), (125, False), (29, False)])
        self.assertEqual(sets[0], (0x0108, 0x03, 0x0108))      # diverted, temporary flag only
        self.assertEqual(sets[-1], (0x0108, 0x02, 0x0108))     # handed back on exit
        self.assertFalse([x for x in sets if x[0] in (0x00D1, 0x00D2, 0x00D3, 0x00C2, 0x00C3) or x[1] & 0x0C])

    def test_no_rule_nothing_diverted_nothing_sent(self):
        log, sets = self.run_listen({}, [[0x01, 0x08], []])
        self.assertEqual((log, sets), ([], []))


if __name__ == "__main__":
    unittest.main()
