"""Shared by every Rigset helper (rigset-ctl, yeti-ctl, audio-ctl, xm4-ctl, q3-ctl, logi-ctl, rigset-appwatch).

Each helper loads it by path next to itself (python3 -I does not search the script folder):
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__))); import common

It holds only plumbing: the state dir, one JSON line out, stable error codes, a subprocess run.
Device rules (what may be sent, read-back, restore) stay in each helper.
"""
import json
import os
import re
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
PLUGIN_ID = "io.github.sirallap.rigset"
OLD_ID = "serallap.rigset"      # the id before the rename; its state and cache are moved once (migrate_dirs)
_STATE_ROOT = os.environ.get("XDG_STATE_HOME") or os.path.join(HOME, ".local/state")
_CACHE_ROOT = os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache")
STATE_DIR = os.path.join(_STATE_ROOT, PLUGIN_ID)
CACHE_DIR = os.path.join(_CACHE_ROOT, PLUGIN_ID)


def migrate_dirs():
    """First run under the new id: if the old state/cache dir exists and the new one does not, rename it (atomic) and keep one log line.
    A symlink old -> new stays in the state root, so a systemd unit written earlier (ExecStart ... <old state>/yeti-voice.conf) still finds its file."""
    for root, new, keep_link in ((_STATE_ROOT, STATE_DIR, True), (_CACHE_ROOT, CACHE_DIR, False)):
        old = os.path.join(root, OLD_ID)
        try:
            if os.path.isdir(old) and not os.path.islink(old) and not os.path.lexists(new):
                os.rename(old, new)
                if keep_link:
                    try:
                        os.symlink(new, old)
                    except OSError:
                        pass
                    with open(os.path.join(new, "migrate.log"), "a") as f:
                        f.write("%s moved %s -> %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), old, new))
        except OSError:
            pass      # a race with another helper that moved it first, or a read-only home: the helper then runs on the new (empty) dir


migrate_dirs()

# Stable error codes. The UI translates the code; the English text of a helper is only a detail.
# Order matters: the first pattern that matches wins.
_CODES = [
    ("codec_busy", r"is in use by"),
    ("busy", r"another .* is running|already running|in use|busy"),
    ("no_permission", r"permission|not permitted|EACCES|udev|Operation not permitted"),
    ("blocked", r"blocked|not allowed|refus"),
    ("crc_invalid", r"CRC"),
    ("readback_mismatch", r"read-back|read back|did not take|did not accept|differs"),
    ("timeout", r"timed? ?out|no answer"),
    ("no_backup", r"no backup|no test recording|record a check first|no check yet"),
    ("no_device", r"not found|no .*device|no Sony|not connected|not reachable|could not open|no (?:Q3|keyboard|mouse|source|output|class|icon)|cannot find|no such"),
    ("not_running", r"is not running|did not start|did not restart|did not appear|could not start|could not stop"),
    ("unsupported", r"unsupported|not supported|unknown (?:action|command)"),
    ("bad_args", r"usage|expected|bad |must be|not a number|not JSON|invalid|unknown|missing|rules must|default must|presets:"),
    ("io", r"^io:|OSError|cannot read|failed"),
]
_CODES = [(c, re.compile(p, re.I)) for c, p in _CODES]


def classify(msg):
    """Stable code for an error message (the English text only picks the code)."""
    s = str(msg or "")
    for code, rx in _CODES:
        if rx.search(s):
            return code
    return "failed"


def tag(obj):
    """Add "code" to a failed answer that has an error text and no code yet."""
    if isinstance(obj, dict) and obj.get("ok") is False and obj.get("error") and not obj.get("code"):
        obj["code"] = classify(obj["error"])
    return obj


def fail(msg, **extra):
    """A failed answer with its stable code."""
    return tag(dict({"ok": False, "error": str(msg)}, **extra))


def out(obj, compact=False, code=None):
    """One JSON line on stdout. With code=N it exits with N (the q3-ctl / xm4-ctl habit)."""
    tag(obj)
    if compact:
        print(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), flush=True)
    else:
        print(json.dumps(obj, ensure_ascii=False), flush=True)
    if code is not None:
        sys.exit(code)


def write_atomic(path, text):
    """Write a file another process may read at the same time: temp file in the same directory, then os.replace (a reader sees the old or the new file, never half)."""
    tmp = "%s.tmp%d" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def ensure_state_dir():
    os.makedirs(STATE_DIR, exist_ok=True)
    return STATE_DIR


DEVICES_FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "devices.json")
_devices = None


def devices():
    """The one table of device ids (helpers/devices.json). QML reads the same file."""
    global _devices
    if _devices is None:
        with open(DEVICES_FILE) as f:
            _devices = json.load(f)
    return _devices


def hexid(s):
    """"046D" -> 0x046D."""
    return int(s, 16)


_bt_ids = {}


def bluez_ids(mac):
    """(vid, pid) BlueZ knows for a paired device (bluetoothctl Modalias), or None. The kernel gives a hid-generic BLE
    node HID_ID 0005:0:0, so the product id only lives in BlueZ. Cached per process."""
    mac = str(mac or "").strip().upper()
    if not mac:
        return None
    if mac not in _bt_ids:
        ids = None
        try:
            out = subprocess.run(["bluetoothctl", "info", mac], capture_output=True, text=True, timeout=3).stdout
            m = re.search(r"Modalias:\s*\w+:v([0-9A-Fa-f]{4})p([0-9A-Fa-f]{4})", out)
            if m:
                ids = (int(m.group(1), 16), int(m.group(2), 16))
        except (OSError, subprocess.SubprocessError):
            pass
        _bt_ids[mac] = ids
    return _bt_ids[mac]


def ble_zero_match(spec, kv, ids=bluez_ids):
    """A BLE node with HID_ID 0005:0:0 (hid-generic): is it this device? By Logitech product id from BlueZ,
    else by a family name pattern (spec name_re), so any variant name works: MX Keys M Mac / Mini / S."""
    pid = ids(kv.get("HID_UNIQ"))
    if pid is not None and pid == (spec["vid"], spec["pid"]):
        return True
    return bool(spec.get("name_re") and re.search(spec["name_re"], kv.get("HID_NAME", "").strip()))


PREV_SINK_FILE = os.path.join(STATE_DIR, "prev-sink")


def _prev_all():
    try:
        with open(PREV_SINK_FILE) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(d, dict) else {}


def prev_sink_read(feature, sinks=None):
    """The sink that was the default before this feature switched the output: one entry per feature ("chain", "yeti", "default").
    Validated before use: with `sinks` (the current sink names) it comes back only if that sink still exists, and never
    a Rigset virtual sink. "" if none."""
    name = _prev_all().get(feature, "")
    if not name or name.startswith("rigset"):
        return ""
    if sinks is not None and name not in sinks:
        return ""
    return name


def prev_sink_write(feature, name):
    """Save a feature's previous default sink atomically (tmp + rename), leaving the other features' entries alone. True if saved."""
    if not feature or not name or name.startswith("rigset"):
        return False
    try:
        ensure_state_dir()
        d = _prev_all()
        d[feature] = name
        tmp = PREV_SINK_FILE + ".tmp%d" % os.getpid()
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, PREV_SINK_FILE)
        return True
    except OSError:
        return False


def _pdeath():
    """prctl(PR_SET_PDEATHSIG, SIGKILL): the kernel kills this process when its parent dies (even by SIGKILL)."""
    try:
        import ctypes, signal
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGKILL), 0, 0, 0)
    except (OSError, ImportError, AttributeError):
        pass  # no libc prctl (not Linux): the child just lives as long as it lives


def spawn(cmd, **kw):
    """Popen for a long-running child (pactl subscribe, parec, pw-record): it dies with this process, whatever kills us."""
    kw.setdefault("stderr", subprocess.DEVNULL)
    kw["preexec_fn"] = _pdeath
    return subprocess.Popen(cmd, **kw)


def die_with_parent():
    """Make THIS helper die when its parent (the shell) dies; children from spawn() then die with it."""
    try:
        import ctypes, signal
        parent = os.getppid()
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGTERM), 0, 0, 0)
        if os.getppid() != parent:
            os._exit(0)
    except (OSError, ImportError, AttributeError):
        pass  # no libc prctl: nothing to do


def run(cmd, timeout=10, merge=True, cwd=None):
    """Run a command: (returncode, text). merge: stdout+stderr, else stdout only. Never raises."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return r.returncode, (r.stdout + r.stderr) if merge else r.stdout
    except Exception as x:
        return 1, str(x)


def serve(dispatch, refuse=("serve",)):
    """Persistent mode: one JSON request per stdin line, one JSON answer per stdout line, in order.

    Request: {"id": any, "args": ["read", ...]} (a bare JSON list of args also works).
    dispatch(args) returns the same dict the one-shot command would print, or raises; every guard
    lives in dispatch, so a request gets exactly what the CLI gives. Ends when stdin closes or the
    parent process changes. The answer echoes "id" when the request had one."""
    parent = os.getppid()
    buf = b""
    while True:
        if os.getppid() != parent:
            return
        import select
        try:
            ready, _, _ = select.select([0], [], [], 1.0)
        except (OSError, ValueError):
            return
        if not ready:
            continue
        chunk = os.read(0, 65536)
        if not chunk:
            return
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if not line.strip():
                continue
            rid = None
            try:
                req = json.loads(line.decode("utf-8", "replace"))
                if isinstance(req, dict):
                    rid, args = req.get("id"), req.get("args")
                else:
                    args = req
                if not isinstance(args, list) or not all(isinstance(a, (str, int, float)) for a in args):
                    res = fail("bad request: args must be a list")
                elif args and str(args[0]) in refuse:
                    res = fail("not allowed in serve: " + str(args[0]))
                else:
                    res = dispatch([str(a) for a in args])
            except ValueError:
                res = fail("bad request: not JSON")
            except SystemExit as e:
                res = fail("exited %s" % e.code)
            except Exception as e:  # one bad request must not end the loop
                res = fail(str(e) or e.__class__.__name__)
            if not isinstance(res, dict):
                res = fail("no answer")
            if rid is not None:
                res = dict(res, id=rid)
            out(res, compact=True)
