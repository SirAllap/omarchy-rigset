import unittest

from helpers_load import load

q3 = load("q3-ctl")


class Packets(unittest.TestCase):
    def test_pkt_pads_to_32(self):
        p = q3.pkt(1, 2, 3)
        self.assertEqual(len(p), 32)
        self.assertEqual(p[:4], b"\x01\x02\x03\x00")

    def test_pkt_too_long(self):
        with self.assertRaises(q3.CtlError):
            q3.pkt(*range(33))

    def test_be16(self):
        self.assertEqual(q3.be16(b"\x12\x34", 0), 0x1234)

    def test_key_write_encode(self):
        p = q3.enc_key_write(1, 2, 3, 0x1234)
        self.assertEqual(p[:6], bytes([0x05, 1, 2, 3, 0x12, 0x34]))

    def test_key_read_encode(self):
        self.assertEqual(q3.enc_key_read(0, 1, 2)[:4], bytes([0x04, 0, 1, 2]))

    def test_key_ranges(self):
        for args in ((4, 0, 0, 4), (0, 6, 0, 4), (0, 0, 16, 4), (0, 0, 0, 0x10000)):
            with self.assertRaises(q3.CtlError):
                q3.enc_key_write(*args)

    def test_blocked_keycodes(self):
        for code in (0x5C00, 0x5C0F, 0x7C00, 0x7C1F):
            with self.assertRaises(q3.CtlError):
                q3.enc_key_write(0, 0, 0, code)

    def test_nkro_allowed(self):
        self.assertEqual(q3.enc_key_write(0, 0, 0, 0x5C14)[4:6], b"\x5c\x14")

    def test_light_set(self):
        self.assertEqual(q3.enc_light_set("brightness", [200])[:3], bytes([0x07, 0x80, 200]))
        self.assertEqual(q3.enc_light_set("color", [10, 20])[:4], bytes([0x07, 0x83, 10, 20]))

    def test_light_errors(self):
        with self.assertRaises(q3.CtlError):
            q3.enc_light_set("nope", [1])
        with self.assertRaises(q3.CtlError):
            q3.enc_light_set("effect", [q3.EFFECT_MAX + 1])
        with self.assertRaises(q3.CtlError):
            q3.enc_light_set("color", [1])
        with self.assertRaises(q3.CtlError):
            q3.enc_light_set("speed", [256])

    def test_light_get_save(self):
        self.assertEqual(q3.enc_light_get("effect")[:2], bytes([0x08, 0x81]))
        self.assertEqual(q3.enc_light_save()[:2], bytes([0x09, 0x00]))


class Guard(unittest.TestCase):
    def test_never_not_sendable(self):
        self.assertFalse(q3.NEVER & q3.SEND_OK)

    def test_never_is_the_destructive_set(self):
        self.assertEqual(q3.NEVER, {0x03, 0x06, 0x0A, 0x0B, 0x10, 0x13})

    def test_macro_set_is_sendable_only_by_listing(self):
        self.assertIn(q3.CMD_MACRO_SET, q3.SEND_OK)

    def test_kbvalue_uptime_only(self):
        self.assertEqual(q3.KBVALUE_OK, {0x01})


class Macros(unittest.TestCase):
    def test_roundtrip(self):
        acts = [{"t": "text", "v": "hi"}, {"t": "down", "k": 225}, {"t": "tap", "k": 40}, {"t": "up", "k": 225}]
        raw = q3.encode_macro(acts)
        self.assertEqual(raw, b"hi\x01\x02\xe1\x01\x01\x28\x01\x03\xe1")
        self.assertEqual(q3.decode_macro(raw), acts)

    def test_delay_needs_protocol_11(self):
        with self.assertRaises(q3.CtlError):
            q3.encode_macro([{"t": "delay", "ms": 5}])
        raw = q3.encode_macro([{"t": "delay", "ms": 100}], delay_ok=True)
        self.assertEqual(raw, b"\x01\x04100|")
        self.assertEqual(q3.decode_macro(raw), [{"t": "delay", "ms": 100}])

    def test_encode_rejects(self):
        for bad in ([{"t": "text", "v": "é"}], [{"t": "tap", "k": 3}], [{"t": "tap", "k": True}],
                    [{"t": "zap"}], "x"):
            with self.assertRaises(q3.CtlError):
                q3.encode_macro(bad)

    def test_decode_rejects(self):
        for bad in (b"\x01", b"\x01\x01", b"\x01\x01\x00", b"\x01\x09\x05", b"\x07"):
            with self.assertRaises(ValueError):
                q3.decode_macro(bad)

    def test_buffer_roundtrip(self):
        buf = q3.encode_buffer([b"ab", b"", b"c"], 32)
        self.assertEqual(len(buf), 32)
        res = q3.decode_buffer(buf, 3)
        self.assertEqual([r["bytes"] for r in res], [2, 0, 1])
        self.assertEqual(res[0]["actions"], [{"t": "text", "v": "ab"}])

    def test_buffer_too_big(self):
        with self.assertRaises(q3.CtlError):
            q3.encode_buffer([b"x" * 32], 32)

    def test_chunks_only_differences(self):
        old = bytes(60)
        new = bytearray(old)
        new[30] = 1
        self.assertEqual(q3.macro_chunks(old, bytes(new)), [(28, bytes(new[28:56]))])

    def test_macro_write_packet(self):
        p = q3.enc_macro_write(28, b"\x01\x02", 100)
        self.assertEqual(p[:6], bytes([0x0F, 0, 28, 2, 1, 2]))
        for args in ((0, b"", 10), (0, bytes(29), 100), (-1, b"a", 10), (10, b"ab", 11)):
            with self.assertRaises(q3.CtlError):
                q3.enc_macro_write(*args)


if __name__ == "__main__":
    unittest.main()
