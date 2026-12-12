import os
import unittest
from unittest import mock

from helpers_load import load

load("common.py")
from yeti import alsa  # noqa: E402  (helpers/ is on sys.path after load)


class Blocklist(unittest.TestCase):
    def reader(self, idx=5):
        pr = alsa.PatternReader()
        pr.fd = 99
        pr.idx = idx
        return pr

    def test_blocked_never_writes(self):
        bad = [(5, 3, b""), (5, 2, b"\x03"), (5, 2, b""), (5, 1, b"\x01"), (6, 1, b""),
               (0, 0, b"\x18\x14"), (0, 1, b"\x83\x30"), (0, 2, b"\x83\x30"), (0xFF, 2, b"\x02")]
        for idx, fn, params in bad:
            with mock.patch.object(alsa.os, "write") as w:
                with self.assertRaises(alsa.Blocked) as cm:
                    self.reader().call(idx, fn, params)
                self.assertEqual(cm.exception.code, "blocked")
                w.assert_not_called()

    def test_unresolved_idx_blocks_non_root(self):
        with mock.patch.object(alsa.os, "write") as w:
            with self.assertRaises(alsa.Blocked):
                self.reader(idx=None).call(5, 2, b"\x02")
            w.assert_not_called()

    def test_allowed_reach_fd(self):
        for idx, fn, params in [(0, 0, b"\x83\x30"), (5, 1, b""), (5, 2, b"\x02"), (5, 2, b"\x04")]:
            with mock.patch.object(alsa.os, "write") as w, \
                    mock.patch.object(alsa.select, "select", return_value=([], [], [])), \
                    mock.patch.object(alsa.time, "time", side_effect=[0, 5]):
                self.reader().call(idx, fn, params)
                w.assert_called_once()
                self.assertEqual(w.call_args[0][0], 99)
                self.assertEqual(len(w.call_args[0][1]), 20)


if __name__ == "__main__":
    unittest.main()
