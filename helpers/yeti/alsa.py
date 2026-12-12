"""ALSA reads and writes for the Yeti Nano (gain, mute, headphone volume) and the listen command."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core


def sget(ctl):
    rc, txt = run(["amixer", "-c", CARD, "sget", ctl])
    if rc != 0:
        return None
    lim = re.search(r"Limits: \w+ (\d+) - (\d+)", txt)
    val = re.search(r"(?:Capture|Playback) (\d+) \[(\d+)%\](?: \[(-?[\d.]+)dB\])? \[(on|off)\]", txt)
    if not lim or not val:
        return None
    return {"min": int(lim.group(1)), "max": int(lim.group(2)), "val": int(val.group(1)),
            "db": float(val.group(3)) if val.group(3) is not None else None, "on": val.group(4) == "on"}


def fmt(x):
    return ("%g" % x)


def describe(label, c):
    f = c.get("Freq")
    g = c.get("Gain")
    if label == "bq_highpass":
        return "High-pass %s Hz" % fmt(f)
    if label == "bq_lowpass":
        return "Low-pass %s Hz" % fmt(f)
    if label == "bq_peaking":
        return "Presence %+g dB at %s Hz" % (g, fmt(f))
    if label == "bq_lowshelf":
        return "Low shelf %+g dB below %s Hz" % (g, fmt(f))
    if label == "bq_highshelf":
        return "High shelf %+g dB above %s Hz" % (g, fmt(f))
    return label


def chip(label, c):
    """Short name for the chain chips."""
    f = c.get("Freq")
    g = c.get("Gain")
    if label == "bq_highpass":
        return "High-pass %s Hz" % fmt(f)
    if label == "bq_lowpass":
        return "Low-pass %s kHz" % fmt(f / 1000.0) if f >= 1000 else "Low-pass %s Hz" % fmt(f)
    if label == "bq_peaking":
        return "Presence %+g dB" % g
    if label == "bq_lowshelf":
        return "Low shelf %+g dB" % g
    if label == "bq_highshelf":
        return "High shelf %+g dB" % g
    return label


def short(label, c):
    f = c.get("Freq")
    g = c.get("Gain")
    if label == "bq_highpass":
        return "HP %s Hz" % fmt(f)
    if label == "bq_lowpass":
        return "LP %s kHz" % fmt(f / 1000.0) if f >= 1000 else "LP %s Hz" % fmt(f)
    if label == "bq_peaking":
        return "presence %+g dB" % g
    if label == "bq_lowshelf":
        return "warm %+g dB" % g
    if label == "bq_highshelf":
        return "air %+g dB" % g
    return label


def profiles():
    """Voice profiles from yeti-profiles.conf: one filter-chain module each."""
    try:
        txt = open(CONF, encoding="utf-8").read()
    except OSError:
        return []
    res = []
    for blk in txt.split("libpipewire-module-filter-chain")[1:]:
        node = re.search(r'playback\.props\s*=\s*\{[^}]*node\.name\s*=\s*"([^"]+)"', blk)
        desc = re.search(r'node\.description\s*=\s*"([^"]+)"', blk)
        if not node:
            continue
        p = {"node": node.group(1), "desc": desc.group(1) if desc else node.group(1), "vad": None, "filters": [], "chain": [], "tags": [], "parts": []}
        for n in re.finditer(r"\{\s*type\s*=\s*(\w+)\s+name\s*=\s*\w+\s+(?:plugin\s*=\s*\"[^\"]*\"\s+)?label\s*=\s*(\w+)\s+control\s*=\s*\{([^}]*)\}", blk):
            ctl = {}
            for k, v in re.findall(r'"([^"]+)"\s*=\s*(-?[\d.]+)', n.group(3)):
                ctl[k] = float(v)
            if n.group(2) == "noise_suppressor_mono":
                p["vad"] = ctl.get("VAD Threshold (%)")
                p["filters"].append("RNNoise, VAD threshold %s %%, grace %s ms" % (fmt(p["vad"]), fmt(ctl.get("VAD Grace Period (ms)", 0))))
                p["parts"].append({"id": "rnnoise", "vad": p["vad"], "grace": ctl.get("VAD Grace Period (ms)", 0)})
                p["chain"].append("RNNoise")
                p["tags"].append("RNNoise %s %%" % fmt(p["vad"]))
            else:
                p["parts"].append({"id": n.group(2), "freq": ctl.get("Freq"), "gain": ctl.get("Gain")})
                p["filters"].append(describe(n.group(2), ctl))
                p["chain"].append(chip(n.group(2), ctl))
                p["tags"].append(short(n.group(2), ctl))
        res.append(p)
    return res


def unit_state():
    exists = os.path.isfile(UNIT)
    rc, txt = run(["systemctl", "--user", "is-enabled", LOGIN_UNIT])
    # while the sources run from the panel (a transient systemd-run unit) systemctl answers "transient";
    # the login link is what counts
    enabled = exists and (txt.strip() == "enabled" or os.path.islink(WANTS))
    rc2, act = run(["systemctl", "--user", "is-active", LOGIN_UNIT])
    return {"file": exists, "ours": exists and MARK in open(UNIT, encoding="utf-8").read(),
            "enabled": enabled, "active": act.strip() == "active", "path": UNIT}


def usb():
    base = "/sys/bus/usb/devices"
    try:
        for d in os.listdir(base):
            p = os.path.join(base, d)
            try:
                if open(p + "/idVendor").read().strip() == "046d" and open(p + "/idProduct").read().strip() == "0ab1":
                    return {"id": "046d:0ab1", "bcd": open(p + "/bcdDevice").read().strip()}
            except OSError:
                pass
    except OSError:
        pass
    return None


def yeti_sink():
    rc, txt = run(["pactl", "list", "short", "sinks"])
    for l in txt.splitlines():
        f = l.split("\t")
        if len(f) > 1 and f[1].startswith("alsa_output.") and "Yeti" in f[1]:
            return f[1]
    return None


def hp_state():
    """Where the PC sound goes: the Yeti headphone jack (the Yeti is the default output) or elsewhere.
    The Yeti has no jack sense, so whether headphones are plugged in cannot be read."""
    ys = yeti_sink()
    rc, d = run(["pactl", "get-default-sink"])
    return {"sink": ys, "default": bool(ys) and d.strip() == ys}


def hpout_cmd(arg):
    ys = yeti_sink()
    if not ys:
        return out({"ok": False, "error": "Yeti output not found"})
    rc, d = run(["pactl", "get-default-sink"])
    d = d.strip()
    if arg == "on":
        if d != ys:
            core.common.prev_sink_write("yeti", d)
            run(["pactl", "set-default-sink", ys], write=True)
    elif arg == "off":
        rc, txt = run(["pactl", "list", "short", "sinks"])
        sinks = [l.split("\t")[1] for l in txt.splitlines() if "\t" in l]
        prev = core.common.prev_sink_read("yeti", sinks)
        if not prev or prev == ys:
            prev = next((s for s in sinks if s != ys and not s.startswith("rigset")), "")
        if prev:
            run(["pactl", "set-default-sink", prev], write=True)
    return out(dict(hp_state(), ok=True))


def amix(ctl, arg):
    rc, txt = run(["amixer", "-c", CARD, "sset", ctl, arg], write=True)
    return rc, txt


def migrate_old():
    """Retire the old yeti-profiles.service safely: read state, stop+disable, snapshot copy, remove, daemon-reload.
    Also points yeti-autogain.service After= at rigset-voice.service. Never starts a unit, never touches
    the default sink/source. Safe to call again: nothing to do once the old unit is gone."""
    r = {"old_file": os.path.lexists(OLD_UNIT), "old_link": os.path.lexists(OLD_WANTS), "steps": []}
    ag = os.path.join(os.path.dirname(UNIT), AUTO_UNIT + ".service")
    try:
        agtxt = open(ag, encoding="utf-8").read()
    except OSError:
        agtxt = ""
    fix_ag = "yeti-profiles.service" in agtxt
    if not (r["old_file"] or r["old_link"] or fix_ag):
        return r
    # 1. read state first (read-only calls run even in dry-run)
    r["was_active"] = run(["systemctl", "--user", "is-active", "yeti-profiles.service"])[1].strip()
    r["was_enabled"] = run(["systemctl", "--user", "is-enabled", "yeti-profiles.service"])[1].strip()
    # 2. stop + disable (a stop never starts anything: the new chain is not started here)
    if r["old_file"] or r["old_link"]:
        run(["systemctl", "--user", "stop", "yeti-profiles.service"], write=True)
        run(["systemctl", "--user", "disable", "yeti-profiles.service"], write=True)
        r["steps"].append("stop+disable yeti-profiles.service")
    # 3. snapshot copy, then remove the file and any leftover login link
    if r["old_file"]:
        snap = os.path.join(SNAP_DIR, "yeti-profiles.service." + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        if core.DRY:
            DRYLOG.append("copy " + OLD_UNIT + " -> " + snap)
        else:
            os.makedirs(SNAP_DIR, exist_ok=True)
            shutil.copy2(OLD_UNIT, snap)
            if not os.path.isfile(snap):
                r["error"] = "snapshot failed, old unit kept"
                return r
        r["snapshot"] = snap
        if core.DRY:
            DRYLOG.append("remove " + OLD_UNIT)
        else:
            os.remove(OLD_UNIT)
        r["steps"].append("snapshot+remove " + OLD_UNIT)
    if os.path.lexists(OLD_WANTS):
        if core.DRY:
            DRYLOG.append("remove " + OLD_WANTS)
        else:
            os.remove(OLD_WANTS)
    # 4. autogain After= -> new unit
    if fix_ag:
        new = agtxt.replace("yeti-profiles.service", LOGIN_UNIT)
        if core.DRY:
            DRYLOG.append("rewrite " + ag + ": After= yeti-profiles.service -> " + LOGIN_UNIT)
        else:
            with open(ag, "w", encoding="utf-8") as f:
                f.write(new)
        r["steps"].append("autogain After= -> " + LOGIN_UNIT)
    run(["systemctl", "--user", "daemon-reload"], write=True)
    r["steps"].append("daemon-reload")
    return r


def autostart(on):
    mig = migrate_old()
    if on:
        if core.DRY:
            DRYLOG.append("write " + UNIT)
        else:
            if os.path.exists(UNIT) and MARK not in open(UNIT, encoding="utf-8").read():
                return {"ok": False, "error": "unit file exists and is not managed by this plugin"}
            os.makedirs(os.path.dirname(UNIT), exist_ok=True)
            open(UNIT, "w", encoding="utf-8").write(UNIT_TEXT)
        rc, txt = run(["systemctl", "--user", "enable", LOGIN_UNIT], write=True)
        if rc != 0 and "transient" in txt and not core.DRY:
            # the sources are running now from a transient unit, which blocks "enable": write the login link
            # by hand (the same link enable makes); the transient unit is gone at the next login
            try:
                os.makedirs(os.path.dirname(WANTS), exist_ok=True)
                if not os.path.islink(WANTS):
                    os.symlink(UNIT, WANTS)
                rc = 0
            except OSError as e:
                txt = str(e)
        if rc != 0:
            return {"ok": False, "error": txt.strip()[:200]}
    else:
        rc, txt = run(["systemctl", "--user", "disable", LOGIN_UNIT], write=True)
        if not core.DRY and os.path.islink(WANTS) and os.path.realpath(WANTS) == os.path.realpath(UNIT):
            os.remove(WANTS)
        if core.DRY:
            DRYLOG.append("remove " + UNIT + " (only if managed by this plugin)")
        elif os.path.isfile(UNIT) and MARK in open(UNIT, encoding="utf-8").read():
            os.remove(UNIT)
    r = state()
    r["migrate"] = mig
    if core.DRY:
        r["would_write"] = UNIT_TEXT if on else None
        r["dry_log"] = DRYLOG
    return r


# ---- polar pattern (rear PATTERN button), read over HID++ 2.0 on the Yeti's vendor HID interface.
# Feature 0x8330 (undocumented, Yeti family): fn 1 returns the pattern, 2 = cardioid, 4 = omni; the mic
# also sends an unsolicited report (fn 0) on every button press; fn 2 <value> sets it (lights follow).
PATTERN_FEATURE = 0x8330
PATTERN_NAMES = {2: "cardioid", 4: "omni"}


def yeti_hidraw():
    for dev in sorted(os.listdir("/sys/class/hidraw")) if os.path.isdir("/sys/class/hidraw") else []:
        try:
            with open("/sys/class/hidraw/%s/device/uevent" % dev) as fh:
                ue = fh.read().upper()
        except OSError:
            continue
        if "0000046D:00000AB1" in ue:
            return "/dev/" + dev
    return None


class Blocked(OSError):
    """A write that is not the pattern request on 0x8330. Never reaches the fd."""
    code = "blocked"


def allowed_write(root_idx, idx, fn, params):
    # Only: IRoot lookup of 0x8330 (idx 0 fn 0), pattern get (fn 1), pattern set (fn 2, cardioid/omni).
    if idx == 0 and fn == 0:
        return params == bytes([PATTERN_FEATURE >> 8, PATTERN_FEATURE & 0xFF])
    if root_idx is None or idx != root_idx:
        return False
    if fn == 1:
        return params == b""
    return fn == 2 and len(params) == 1 and params[0] in PATTERN_NAMES


class PatternReader:
    def __init__(self):
        self.fd = None
        self.idx = None

    def open(self):
        path = yeti_hidraw()
        if not path:
            raise OSError("Yeti HID interface not found")
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        r = self.call(0, 0, bytes([PATTERN_FEATURE >> 8, PATTERN_FEATURE & 0xFF]))
        if not r or r[4] == 0:
            raise OSError("feature 0x8330 not found")
        self.idx = r[4]

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
        self.fd = None

    def call(self, idx, fn, params=b""):
        if not allowed_write(self.idx, idx, fn, bytes(params)):
            raise Blocked("blocked: only the pattern on 0x8330 may be sent")
        pkt = bytes([0x11, 0xFF, idx, (fn << 4) | 0x0A]) + params
        os.write(self.fd, pkt + bytes(20 - len(pkt)))
        t = time.time()
        while time.time() - t < 1.0:
            r, _, _ = select.select([self.fd], [], [], 0.3)
            if not r:
                continue
            d = os.read(self.fd, 64)
            if d[0] in (0x10, 0x11) and d[2] in (idx, 0xFF) and (d[3] & 0x0F) == 0x0A:
                return None if d[2] == 0xFF else d
        return None

    def get(self):
        d = self.call(self.idx, 1)
        return PATTERN_NAMES.get(d[4]) if d else None

    def event(self, d):
        # unsolicited report from a button press: 10/11 ff <idx> 00 <value>
        if len(d) > 4 and d[0] in (0x10, 0x11) and d[2] == self.idx and (d[3] & 0x0F) == 0:
            return PATTERN_NAMES.get(d[4])
        return None


def pattern_cmd(arg):
    pr = PatternReader()
    if arg in ("cardioid", "omni"):
        want = {v: k for k, v in PATTERN_NAMES.items()}[arg]
        try:
            pr.open()
            if core.DRY:
                return out({"ok": True, "dry_run": True, "pattern": pr.get(), "would_set": arg})
            pr.call(pr.idx, 2, bytes([want]))
            got = pr.get()
            return out({"ok": got == arg, "pattern": got, "error": None if got == arg else "the mic did not take it"})
        except OSError as e:
            return out({"ok": False, "error": str(e), "code": getattr(e, "code", None)})
        finally:
            pr.close()
    if arg != "watch":
        try:
            pr.open()
            return out({"ok": True, "pattern": pr.get()})
        except OSError as e:
            return out({"ok": False, "error": str(e)})
        finally:
            pr.close()
    last = "?"
    while True:
        try:
            pr.open()
            cur = pr.get()
            next_poll = time.time() + 15
            while True:
                if cur != last:
                    print(json.dumps({"ok": True, "pattern": cur}), flush=True)
                    last = cur
                r, _, _ = select.select([pr.fd], [], [], 1.0)
                if r:
                    v = pr.event(os.read(pr.fd, 64))
                    if v:
                        cur = v
                if time.time() >= next_poll:
                    cur = pr.get() or cur
                    next_poll = time.time() + 15
        except OSError as e:
            if last is not None:
                print(json.dumps({"ok": False, "pattern": None, "error": str(e)}), flush=True)
                last = None
            pr.close()
            time.sleep(3)


# ---- live self-listen: a PipeWire loopback from the mic to the default output, so you hear yourself in
# the headphones as the apps get you. raw = the Yeti source itself; voice = the default input the apps use
# (a Rigset voice source), else rigset_voice. Runs until killed; the panel stops it when it closes.
def listen_cmd(arg):
    srcs = [l.split("\t")[1] for l in sh(["pactl", "list", "short", "sources"]).splitlines() if "\t" in l]
    raw = next((s for s in srcs if s.startswith("alsa_input.") and "Yeti" in s), None)
    if arg == "raw":
        src = raw
    else:
        dflt = sh(["pactl", "get-default-source"]).strip()
        # Legacy PipeWire node names (Spanish: voz = voice, juego = game): installed profiles still use them, so they stay.
        src = dflt if dflt in ("rigset_voice", "yeti_voz", "yeti_juego", "yeti_stream") else ("rigset_voice" if "rigset_voice" in srcs else None)
    sink = sh(["pactl", "get-default-sink"]).strip()
    if not src or not sink:
        return out({"ok": False, "error": "no source to listen to" if not src else "no output"})
    print(json.dumps({"ok": True, "listen": arg, "source": src, "sink": sink}), flush=True)
    os.execvp("pw-loopback", ["pw-loopback", "-n", "rigset_listen", "-l", "15", "-C", src, "-P", sink,
                              "-i", "{ node.dont-reconnect = true node.dont-move = true node.dont-fallback = true media.role = Production }",
                              "-o", "{ node.dont-reconnect = true media.role = Production }"])


def state():
    from yeti.autogain import auto_active  # late: autogain and knob import this module
    from yeti.knob import knob_state
    mic, pcm = sget("Mic"), sget("PCM")
    return {"ok": mic is not None, "card": CARD, "mic": mic, "pcm": pcm, "hpout": hp_state(), "profiles": profiles(),
            "unit": unit_state(), "auto": {"active": auto_active()}, "knob": knob_state(), "usb": usb(), "dry": core.DRY, "dry_log": DRYLOG,
            "error": None if mic is not None else "ALSA card '%s' not found" % CARD}
