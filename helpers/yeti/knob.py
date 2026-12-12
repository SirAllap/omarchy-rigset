"""Front-knob daemon and on-screen display for the Yeti Nano."""
from yeti.core import *  # noqa: F401,F403  (stdlib names, constants, out, run, clamp)
from yeti import core
from yeti.alsa import amix, sget, state
from yeti.autogain import ALSA_MAX, atomic_json, auto_active


# ---------------------------------------------------------------------------------------------
# Knob mode: the Yeti's front knob sends KEY_VOLUMEUP / KEY_VOLUMEDOWN on its own evdev device.
# mode "volume" (default): the keys reach the desktop as usual. mode "gain": the unit yeti-knob grabs
# the device (EVIOCGRAB) so the desktop no longer sees the keys, and the knob moves the ALSA Mic gain.
# ---------------------------------------------------------------------------------------------
KNOB_UNIT = "yeti-knob"
KNOB_DEV = core.common.devices()["yeti"]["knob_name"]
KEY_VOLUMEDOWN, KEY_VOLUMEUP = 114, 115
EV_KEY = 1
EVIOCGRAB = 0x40044590
EV_FMT = "llHHi"                            # struct input_event on 64-bit Linux
EV_SIZE = struct.calcsize(EV_FMT)
_osd_id = [None]


def knob_find(name, text=None):
    """/dev/input/eventN of the device called NAME, read from /proc/bus/input/devices (never hardcoded)."""
    if text is None:
        try:
            text = open("/proc/bus/input/devices", encoding="utf-8", errors="replace").read()
        except OSError:
            return None
    for blk in text.split("\n\n"):
        m = re.search(r'^N: Name="([^"]*)"', blk, re.M)
        if m and m.group(1) == name:
            h = re.search(r"^H: Handlers=.*?\b(event\d+)\b", blk, re.M)
            if h:
                return "/dev/input/" + h.group(1)
    return None


def knob_step(code, gain, ceiling=ALSA_MAX):
    """New gain for one key press, or None when the key is not a knob key. 1 dB per step, 0..33, raises stop at the ceiling."""
    ceiling = clamp(int(ceiling), 0, ALSA_MAX)
    if code == KEY_VOLUMEUP:
        return gain if gain >= ceiling else min(gain + 1, ceiling)
    if code == KEY_VOLUMEDOWN:
        return clamp(gain - 1, 0, ALSA_MAX)
    return None


def knob_ceiling(sdir):
    """Autogain ceiling file (plain integer), if one exists; else the hardware maximum."""
    try:
        return clamp(int(open(os.path.join(sdir, "yeti-ceiling"), encoding="utf-8").read().strip()), 0, ALSA_MAX)
    except (OSError, ValueError):
        return ALSA_MAX


def prefs_path(sdir):
    return os.path.join(sdir, "yeti.json")


def prefs_read(sdir):
    try:
        return json.load(open(prefs_path(sdir), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def knob_saved(sdir=None):
    return "gain" if prefs_read(sdir or STATE_DIR).get("knob") == "gain" else "volume"


def knob_save(sdir, mode):
    if core.DRY:
        DRYLOG.append("write %s knob=%s" % (prefs_path(sdir), mode))
        return
    p = prefs_read(sdir)
    p["knob"] = mode
    os.makedirs(sdir, exist_ok=True)
    atomic_json(prefs_path(sdir), p)


def knob_active():
    rc, txt = run(["systemctl", "--user", "is-active", KNOB_UNIT])
    return txt.strip() == "active"


def knob_state():
    return {"mode": knob_saved(), "active": knob_active(), "file": os.path.join(STATE_DIR, "yeti-knob.json")}


def knob_publish(sdir, mode, gain):
    os.makedirs(sdir, exist_ok=True)
    atomic_json(os.path.join(sdir, "yeti-knob.json"), {"mode": mode, "gain": gain, "t": round(time.time(), 3)})


def knob_osd(text, frac, on=True):
    """On-screen bar: swayosd-client when installed, else one replaceable notification."""
    if not on:
        return
    frac = max(0.0, min(1.0, frac))
    try:
        if shutil.which("swayosd-client"):
            subprocess.run(["swayosd-client", "--custom-progress", "%.3f" % frac, "--custom-icon", "audio-input-microphone-symbolic",
                            "--custom-progress-text", text], capture_output=True, timeout=2)
            return
        cmd = ["notify-send", "-a", "Yeti Nano", "-i", "audio-input-microphone-symbolic", "-t", "1500", "-p",
               "-h", "int:value:%d" % round(frac * 100), "-h", "string:x-canonical-private-synchronous:yeti-knob"]
        if _osd_id[0]:
            cmd += ["-r", _osd_id[0]]
        r = subprocess.run(cmd + [text], capture_output=True, text=True, timeout=2)
        if r.returncode == 0 and r.stdout.strip().isdigit():
            _osd_id[0] = r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass


def knob_release(fd):
    if fd is None:
        return
    try:
        fcntl.ioctl(fd, EVIOCGRAB, 0)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def knob_run(o):
    """Daemon: grab the knob device, turn VOLUMEUP/DOWN into gain steps. Reconnects on replug, SIGTERM releases the grab."""
    sdir = o.get("state-dir") or STATE_DIR
    name = o.get("name") if isinstance(o.get("name"), str) else KNOB_DEV
    fake = int(o["fake-alsa"]) if o.get("fake-alsa") not in (None, True) else None
    osd = not o.get("no-osd")
    stop = [False]

    def term(sig, frm):
        stop[0] = True
    signal.signal(signal.SIGTERM, term)
    signal.signal(signal.SIGINT, term)

    def cur_gain():
        if fake is not None:
            return fake_box[0]
        m = sget("Mic")
        return m["val"] if m else None

    fake_box = [fake]
    fd, said = None, False
    g0 = cur_gain()
    if g0 is not None:
        knob_publish(sdir, "gain", g0)
    try:
        while not stop[0]:
            if fd is None:
                path = knob_find(name)
                if path:
                    try:
                        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                        fcntl.ioctl(fd, EVIOCGRAB, 1)
                        out({"ok": True, "event": "grabbed", "dev": path, "name": name})
                        said = False
                    except OSError as x:
                        knob_release(fd)
                        fd = None
                        if not said:
                            out({"ok": False, "event": "grab failed", "dev": path, "error": str(x)})
                            said = True
                if fd is None:
                    time.sleep(0.5)
                    continue
            r, _, _ = select.select([fd], [], [], 0.5)
            if not r:
                continue
            try:
                data = os.read(fd, EV_SIZE * 64)
            except BlockingIOError:
                continue
            except OSError:
                data = b""
            if not data:                                  # device gone (USB replug): release and look again
                knob_release(fd)
                fd = None
                out({"ok": True, "event": "lost", "name": name})
                continue
            codes = []
            for i in range(0, len(data) - EV_SIZE + 1, EV_SIZE):
                _, _, et, code, val = struct.unpack(EV_FMT, data[i:i + EV_SIZE])
                if et == EV_KEY and val in (1, 2) and code in (KEY_VOLUMEUP, KEY_VOLUMEDOWN):
                    codes.append(code)
            if not codes:
                continue
            g = cur_gain()
            if g is None:
                continue
            ceil = knob_ceiling(sdir)
            ng = g
            for c in codes:
                ng = knob_step(c, ng, ceil)
            manual = False
            if auto_active():
                run(["systemctl", "--user", "stop", AUTO_UNIT], write=True)
                manual = True
            if ng != g:
                if fake is not None:
                    fake_box[0] = ng
                else:
                    amix("Mic", "%d" % ng)
            knob_publish(sdir, "gain", ng)
            out({"ok": True, "event": "step", "from": g, "gain": ng, "manual": manual})
            knob_osd(("Manual · " if manual else "") + "Mic gain %d dB" % ng, ng / float(ALSA_MAX), osd)
    finally:
        knob_release(fd)
        try:
            out({"ok": True, "event": "released"})
        except BrokenPipeError:
            pass


def knob_cmd(o, arg):
    sdir = o.get("state-dir") or STATE_DIR
    if arg == "run":
        return knob_run(o)
    if arg == "status":
        return out(dict(ok=True, unit=KNOB_UNIT, **knob_state()))
    if arg in ("gain", "restore"):
        if arg == "restore" and knob_saved(sdir) != "gain":
            return out({"ok": True, "mode": "volume", "active": False, "note": "saved mode is volume"})
        if not core.DRY and knob_active():
            if arg == "gain":
                knob_save(sdir, "gain")
            return out({"ok": True, "mode": "gain", "active": True, "note": "already running"})
        cmd = ["systemd-run", "--user", "--unit=" + KNOB_UNIT, "--collect", "--description=Yeti Nano knob = mic gain",
               "/usr/bin/python3", "-I", core.ENTRY, "knob", "run"]
        rc, txt = run(cmd, write=True)
        if rc != 0:
            return out({"ok": False, "error": txt.strip()[:200]})
        if arg == "gain":
            knob_save(sdir, "gain")
        return out(state() if arg == "gain" else {"ok": True, "mode": "gain", "active": not core.DRY, "dry_log": DRYLOG})
    if arg == "volume":
        run(["systemctl", "--user", "stop", KNOB_UNIT], write=True)
        knob_save(sdir, "volume")
        if not core.DRY:
            m = sget("Mic")
            knob_publish(sdir, "volume", m["val"] if m else -1)
        return out(state())
    out({"ok": False, "error": "knob gain|volume|status|restore|run"})
