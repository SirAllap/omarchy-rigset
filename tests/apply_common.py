"""Shared harness for tests/test_apply_<device>.py (not a test itself).

Loads a real page in quickshell (offscreen) with FAKE helper tools in a temp helpers/ dir (no HID, no real device,
no real write): every fake call sleeps FAKE_MS like a slow write. A scenario is a list of clicks; for each click the
harness records (ms after the click) when the visible value changed, the ApplyState stamps (applying / saved / failed)
and every later change of the value (a flicker back, a revert).  `root` is either the working tree or a baseline
extracted with `git archive HEAD qml js helpers assets shaders i18n` (the old code, no ApplyState)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"
HAVE = bool(shutil.which("quickshell")) and os.path.isdir(SHELL)

# ---- fake helpers: all share one tiny base (state in a JSON file, a log line when a WRITE answers) -------------------------

BASE = r'''#!/usr/bin/env python3
import json, os, sys, time
S = os.environ["FAKE_STATE"]
MS = int(os.environ.get("FAKE_MS", "300")) / 1000.0
FAIL = [x for x in os.environ.get("FAKE_FAIL", "").split(",") if x]
def load():
    try:
        return json.load(open(S))
    except Exception:
        return INIT()
def save(s):
    json.dump(s, open(S, "w"))
def wlog(a):
    open(os.environ["FAKE_LOG"], "a").write("W %d %s\n" % (int(time.time() * 1000), " ".join(str(x) for x in a)))
def flog(a):
    open(os.environ["FAKE_LOG"], "a").write("S %d %s\n" % (int(time.time() * 1000), " ".join(str(x) for x in a)))
'''

LOGI = BASE + r'''
def INIT():
    return {"name": "MX", "fw": "1.0", "dpi": {"min": 200, "max": 4000, "step": 50, "cur": 800, "default": 1000, "sensors": 1},
            "smartshift": {"mode": "ratchet", "mode_raw": 2, "threshold": 10, "default": 10}, "wheel": {"hires": False, "invert": False, "divert": False, "raw": 0},
            "thumb": {"invert": False, "divert": False, "raw": [0, 0]}, "battery": {"pct": 80, "level": "Good", "status": 0, "charging": False, "full": False, "external_power": False},
            "hosts": {"count": 3, "current": 0, "hosts": [{"name": "a", "paired": True}, {"name": "b", "paired": True}, {"name": "c", "paired": False}]},
            "backlight": {"enabled": True, "mode": "manual", "level": 2, "levels": 8, "dho": 2, "dhi": 2, "dpow": 1, "options": 0}, "fn": {"host": 0, "on": False},
            "controls": [{"cid": "0x50", "name": "Left button", "reprogrammable": False}]}
def handle(a):
    kind, cmd, rest = a[0], a[1], a[2:]
    s = load()
    time.sleep(MS)
    if cmd == "read":
        o = {k: v for k, v in s.items()}
        if kind == "master":
            o.pop("backlight", None); o.pop("fn", None)
        else:
            for k in ("dpi", "smartshift", "wheel", "thumb"):
                o.pop(k, None)
        o["ok"] = True
        return o
    verb = rest[0] if cmd == "set" else cmd
    wlog(a)
    if verb in FAIL or "set" in FAIL:
        return {"ok": False, "error": "write failed", "code": "write_failed"}
    out = {"ok": True, "set": verb}
    if cmd == "restore":
        return out
    v = rest[1:]
    if verb == "dpi": s["dpi"]["cur"] = int(v[0]); out["dpi"] = s["dpi"]
    elif verb == "smartshift": s["smartshift"]["mode"] = v[0]; s["smartshift"]["threshold"] = int(v[1]); out["smartshift"] = s["smartshift"]
    elif verb == "hires": s["wheel"]["hires"] = v[0] == "on"; out["wheel"] = s["wheel"]
    elif verb == "wheel-invert": s["wheel"]["invert"] = v[0] == "on"; out["wheel"] = s["wheel"]
    elif verb == "thumb-invert": s["thumb"]["invert"] = v[0] == "on"; out["thumb"] = s["thumb"]
    elif verb == "backlight-level": s["backlight"]["level"] = int(v[0]); out["backlight"] = s["backlight"]
    elif verb == "backlight-mode":
        s["backlight"]["mode"] = v[0]
        if len(v) > 1: s["backlight"]["level"] = int(v[1])
        out["backlight"] = s["backlight"]
    elif verb == "backlight-timeout": u = (int(v[0]) + 4) // 5; s["backlight"]["dho"] = u; s["backlight"]["dhi"] = u; out["backlight"] = s["backlight"]
    elif verb == "fn-invert": s["fn"]["on"] = v[0] == "on"; out["fn"] = s["fn"]
    elif verb == "os": s.setdefault("platform", {"os": "mac"})["os"] = "windows" if v[0] == "linux" else v[0]; out["platform"] = s["platform"]
    save(s)
    return out
if sys.argv[1:] == ["serve"]:
    flog(["start"])
    for line in sys.stdin:
        flog(["req", line.strip()])
        req = json.loads(line)
        r = handle(req["args"]); r["id"] = req["id"]
        print(json.dumps(r), flush=True)
else:
    flog(["oneshot"] + sys.argv[1:])
    print(json.dumps(handle(sys.argv[1:])))
'''

Q3 = BASE + r'''
def INIT():
    km = [[[4 + (r * 20 + c) % 40 for c in range(20)] for r in range(6)] for l in range(4)]
    return {"keymap": km, "backup": [[[x for x in row] for row in lay] for lay in km], "lighting": {"brightness": 200, "effect": 1, "speed": 100, "hue": 10, "sat": 255},
            "macros": [{"actions": []} for _ in range(16)]}
def handle(a):
    s = load()
    time.sleep(MS)
    cmd = a[0]
    if cmd == "read":
        return {"ok": True, "protocol": 9, "layers": 4, "macro_count": 16, "macro_size": 1241, "uptime_ms": 100000, "keymap": s["keymap"], "keymap_backup": s["backup"], "lighting": s["lighting"]}
    if cmd == "macros" and a[1] == "read":
        return {"ok": True, "macros": s["macros"], "count": 16, "size": 1241, "used": 0, "delay_supported": False, "protocol": 9, "backups": ["b1"]}
    verb = "macros-" + a[1] if cmd == "macros" else cmd
    wlog(a)
    if verb in FAIL:
        return {"ok": False, "error": "write failed", "code": "write_failed"}
    if cmd == "key":
        l, r, c, code = [int(x) for x in a[1:5]]; s["keymap"][l][r][c] = code; save(s); return {"ok": True, "match": True, "backup_created": False}
    if cmd == "light":
        k, v = a[1], [int(x) for x in a[2:]]; L = s["lighting"]
        if k == "color": L["hue"], L["sat"] = v
        else: L[k] = v[0]
        save(s); return {"ok": True, "match": True, "lighting": L}
    if cmd == "light-save":
        return {"ok": True, "lighting": s["lighting"]}
    if cmd == "restore-keymap":
        s["keymap"] = s["backup"]; save(s); return {"ok": True, "restored": 3}
    if verb == "macros-set":
        s["macros"][int(a[2])] = {"actions": json.loads(a[3])}; save(s); return {"ok": True}
    return {"ok": True}
if sys.argv[1:] == ["serve"]:
    flog(["start"])
    for line in sys.stdin:
        flog(["req", line.strip()])
        req = json.loads(line)
        r = handle(req["args"]); r["id"] = req["id"]
        print(json.dumps(r), flush=True)
else:
    flog(["oneshot"] + sys.argv[1:])
    print(json.dumps(handle(sys.argv[1:])))
'''

XM4 = BASE + r'''
KEYS = ["mode", "level", "voice", "dsee", "eq", "eq_bands", "stc", "stc_cfg", "wear", "apo", "touch", "button", "vguide", "optimizer", "pressure"]
def INIT():
    return {"ok": True, "mode": "anc", "ambient_level": 10, "voice": False, "battery": 80, "codec": "aac", "fw": "1", "dsee": False, "stc": False, "wear": True,
            "apo": "off", "touch": True, "button": "ambient", "vguide": True, "stc_sens": "auto", "stc_timeout": "standard", "stc_focus": False, "optimizer": "idle",
            "eq": {"preset": "off", "bass": 0, "bands": [0, 0, 0, 0, 0]}, "verified": KEYS, "address": "00:00:00:00:00:00", "stale": False, "busy": False}
def say(o):
    print(json.dumps(o), flush=True)
a = sys.argv[1:]
if a[:1] == ["last"]:
    say(load())
elif a[:1] == ["watch"]:
    s = load(); say(s)
    for line in sys.stdin:
        p = line.split()
        if p[:1] != ["set"]:
            continue
        key, val = p[1], p[2]
        time.sleep(MS)
        wlog(p)
        if key in FAIL:
            say({"ok": False, "error": "the headphones did not take " + key, "rejected": True}); say(s); continue
        say({"ok": True, "ack": key, "ms": int(MS * 1000)})
        if key == "mode": s["mode"] = val
        elif key == "level": s["ambient_level"] = int(val); s["mode"] = "ambient"
        elif key == "voice": s["voice"] = val == "on"
        elif key == "eq-preset": s["eq"]["preset"] = val
        elif key == "eq-band":
            if val == "bass": s["eq"]["bass"] = int(p[3])
            else: s["eq"]["bands"][int(val) - 1] = int(p[3])
        elif key in ("dsee", "stc", "wear", "touch", "vguide"): s[key] = val == "on"
        elif key == "stc-sens": s["stc_sens"] = val
        elif key == "apo": s["apo"] = val
        elif key == "button": s["button"] = val
        save(s)
        time.sleep(0.2)
        say(s)
else:
    say(load())
'''

FAKES = {"logi-ctl": LOGI, "q3-ctl": Q3, "xm4-ctl": XM4}

TEMPLATE = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/%(page)s.qml")
  if (c.status !== 1) { console.log("RESULT error " + c.errorString()); Qt.quit(); return }
  var o = c.createObject(null, %(props)s)
  var steps = [
%(steps)s
  ]
  function ready() { return %(ready)s }
  var i = -1, t0 = 0, pre = "", last = "", changedAt = -1, phase = "boot", t00 = Date.now(), cur = null
  function log(s) { console.log("RESULT " + s) }
  function ap() { return o.applyStore }
  function start() {
    i++
    if (i >= steps.length) { log("done"); Qt.quit(); return }
    cur = steps[i]; pre = JSON.stringify(cur.val()); last = pre; changedAt = -1
    t0 = Date.now(); cur.act()
    var post = JSON.stringify(cur.val()), a = ap()
    if (post !== pre) { changedAt = 0; last = post; log(cur.label + " ev 0 " + post) }
    log(cur.label + " click t0=" + t0 + " applying0=" + (a ? a.state(cur.key) : "none"))
    phase = "run"
  }
  function report() {
    var a = ap(), s = a && a.t[cur.key] ? a.t[cur.key] : null
    log(cur.label + " end changedAt=" + changedAt + " final=" + last + " state=" + (a ? a.state(cur.key) : "none") +
        " applying=" + (s && s.applying ? s.applying - s.begin : -1) + " saved=" + (s && s.saved ? s.saved - t0 : -1) +
        " failed=" + (s && s.failed ? s.failed - t0 : -1) + " begin=" + (s ? s.begin - t0 : -1) + " msg=" + (a ? a.msg(cur.key) : ""))
  }
  var clk = Qt.createQmlObject('import QtQuick; Timer { interval: 5; repeat: true; running: true }', o)
  clk.triggered.connect(function() {
    if (phase === "boot") { if (Date.now() - t00 > 400) { o.active = true; phase = "wait" } return }
    if (phase === "wait") {
      if (ready()) { phase = "pause"; t0 = Date.now() }
      else if (Date.now() - t00 > %(wait)d) { log("notready"); Qt.quit() }
      return
    }
    if (phase === "pause") { if (Date.now() - t0 > 500) start(); return }
    var v = JSON.stringify(cur.val()), n = Date.now() - t0
    if (v !== last) { if (changedAt < 0) changedAt = n; log(cur.label + " ev " + n + " " + v); last = v }
    if (n > cur.dur) { report(); phase = "pause"; t0 = Date.now() }
  })
} }
'''


def step(label, key, act, val, dur=2200):
    return '    { label: "%s", key: "%s", dur: %d, act: function() { %s }, val: function() { return %s } }' % (label, key, dur, act, val)


def extract_baseline(name="apply-base"):
    """The old code: HEAD of the repo, in /dev/shm (a copy, never a symlink into the working tree)."""
    d = os.path.join("/dev/shm", name + "-" + subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip())
    if not os.path.isdir(os.path.join(d, "qml")):
        os.makedirs(d, exist_ok=True)
        a = subprocess.Popen(["git", "-C", ROOT, "archive", "HEAD", "qml", "js", "helpers", "assets", "shaders", "i18n"], stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", d], stdin=a.stdout, check=True)
        a.wait()
    return d


def run(root, page, steps, ready, props="({})", helpers=("logi-ctl", "q3-ctl"), fake_ms=300, fail="", timeout=180):
    """Returns (lines, log, raw): the RESULT lines, the fake write log lines [(epoch_ms, argv)], the raw output."""
    root = os.path.realpath(root)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(root, x)):
                os.symlink(os.path.join(root, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "helpers"))
        for h in helpers:
            p = os.path.join(d, "helpers", h)
            open(p, "w").write(FAKES[h])
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        # the page may run other helpers on open (kb-layout, rigset-appwatch...): a real copy would only read, but stay inert
        for h in os.listdir(os.path.join(root, "helpers")):
            q = os.path.join(d, "helpers", h)
            if not os.path.exists(q):
                open(q, "w").write("#!/bin/sh\necho '{\"ok\":false,\"error\":\"fake\",\"code\":\"fake\"}'\n")
                os.chmod(q, 0o755)
        open(os.path.join(d, "shell.qml"), "w").write(TEMPLATE % {"page": page, "props": props, "steps": ",\n".join(steps), "ready": ready, "wait": int(os.environ.get("APPLY_WAIT", "15000"))})
        log = os.path.join(d, "calls.log")
        env = qs_env(FAKE_STATE=os.path.join(d, "state.json"), FAKE_LOG=log,
                   FAKE_MS=str(fake_ms), FAKE_FAIL=fail, XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
        os.makedirs(env["HOME"])
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=timeout)
        out = p.stdout + p.stderr
        lines = [l.split("RESULT ", 1)[1] for l in out.splitlines() if "RESULT " in l]
        wl = []
        if os.path.exists(log):
            for l in open(log):
                f = l.split(None, 2)
                if os.environ.get("APPLY_DEBUG"):
                    print("LOG", l.strip())
                if f and f[0] == "W":
                    wl.append((int(f[1]), f[2].strip()))
        return lines, wl, out


def parse(lines):
    """label -> { t0, applying0, changedAt, final, state, applying, saved, failed, evs: [(ms, value)] }"""
    r = {}
    for l in lines:
        f = l.split(" ", 2)
        if len(f) < 2:
            continue
        lab, kind = f[0], f[1]
        d = r.setdefault(lab, {"evs": []})
        rest = f[2] if len(f) > 2 else ""
        if kind == "click":
            kv = dict(x.split("=", 1) for x in rest.split())
            d["t0"] = int(kv["t0"]); d["applying0"] = kv["applying0"]
        elif kind == "ev":
            ms, v = rest.split(" ", 1)
            d["evs"].append((int(ms), v))
        elif kind == "end":
            m = re.match(r"changedAt=(-?\d+) final=(.*) state=(\S*) applying=(-?\d+) saved=(-?\d+) failed=(-?\d+) begin=(-?\d+) msg=(.*)$", rest)
            d.update(changedAt=int(m.group(1)), final=m.group(2), state=m.group(3), applying=int(m.group(4)), saved=int(m.group(5)), failed=int(m.group(6)), msg=m.group(8))
    return r


def first_write_after(wl, t0, needle):
    """ms from the click to the first fake WRITE answer (the old UI's first sign of success) containing needle."""
    for ts, a in wl:
        if ts >= t0 and needle in a:
            return ts - t0
    return -1


def summary(r, wl):
    """[(step, ms to the first visible value change (-1: none), ms to the applying stamp (-1: no ApplyState), ms to saved)]
    saved: the ApplyState stamp; the old code has none, so the fake's write answer (when the old UI first knew) stands in."""
    out = []
    for k, v in r.items():
        if "t0" not in v:
            continue
        old = v["applying0"] == "none"
        out.append((k, v["changedAt"], -1 if old else v["applying"], first_write_after(wl, v["t0"], "") if old else v["saved"]))
    return out
