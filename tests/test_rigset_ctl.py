import os
import unittest

from helpers_load import load

rg = load("rigset-ctl")
needs_hidpp = unittest.skipUnless(rg.hidpp, "gpro-control (hidpp) is not installed")


class Crc(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(rg.crc16(b""), 0xFFFF)

    def test_known_ccitt_false(self):
        self.assertEqual(rg.crc16(b"123456789"), 0x29B1)

    def test_changes_with_data(self):
        self.assertNotEqual(rg.crc16(b"abc"), rg.crc16(b"abd"))


@needs_hidpp
class Guard(unittest.TestCase):
    def test_call_ok_has_no_firmware_or_easy_switch(self):
        for fid in (0x00C2, 0x00C3, 0x1814):
            self.assertNotIn(fid, rg.CALL_OK)

    def test_guarded_call_blocks(self):
        class Dev:
            pass
        with self.assertRaises(rg.hidpp.HidppError):
            rg._guarded_call(Dev(), 0x1814, 1)
        with self.assertRaises(rg.hidpp.HidppError):
            rg._guarded_call(Dev(), 0x2201, 0)


@needs_hidpp
class SleepVsOff(unittest.TestCase):
    """Off = the receiver says the link is lost (0x41 notice, kernel flag False): gone at once.
    Asleep = the receiver keeps the link (kernel flag True, no notice) and the ping is silent: it stays."""

    def up(self, io):
        w = rg.Watch(io, perm=io.perm)
        w.step(0.0)
        return w

    def test_asleep_stays_present_and_never_flaps(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        io.on = False                      # sleeps: link kept, no notice
        seen = []
        t = 5.0
        while t < 65.0:                    # a minute of silence
            ch = w.step(t)
            if ch is not None:
                seen.append((round(t - 5.0, 2), ch, w.asleep))
            t += 0.15
        self.assertEqual(len(seen), 1, seen)           # one change only: awake -> asleep, never an off/on pair
        self.assertEqual(seen[0][1:], (True, True))
        self.assertTrue(w.online and w.asleep)

    def test_wakes_up_with_one_change_and_no_off(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        io.on = False
        run_until(w, io, 5.0, 12.0)        # the passive ping (every 10 s) finds the silence
        self.assertTrue(w.asleep)
        io.on = True
        dt, state = run_until(w, io, 20.0, 3.0)
        self.assertIs(state, True)
        self.assertFalse(w.asleep)
        self.assertLessEqual(dt, 1.2)

    def test_off_notice_is_gone_at_once_even_when_asleep(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        io.on = False
        run_until(w, io, 5.0, 12.0)        # asleep
        io.ev = [(2, False)]               # the receiver says the link is lost
        dt, state = run_until(w, io, 20.0, 3.0)
        self.assertIs(state, False)
        self.assertLessEqual(dt, 0.2)
        self.assertFalse(w.asleep)

    def test_off_from_awake_is_gone_within_two_seconds(self):
        for how in ("notice", "kernel"):
            io = FakeIO(on=True, kern=True)
            w = self.up(io)
            io.on = False
            if how == "notice":
                io.ev = [(2, False)]
            else:
                io.kern = False
            dt, state = run_until(w, io, 5.0, 3.0)
            self.assertIs(state, False, how)
            self.assertLessEqual(dt, 2.0, how)

    def test_cold_start_with_a_sleeping_mouse_is_present_and_asleep(self):
        io = FakeIO(on=False, kern=True)   # the receiver holds the link, nothing answers
        w = rg.Watch(io, perm=io.perm)
        self.assertIs(w.step(0.0), True)
        self.assertTrue(w.asleep)

    def test_wire_lines_carry_asleep(self):
        io, lines = FakeIO(on=True, kern=True), []
        t = [0.0]
        n = [0]

        def sleep(dt):
            t[0] += 0.15
            if t[0] >= 2.0:
                io.on = False
            if t[0] >= 30.0:
                io.on = True

        def stop():
            n[0] += 1
            return n[0] > 260
        rg.watch(clock=lambda: t[0], io=io, emit=lines.append, sleep=sleep, stop=stop)
        self.assertEqual([(l["online"], l["asleep"]) for l in lines], [(True, False), (True, True), (True, False)])

    def test_panel_open_ping_keeps_a_sleeping_mouse(self):
        io = FakeIO(on=False, kern=True)
        io.close = lambda: None
        r = rg.ping_once(io)
        self.assertEqual((r["online"], r["asleep"]), (True, True))
        io = FakeIO(on=False, kern=False)
        io.close = lambda: None
        self.assertFalse(rg.ping_once(io)["online"])


if __name__ == "__main__":
    unittest.main()


class FakeIO:
    """A fake wire: `on` is whether the mouse answers; `kern` the kernel flag; `mx` an MX Master the finder must skip."""

    def __init__(self, on=False, kern=None, perm=False):
        self.on, self.kern, self.denied = on, kern, perm
        self.pings = 0
        self.finds = 0
        self.ev = []
        self.sent = []

    def kernel(self):
        return self.kern

    def perm(self):
        return self.denied

    def find(self):
        self.finds += 1
        return (7, 2) if self.on else None

    def ping(self, fd, idx):
        self.pings += 1
        return self.on

    def events(self, fd, t):
        e, self.ev = self.ev, []
        return e


def run_until(w, io, t0, limit, tick=0.15, **change):
    """Advance the clock; return (seconds until the first state change, new state) or (None, None)."""
    t = t0
    while t - t0 <= limit:
        ch = w.step(t)
        if ch is not None:
            return round(t - t0, 2), ch
        t += tick
    return None, None


class WatchRules(unittest.TestCase):
    def up(self, io):
        w = rg.Watch(io, perm=io.perm)
        w.step(0.0)
        return w

    def test_off_at_start_means_not_present(self):
        io = FakeIO(on=False)
        w = rg.Watch(io, perm=io.perm)
        self.assertIs(w.step(0.0), False)   # the first line says so: the panel never has to guess
        self.assertFalse(w.online)

    def test_comes_on_within_two_seconds_without_a_kernel_flag(self):
        io = FakeIO(on=False)
        w = self.up(io)
        io.on = True
        dt, state = run_until(w, io, 10.0, 3.0)
        self.assertIs(state, True)
        self.assertLessEqual(dt, 1.2)

    def test_comes_on_at_once_when_the_kernel_flips(self):
        io = FakeIO(on=False, kern=False)
        w = self.up(io)
        io.on, io.kern = True, True
        dt, state = run_until(w, io, 10.0, 3.0)
        self.assertIs(state, True)
        self.assertLessEqual(dt, 0.2)

    def test_goes_off_on_disconnect_notice_at_once(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        self.assertTrue(w.online)
        io.on = False
        io.ev = [(2, False)]
        dt, state = run_until(w, io, 5.0, 3.0)
        self.assertIs(state, False)
        self.assertEqual(dt, 0)

    def test_goes_off_when_the_kernel_says_so(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        io.on, io.kern = False, False
        dt, state = run_until(w, io, 5.0, 3.0)
        self.assertIs(state, False)
        self.assertLessEqual(dt, 0.2)

    def test_goes_off_in_two_seconds_with_no_notice_and_no_kernel_flag(self):
        io = FakeIO(on=True, kern=None)
        w = self.up(io)
        io.on = False
        dt, state = run_until(w, io, 5.0, 4.0)
        self.assertIs(state, False)
        self.assertLessEqual(dt, 2.0)

    def test_one_missed_ping_does_not_drop_it(self):
        io = FakeIO(on=True, kern=None)
        w = self.up(io)
        io.on = False
        w.step(1.0)           # first miss
        io.on = True
        self.assertIsNone(w.step(1.2))
        self.assertTrue(w.online)

    def test_pings_rarely_while_on_and_the_kernel_is_watching(self):
        io = FakeIO(on=True, kern=True)
        w = self.up(io)
        n = io.pings
        for i in range(1, 60):          # 9 s
            w.step(i * 0.15)
        self.assertEqual(io.pings, n)   # passive: no traffic to the mouse

    def test_a_mouse_that_is_never_answering_is_not_present(self):
        io = FakeIO(on=False)
        w = rg.Watch(io, perm=io.perm)
        for i in range(40):
            w.step(i * 0.5)
        self.assertFalse(w.online)

    def test_no_permission_shows_only_when_the_kernel_knows_a_mouse(self):
        io = FakeIO(on=False, kern=None, perm=True)
        w = rg.Watch(io, perm=io.perm)
        w.step(0.0)
        self.assertFalse(w.online)      # a user without a PRO X sees nothing, even without the udev rule
        io = FakeIO(on=False, kern=True, perm=True)
        w = rg.Watch(io, perm=io.perm)
        w.step(0.0)
        self.assertTrue(w.online)       # the paired mouse is there: its tab can offer the one-time setup


class FakeDev:
    def __init__(self, onboard):
        self.onboard = onboard

    def feature(self, fid):
        return 5 if (fid == 0x8100 and self.onboard) else None


@needs_hidpp
class OnlyTheGamingMouse(unittest.TestCase):
    def test_mx_master_with_dpi_is_never_the_pro_x(self):
        mx, g = FakeDev(False), FakeDev(True)
        self.assertIs(rg.pick_mouse([mx, g]), g)
        self.assertIsNone(rg.pick_mouse([mx]))

    def test_open_mouse_closes_the_others_and_none_when_only_an_mx(self):
        real, closed = rg.hidpp.open_devices, []
        mx = FakeDev(False)
        mx.fd = 9
        rg.hidpp.open_devices = lambda: ([mx], False)
        real_close, rg.os.close = rg.os.close, lambda fd: closed.append(fd)
        try:
            dev, _ = rg.open_mouse()
        finally:
            rg.hidpp.open_devices, rg.os.close = real, real_close
        self.assertIsNone(dev)
        self.assertEqual(closed, [9])

    def test_kernel_flag_reads_only_the_gaming_mouse(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for name, dev, online in (("hidpp_battery_0", "0003:046D:4093.000E", "0"), ("hidpp_battery_1", "0005:046D:B023.0010", "1")):
                os.makedirs(os.path.join(d, "devs", dev))
                os.makedirs(os.path.join(d, name))
                os.symlink(os.path.join(d, "devs", dev), os.path.join(d, name, "device"))
                with open(os.path.join(d, name, "online"), "w") as f:
                    f.write(online)
            self.assertIs(rg.kernel_online(d), False)   # the MX (online=1) does not count


@needs_hidpp
class WatchWire(unittest.TestCase):
    def test_watch_emits_one_line_per_change_and_only_pings(self):
        io, lines = FakeIO(on=False), []
        t = [0.0]
        script = [(0.5, True), (3.0, False)]

        def sleep(dt):
            t[0] += 0.15
            while script and t[0] >= script[0][0]:
                io.on = script.pop(0)[1]
                if not io.on:
                    io.ev = [(2, False)]
        n = [0]

        def stop():
            n[0] += 1
            return n[0] > 60
        rg.watch(clock=lambda: t[0], io=io, emit=lines.append, sleep=sleep, stop=stop)
        self.assertEqual([l["online"] for l in lines], [False, True, False])
        self.assertEqual(rg.hidpp.SWID, rg.WATCH_SWID)

    def test_link_event_0x41(self):
        self.assertEqual(rg.link_event(bytes([0x10, 2, 0x41, 0x04, 0x00, 0, 0])), (2, True))
        self.assertEqual(rg.link_event(bytes([0x10, 2, 0x41, 0x04, 0x40, 0, 0])), (2, False))
        self.assertIsNone(rg.link_event(bytes([0x10, 2, 0x40, 0x04, 0x00, 0, 0])))


@needs_hidpp
class FindRetries(unittest.TestCase):
    """A mouse that wakes between the probe and the feature question must not be rejected for good (live bug: shell
    started with the PRO X asleep, it answered later, and the tab never came)."""

    def _io(self, answers):
        import types
        from unittest import mock
        io = rg.WireIO()
        node = types.SimpleNamespace(path="/dev/hidraw-fake")
        feats = iter(answers)

        class Dev:
            def __init__(self, *a):
                pass

            def feature(self, fid):
                r = next(feats)
                if r == "err":
                    raise rg.hidpp.HidppError("timeout")
                return r
        pats = [mock.patch.object(rg.hidpp, "find_hidpp_nodes", lambda: [node]),
                mock.patch.object(rg.os, "open", lambda *a, **k: 99),
                mock.patch.object(rg.os, "close", lambda fd: None),
                mock.patch.object(rg.hidpp, "Device", Dev),
                mock.patch.object(io, "_probe", lambda fd, idx, t: True)]
        for x in pats:
            x.start()
            self.addCleanup(x.stop)
        return io

    def test_failed_feature_question_is_retried_next_second(self):
        n = 1 + len(rg.hidpp.RECEIVER_SLOTS)
        io = self._io(["err"] * n + [7])   # first scan: every slot errors; second scan: the mouse answers
        self.assertIsNone(io.find())
        self.assertEqual(io.rejected, set())
        self.assertIsNotNone(io.find())

    def test_other_device_is_still_rejected_for_good(self):
        n = 1 + len(rg.hidpp.RECEIVER_SLOTS)
        io = self._io([None] * n)
        self.assertIsNone(io.find())
        self.assertEqual(len(io.rejected), n)


@needs_hidpp
class FastCheck(unittest.TestCase):
    def test_receiver_pulled_is_offline_at_once(self):
        io = FakeIO(on=False)
        io.close = lambda: None
        r = rg.ping_once(io)
        self.assertEqual((r["ok"], r["online"]), (True, False))
        self.assertLess(r["ms"], 300)   # a fake wire answers at once; the real probe is capped at 0.3 s per index
        self.assertEqual(rg.PING_T, 0.3)

    def test_mouse_answering_is_online(self):
        io = FakeIO(on=True)
        io.close = lambda: None
        self.assertTrue(rg.ping_once(io)["online"])

    def test_receiver_pulled_while_watching_goes_off_on_the_next_tick(self):
        class Gone(FakeIO):
            def ping(self, fd, idx):
                self.on = False   # the receiver is gone: nothing finds it again either
                raise OSError(19, "No such device")
        io = Gone(on=True, kern=True)
        w = rg.Watch(io, perm=io.perm)
        w.step(0.0)
        self.assertTrue(w.online)
        lines = []
        # the watch loop turns an OSError into "off" at once
        t = [0.0]
        n = [0]

        def stop():
            n[0] += 1
            return n[0] > 3
        io2 = Gone(on=True, kern=None)
        rg.watch(clock=lambda: t[0], io=io2, emit=lines.append, sleep=lambda d: t.__setitem__(0, t[0] + 1.0), stop=stop)
        self.assertEqual([l["online"] for l in lines], [True, False])
