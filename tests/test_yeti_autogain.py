"""Yeti auto gain on simulated time (fake mic, FakeHw: no ALSA, no PipeWire, no device). Windows are 0.1 s of samples fed to the real
Analyzer + AutoGain; the fake voice follows the fake gain, so the loop is closed. Run: python3 -I tests/test_yeti_autogain.py
YETI_HELPERS=<dir> runs the same tests against another copy of helpers/ (to see them fail on the old code)."""
import array, math, os, sys, tempfile, unittest

HELPERS = os.environ.get("YETI_HELPERS") or os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "helpers")
sys.path.insert(0, HELPERS)
from yeti import autogain as ag  # noqa: E402

W = ag.WIN
TABLE = ag.fake_table()


def bump(hw, v):
    """Somebody else sets the gain (FakeHw.external on the new code; the old FakeHw has no such door)."""
    hw.alsa["val"] = v
    hw.alsa["db"] = float(v)
    hw.dirty = True


class Sim:
    """level(t) = voice peak in dBFS at the gain the run starts with (None = silence); the voice is 0.6 s on, 0.4 s off a second."""

    def __init__(self, gain, level, ceiling=24, steady=None, events=(), bangs=(), delay=0.0):
        self.hw = ag.FakeHw(gain)
        self.delay = delay                 # the real chain: a gain change reaches the audio this many seconds later
        self.hist = [(-1e9, gain)]         # (window start, gain) as the controller left it
        self.g0 = gain
        self.level, self.steady, self.events, self.bangs = level, steady, sorted(events), list(bangs)
        self.dir = tempfile.mkdtemp(prefix="yeti-auto.", dir="/dev/shm")
        self.an = ag.Analyzer()
        self.ctl = ag.AutoGain(self.hw, os.path.join(self.dir, "yeti-autogain.log"), ceiling)
        self.st = {"last_hw": -1e9}
        self.trace = []                    # (t, gain after the window, clipped samples in the window, window peak dBFS)
        self.rnd = __import__("random").Random(3)
        self.pos = 0

    def window(self, t0):
        amp_db = self.level(t0)
        out = array.array("h")
        bangs = [b for b in self.bangs if b[0] < t0 + W / ag.RATE and b[0] + b[1] > t0]
        eff = [g for tt, g in self.hist if tt <= t0 - self.delay][-1]      # the gain the audio of this window was captured at
        for i in range(W):
            t = t0 + i / ag.RATE
            ph = t % 1.0
            v = TABLE[(self.pos + i) % ag.RATE] * (max(0.0, min(1.0, ph / 0.02, (0.6 - ph) / 0.02)) if ph < 0.6 else 0.0)
            amp = 0.0 if amp_db is None else 10 ** ((amp_db + eff - self.g0) / 20)
            x = v * amp
            if self.steady is not None:                       # steady room noise at this RMS (dBFS), moves with the gain
                x += self.rnd.gauss(0, 10 ** ((self.steady + eff - self.g0) / 20))
            for b0, bd, bdb in bangs:
                if b0 <= t < b0 + bd:
                    x += math.sin(2 * math.pi * 800 * t) * 10 ** ((bdb + eff - self.g0) / 20)
            out.append(int(max(-1.0, min(1.0, x + self.rnd.uniform(-1, 1) * 0.0003)) * 32767))
        self.pos += W
        return out

    def run(self, secs):
        n = int(round(secs * ag.RATE / W))
        for k in range(n):
            t0 = k * W / ag.RATE
            while self.events and self.events[0][0] <= t0:
                self.events.pop(0)[1](self.hw)
            a = self.window(t0)
            if hasattr(ag, "pump"):
                info = ag.pump(self.an, self.hw, self.ctl, a, self.st)
            else:                                             # the old loop of monitor()
                info = self.an.feed(a)
                if self.an.t - self.st["last_hw"] >= 2.0:
                    self.hw.refresh()
                    self.st["last_hw"] = self.an.t
                self.ctl.step(info, self.an)
            self.hist.append((t0 + W / ag.RATE, self.hw.alsa["val"]))          # a change made at the end of this window reaches the audio after it
            self.trace.append((self.an.t, self.hw.alsa["val"], info["clip_samples"] if info and "clip_samples" in info else (1 if info and info["new_clip"] else 0), self.an.peak_db))
        return self

    def gain_at(self, t):
        g = self.g0
        for tt, gg, _, _ in self.trace:
            if tt <= t + 1e-9:
                g = gg
        return g

    def first_change_after(self, t):
        prev = self.gain_at(t)
        for tt, gg, _, _ in self.trace:
            if tt > t + 1e-9 and gg != prev:
                return tt
        return None


DELAYS = (0.0, 0.1, 0.2, 0.4)


def turns(trace, t0, t1):
    """How many times the gain changed direction between t0 and t1."""
    ds = []
    prev = None
    for t, g, _, _ in trace:
        if t0 <= t <= t1 and prev is not None and g != prev:
            ds.append(1 if g > prev else -1)
        prev = g
    return sum(1 for x, y in zip(ds, ds[1:]) if x != y)


class AutoGain(unittest.TestCase):
    def test_loud_voice_first_cut_within_200ms_stops_clipping_and_does_not_over_cut(self):
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(20, lambda t: -9.0 if t < 3.0 else 4.0, delay=d).run(10.0)       # at 3.0 s the voice is 13 dB louder
                first = s.first_change_after(3.0)
                self.assertIsNotNone(first)
                self.assertLessEqual(first - 3.0, 0.2, "first cut at %.2f s" % first)
                late = [t for t, g, c, _ in s.trace if t > 3.3 + d and c > 0]
                self.assertEqual(late, [], "still clipping after 0.3 s + delay: %s" % late[:5])
                peak = max(pk for t, g, c, pk in s.trace if t > 8.0)                     # settled speech peak
                self.assertTrue(-15 <= peak <= -5, "settled peak %.1f dBFS (gain %s)" % (peak, s.gain_at(10.0)))
                self.assertLessEqual(turns(s.trace, 3.0, 10.0), 2)

    def test_gain_above_ceiling_back_within_200ms_without_a_clip(self):
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(20, lambda t: None, ceiling=24, events=[(2.05, lambda hw: bump(hw, 33))], delay=d).run(4.0)
                back = s.first_change_after(2.06)
                self.assertEqual(s.gain_at(4.0), 24)
                self.assertIsNotNone(back)
                self.assertLessEqual(back - 2.05, 0.2, "back at the ceiling after %.2f s" % (back - 2.05))

    def test_quiet_voice_first_raise_within_1500ms_and_at_target_within_3s(self):
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(5, lambda t: -22.0 if t >= 1.0 else None, delay=d).run(10.0)       # speech from 1.0 s, 13 dB under -9
                first = s.first_change_after(1.0)
                self.assertIsNotNone(first)
                self.assertLessEqual(first - 1.0, 1.5, "first raise %.2f s after the speech began" % (first - 1.0))
                self.assertTrue(17 <= s.gain_at(4.0) <= 19, "gain %s at 3 s" % s.gain_at(4.0))     # 5 + 13 = 18
                self.assertLessEqual(turns(s.trace, 1.0, 10.0), 2)
                peak = max(pk for t, g, c, pk in s.trace if t > 7.0)
                self.assertTrue(-15 <= peak <= -5, "settled peak %.1f" % peak)

    def test_never_raises_on_silence_or_room_noise(self):
        for d in DELAYS:
            for kw in ({"level": lambda t: None}, {"level": lambda t: None, "steady": -42.0}):
                with self.subTest(delay=d, noise=kw.get("steady")):
                    s = Sim(8, delay=d, **kw).run(25.0)
                    self.assertEqual({g for _, g, _, _ in s.trace}, {8}, "moved on %s" % kw)

    def test_typing_and_mouse_clicks_do_not_raise_the_gain(self):
        bursts = [(0.5 + k / 8.0, 0.06, -25.0) for k in range(160)]       # 8 key clicks a second, 60 ms, peaks -25 dBFS, 20 s
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(10, lambda t: None, bangs=bursts, delay=d).run(20.0)
                self.assertEqual({g for _, g, _, _ in s.trace}, {10}, "typing moved the gain")
                self.assertFalse(os.path.exists(s.ctl.logpath), "typing logged a move")

    def test_speech_at_target_moves_at_most_1db_in_30s(self):
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(18, lambda t: -9.0 + 1.5 * math.sin(t * 1.3), delay=d).run(40.0)
                gs = [g for t, g, _, _ in s.trace if t >= 5.0]
                self.assertLessEqual(max(gs) - min(gs), 1, "gain range %s..%s" % (min(gs), max(gs)))

    def test_short_bang_leaves_the_voice_loud_enough_within_3s(self):
        for d in DELAYS:
            with self.subTest(delay=d):
                s = Sim(20, lambda t: -9.0, bangs=[(5.0, 0.04, 12.0)], delay=d).run(14.0)
                g = s.gain_at(8.05 + d)
                self.assertTrue(19 <= g <= 20, "gain %s 3 s after the bang" % g)
                self.assertLessEqual(turns(s.trace, 5.0, 14.0), 2)

    def test_the_move_is_in_the_snapshot_of_the_same_window(self):
        s = Sim(20, lambda t: 4.0)
        s.run(0.4)
        snap = ag.snapshot(s.an, s.hw, s.ctl, "fake", "auto", 0)
        self.assertEqual(snap["alsa"]["val"], s.trace[-1][1])
        self.assertLess(snap["alsa"]["val"], 20)
        self.assertIsInstance(snap["auto"]["last"]["to"], int)

    def test_last_move_read_back_from_the_log_has_numbers(self):
        d = tempfile.mkdtemp(prefix="yeti-auto.", dir="/dev/shm")
        p = os.path.join(d, "yeti-autogain.log")
        open(p, "w").write("2026-12-12T12:52:37\talsa\t9\t17\tabove the ceiling\n")
        last = ag.AutoGain(ag.FakeHw(), p).last
        self.assertEqual((last["from"], last["to"]), (9, 17))            # "9" < "17" is false as text: the page would read a lowering as a raise

    def test_log_stays_bounded(self):
        d = tempfile.mkdtemp(prefix="yeti-auto.", dir="/dev/shm")
        p = os.path.join(d, "yeti-autogain.log")
        c = ag.AutoGain(ag.FakeHw(), p)
        for i in range(5000):
            c.log("alsa", 20, 18, "clip event")
        self.assertLess(os.path.getsize(p), 100 * 1024)
        self.assertEqual(c.read_last()["to"], 18)

    def test_digital_silence_is_not_a_noise_floor(self):
        an = ag.Analyzer()
        for i in range(40):                                                   # bursts of speech between exact zeros
            an.feed(array.array("h", [0] * W) if i % 4 else array.array("h", [int(8000 * math.sin(j / 7.0)) for j in range(W)]))
        self.assertTrue(an.speech or an.noise_floor() is None)
        self.assertIsNone(an.noise_floor(), "floor %s" % an.noise_floor())

    def test_the_page_hears_the_unit_within_one_poll(self):
        self.assertLessEqual(ag.WATCH_FAST_S, 0.05)


if __name__ == "__main__":
    unittest.main()
