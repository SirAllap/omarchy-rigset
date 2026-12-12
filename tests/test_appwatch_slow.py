"""rigset-appwatch: the hidraw scan is a hint. A device that answers logi-ctl (also slowly, a BLE wake takes 2-3 s) is present;
only no node AND no answer shows 'asleep'. Fake logi-ctl script, no real device."""
import io
import json
import os
import stat
import tempfile
import time
import unittest
from contextlib import redirect_stdout

from helpers_load import load

aw = load("rigset-appwatch")

READ = {"ok": True, "device": "mx-master-3", "dpi": {"cur": 1000, "min": 200, "max": 4000, "step": 50, "default": 1000},
        "smartshift": {"mode": "ratchet", "threshold": 10}, "wheel": {"hires": True, "invert": False}, "thumb": {"invert": False}}


def fake_logi(delay, answer):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "logi-ctl")
    with open(p, "w") as f:
        f.write("#!/bin/sh\nsleep %s\necho '%s'\n" % (delay, json.dumps(answer)))
    os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
    return p


def watch(logi, node_here):
    a = {"dry": True, "socket": None, "rules": "/nonexistent", "debounce": 300, "exit_on_eof": False, "fake": None,
         "logi": logi, "asleep": set(), "no_initial": False, "log": None}
    w = aw.Watch(a)
    w.doc = {"default": {"dpi": 800}}
    w.window = ("kitty", "x")
    w.is_present = lambda d: node_here
    w.match_rule = lambda k, c, t: {"match": "kitty"} if k == "mx-master" else None
    return w


class Slow(unittest.TestCase):
    def run_apply(self, w):
        d = w.dev["mx-master"]
        out = io.StringIO()
        with redirect_stdout(out):
            w.apply(d, ask=True)
        return d, out.getvalue()

    def test_no_node_but_answers_slowly_is_present(self):
        w = watch(fake_logi(3, READ), False)
        t = time.monotonic()
        d, out = self.run_apply(w)
        self.assertGreaterEqual(time.monotonic() - t, 3)
        self.assertTrue(d.present)
        self.assertIn("PLAN\tmx-master", out)
        self.assertIn("dpi 800", out)

    def test_node_and_slow_answer(self):
        d, out = self.run_apply(watch(fake_logi(2.5, READ), True))
        self.assertTrue(d.present)
        self.assertIn("dpi 800", out)

    def test_absent_device_is_never_asked_on_a_timer(self):
        w = watch(fake_logi(0, {"ok": False, "error": "device not connected"}), False)
        w.rules_for = lambda k: []
        w.doc = {"default": {"dpi": 800}}
        calls = []
        w.read_device = lambda dev: calls.append(1) or (None, "x")
        d = w.dev["mx-master"]
        with redirect_stdout(io.StringIO()):
            w.apply(d)                       # nothing changed: no ask
            for i in range(60):              # 60 s of ticks, faked clock
                w.tick()
                d.retry_at = 0.0
        self.assertEqual(calls, [])

    def test_matching_focus_change_asks_once_then_waits(self):
        w = watch(fake_logi(0, {"ok": False, "error": "device not connected"}), False)
        rule = {"match": "kitty", "dpi": 1200}
        w.rules_for = lambda k: [rule] if k == "mx-master" else []
        w.match_rule = lambda k, c, t: rule if k == "mx-master" else None
        calls = []
        w.read_device = lambda dev: calls.append(1) or (None, "x")
        d = w.dev["mx-master"]
        with redirect_stdout(io.StringIO()):
            w.apply(d, ask=True)
            self.assertEqual(calls, [1])
            self.assertIs(d.present, False)
            for i in range(30):
                w.tick()
        self.assertEqual(calls, [1])

    def test_matching_rule_applied_when_device_answers_late(self):
        w = watch(fake_logi(3, READ), False)
        rule = {"match": "kitty", "dpi": 1200}
        w.rules_for = lambda k: [rule] if k == "mx-master" else []
        w.match_rule = lambda k, c, t: rule if k == "mx-master" else None
        d = w.dev["mx-master"]
        out = io.StringIO()
        with redirect_stdout(out):
            w.apply(d, ask=True)
        self.assertTrue(d.present)
        self.assertIn("dpi 1200", out.getvalue())

    def test_tick_does_not_flip_probe_answer_back_to_asleep(self):
        w = watch(fake_logi(0, READ), False)
        w.rules_for = lambda k: []
        d, _ = self.run_apply(w)
        self.assertTrue(d.present)
        with redirect_stdout(io.StringIO()):
            w.tick()
        self.assertTrue(d.present)


if __name__ == "__main__":
    unittest.main()
