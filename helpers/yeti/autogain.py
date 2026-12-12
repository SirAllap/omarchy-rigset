"""Level analyser and slow ALSA gain controller for the Yeti Nano."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core
import threading
from yeti.alsa import amix, sget


ANALYSER_NAME = "rigset-yeti-analyser"   # our own recorders carry this name, so "somebody records" can leave them out
PROBE_NAME = "rigset-yeti-probe"         # the always-on knob-mute probe: also ours, never "somebody records"
PROBE_NODE = "quickshell-peak-monitor"   # the Omarchy bar mic widget ignores streams with this node name (the shell's own level meter): no permanent "mic in use"
PROBE_RATE = 16000
PROBE_WIN_S = 0.2                        # one read = 0.2 s: exact zeros for that long = the front knob (a live capsule never does)


def meter(node):
    """Peak per ~1/15 s window, in dBFS, one number per line. pw-record is stopped with this process."""
    cmd = ["pw-record", "-P", "{ node.dont-move = true node.dont-fallback = true application.name = " + ANALYSER_NAME + " }", "--target", node, "--rate", "48000", "--channels", "1", "--format", "s16", "--latency", "1024", "--media-category", "Capture", "--raw", "-"]
    if core.DRY:
        out({"ok": True, "would_run": cmd})
        return
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def bye(*a):
        try:
            p.kill()
        finally:
            os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    win = 6400  # 3200 samples of 2 bytes = 1/15 s at 48 kHz
    try:
        while True:
            chunk = p.stdout.read(win)
            if not chunk:
                break
            if len(chunk) % 2:
                chunk = chunk[:-1]
            a = array.array("h")
            a.frombytes(chunk)
            if sys.byteorder == "big":
                a.byteswap()
            pk = max((abs(x) for x in a), default=0)
            print("%.1f" % (20 * math.log10(pk / 32768.0) if pk > 0 else -120.0), flush=True)
    except BrokenPipeError:
        p.kill()
        os._exit(0)
    finally:
        p.kill()


# ---------------------------------------------------------------------------------------------
# Level analyser, auto gain and test recording. Everything below works on the RAW Yeti source
# (before any voice profile) so the numbers are what the microphone really delivers.
# ---------------------------------------------------------------------------------------------
RATE = 48000
WIN = 4800                                  # analysis window: 0.1 s of mono samples
CLIP_LEVEL = 32768 * 10 ** (-0.5 / 20)      # samples at or above -0.5 dBFS count as clipped
SPEECH_DB = -45.0                           # window RMS above this = somebody is talking
ALSA_MAX = 33
GAIN_TARGET_DB = -9.0                       # speech peaks the advice aims for
CLIP_DB = -0.5                              # CLIP_LEVEL in dBFS
DIGITAL_ZERO_DB = -119.5                    # window RMS under one LSB: exact digital silence (todb clamps it to -120)


BLK = 480                                   # 10 ms block
BLK_ACTIVE_SQ = (32768 * 10 ** (-50 / 20.0)) ** 2   # a block with RMS above -50 dBFS is "active"
RUN_GAP_S = 0.04                            # a pause up to this long stays inside one run of speech (a plosive)
SUSTAIN_S = 0.25                            # speech = a run of at least this long; a key click or a mouse click is 60 ms
ACTIVE_LEVEL = 32768 * 10 ** (-20 / 20.0)   # samples above -20 dBFS: the loud part of a window
DEAD_S = 0.5                                # after a gain move, audio captured before it still arrives for 0.1-0.4 s (pw-record + window)


def clip_over(frac):
    """dB by which a signal overshoots full scale, from the share of samples that are clipped (sine model, capped)."""
    f = max(0.0, min(0.9, frac))
    return -20 * math.log10(math.cos(math.pi * f / 2)) if f > 0 else 0.0


def now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")


def todb(x):
    """Linear s16 magnitude -> dBFS, -120 floor."""
    return 20 * math.log10(x / 32768.0) if x >= 1 else -120.0


def r1(x):
    return None if x is None else round(x, 1) + 0.0


class Analyzer:
    """Fed with 0.1 s windows of s16 samples. Its clock is the sample count, so tests run faster than real time."""

    def __init__(self):
        self.t = 0.0
        self.peak_db = self.rms_db = -120.0
        self.hold = collections.deque()          # (t, peak dB) 2 s, for the peak-hold tick
        self.sp = collections.deque()            # (t, peak dB) of speech windows, 8 s (a clipped window counts with its estimated true peak)
        self.win = collections.deque()           # (t, peak dB, clipped) of speech windows, 3 s: what the controller raises on
        self.rec = collections.deque()           # (t, rms dB) of every window, 1.5 s: speech moves, steady noise does not
        self.floor = collections.deque(maxlen=300)   # RMS dB of non-speech windows that are not digital silence, ~30 s
        self.events = collections.deque()        # clip event times, 10 min
        self.clip_total = 0
        self.clip_samples = 0
        self.last_clip_t = -1e9                  # last window that held a clipped sample
        self.last_event_t = None
        self.last_loud_t = 0.0                   # last window above -60 dBFS
        self.speech = False
        self.speech_t = -1e9
        self.peak_all = -120.0
        self.dead_until = -1.0                   # after a gain move: windows up to here still carry audio captured at the old gain
        self.run_start = self.last_act_t = -1e9  # the current run of active 10 ms blocks (gaps up to 40 ms do not break it)

    def feed(self, a):
        n = len(a)
        if n == 0:
            return None
        self.t += n / float(RATE)
        t = self.t
        pk = max(max(a), -min(a))
        sust = False
        ss = 0
        for i in range(0, n, BLK):
            b = a[i:i + BLK]
            bs = sum(map(operator.mul, b, b))
            ss += bs
            tb = t - (n - i - len(b)) / float(RATE)
            if bs >= len(b) * BLK_ACTIVE_SQ:
                if tb - len(b) / float(RATE) - self.last_act_t > RUN_GAP_S:
                    self.run_start = tb - len(b) / float(RATE)
                self.last_act_t = tb
                if tb - self.run_start >= SUSTAIN_S:
                    sust = True
        dead = t <= self.dead_until + 1e-9
        self.peak_db = todb(pk)
        self.rms_db = todb(math.sqrt(ss / n))
        self.peak_all = max(self.peak_all, self.peak_db)
        new_clip = False
        cs = 0
        clip_frac = 0.0
        peak_est = self.peak_db
        if pk >= CLIP_LEVEL:
            cs = sum(1 for x in a if x >= CLIP_LEVEL or x <= -CLIP_LEVEL)
            act = sum(1 for x in a if x > ACTIVE_LEVEL or x < -ACTIVE_LEVEL)   # share of the loud part of the window, not of the pauses in it
            clip_frac = cs / float(max(act, 1))
            peak_est = CLIP_DB + clip_over(clip_frac)
            self.clip_samples += cs
            if t - self.last_clip_t > 0.3:           # hysteresis: one event until 0.3 s without a clipped sample
                self.clip_total += 1
                self.events.append(t)
                self.last_event_t = t
                new_clip = True
            self.last_clip_t = t
        while self.events and t - self.events[0] > 600:
            self.events.popleft()
        if self.peak_db > -60:
            self.last_loud_t = t
        if self.peak_db > -119.5:
            self.last_sound_t = t
        talk = self.rms_db > SPEECH_DB
        if talk:
            self.speech_t = t
            self.sp.append((t, peak_est))
            if sust and not dead:                # only speech that goes on (not a key click or a bang) and was captured at the current gain
                self.win.append((t, peak_est, cs > 0))
        elif self.rms_db > DIGITAL_ZERO_DB and not dead:
            self.floor.append(self.rms_db)       # exact zeros are -120 only because that is where todb stops: no room is that quiet
        if not dead:
            self.rec.append((t, self.rms_db))
        while self.rec and t - self.rec[0][0] > 1.5:
            self.rec.popleft()
        while self.win and t - self.win[0][0] > 3:
            self.win.popleft()
        self.speech = t - self.speech_t < 0.3
        self.hold.append((t, self.peak_db))
        while self.hold and t - self.hold[0][0] > 2:
            self.hold.popleft()
        while self.sp and t - self.sp[0][0] > 8:
            self.sp.popleft()
        return {"new_clip": new_clip, "talk": talk, "peak_db": self.peak_db, "clip_samples": cs, "clip_frac": clip_frac, "dead": dead}

    def rebase(self, delta):
        """The gain moved by delta dB: what was measured before now reads that much louder (or quieter)."""
        if delta:
            self.sp = collections.deque((t, p + delta) for t, p in self.sp)
            self.win = collections.deque((t, p + delta, c) for t, p, c in self.win)

    def speech_now(self, floor_margin=12.0):
        """Peak (dBFS) of the speech of the last 3 s, from windows that did not clip; None unless somebody is really talking:
        at least 4 speech windows, a level that moves (steady noise does not move), clear of the room floor, no clip in the last second."""
        if len(self.win) < 3 or any(c and self.t - t <= 1.0 for t, _, c in self.win):
            return None
        rms = [r for _, r in self.rec]
        if len(rms) < 5 or max(rms) - min(rms) < 5.0:
            return None
        ps = [p for _, p, c in self.win if not c]
        if len(ps) < 3:
            return None
        nf = self.noise_floor()
        if nf is not None and max(ps) < nf + 2 * floor_margin:
            return None
        return max(ps)

    def clips_in(self, secs):
        return sum(1 for e in self.events if self.t - e <= secs)

    def hold_db(self):
        return max((p for _, p in self.hold), default=-120.0)

    def speech_peak(self):
        return max((p for _, p in self.sp), default=None) if len(self.sp) >= 3 else None

    def noise_floor(self):
        if len(self.floor) < 10:
            return None
        s = sorted(self.floor)
        return s[int(len(s) * 0.1)]

    def verdict(self):
        # the front-knob mute sends exact digital zero; a live capsule never does (room floor about -55 dBFS),
        # so 0.15 s of zeros is enough
        if self.t >= 0.15 and self.t - getattr(self, "last_sound_t", 0.0) >= 0.15:
            return "silent"
        if self.last_event_t is not None and self.t - self.last_event_t <= 10:
            return "clipping"
        sp = self.speech_peak()
        if sp is None:
            return "idle"
        if sum(1 for _, p in self.sp if p > -3) >= 3:
            return "hot"
        if sp < -24:
            return "quiet"
        return "good"

    def suggest(self, gain):
        """ALSA gain that would put speech peaks near -9 dBFS; None when not enough speech yet."""
        sp = self.speech_peak()
        if sp is None or gain is None:
            return None
        if self.verdict() == "clipping":
            sp = max(sp, 0.0)
        return int(max(0, min(ALSA_MAX, round(gain + GAIN_TARGET_DB - sp))))


# ---- hardware access: the real ALSA card and PipeWire source, or an in-memory fake for tests
def pw_node_id(src):
    """Id of the PipeWire source node called src (wpctl status lists descriptions, so inspect each candidate)."""
    rc, txt = run(["wpctl", "status"])
    if rc != 0:
        return None
    sec = ""
    for l in txt.split("\n"):
        m = re.search(r"(Devices|Sinks|Sources|Filters|Streams):", l)
        if m:
            sec = m.group(1)
            continue
        m = re.search(r"(\d+)\.\s+(\S.*?)\s+\[vol:", l)
        if sec == "Sources" and m:
            rc, ins = run(["wpctl", "inspect", m.group(1)])
            if 'node.name = "%s"' % src in ins:
                return int(m.group(1))
    return None


class RealHw:
    fake = False

    def __init__(self, src):
        self.src = src
        self.nid = None
        self.alsa = None
        self.pw = None
        self.dirty = False       # the ALSA controls changed (somebody moved the gain or the mute): read them now, not in 2 s
        self.events = None

    def watch_events(self):
        """`amixer events` prints a line whenever a control of the card changes: no polling, and the unit hears about it at once."""
        try:
            self.events = subprocess.Popen(["amixer", "-c", CARD, "events"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                           text=True, preexec_fn=die_with_parent_kill)
        except OSError:
            return
        threading.Thread(target=self._events, daemon=True).start()

    def _events(self):
        for _ in self.events.stdout:
            self.dirty = True

    def refresh_alsa(self):
        self.alsa = sget("Mic")

    def refresh(self):
        self.alsa = sget("Mic")
        if self.nid is None:
            self.nid = pw_node_id(self.src)
        self.pw = None
        if self.nid is not None:
            rc, txt = run(["wpctl", "get-volume", str(self.nid)])
            m = re.search(r"Volume:\s*([0-9.]+)(\s*\[MUTED\])?", txt)
            if rc == 0 and m:
                self.pw = {"vol": float(m.group(1)), "muted": bool(m.group(2)), "id": self.nid}
            else:
                self.nid = None

    def set_gain(self, v):
        rc, txt = amix("Mic", "%d" % v)
        return rc == 0

    def set_pw(self, v):
        if self.nid is None:
            return False
        rc, txt = run(["wpctl", "set-volume", str(self.nid), "%.2f" % v], write=True)
        return rc == 0


class FakeHw:
    """Never touches the device: gain and PipeWire volume live in this object."""
    fake = True

    def __init__(self, gain=20, pw=1.0):
        self.alsa = {"min": 0, "max": ALSA_MAX, "val": int(gain), "db": float(gain), "on": True}
        self.pw = {"vol": float(pw), "muted": False, "id": 0}
        self.dirty = False

    def refresh(self):
        pass

    def refresh_alsa(self):
        pass

    def external(self, v):
        """Somebody else (another app, alsamixer) sets the gain: like RealHw, the unit is told at once."""
        self.alsa["val"] = v
        self.alsa["db"] = float(v)
        self.dirty = True

    def set_gain(self, v):
        self.alsa["val"] = v
        self.alsa["db"] = float(v)
        return True

    def set_pw(self, v):
        self.pw["vol"] = v
        return True


class AutoGain:
    """ALSA gain controller, one decision per 0.1 s window (the page sees it at once: the snapshot is written in the same window).
      * above the ceiling (somebody else raised it): back to the ceiling in that window, clip or not
      * clipping: the first clipped window cuts so the peak lands on the -9 dBFS target (overshoot from the clipped samples, at most
        14 dB); then a dead time (0.5 s, the audio still in flight was captured at the old gain) with no second cut and nothing
        stored for the raise; a bang is won back by the raise within 3 s
      * speech under the target (peak below -12.5 dBFS): raise by the distance to -9, at most 8 dB a move, 0.5 s apart, up to the ceiling;
        only on sustained speech (a run of 0.25 s or more), never on silence, steady noise, key clicks or a window that clipped. No move for speech at the target.
    ALSA gain only (on the Yeti the PipeWire source volume is the same hardware control)."""
    RAISE_GAP = 0.5
    QUIET_DB = -12.5
    LOG_MAX = 64 * 1024
    LOG_KEEP = 200

    def __init__(self, hw, logpath, ceiling=24):
        self.hw = hw
        self.logpath = logpath
        self.ceiling = max(0, min(ALSA_MAX, int(ceiling)))
        self.last_move = -1e9
        self.pending_clip = False
        self.cut_t = -1e9
        self.seen = None
        self.pw_fixed = False
        self.last = self.read_last()

    def read_last(self):
        try:
            with open(self.logpath, encoding="utf-8") as f:
                line = f.read().strip().split("\n")[-1]
            t, what, a, b, why = line.split("\t", 4)
            if what == "alsa":
                a, b = int(a), int(b)       # numbers, as in a live move: the page compares them
            return {"time": t, "what": what, "from": a, "to": b, "reason": why}
        except (OSError, ValueError):
            return None

    def log(self, what, a, b, why):
        self.last = {"time": now_iso(), "what": what, "from": a, "to": b, "reason": why}
        try:
            os.makedirs(os.path.dirname(self.logpath), exist_ok=True)
            with open(self.logpath, "a", encoding="utf-8") as f:
                f.write("\t".join([self.last["time"], what, str(a), str(b), why]) + "\n")
            if os.path.getsize(self.logpath) > self.LOG_MAX:     # bounded: keep the newest lines
                with open(self.logpath, encoding="utf-8") as f:
                    keep = f.read().split("\n")[-self.LOG_KEEP - 1:]
                with open(self.logpath, "w", encoding="utf-8") as f:
                    f.write("\n".join(keep))
        except OSError:
            pass

    def step(self, info, an):
        hw, t = self.hw, an.t
        # Only above 100 % is fixed: on the Yeti the source volume IS the hardware gain (100 % = 33 dB), so
        # forcing 100 % would push the gain to the top and clip (2026-12-07). The ALSA gain below is the control.
        if hw.pw and hw.pw["vol"] > 1.005 and not self.pw_fixed:
            old = hw.pw["vol"]
            self.pw_fixed = True
            if hw.set_pw(1.0):
                hw.pw["vol"] = 1.0
                self.log("pipewire", "%.2f" % old, "1.00", "PipeWire source volume above 100 % can clip digitally")
        self.virtual_full(an.t)
        if info is None or not hw.alsa or not hw.alsa["on"]:
            return
        g = hw.alsa["val"]
        if self.seen is not None and g != self.seen:
            an.rebase(g - self.seen)             # moved by somebody else: the speech peaks measured so far shift with it
            an.dead_until = t + DEAD_S           # and the windows still in flight carry the old level
        self.seen = g
        clipped = info["clip_samples"] > 0
        self.pending_clip = clipped
        if g > self.ceiling:
            self.move(g, self.ceiling, "above the ceiling", t, an)
            return
        dead = t <= an.dead_until + 1e-9
        if clipped:
            # In the dead time a clip is the old gain still arriving: one cut at a time, so that one is sized to land the peak on the
            # -9 dBFS target from the overshoot; a clip that is still there after the dead time cuts again the same way.
            if g > 0 and not dead:
                over = clip_over(info["clip_frac"])
                again = t - self.cut_t < 3.0
                drop, why = min(14, int(math.ceil(over + CLIP_DB - GAIN_TARGET_DB))), "clipping hard" if again else "clip event"
                self.move(g, max(0, g - max(1, drop)), why, t, an)
            return
        if dead:
            return
        if g < self.ceiling and t - self.last_move >= self.RAISE_GAP:
            sp = an.speech_now()
            if sp is not None and sp < self.QUIET_DB:
                up = max(1, min(8, int(round(GAIN_TARGET_DB - sp))))
                self.move(g, min(self.ceiling, g + up), "speech below the target", t, an)

    # Legacy PipeWire node names (Spanish: voz = voice, juego = game): installed profiles still use them, so they stay.
    VIRTUAL = ("rigset_voice", "yeti_voz", "yeti_juego", "yeti_stream")

    def virtual_full(self, t):
        """The virtual voice sources stay at 100 %: their volume is software only (the hardware gain is the ALSA
        control above), and an app or the audio menu lowering it makes the voice quiet for the other side."""
        if isinstance(self.hw, FakeHw) or t - getattr(self, "virt_checked", -1e9) < 5.0:
            return
        self.virt_checked = t
        fights = getattr(self, "virt_fights", {})
        self.virt_fights = fights
        for name in self.VIRTUAL:
            rc, txt = run(["pactl", "get-source-volume", name])
            m = re.search(r"/\s*(\d+)%", txt or "")
            if rc != 0 or not m or int(m.group(1)) == 100:
                continue
            # an app with automatic gain (Discord) lowering it again and again: putting it back makes the level
            # jump for the other side, so after 3 times in a minute Auto leaves it and says why
            hist = [x for x in fights.get(name, []) if t - x < 60]
            if len(hist) >= 3:
                if not getattr(self, "virt_warned", {}).get(name):
                    self.virt_warned = dict(getattr(self, "virt_warned", {}), **{name: True})
                    self.log("virtual", m.group(1) + " %", m.group(1) + " %", "an app keeps lowering " + name + ": turn off its automatic gain")
                continue
            hist.append(t)
            fights[name] = hist
            if run(["pactl", "set-source-volume", name, "100%"], write=True)[0] == 0:
                self.log("virtual", m.group(1) + " %", "100 %", name + " put back to 100 % (software volume, Auto owns the level)")

    def move(self, a, b, why, t, an):
        if self.hw.set_gain(b):
            self.hw.alsa["val"] = b
            self.hw.alsa["db"] = float(b)
            self.seen = b
            an.rebase(b - a)
            an.dead_until = t + DEAD_S
            if "clip" in why:
                self.cut_t = t
                an.win.clear()                   # what was measured before the clip is another voice: the raise waits for fresh speech
            self.log("alsa", a, b, why)
        else:
            self.log("alsa", a, a, "write failed: " + why)
        self.last_move = t


# ---- fake input: speech-like bursts, closed loop with the fake gain
def fake_table():
    t = [math.sin(2 * math.pi * 150 * i / RATE) + 0.6 * math.sin(2 * math.pi * 300 * i / RATE) +
         0.35 * math.sin(2 * math.pi * 450 * i / RATE) for i in range(RATE)]
    m = max(abs(x) for x in t)
    return [x / m for x in t]


def fake_source(spec, hw, seconds, delay=0.0):
    """spec: silence | sine:DB | speech:DB | clip. DB = peak dBFS at the gain the run starts with; clip = speech far too hot.
    Level follows the fake gain, so the auto controller can be watched converging. delay = seconds a gain change takes to
    reach the audio (the real chain: pw-record and the window deliver older audio first)."""
    kind, _, arg = spec.partition(":")
    g0 = hw.alsa["val"]
    table = fake_table()
    rnd = random.Random(7)
    base = {"silence": 0.0, "clip": 1.8, "sine": 10 ** (float(arg or -20) / 20), "speech": 10 ** (float(arg or -12) / 20)}.get(kind)
    if base is None:
        raise ValueError("fake: silence | sine:DB | speech:DB | clip")
    pos = 0
    nwin = int(seconds * RATE / WIN)
    lag = int(round(delay * RATE / WIN))
    gains = []
    for w in range(nwin):
        gains.append(hw.alsa["val"])                  # the gain at the start of this window; the audio uses the one lag windows ago
        amp = base * 10 ** ((gains[max(0, w - lag)] - g0) / 20.0)
        out_ = array.array("h")
        for p_ in range(pos, pos + WIN):
            if kind == "sine":
                v = math.sin(2 * math.pi * 440 * p_ / RATE)
            elif kind == "silence":
                v = 0.0
            else:
                ph = (p_ % RATE) / float(RATE)      # 1 s cycle: 0.6 s of voice, 0.4 s of room
                v = table[p_ % RATE] * (max(0.0, min(1.0, ph / 0.02, (0.6 - ph) / 0.02)) if ph < 0.6 else 0.0)
            x = v * amp + (rnd.uniform(-1, 1) * 0.0003 if kind != "silence" else 0.0)
            out_.append(int(max(-1.0, min(1.0, x)) * 32767))
        pos += WIN
        yield out_


def read_windows(proc, nbytes):
    while True:
        chunk = proc.stdout.read(nbytes)
        if len(chunk) < nbytes:
            return
        a = array.array("h")
        a.frombytes(chunk)
        if sys.byteorder == "big":
            a.byteswap()
        yield a


def atomic_json(path, obj):
    tmp = "%s.%d.tmp" % (path, os.getpid())  # one temp file per writer: two writers never rename the same file
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def live_verdict(an, alsa):
    """Exact zeros with the capture gain on its minimum are the gain, not the front knob: at ALSA 0 the Yeti
    sits near -80 dB, under one 16-bit step, so even speech reads as digital silence. Say "floor", not "silent"."""
    v = an.verdict()
    if v == "silent" and alsa and alsa.get("val") is not None and alsa["val"] <= alsa.get("min", 0):
        return "floor"
    return v


def snapshot(an, hw, ctl, src, mode, started):
    gain = hw.alsa["val"] if hw.alsa else None
    s = {"ok": True, "ts": round(time.time(), 2), "time": now_iso(), "mode": mode, "source": src, "fake": hw.fake,
         "up": round(an.t, 1), "peak_db": r1(an.peak_db), "rms_db": r1(an.rms_db), "hold_db": r1(an.hold_db()),
         "clip_total": an.clip_total, "clip_samples": an.clip_samples, "clips_60s": an.clips_in(60), "clips_10m": an.clips_in(600),
         "clip_ago": r1(an.t - an.last_event_t) if an.last_event_t is not None else None,
         "speech": an.speech, "speech_peak_db": r1(an.speech_peak()), "noise_floor_db": r1(an.noise_floor()),
         "alsa": hw.alsa, "pw": hw.pw, "verdict": live_verdict(an, hw.alsa), "suggest_gain": an.suggest(gain)}
    if ctl:
        s["auto"] = {"ceiling": ctl.ceiling, "last": ctl.last, "quiet_speech_s": 0, "pending": ctl.pending_clip}
    return s


def pump(an, hw, ctl, a, st):
    """One 0.1 s window: measure, read the card again when it changed (events) or every 2 s, then let the controller act."""
    info = an.feed(a)
    if hw.dirty:
        hw.dirty = False
        hw.refresh_alsa()
    if an.t - st["last_hw"] >= 2.0:
        hw.refresh()
        st["last_hw"] = an.t
    if ctl:
        ctl.step(info, an)
    return info


def monitor(o, auto=False):
    """Analyse the raw source ~10 times a second; each result goes to yeti-level.json (atomic) and, with --stdout, to stdout."""
    src = o.get("source") or raw_source()
    sdir = o.get("state-dir") or STATE_DIR
    secs = float(o["seconds"]) if o.get("seconds") else None
    cmd = ["pw-record", "-P", "{ node.dont-move = true node.dont-fallback = true application.name = " + ANALYSER_NAME + " }", "--target", src, "--rate", str(RATE), "--channels", "1", "--format", "s16", "--latency", "1024",
           "--media-category", "Capture", "--raw", "-"]
    if core.DRY:
        return out({"ok": True, "would_run": cmd, "writes": os.path.join(sdir, "yeti-level.json"),
                    "auto": auto, "unit": AUTO_UNIT if auto else None})
    os.makedirs(sdir, exist_ok=True)
    lvl_path = os.path.join(sdir, "yeti-level.json")
    fake = o.get("fake")
    proc = None
    if fake or o.get("fake-alsa") is not None:
        hw = FakeHw(int(o.get("fake-alsa") or 20), float(o.get("fake-pw") or 1.0))
    else:
        hw = RealHw(src)
    if fake:
        try:
            feed = fake_source(fake, hw, secs or 30, float(o.get("fake-delay") or 0))
        except ValueError as x:
            return out({"ok": False, "error": str(x)})
    else:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        def bye(*a):
            try:
                proc.kill()
            finally:
                os._exit(0)
        signal.signal(signal.SIGTERM, bye)
        signal.signal(signal.SIGINT, bye)
        feed = read_windows(proc, WIN * 2)
    an = Analyzer()
    ctl = AutoGain(hw, os.path.join(sdir, "yeti-autogain.log"), int(o.get("ceiling") or 24)) if auto else None
    mode = "auto" if auto else "manual"
    started = time.time()
    pst = {"last_hw": -1e9}
    fast = bool(fake)
    if not fake and hw.fake is False:
        hw.watch_events()
    try:
        hw.refresh()
        for a in feed:
            info = pump(an, hw, ctl, a, pst)
            snap = snapshot(an, hw, ctl, src, mode, started)
            atomic_json(lvl_path, snap)
            if o.get("stdout"):
                print(json.dumps(snap, ensure_ascii=False, separators=(",", ":")), flush=True)
            if secs and an.t >= secs:
                break
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)     # reader went away: no traceback at exit
    finally:
        if proc:
            proc.kill()
    if fast:
        out({"ok": True, "final": snapshot(an, hw, ctl, src, mode, started), "log": ctl.logpath if ctl else None})


def probe(o):
    """Always-on knob-mute probe, cheap: 16 kHz mono, one read per 0.2 s, only 'is every byte zero?' (no analysis).
    Writes yeti-level.json in the shape MicMute reads (verdict "silent" = front knob, alsa.on false = PC mute), at 1/s and at once on a change.
    Test flags: --record-cmd "CMD ARGS" (fake recorder to stdout), --seconds N, --state-dir D, --source S."""
    src = o.get("source") or raw_source()
    sdir = o.get("state-dir") or STATE_DIR
    secs = float(o["seconds"]) if o.get("seconds") else None
    nbytes = int(PROBE_RATE * PROBE_WIN_S) * 2
    cmd = o["record-cmd"].split() if o.get("record-cmd") else [
        "pw-record", "-P", "{ node.dont-move = true node.dont-fallback = true node.name = " + PROBE_NODE + " application.name = " + PROBE_NAME + " }", "--target", src,
        "--rate", str(PROBE_RATE), "--channels", "1", "--format", "s16", "--latency", str(int(PROBE_RATE * PROBE_WIN_S)),
        "--media-category", "Capture", "--raw", "-"]
    if core.DRY:
        return out({"ok": True, "would_run": cmd, "writes": os.path.join(sdir, "yeti-level.json")})
    os.makedirs(sdir, exist_ok=True)
    lvl_path = os.path.join(sdir, "yeti-level.json")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def bye(*a):
        try:
            proc.kill()
        finally:
            os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    signal.signal(signal.SIGINT, bye)
    zeros = bytes(nbytes)
    t0 = time.monotonic()
    started = time.time()
    last_w = last_hw = -1e9
    last_v = None
    alsa = None
    try:
        while True:
            chunk = proc.stdout.read(nbytes)
            if len(chunk) < nbytes:
                break
            now = time.monotonic()
            silent = chunk == zeros
            if silent and last_v != "silent":
                last_hw = -1e9               # a mute edge: read the ALSA switch now, so the bubble says PC or knob right
            if now - last_hw >= 5.0:
                alsa = sget("Mic") if not o.get("record-cmd") else None
                last_hw = now
            verdict = "silent" if silent else "live"
            if verdict == "silent" and alsa and alsa.get("val") is not None and alsa["val"] <= alsa.get("min", 0):
                verdict = "floor"            # gain on its minimum reads as zeros too: not the knob (see live_verdict)
            if verdict != last_v or now - last_w >= 1.0:
                atomic_json(lvl_path, {"ok": True, "ts": round(time.time(), 2), "time": now_iso(), "mode": "probe", "source": src,
                                       "fake": False, "up": round(time.time() - started, 1), "alsa": alsa, "verdict": verdict})
                last_w, last_v = now, verdict
            if secs and now - t0 >= secs:
                break
    finally:
        proc.kill()


WATCH_FAST_S, WATCH_IDLE_S = 0.05, 1.0


def watch(o):
    """Print yeti-level.json each time it changes (the page uses it while the auto unit is the one measuring)."""
    path = os.path.join(o.get("state-dir") or STATE_DIR, "yeti-level.json")
    if core.DRY:
        return out({"ok": True, "would_watch": path})
    signal.signal(signal.SIGTERM, lambda *a: os._exit(0))
    last = None
    changed_at = 0.0
    try:
        while True:
            try:
                m = os.stat(path).st_mtime_ns
                if m != last:
                    last = m
                    changed_at = time.monotonic()
                    with open(path, encoding="utf-8") as f:
                        print(f.read().strip(), flush=True)
            except (OSError, ValueError):
                pass
            # the monitor writes ~10/s while it measures; when the file has been still for 3 s poll slowly (the panel is closed or no Yeti)
            time.sleep(WATCH_FAST_S if time.monotonic() - changed_at < 3 else WATCH_IDLE_S)
    except BrokenPipeError:
        pass


GUARD_RECHECK_S = 3.0


def in_use(outputs, src_index):
    """True when a stream other than our own analysers is running (not corked) on the source with index src_index.
    outputs = `pactl -f json list source-outputs`."""
    for so in outputs:
        pr = so.get("properties") or {}
        if so.get("source") == src_index and not so.get("corked") and pr.get("application.name") not in (ANALYSER_NAME, PROBE_NAME):
            return True
    return False


def analyser_running(outputs, src_index):
    """True when some analyser (the page, the auto unit) already has its stream on the source: it writes the level file."""
    return any(so.get("source") == src_index and (so.get("properties") or {}).get("application.name") == ANALYSER_NAME for so in outputs)


def die_with_parent():
    """Child side of fork: SIGTERM me when the guard dies, even by SIGKILL, so no analyser outlives it (Linux)."""
    try:
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


def die_with_parent_kill():
    """Same, SIGKILL: for `pactl subscribe`, which holds a server client slot and must never outlive the guard."""
    try:
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)
    except (OSError, AttributeError):
        pass


def guard(o):
    """Background knob-mute detection (-> yeti-level.json, which MicMute watches), whenever the Yeti is connected:
    somebody else records from it = the full analyser (levels, dB); nobody does = the cheap probe (only exact zeros = the knob),
    because the knob mute is internal to the mic and shows nowhere else. Yeti gone = nothing runs. Sleeps on `pactl subscribe`.
    Test flags: --pactl PATH (fake pactl), --monitor-cmd / --probe-cmd "CMD ARGS" (fakes), --seconds N (leave after N s)."""
    sdir = o.get("state-dir") or STATE_DIR
    pactl = o.get("pactl") or "pactl"
    if core.DRY:
        return out({"ok": True, "would_run": "yeti-ctl monitor", "when": "a stream records from the Yeti source"})
    child = None
    kind = None                    # "monitor" (full analyser, a recorder is on the Yeti) | "probe" (always-on knob-mute probe)

    def stop():
        nonlocal child, kind
        if child:
            child.terminate()      # SIGTERM: the child's handler kills its own pw-record before it leaves
            try:
                child.wait(3)
            except subprocess.TimeoutExpired:
                child.kill()
            child = kind = None

    def bye(*a):
        stop()
        os._exit(0)
    signal.signal(signal.SIGTERM, bye)
    # the guard dies with the shell (SIGTERM -> bye) and so does its subscriber: no orphan holds a pipewire-pulse client slot
    die_with_parent()
    ev = subprocess.Popen([pactl, "subscribe"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=die_with_parent_kill)

    def check():
        nonlocal child, kind
        src = o.get("source") or raw_source()    # looked up each time: the Yeti may be plugged in later
        base = [sys.executable, "-I", core.ENTRY]
        mon = o["monitor-cmd"].split() if o.get("monitor-cmd") else base + ["monitor", "--source", src, "--state-dir", sdir]
        prb = o["probe-cmd"].split() if o.get("probe-cmd") else base + ["probe", "--source", src, "--state-dir", sdir]
        if child and child.poll() is not None:
            child = kind = None
        try:
            idx = next((int(l.split("\t")[0]) for l in subprocess.run([pactl, "list", "short", "sources"], capture_output=True, text=True).stdout.splitlines()
                        if l.split("\t")[1:2] == [src]), None)
            outs = json.loads(subprocess.run([pactl, "-f", "json", "list", "source-outputs"], capture_output=True, text=True).stdout or "[]")
        except (OSError, ValueError, IndexError):
            return
        if idx is None:                          # Yeti unplugged: nothing to watch
            stop()
            return
        want = in_use(outs, idx)
        # another analyser's stream on the Yeti (the page, the auto unit) = it is already writing the file: do not double up.
        # Judged by the live stream, not by the file's age: a file the previous guard wrote a second ago says nothing.
        # (A running monitor child of ours is such a stream too, so `other` is only asked while we run no monitor.)
        other = analyser_running(outs, idx) and kind != "monitor"
        if other or want:
            if kind == "probe":
                stop()                            # one writer at a time: the analyser has the level file now
            if want and not other and not child:
                child, kind = subprocess.Popen(mon, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=die_with_parent), "monitor"
        else:
            if kind == "monitor":
                stop()
            if not child:                         # nobody records: the cheap probe keeps the knob mute visible
                child, kind = subprocess.Popen(prb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=die_with_parent), "probe"

    end = time.monotonic() + float(o["seconds"]) if o.get("seconds") else None
    fd = ev.stdout.fileno()
    try:
        check()
        due = time.monotonic() + GUARD_RECHECK_S
        dirty = False
        while end is None or time.monotonic() < end:
            # asleep until the sound server reports a source or stream change. Raw reads, not readline: a buffered line is
            # invisible to select. Client events (every pactl call anywhere is one) never count and never postpone the
            # slow recheck, which runs on its own clock.
            r, _, _ = select.select([fd], [], [], max(0.0, due - time.monotonic()))
            if r:
                data = os.read(fd, 65536)
                if not data:
                    break
                dirty = dirty or b"source" in data
                if dirty:
                    time.sleep(0.15)  # a burst of events (stream start) = one check
                    while select.select([fd], [], [], 0)[0]:
                        more = os.read(fd, 65536)
                        if not more:
                            break
                        dirty = True
            if dirty or time.monotonic() >= due:
                check()
                dirty = False
                due = time.monotonic() + GUARD_RECHECK_S
    finally:
        stop()
        ev.kill()


def auto_active():
    rc, txt = run(["systemctl", "--user", "is-active", AUTO_UNIT])
    return txt.strip() == "active"


def auto_cmd(o, arg):
    if arg == "status":
        return out({"ok": True, "active": auto_active(), "unit": AUTO_UNIT})
    # Auto is a real user unit linked into default.target, so it keeps regulating after a logout or reboot and
    # comes back on its own if it dies (Restart=always); Manual stops it and removes the login link
    unit = os.path.join(os.path.dirname(UNIT), AUTO_UNIT + ".service")
    wants = os.path.join(os.path.dirname(UNIT), "default.target.wants", AUTO_UNIT + ".service")
    if arg == "on":
        ceil = str(clamp(int(o.get("ceiling") or 24), 0, ALSA_MAX))
        text = (MARK + "\n[Unit]\nDescription=Yeti Nano auto gain\nAfter=pipewire.service wireplumber.service rigset-voice.service\n\n"
                "[Service]\nExecStart=/usr/bin/python3 -I " + core.ENTRY + " autogain --ceiling " + ceil + "\n"
                "Restart=always\nRestartSec=5\n\n[Install]\nWantedBy=default.target\n")
        if core.DRY:
            run(["write", unit], write=True)
            return out({"ok": True, "active": False, "unit": AUTO_UNIT, "dry_log": DRYLOG})
        try:
            old = open(unit, encoding="utf-8").read()
        except OSError:
            old = ""
        if old != text:
            os.makedirs(os.path.dirname(wants), exist_ok=True)
            with open(unit, "w", encoding="utf-8") as f:
                f.write(text)
            run(["systemctl", "--user", "daemon-reload"], write=True)
        if not os.path.islink(wants):
            os.symlink(unit, wants)
        if auto_active():
            # a run started the old way (transient systemd-run) or with another ceiling: hand over to the unit file
            rc, frag = run(["systemctl", "--user", "show", "-P", "FragmentPath", AUTO_UNIT])
            if frag.strip() != unit or old != text:
                run(["systemctl", "--user", "stop", AUTO_UNIT], write=True)
                # a transient unit of the same name hid the file at the first reload: load it now that it is gone
                run(["systemctl", "--user", "daemon-reload"], write=True)
        rc, txt = run(["systemctl", "--user", "start", AUTO_UNIT], write=True)
        if rc != 0:
            return out({"ok": False, "error": txt.strip()[:200]})
        return out({"ok": True, "active": auto_active(), "unit": AUTO_UNIT, "persistent": True})
    if arg == "off":
        if not core.DRY and os.path.islink(wants):
            os.unlink(wants)
        rc, txt = run(["systemctl", "--user", "stop", AUTO_UNIT], write=True)
        return out({"ok": True, "active": False, "unit": AUTO_UNIT, "dry_log": DRYLOG})
    out({"ok": False, "error": "auto on|off|status"})


def pwvol_cmd(o, arg):
    """PipeWire volume of the raw source in percent (the software gain: above 100 it can clip)."""
    hw = RealHw(o.get("source") or raw_source())
    hw.refresh()
    if hw.nid is None:
        return out({"ok": False, "error": "raw Yeti source not found in PipeWire"})
    try:
        v = clamp(int(arg), 0, 150) / 100.0
    except ValueError:
        return out({"ok": False, "error": "percent expected"})
    if not hw.set_pw(v):
        return out({"ok": False, "error": "wpctl set-volume failed"})
    if not core.DRY:
        hw.refresh()
    out({"ok": True, "pw": hw.pw, "set": v, "dry_log": DRYLOG})


def test_cmd(o):
    """Record 5 s of the raw source, say how it sounded, play it back. One json line per stage."""
    src = o.get("source") or raw_source()
    sdir = o.get("state-dir") or STATE_DIR
    wav = os.path.join(sdir, "yeti-test.wav")
    rec = ["pw-record", "-P", "{ node.dont-move = true node.dont-fallback = true application.name = " + ANALYSER_NAME + " }", "--target", src, "--rate", str(RATE), "--channels", "1", "--format", "s16", wav]
    play = ["pw-play", wav]
    if core.DRY:
        return out({"ok": True, "stage": "dry", "would_run": [rec, play], "seconds": 5})
    os.makedirs(sdir, exist_ok=True)
    if o.get("fake"):
        hw = FakeHw(int(o.get("fake-alsa") or 20))
        samples = array.array("h")
        for w in fake_source(o["fake"], hw, 5):
            samples.extend(w)
    else:
        out({"ok": True, "stage": "recording", "seconds": 5})
        p = subprocess.Popen(rec, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
        p.send_signal(signal.SIGINT)
        try:
            p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            p.kill()
        try:
            with wave.open(wav, "rb") as w:
                samples = array.array("h")
                samples.frombytes(w.readframes(w.getnframes()))
        except (OSError, wave.Error, EOFError) as x:
            return out({"ok": False, "stage": "failed", "error": "recording failed: %s" % x})
    an = Analyzer()
    for i in range(0, len(samples) - WIN + 1, WIN):
        an.feed(samples[i:i + WIN])
    res = {"ok": True, "peak_db": r1(an.peak_all), "speech_peak_db": r1(an.speech_peak()), "clips": an.clip_total,
           "clip_samples": an.clip_samples, "noise_floor_db": r1(an.noise_floor()), "verdict": an.verdict(), "seconds": round(an.t, 1)}
    if o.get("fake") or o.get("no-play"):
        out(dict(res, stage="done"))
        return
    out(dict(res, stage="playing"))
    subprocess.run(play, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    out(dict(res, stage="done"))
