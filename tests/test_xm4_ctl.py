import unittest

from helpers_load import load

xm = load("xm4-ctl")


class Framing(unittest.TestCase):
    def test_esc_unesc(self):
        raw = bytes([0x3E, 0x3C, 0x3D, 0x41])
        e = xm.esc(raw)
        self.assertEqual(e, bytes([0x3D, 0x2E, 0x3D, 0x2C, 0x3D, 0x2D, 0x41]))
        self.assertEqual(xm.unesc(e), raw)

    def test_unesc_trailing_escape(self):
        self.assertEqual(xm.unesc(b"\x41\x3d"), b"\x41")

    def test_encode_layout_and_checksum(self):
        f = xm.encode(xm.DATA, 1, b"\x66\x02")
        self.assertEqual(f[0], xm.HDR)
        self.assertEqual(f[-1], xm.TRL)
        body = bytes([xm.DATA, 1, 0, 0, 0, 2, 0x66, 0x02])
        self.assertEqual(f, bytes([xm.HDR]) + body + bytes([sum(body) & 255]) + bytes([xm.TRL]))

    def test_roundtrip_with_escapes(self):
        payload = bytes([0x3E, 0x3C, 0x3D, 0, 255])
        self.assertEqual(xm.decode(xm.encode(xm.DATA2, 7, payload)), (xm.DATA2, 7, payload))

    def test_roundtrip_empty(self):
        self.assertEqual(xm.decode(xm.encode(xm.ACK, 0)), (xm.ACK, 0, b""))

    def test_bad_checksum_dropped(self):
        f = bytearray(xm.encode(xm.DATA, 1, b"\x01\x02\x03"))
        f[-3] ^= 1
        self.assertIsNone(xm.decode(bytes(f)))

    def test_bad_frames_dropped(self):
        good = xm.encode(xm.DATA, 1, b"\x01")
        self.assertIsNone(xm.decode(good[1:]))
        self.assertIsNone(xm.decode(good[:-1]))
        self.assertIsNone(xm.decode(b"\x3e\x3c"))
        self.assertIsNone(xm.decode(b""))


class OpcodeGroups(unittest.TestCase):
    def test_features_get_requests_are_sendable(self):
        for name, g in xm.FEATURES.items():
            self.assertIn(g[0][:2], xm.SEND_OK, name)

    def test_handshake_sendable(self):
        self.assertIn(b"\x00\x00", xm.SEND_OK)

    def test_replies_follow_request(self):
        for name, g in xm.FEATURES.items():
            self.assertTrue(g[2], name)
            self.assertIn(g[1], (xm.DATA, xm.DATA2), name)

    def test_feature_keys_cover_features(self):
        self.assertEqual(set(xm.FEAT_KEYS), set(xm.FEATURES))

    def test_set_feat_targets_exist(self):
        for k, feat in xm.SET_FEAT.items():
            if feat != "button":  # button has a set frame but no read feature
                self.assertIn(feat, xm.FEATURES, k)

    def test_nothing_dangerous_sendable(self):
        for op in (b"\x00\x01", b"\x30\x00", b"\xc0\x00"):
            self.assertNotIn(op, xm.SEND_OK)


class ApoVerify(unittest.TestCase):
    class FakeLink:
        def __init__(self, apo):
            self.apo = apo
            self.st = {"apo": apo}
            self.sent = []

        def get(self, key, timeout=1.6):
            self.st["apo"] = self.apo

        def put(self, mt, payload):
            self.sent.append(payload)

    def run_verify(self, apo):
        link = self.FakeLink(apo)
        xm.time.sleep = lambda s: None
        old = xm.expect
        xm.expect = lambda key, val, val2, st: True
        try:
            results, _ = xm.verify(link, ["apo"])
        finally:
            xm.expect = old
        return results, link.sent

    def test_progress_names_each_feature_once(self):
        link = self.FakeLink("off")
        xm.time.sleep = lambda s: None
        seen = []
        xm.verify(link, ["apo"], seen.append)
        self.assertEqual(seen, ["apo"])

    def test_timed_value_is_never_written(self):
        results, sent = self.run_verify("30m")
        self.assertEqual(sent, [])
        self.assertFalse(results["apo"])

    def test_only_proved_values_are_written(self):
        for start in ("off", "taken-off"):
            _, sent = self.run_verify(start)
            self.assertTrue(sent)
            for p in sent:
                self.assertEqual(p[:3], bytes([0xF8, 0x04, 0x01]))
                self.assertIn((p[3], p[4]), xm.APO_SET.values())


class PressureFrame(unittest.TestCase):
    # probe on a real unit: GET 86 01 -> RET 87 01 01 01 01 0a = 1.0 atm
    REPLY = bytes([0x87, 0x01, 0x01, 0x01, 0x01, 0x0A])

    def test_get_frame_is_86_01(self):
        self.assertEqual(xm.FEATURES["pressure"][0], b"\x86\x01")

    def test_absorb_reply_gives_one_atm(self):
        st = {}
        xm.absorb(self.REPLY, xm.DATA, st)
        self.assertEqual(st["pressure"], 1.0)

    def test_absorb_reply_through_wire_frame(self):
        st = {}
        mtype, _, payload = xm.decode(xm.encode(xm.DATA, 3, self.REPLY))
        xm.absorb(payload, mtype, st)
        self.assertEqual(st["pressure"], 1.0)

    def test_notify_89_also_parsed(self):
        st = {}
        xm.absorb(bytes([0x89]) + self.REPLY[1:], xm.DATA, st)
        self.assertEqual(st["pressure"], 1.0)


class SendGuard(unittest.TestCase):
    class Dummy:
        sock = object()
        seq = 0
        send = xm.Link.send

    def code(self, payload):
        try:
            self.Dummy().send(xm.DATA, payload)
        except xm.Fail as e:
            return e.code
        return None

    def test_dangerous_opcodes_blocked_with_code(self):
        for op in sorted(xm.SEND_DENY):
            self.assertEqual(self.code(op + b"\x01"), "blocked", op.hex())
            self.assertNotIn(op, xm.SEND_OK)

    def test_unknown_opcode_blocked(self):
        self.assertEqual(self.code(b"\x99\x99"), "blocked")
        self.assertEqual(self.code(b""), "blocked")

    def test_every_proved_set_and_get_is_allowed(self):
        for op in ((0x68, 0x02), (0x58, 0x01), (0xE8, 0x02), (0xF8, 0x05), (0xFC, 0x05), (0xF8, 0x03), (0xF8, 0x04),
                   (0xD8, 0xD1), (0x48, 0x01), (0x84, 0x01), (0x86, 0x01), (0x82, 0x01), (0x00, 0x00)):
            self.assertIn(bytes(op), xm.SEND_OK, bytes(op).hex())

    def test_deny_and_ok_disjoint(self):
        self.assertFalse(xm.SEND_OK & xm.SEND_DENY)


class VerifyBackup(unittest.TestCase):
    ST = {"mode": "ambient", "level": 7, "ambient_level": 7, "voice": True, "dsee": False, "stc": True, "wear": True,
          "touch": False, "vguide": True, "apo": "off", "stc_sens": "high", "stc_timeout": "long", "stc_focus": False,
          "eq": {"preset": "vocal", "bass": 0, "bands": [0] * 5}}

    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.path = self.dir + "/xm4-verify-backup.json"

    def test_backup_of_and_plan(self):
        b = xm.backup_of(self.ST)
        self.assertEqual(b["mode"], "ambient")
        self.assertEqual(b["eq_preset"], "vocal")
        plan = xm.restore_plan(b)
        keys = [k for k, _ in plan]
        self.assertEqual(keys[:3], ["voice", "level", "mode"])
        self.assertIn(("apo", "off"), plan)
        self.assertIn(("dsee", "off"), plan)
        self.assertIn(("stc-focus", "off"), plan)
        self.assertIn(("eq-preset", "vocal"), plan)

    def test_timed_apo_and_manual_eq_are_not_restored(self):
        st = dict(self.ST, apo="30m", eq={"preset": "manual", "bass": 0, "bands": [0] * 5})
        keys = [k for k, _ in xm.restore_plan(xm.backup_of(st))]
        self.assertNotIn("apo", keys)
        self.assertNotIn("eq-preset", keys)

    def test_wind_reads_as_anc_and_missing_stays_out(self):
        b = xm.backup_of({"mode": "wind"})
        self.assertEqual(b, {"mode": "anc"})
        self.assertEqual(xm.restore_plan(b), [("mode", "anc")])

    def test_save_load_drop(self):
        xm.backup_save("AA:BB", self.ST, self.path)
        self.assertIsNone(xm.backup_load("CC:DD", self.path))
        d = xm.backup_load("AA:BB", self.path)
        self.assertEqual(d["state"]["mode"], "ambient")
        xm.backup_drop(self.path)
        self.assertIsNone(xm.backup_load("AA:BB", self.path))

    def test_corrupt_file_is_no_backup(self):
        open(self.path, "w").write("{nope")
        self.assertIsNone(xm.backup_load(None, self.path))

    def test_unwritable_state_dir_is_coded(self):
        with self.assertRaises(xm.Fail) as c:
            xm.backup_save("AA", self.ST, "/proc/nope/x.json")
        self.assertEqual(c.exception.code, "no_state_dir")

    def test_verify_clean(self):
        self.assertTrue(xm.verify_clean([{"step": "write+readback", "ok": False}, {"step": "restore+readback", "ok": True}]))
        self.assertFalse(xm.verify_clean([{"step": "restore+readback", "ok": False}]))

    def test_restore_backup_writes_plan(self):
        class L:
            pass
        sent = []
        old = xm.write_verified
        xm.write_verified = lambda link, k, v, v2=None: sent.append((k, v)) or True
        try:
            ok = xm.restore_backup(L(), {"state": xm.backup_of(self.ST)})
        finally:
            xm.write_verified = old
        self.assertTrue(ok)
        self.assertEqual(sent, xm.restore_plan(xm.backup_of(self.ST)))


class WriteLog(unittest.TestCase):
    def test_write_logged_with_source_and_unclicked_listed(self):
        import json, os, tempfile
        d = tempfile.mkdtemp()
        old = (xm.WRITES_LOG, xm.SRC)
        xm.WRITES_LOG = os.path.join(d, "w.log")
        try:
            xm.SRC = "watch"
            xm.log_write(bytes([0xF8, 0x05, 0x01, 1]))
            xm.SRC = "verify"
            xm.log_write(bytes([0xF8, 0x05, 0x01, 0]))
            xm.log_write(bytes([0x66, 0x02]))  # a read, never logged
            lines = [json.loads(x) for x in open(xm.WRITES_LOG)]
            self.assertEqual([x["src"] for x in lines], ["watch", "verify"])
            self.assertEqual([x["src"] for x in xm.unclicked_writes()], ["verify"])
        finally:
            xm.WRITES_LOG, xm.SRC = old


if __name__ == "__main__":
    unittest.main()


class WatchDispatch(unittest.TestCase):
    """The page writes 'set stc on' on the watcher's stdin; the watcher must send the frame and answer with the new state."""

    class FakeLink:
        def __init__(self, taken=True):
            import socket
            self.sock, self._peer = socket.socketpair()
            self.st = {"stc": False}
            self.taken = taken
            self.dev_stc = False
            self.sent = []

        def get(self, key, timeout=1.6):
            self.st["stc"] = self.dev_stc   # a read shows what the headset holds

        def read(self, keys):
            return self.st

        def put(self, mt, payload):
            self.sent.append(payload)
            if self.taken and payload[:2] == b"\xf8\x05":
                self.dev_stc = bool(payload[3])
            return True

        def frames(self, t):
            return iter(())

        def close(self):
            self.sock.close()
            self._peer.close()

    def run_watch(self, lines, taken=True):
        import json
        import os
        import threading
        out = []
        r, w = os.pipe()
        saved = os.dup(0)
        os.dup2(r, 0)
        old = (xm.say, xm.verified_keys, xm.read_keys, xm.paused, xm.time.sleep, xm.unknown_keys)
        xm.unknown_keys = lambda addr: []
        xm.say = lambda o: out.append(json.loads(json.dumps(o)))
        xm.verified_keys = lambda addr: ["stc", "stc_cfg", "dsee"]
        xm.read_keys = lambda addr: ["mode"]
        xm.paused = lambda: False
        xm.public = lambda addr, link, **k: {"ok": True, "stc": link.st.get("stc")}
        link = self.FakeLink(taken)
        t = threading.Thread(target=xm.watch, args=(link, "AA:BB"), daemon=True)
        try:
            t.start()
            for ln in lines:
                os.write(w, (ln + "\n").encode())
            import time
            end = time.time() + 5
            while time.time() < end and not any(o.get("stc") is not None for o in out[1:]) and not any(o.get("rejected") for o in out):
                time.sleep(0.05)
            time.sleep(1.2)  # past the 0.6 s confirm delay
            os.close(w)
            t.join(5)
        finally:
            os.dup2(saved, 0)
            os.close(saved)
            os.close(r)
            xm.say, xm.verified_keys, xm.read_keys, xm.paused, xm.time.sleep, xm.unknown_keys = old
        return out, link

    def test_set_stc_on_sends_frame_and_reports_state(self):
        out, link = self.run_watch(["set stc on"])
        self.assertEqual(link.sent, [bytes([0xF8, 0x05, 0x01, 1])])
        self.assertTrue(any(o.get("ack") == "stc" for o in out), out)
        self.assertEqual(out[-1].get("stc"), True, out)
        self.assertFalse(any(o.get("rejected") for o in out), out)

    def test_refused_stc_is_reported_not_silent(self):
        out, _ = self.run_watch(["set stc on"], taken=False)
        self.assertTrue(any(o.get("rejected") for o in out), out)


class StcNotification(unittest.TestCase):
    """A real unit sends 'f9 05 02 00' right after a stc write. It is not the on/off value (F8 round 3)."""

    def test_sub_notification_does_not_turn_stc_off(self):
        st = {}
        xm.absorb(bytes([0xF7, 0x05, 0x00, 0x01]), xm.DATA, st)
        xm.absorb(bytes([0xF9, 0x05, 0x01, 0x01]), xm.DATA, st)
        xm.absorb(bytes([0xF9, 0x05, 0x02, 0x00]), xm.DATA, st)
        self.assertEqual(st["stc"], True)

    def test_ack_and_get_answer_still_set_stc(self):
        st = {}
        xm.absorb(bytes([0xF9, 0x05, 0x01, 0x00]), xm.DATA, st)
        self.assertEqual(st["stc"], False)
        xm.absorb(bytes([0xF7, 0x05, 0x00, 0x01]), xm.DATA, st)
        self.assertEqual(st["stc"], True)


class FirstConnectDiscovery(unittest.TestCase):
    """A fresh install has no xm4-verified.json: the read-only probe must find the features by itself, never write."""

    class Link:
        addr = "AA:BB:CC:DD:EE:FF"

        def __init__(self, answers):
            self.answers, self.st, self.asked, self.put_calls = answers, {}, [], []

        def get(self, key, timeout=1.6):
            self.asked.append(key)
            if key in self.answers:
                self.st.update(self.answers[key])
                return b"x"
            return None

        def read(self, keys):
            for k in keys:
                self.get(k)

        def put(self, *a):
            self.put_calls.append(a)

        send = put

    def setUp(self):
        import os
        import tempfile
        self.d = tempfile.mkdtemp()
        self.old = xm.VERIFIED
        xm.VERIFIED = os.path.join(self.d, "xm4-verified.json")
        xm.STATE_DIR = self.d

    def tearDown(self):
        import shutil
        xm.VERIFIED = self.old
        shutil.rmtree(self.d, ignore_errors=True)

    def test_fresh_state_checks_everything_and_shows_only_baseline(self):
        a = "AA:BB:CC:DD:EE:FF"
        self.assertEqual(xm.verified_keys(a), [])
        self.assertIn("dsee", xm.unknown_keys(a))
        self.assertIn("eq", xm.unknown_keys(a))

    def test_discover_reads_only_and_unlocks_answered_features(self):
        a = "AA:BB:CC:DD:EE:FF"
        link = self.Link({"dsee": {"dsee": True}, "eq": {"eq": {"preset": "off", "bass": 0, "bands": [0] * 5}}})
        xm.discover(link, a)
        self.assertEqual(link.put_calls, [])
        vk = xm.verified_keys(a)
        self.assertIn("dsee", vk)
        self.assertIn("eq", vk)
        self.assertIn("eq_bands", vk)
        self.assertNotIn("stc", vk)
        self.assertEqual(xm.unknown_keys(a), [])
        self.assertIn("stc", xm.discovered(a))
        self.assertFalse(xm.discovered(a)["stc"])

    def test_discover_runs_once(self):
        a = "AA:BB:CC:DD:EE:FF"
        link = self.Link({"dsee": {"dsee": False}})
        xm.discover(link, a)
        n = len(link.asked)
        xm.discover(link, a)
        self.assertEqual(len(link.asked), n)

    def test_verify_false_beats_discovery(self):
        import json
        a = "AA:BB:CC:DD:EE:FF"
        with open(xm.VERIFIED, "w") as f:
            json.dump({a: {"features": {"dsee": False}}}, f)
        link = self.Link({"dsee": {"dsee": True}})
        xm.discover(link, a)
        self.assertNotIn("dsee", xm.verified_keys(a))

    def test_first_read_emits_checking_state_before_probe(self):
        a = "AA:BB:CC:DD:EE:FF"
        link = self.Link({"mode": {"mode": "anc", "level": 0, "voice": False}, "dsee": {"dsee": True}})
        out = []
        old = xm.public
        xm.public = lambda addr, link, **k: {"checking": xm.unknown_keys(addr)}
        try:
            xm.first_read(link, a, out.append)
        finally:
            xm.public = old
        self.assertIn("dsee", out[0]["checking"])
        self.assertEqual(xm.unknown_keys(a), [])
        self.assertEqual(link.put_calls, [])
