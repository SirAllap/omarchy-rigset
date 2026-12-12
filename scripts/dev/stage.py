#!/usr/bin/env python3
"""stage: the whole plugin (BarWidget + panel) in a plain floating window, with EVERY registered device present and plausible
in fake helpers. Used by `record-promo.sh --stage`, so the promo can be recorded on a desk where the real devices are asleep.

Same harness as scripts/dev/bench.py (private HOME and XDG dirs, a throw-away copy of the plugin, every helper a fake, the device
scan a fixture), but:
  - on the REAL Wayland GPU (QT_QPA_PLATFORM=wayland), so shaders, backdrops, blur and the stipple art render. --offscreen = software
    raster, for the self test only;
  - the window has a fixed size (default 1130x806, the panel's own), is floating and is placed by hyprctl at the centre of the focused
    monitor, on the current workspace, every time it appears;
  - the story is driven by the plugin's own IPC verbs (open, close, device, tab, profile), through `quickshell ipc --pid PID call
    io.github.sirallap.rigset ...`, never through your shell launcher. One extra target, rigset.stage, exists only here: `eq NAME` (the XM4 EQ preset, on
    the fake headset) and `shot PATH` (a PNG of the panel).
Nothing here reaches a real device or your live shell: no D-Bus, no real helper that opens hardware, a private HOME, and
the PRO X per-app rule is a made-up game (class orbitstrike), so no real rule of yours can match its window.

Usage: stage.py [--size WxH] [--offscreen] [--capture] [--selftest DIR]
  prints one line when ready:  READY pid=N game=CLASS apps=CLASS,CLASS mic=ID mx=ID hp=ID bc=ID mxk=ID
  --capture: no hyprctl placement at all (record-promo.sh puts the window on its own special workspace, fullscreen, and records the whole
             output); the panel is scaled up and centred on the Rigset dark background to fill any window size (16:9 frame).
  IPC rigset.stage: `ready` ("dev=ID hook=0|1 frames=N": page and frame counter, forces a repaint: wait on it before a beat), `eq NAME`, `shot PATH`, `focus CLASS TITLE` / `focusclear` (the app the panel thinks has the focus; also what the fake MX per-app engine sees), `bctheme` (BCORNE follows the theme colour), `footrect` (the All page foot row's box, fractions of the window), `fit` (window size and panel scale).
  runs until SIGTERM / SIGINT (it then stops its quickshell and removes its temp tree).
  README picture docs/media/new-device.png (the All page with the New device card of a made-up USB keyboard, 2x):
    STAGE_NEWDEV=1 STAGE_SHARP=1 QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=offscreen stage.py --selftest DIR --pages 1   (DIR/all.png; crop the cut bottom row, scale to 1600 px)
  --selftest DIR: no window placement; open every device page once, write DIR/<id>.png, print DEVICES {...}, exit."""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "tests"))
import bench  # noqa: E402  (the harness: build(), SCAN, PANEL_STUB, the shims)

ROOT = bench.ROOT
SHELL = bench.SHELL
GAME = "orbitstrike"
TITLE = "Rigset stage"
FAKE_MS = "60"

# ---- the fake helpers: the same ones the apply tests use (state in a file, no HID), patched to look like a lived-in desk ----------
import apply_common as AC  # noqa: E402
import apply_fakes as AF  # noqa: E402


def patch(src, *pairs):
    for a, b in pairs:
        if a not in src:
            raise SystemExit("stage.py: the test fake changed, update the patch: %r" % a[:60])
        src = src.replace(a, b, 1)
    return src


def own_state(src, name):
    """Each fake keeps its own state file (the apply tests give each run one fake only)."""
    return patch(src, ('S = os.environ["FAKE_STATE"]', 'S = os.environ["FAKE_STATE"] + ".%s"' % name))


MX_CONTROLS = ('[{"cid": "0x%04X" % (0x50 + i), "name": n, "reprogrammable": i > 1} for i, n in '
               'enumerate(["Left button", "Right button", "Middle button", "Back", "Forward", "Gesture button", "Mode shift"])]')

# MX Apps tab: two made-up per-app rules and the app the stage says has the focus (`stagectl focus` writes $FAKE_DIR/focus: "class<TAB>title").
# `logi-ctl apps status|watch` answer like the real helper with the unit running; the focused rule also shows in the Performance read (DPI, wheel mode).
APPS_FAKE = r'''FOCUS = os.path.join(os.environ["FAKE_DIR"], "focus")
RULES = [{"name": "Code editor", "match": "^orbitedit$", "by": "class", "enabled": True, "icon": "", "dpi": 800, "smartshift": {"mode": "ratchet", "threshold": 20}},
         {"name": "Web browser", "match": "^orbitweb$", "by": "class", "enabled": True, "icon": "", "dpi": 2400, "smartshift": {"mode": "free"}, "hires": True}]
def focused():
    try:
        c, _, t = open(FOCUS).read().partition("\t")
    except OSError:
        c = t = ""
    return c, t
def hit():
    import re
    c = focused()[0]
    return next((r for r in RULES if c and re.search(r["match"], c)), None)
def apps_status():
    c, t = focused(); r = hit(); last = None
    if os.path.exists(FOCUS):
        if r:
            ss = r["smartshift"]
            text = "%d DPI \u00b7 %s" % (r["dpi"], "Free-spin" if ss["mode"] == "free" else "Ratchet \u00b7 threshold %d" % ss["threshold"])
        else:
            text = "1600 DPI \u00b7 Ratchet \u00b7 default"
        last = {"ok": True, "t": time.strftime("%H:%M", time.localtime(os.path.getmtime(FOCUS))), "text": text}
    return {"ok": True, "running": True, "unit": "rigset-appwatch", "rules": {"mx-master": RULES, "mx-keys": []}, "file": "", "fallback": None,
            "status": {"window": {"class": c, "title": t}, "devices": {"mx-master": {"present": True, "last": last}}}}
def apps_main(a):
    sub = a[0] if a else "status"
    if sub == "status":
        return apps_status()
    return {"ok": True, "running": sub != "off"}
def apps_watch():
    parent = os.getppid(); last = None
    while os.getppid() == parent:
        line = json.dumps(apps_status(), sort_keys=True)
        if line != last:
            last = line; print(line, flush=True)
        time.sleep(0.2)
    sys.exit(0)
'''

LOGI = patch(own_state(AC.LOGI, "logi"),
             ('"name": "MX", "fw": "1.0"', '"name": "MX Master 3", "fw": "RBM21.00"'),
             ('"cur": 800, "default": 1000', '"cur": 1600, "default": 1000'),
             ('"controls": [{"cid": "0x50", "name": "Left button", "reprogrammable": False}]', '"controls": ' + MX_CONTROLS),
             ('"hosts": {"count": 3, "current": 0, "hosts": [{"name": "a", "paired": True}, {"name": "b", "paired": True}, {"name": "c", "paired": False}]}',
              '"hosts": {"count": 3, "current": 0, "hosts": [{"name": "Orbit PC", "paired": True}, {"name": "Laptop", "paired": True}, {"name": "", "paired": False}]}'),
             ('def handle(a):\n    kind, cmd, rest = a[0], a[1], a[2:]\n', APPS_FAKE + 'def handle(a):\n    if a[:1] == ["apps"]:\n        return apps_main(a[1:])\n    kind, cmd, rest = a[0], a[1], a[2:]\n'),
             ('            o.pop("backlight", None); o.pop("fn", None)\n', '            o.pop("backlight", None); o.pop("fn", None)\n'
              '            r = hit()\n            if r:\n                o["dpi"] = dict(o["dpi"], cur=r["dpi"]); o["smartshift"] = dict(o["smartshift"], mode=r["smartshift"]["mode"], threshold=r["smartshift"].get("threshold", 10))\n'),
             ('if sys.argv[1:] == ["serve"]:\n    flog(["start"])', 'if sys.argv[1:3] == ["apps", "watch"]:\n    apps_watch()\nif sys.argv[1:] == ["serve"]:\n    flog(["start"])'),
             ('        o["ok"] = True\n', '        o["ok"] = True\n        if kind == "keys": o["name"] = "MX Keys Mini"; o["controls"] = [{"cid": "0x%04X" % c, "name": n, "reprogrammable": True} for c, n in [(0x103, "Dictation"), (0x108, "Emoji"), (0x10A, "Screen capture"), (0xE5, "Play/Pause")]]\n'))

Q3 = own_state(AC.Q3, "q3")

XM4 = patch(own_state(AC.XM4, "xm4"),
            ('"battery": 80, "codec": "aac"', '"battery": 74, "codec": "ldac"'),
            ('"mode": "anc"', '"mode": "ambient"'),
            ('"dsee": False, "stc": False', '"dsee": True, "stc": True'),
            ('"eq": {"preset": "off", "bass": 0, "bands": [0, 0, 0, 0, 0]}', '"eq": {"preset": "bright", "bass": 3, "bands": [3, 1, -1, 2, 4]}'),
            ('"address": "00:00:00:00:00:00"', '"address": "00:11:22:33:44:55"'),
            ('s["eq"]["preset"] = val\n', 's["eq"]["preset"] = val; s["eq"]["bass"], *s["eq"]["bands"] = EQ_CURVES.get(val, [0] * 6)\n'),   # like the headset: a preset moves the bands
            ('KEYS = ["mode"', 'EQ_CURVES = {"bright": [3, 1, -1, 2, 4, 5], "excited": [8, 2, 0, -1, 3, 7], "vocal": [-5, 1, 6, 5, 2, -3], "treble": [-2, -1, 0, 3, 7, 9], "bass": [9, 5, 1, 0, -1, -2], "relaxed": [3, 0, -3, -4, -6, -7]}\nKEYS = ["mode"'))

# the Yeti: a moving level (a made-up speaking voice), one json line ~10/s, the same fields as `yeti-ctl monitor`
_YETI_SRC = open(os.path.join(HERE, "..", "..", "tests", "test_apply_yeti.py")).read().split("FAKE = r'''", 1)[1].split("'''", 1)[0]
YETI = patch(_YETI_SRC,
             ('D = os.environ["FAKE_DIR"]; S = os.path.join(D, "yeti.json")', 'D = os.environ["FAKE_DIR"]; S = os.path.join(D, "yeti.stage.json")'),
             ('if a[:1] in (["monitor"], ["watch"], ["guard"], ["listen"]) or a[:2] == ["pattern", "watch"]:',
              'if a[:1] in (["monitor"], ["watch"]):\n    level()\nif a[:1] in (["guard"], ["listen"]) or a[:2] == ["pattern", "watch"]:'),
             ('"auto": {"active": False}', '"auto": {"active": True}'),
             ('"mic": {"val": 10, "db": 10', '"mic": {"val": 18, "db": 18'),
             ('import json, os, sys, time\n', '''import json, math, os, sys, time
def level():
    t0 = time.time(); hold = -60.0; n = 0
    while True:
        t = time.time() - t0
        # phrases of about 4.5 s with syllables (about 3 per second): the peak swings between about -40 and -10 dB, mostly in the green
        env = max(0.0, 0.5 + 0.55 * math.sin(t * 1.4))
        pk = -46.0 + 38.0 * env * (0.72 + 0.28 * abs(math.sin(t * 9.4))) + 1.5 * math.sin(t * 23.0)
        rms = pk - 6.0 - 1.5 * abs(math.sin(t * 5.0))
        # `stagectl focus shout x`: a loud moment. Like the real controller, one clip costs 2 dB at once, and the rest of the phrase fits.
        try:
            p = os.path.join(os.environ["FAKE_DIR"], "focus"); since = time.time() - os.path.getmtime(p) if open(p).read().startswith("shout") else -1.0
        except (OSError, KeyError):
            since = -1.0
        clip = 0 <= since < 0.5; gain = 16 if since >= 0.5 else 18; clips = 1 if since >= 0 else 0
        if clip: pk = -0.2; env = 1.0
        elif 0 <= since < 2.6: pk = -10.0 + 2.0 * math.sin(t * 9.4); env = 1.0
        hold = pk if pk > hold else max(pk, hold - 0.5)
        v = "clipping" if clip else "good" if pk > -22 else "idle"
        print(json.dumps({"ok": True, "ts": time.time(), "mode": "auto", "source": "stage", "fake": True, "up": t, "peak_db": round(pk, 1), "rms_db": round(rms, 1),
                          "hold_db": round(hold, 1), "clip_total": clips, "clip_samples": clips, "clips_60s": clips, "clips_10m": clips, "clip_ago": since if clips else None, "speech": env > 0.2,
                          "speech_peak_db": round(pk, 1) if env > 0.2 else None, "noise_floor_db": -62.0, "alsa": {"min": 0, "max": 33, "val": gain, "db": float(gain), "on": True},
                          "pw": {"vol": 1.0, "muted": False, "id": 0}, "verdict": v, "suggest_gain": None,
                          "auto": {"ceiling": 24, "last": {"time": "2026-01-01T10:00:00", "what": "alsa", "from": 18, "to": 16, "reason": "clip event"} if since >= 0.5 else None, "quiet_speech_s": 0, "pending": clip}}), flush=True)
        time.sleep(0.1)
'''))

MONITOR = patch(open(os.path.join(HERE, "..", "..", "tests", "test_apply_monitor.py")).read().split("FAKE = r'''", 1)[1].split("'''", 1)[0],
                ('S = os.path.join(D, "mon.json")', 'S = os.path.join(D, "mon.stage.json")'),
                ('"brightness": 100, "contrast": 70', '"brightness": 80, "contrast": 70'))

AUDIO = patch(AF.AUDIO, ('BT = "bluez_output.AA_BB_CC_DD_EE_FF.1"', 'BT = "bluez_output.00_11_22_33_44_56.1"'),   # the ATH sink, and the chain on
              ('return {"default": "alsa_out"', 'return {"default": BT'), ('"chain": {"ok": True, "active": False, "default": False, "target": ""', '"chain": {"ok": True, "active": True, "default": True, "target": BT'),
              ('"label": "Line Out", "desc": "Line Out", "default": True', '"label": "Speakers", "desc": "Speakers", "default": False'),
              ('D = os.environ["FAKE_DIR"]; S = os.path.join(D, "audio.json")', 'D = os.environ["FAKE_DIR"]; S = os.path.join(D, "audio.stage.json")'))

# bt-ctl: the XM4 on LDAC, the ATH on AAC, the FreeBuds on AAC (each holds its own codec)
BT = patch(open(os.path.join(HERE, "..", "..", "tests", "fake", "bt-ctl")).read(),
           ('INIT = {"11:22:33:44:55:66": {"name": "Acme Over-ear", "offers": ["sbc", "sbc_xq", "aac"], "active": "sbc"},\n        "AA:BB:CC:00:11:22": {"name": "Acme Buds", "offers": ["sbc", "sbc_xq", "aac"], "active": "aac"}}',
            'INIT = {"00:11:22:33:44:55": {"name": "WH-1000XM4", "offers": ["sbc", "aac", "ldac"], "active": "ldac"},\n        "00:11:22:33:44:56": {"name": "ATH-M50xBT2", "offers": ["sbc", "aac"], "active": "aac"}}'),
           ('ST = os.environ["FAKE_STATE"]', 'ST = os.environ["FAKE_STATE"] + ".bt"'))

# the PRO X: the HID verbs are fake, `load` and `save` (the settings file in the private state dir) are the real helper's
PROX = r'''#!/usr/bin/python3
import json, os, sys, time
D = os.path.join(os.environ["XDG_STATE_HOME"], "io.github.sirallap.rigset"); S = os.path.join(D, "stage-prox.json")
REAL = "@@REAL@@"
a = sys.argv[1:]
c = a[0] if a else "status"
def out(o): print(json.dumps(o), flush=True)
def slot(rate, stage, dpi, shift=0):
    names = ["left", "right", "middle", "back", "forward"]
    return {"rate": rate, "stage": stage, "shift": shift, "dpi": dpi, "buttons": [{"kind": "mouse", "name": n, "raw": ""} for n in names], "crc": True}
try:
    s = json.load(open(S))
except Exception:
    s = {"cur": 0, "slots": [slot(1, 2, [400, 800, 1600, 3200, 6400]), slot(1, 1, [400, 800, 1600, 3200, 6400]), slot(1, 0, [400, 800, 1600, 3200, 6400]),
                              slot(1, 3, [400, 800, 1600, 3200, 6400]), slot(1, 2, [800, 1600, 3200, 6400, 12800])]}
def save():
    os.makedirs(D, exist_ok=True); json.dump(s, open(S, "w"))
def status():
    sl = s["slots"][s["cur"]]
    out({"ok": True, "online": True, "name": "PRO X SUPERLIGHT", "model": "PRO X SUPERLIGHT", "wpid": "4093", "battery": 83, "status": "discharging", "dpi": sl["dpi"][sl["stage"]],
         "min": 100, "max": 25600, "step": 50, "onboard": True, "rates": [1, 2, 4, 8], "rate": sl["rate"],
         "spec": {"model": "PRO X SUPERLIGHT", "shape": "egg", "left": 2, "right": 0, "weight": 63, "sensor": "HERO 25K", "maxdpi": 25600, "link": "LIGHTSPEED"}})
if c in ("watch",):
    out({"ok": True, "online": True, "asleep": False, "perm": False})
    time.sleep(36000)
elif c == "ping":
    out({"ok": True, "online": True, "asleep": False, "perm": False, "ms": 5})
elif c == "status":
    status()
elif c == "perm":
    out({"ok": True, "perm": "ok"})
elif c == "onboard-read":
    out({"ok": True, "info": {"count": 5, "buttons": 5, "sectors": 6, "size": 256}, "slots": s["slots"], "mode": 1, "current": "", "original": True})
elif c == "onboard-apply":
    av = [x for x in a[1:] if x != "--stage"]
    s["cur"] = int(av[0])
    if "--stage" in a: s["slots"][s["cur"]]["stage"] = int(a[a.index("--stage") + 1])
    save(); out({"ok": True})
elif c == "onboard-slot":
    r = json.loads(a[1]); sl = s["slots"][r["slot"]]
    if "dpis" in r: sl["dpi"] = r["dpis"]
    if "dpi" in r: sl["dpi"][r.get("stageIndex", sl["stage"])] = r["dpi"]
    if "stage" in r: sl["stage"] = r["stage"]
    if "rate" in r: sl["rate"] = r["rate"]
    save(); out({"ok": True, "parsed": sl})
elif c == "apply":
    out({"ok": True})
elif c == "newdev" and os.environ.get("STAGE_NEWDEV"):     # README picture: the "New device" card for one made-up USB keyboard (never opened)
    out({"ok": True, "devices": [{"id": "usb-1234abcd", "name": "Orbit Pad", "kind": "keyboard", "link": "usb", "vid": "1234", "pid": "abcd", "mac": "", "sink": "", "source": "", "codec": "", "battery": -1, "offer": True}],
         "unsupported": [], "issue_url": "https://example.invalid/rigset/issues/new?template=device_request.yml&device=Orbit+Pad&usbid=1234%3AABCD", "newdev": True, "registered": [], "ignored": []})
elif c == "newdev":     # the quiet "Detected, not supported yet" row: one made-up USB pad with no page, and the request link (never opened)
    out({"ok": True, "devices": [], "unsupported": [{"id": "usb-1234abcd", "name": "Orbit Pad", "kind": "gamepad", "link": "usb", "vid": "1234", "pid": "abcd"}],
         "issue_url": "https://example.invalid/rigset/issues/new?template=device_request.yml&device=Orbit+Pad&usbid=1234%3AABCD", "newdev": True, "registered": [], "ignored": []})
elif c in ("load", "save", "icon"):
    os.execv(sys.executable, [sys.executable, "-I", REAL] + a)
else:
    out({"ok": True})
'''

# the settings the PRO X page loads: four modes, and one per-app rule for a made-up game (no real game class, so no real rule can match it)
SETTINGS = {"profiles": [{"id": "desk", "name": "Desktop", "icon": "desk", "dpi": 1600, "rate": 1}, {"id": "game", "name": "Gaming", "icon": "game", "dpi": 800, "rate": 1},
                         {"id": "aim", "name": "Precision", "icon": "aim", "dpi": 400, "rate": 1}, {"id": "fast", "name": "Speed", "icon": "fast", "dpi": 3200, "rate": 1}],
            "auto": True, "autoProfile": "game", "autoMatch": "",
            "apps": [{"name": "Orbit Strike", "match": GAME, "cls": GAME, "by": "class", "icon": "", "enabled": True, "dpi": 1600, "rate": 1000, "slot": 4}],
            "after": {"mode": "previous", "wait": 3, "fsOnly": False}, "cur": 0, "lastDev": "all", "lastTab": 0}

# the BCORNE: Static (VialRGB solid, mode 2) in a colour that is not yet the theme's, and "follow theme" on; `stagectl bctheme` then writes the accent
# (the plugin's own Dh747Theme path), so the keys page shows the lit board changing to the theme colour
BC_FAKE = {"mode": 2, "speed": 65, "h": 147, "s": 230, "v": 50}
BC_THEME = {"follow": True, "sat": 245, "hue": 147, "nSat": 230}
# the fake theme accent of the stage (the real one may be grey): the board and the art start in this colour (follow theme on, so the art is tinted like
# the live plugin tints it); `stagectl bctheme RRGGBB` moves the accent to a new colour, the art fades over and the keys are rewritten to it
BC_ACCENT = "4fa8ff"

# the device scan fixture: bench.SCAN plus the MX Keys Mini, and a battery line for each mouse and keyboard
KEYS_BLOCK = bench.BLOCK % ("0005", "046d", "b369", "MX Keys M Mac Keyboard", "aa:cc", "sysrq kbd event4")
POWER = "PS|MX Master 3|discharging|84|Normal\nPS|MX Keys M Mac|discharging|72|Normal\nPS|Keychron Q3|discharging|90|Normal"
WPCTL = '''#!/bin/sh
case "$1" in
  status) printf 'Audio\\n ├─ Sources:\\n │  *   50. Blue Microphones Yeti Nano                  [vol: 1.00]\\n │      51. yeti_stream [Audio/Source]\\n';;
  inspect) echo '  * node.name = "alsa_input.usb-Blue_Yeti_Nano-00.analog-stereo"';;
  *) echo "{}";;
esac
'''


def scan_text():
    s = bench.SCAN.split("\n@@@\n")
    s[0] = s[0] + "\n" + KEYS_BLOCK
    s[2] = POWER
    return "\n@@@\n".join(s)


def build(d, offscreen):
    """bench.build(), then the lived-in fakes on top. Everything under d is a throw-away."""
    bench.build(d)
    h = f"{d}/helpers"

    def put(name, text):
        p = f"{h}/{name}"
        if os.path.lexists(p):
            os.remove(p)
        open(p, "w").write(text)
        os.chmod(p, 0o755)

    put("logi-ctl", LOGI)
    put("q3-ctl", Q3)
    put("xm4-ctl", XM4)
    put("yeti-ctl", YETI)
    put("monitor-ctl", MONITOR)
    put("audio-ctl", AUDIO)
    put("bt-ctl", BT)
    put("rigset-ctl", PROX.replace("@@REAL@@", f"{ROOT}/helpers/rigset-ctl"))
    # the two keyboards/earbuds that have a built-in simulator: the real helper, answering from it (BORNE_FAKE / FBP_FAKE)
    for n in ("dh747-bcorne-ctl", "huawei-freebuds-pro-ctl"):
        os.remove(f"{h}/{n}")
        os.symlink(f"{ROOT}/helpers/{n}", f"{h}/{n}")
    for n in ("common.py", "prefs.py", "requirements_schema.py"):
        if os.path.exists(f"{ROOT}/helpers/{n}"):
            if os.path.lexists(f"{h}/{n}"):
                os.remove(f"{h}/{n}")
            os.symlink(f"{ROOT}/helpers/{n}", f"{h}/{n}")
    for n in ("yeti", "gpro_control"):
        if os.path.isdir(f"{ROOT}/helpers/{n}") and not os.path.lexists(f"{h}/{n}"):
            os.symlink(f"{ROOT}/helpers/{n}", f"{h}/{n}")
    open(f"{d}/scan.txt", "w").write(scan_text())
    for n in ("wpctl",):
        open(f"{d}/bin/{n}", "w").write(WPCTL)
    if not offscreen:
        os.remove(f"{d}/bin/hyprctl")      # the real one: read only here (activewindow, clients, binds); the story never dispatches
    # the window: titled, fixed size, content built on first open and kept (bench's stub, with a title)
    stub = open(f"{d}/Ui/KeyboardPanel.qml").read()
    stub = patch(stub, ("FloatingWindow {\n  id: root\n", "FloatingWindow {\n  id: root\n  title: \"%s\"\n" % TITLE))
    # a window of any size: the Rigset dark background, the panel scaled up to ~88 % of the frame height and centred (the whole output is recorded, 16:9).
    # The size is read from the background item (the window's content item: always the real size), in steps of 1/16 so the panel's edges stay crisp
    stub = patch(stub, ("Loader { id: loader; width: 1130; height: 806; active: root.requested; sourceComponent: root.content }",
                        'readonly property string fit: "win=" + Math.round(bgr.width) + "x" + Math.round(bgr.height) + " scale=" + loader.scale + " panel_h_pct=" + Math.round(804 * loader.scale * 100 / bgr.height)\n  Rectangle { id: bgr; anchors.fill: parent; color: "#0e0e14" }\n  Loader { id: loader; width: 1130; height: 806; anchors.centerIn: parent; active: root.requested; sourceComponent: root.content\n'
                        '    scale: bgr.width > 1200 ? Math.round(Math.min(bgr.width * 0.95 / 1130, bgr.height * 0.88 / 806) * 16) / 16 : 1 }'))
    open(f"{d}/Ui/KeyboardPanel.qml", "w").write(stub)
    # the BCORNE theme accent is the stage's own (stageTarget; stageAccent follows it with a fade): bcNormal (art tint, keys page, tile) and the colour
    # Dh747Theme writes to the board both read it, so a theme change recolours the lit board and its art on camera
    if os.environ.get("STAGE_SHARP"):     # README picture at a larger pixel ratio (QT_SCALE_FACTOR): the grid's one-texture clip is cut wrong there, the plain clip is enough
        ah = f"{d}/qml/AllHome.qml"
        src = open(ah).read()
        i = src.index("id: flick")
        open(ah, "w").write(src[:i] + src[i:].replace("layer.enabled: true", "layer.enabled: false", 1))
    tp = f"{d}/qml/Th.qml"
    th = patch(open(tp).read(),
               ("  property real rainbowHue: 0.75\n", '  property real rainbowHue: 0.75\n  property color stageTarget: "#%s"\n  property color stageAccent: stageTarget\n  Behavior on stageAccent { ColorAnimation { duration: 1400; easing.type: Easing.InOutCubic } }\n' % BC_ACCENT),
               ("readonly property color bcNormal: Dh747Theme.follow ? c :", "readonly property color bcNormal: Dh747Theme.follow ? stageAccent :"))
    open(tp, "w").write(th)
    tp = f"{d}/qml/Dh747Theme.qml"
    dt = patch(open(tp).read(), ("const a = Qt.color(Commons.Color.accent)", "const a = Qt.color(Th.stageTarget)"))
    open(tp, "w").write(dt)
    # the focused app comes from the stage (`stagectl focus`), never from the compositor: the stage itself stays the focused fullscreen window.
    # The plugin's own rule path (matchApp, goLive, backdrop, DPI, note) runs unchanged on what is fed to noteWindow.
    sp = f"{d}/qml/Store.qml"
    store = patch(open(sp).read(),
                  ("  function noteWindow(data) {", "  property bool stagePinned: false\n  function stageFocus(cls, title) { stagePinned = true; noteWindow(cls ? cls + \",\" + title : \",\") }\n  function noteWindow(data) {"),
                  ("if (idx >= 0 && auto) fsProbe.running = true", "if (idx >= 0 && auto && !st.stagePinned) fsProbe.running = true"),
                  ("if (w) st.noteWindow(", "if (w && !st.stagePinned) st.noteWindow("),
                  ('String(event.name) === "activewindow") st.noteWindow', 'String(event.name) === "activewindow" && !st.stagePinned) st.noteWindow'))
    open(sp, "w").write(store)
    st = f"{d}/state/io.github.sirallap.rigset"
    os.makedirs(st, exist_ok=True)
    json.dump(SETTINGS, open(f"{st}/settings.json", "w"))
    json.dump(BC_FAKE, open(f"{st}/dh747-bcorne-fake.json", "w"))
    json.dump(BC_THEME, open(f"{st}/dh747-bcorne-theme.json", "w"))


def env_for(d, offscreen):
    env = bench.env_for(d)
    env.update(BORNE_FAKE="1", FBP_FAKE="1", FAKE_DIR=d, FAKE_STATE=f"{d}/state/fake", FAKE_LOG=f"{d}/calls.log", FAKE_MS=FAKE_MS,
               PATH=f"{d}/bin:/usr/bin:/bin")
    # the caller's runtime dir in both modes: `quickshell ipc --pid` finds the instance there (by pid; the config path is unique, so the live shell is never touched)
    for k in ("STAGE_NEWDEV", "QT_SCALE_FACTOR"):      # the README "New device" picture: the card of a made-up device
        if k in os.environ:
            env[k] = os.environ[k]
    if "XDG_RUNTIME_DIR" in os.environ:
        env["XDG_RUNTIME_DIR"] = os.environ["XDG_RUNTIME_DIR"]
    if offscreen:
        return env
    # the real display and compositor (read only), never the session bus: nothing here can reach BlueZ, notifications or the live shell
    for k in ("WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "DISPLAY"):
        if k in os.environ:
            env[k] = os.environ[k]
    env["QT_QPA_PLATFORM"] = "wayland"
    return env


STAGE_QML = r'''
import QtQuick
import Quickshell
import Quickshell.Io
import "qml"
ShellRoot {
  id: sr
  property var bw: null
  property var panel: null
  property var popup: null
  property var xm4: null
  property var stores: []
  function mark(s) { console.log("MARK " + s) }
  // the focused app, for the fake MX per-app engine (logi-ctl apps): a file the fake reads
  Process { id: focusFile }
  function writeFocus(cls, title) { focusFile.command = ["sh", "-c", "printf '%s\\t%s' \"$1\" \"$2\" > \"$3\"", "x", cls, title, "@@FOCUS@@"]; focusFile.running = true }
  function walk(o, seen, f) {
    if (!o || typeof o !== "object" || seen.indexOf(o) >= 0 || seen.length > 40000) return
    seen.push(o); f(o)
    var lists = [o.data, o.children]
    for (var l of lists) { var n = 0; try { n = l ? l.length : 0 } catch (e) { n = 0 } if (typeof n === "number") for (var i = 0; i < n; i++) walk(l[i], seen, f) }
    for (var k in o) { if (k === "parent" || k === "data" || k === "children") continue; var v; try { v = o[k] } catch (e) { continue }
      if (v && typeof v === "object" && /\(0x[0-9a-f]+/.test(String(v))) walk(v, seen, f) }
  }
  function after(ms, f) { var t = Qt.createQmlObject('import QtQuick; Timer {}', sr); t.interval = ms; t.triggered.connect(function() { t.destroy(); f() }); t.start() }
  // the full walk touches every property of every object: seconds on a big tree. It runs once at start-up (find), never inside an IPC call.
  function find() {
    walk(bw, [sr], function(o) { if (o.deviceList !== undefined && o.dev !== undefined) panel = o; if (o.loadedContent !== undefined) popup = o; if (o.stageFocus !== undefined && stores.indexOf(o) < 0) stores.push(o) })
  }
  // the XM4 page, children only, early exit (an IPC call runs on the GUI thread: a long walk there is what made the window "not responding")
  function findXm4() {
    if (xm4) return
    var stack = [popup && popup.loadedContent], n = 0
    while (stack.length && n++ < 20000) {
      var o = stack.pop(); if (!o) continue
      if (o.setKey !== undefined && o.presets !== undefined) { xm4 = o; return }
      var c = o.children, m = 0; try { m = c ? c.length : 0 } catch (e) { m = 0 }
      for (var i = 0; i < m; i++) stack.push(c[i])
    }
  }
  // the All page foot row ("Detected, not supported yet" + Request support): children only, early exit, cached
  property var footRow: null
  function findFoot() {
    if (footRow && footRow.parent) return footRow
    footRow = null
    var q = [popup && popup.loadedContent], h = 0, n = 0   // breadth first: the row sits near the top of the All page; one walk per call, bounded, children only
    while (h < q.length && n++ < 100000) {
      var o = q[h++]; if (!o) continue
      if (o.objectName === "unsupportedRow") { footRow = o; return o }
      var c = o.children, m = 0; try { m = c ? c.length : 0 } catch (e) { m = 0 }
      for (var i = 0; i < m; i++) q.push(c[i])
      try { if (o.contentItem) q.push(o.contentItem); if (o.item) q.push(o.item) } catch (e) {}   // Flickable / Loader: their content is not in `children`
    }
    return null
  }
  property int frames: 0
  property bool hooked: false
  function hook() {
    var w = popup && popup.loadedContent ? popup.loadedContent.window : null
    if (w && !hooked) { w.afterRendering.connect(function() { sr.frames++ }); hooked = true }
  }
  function snap(path) { if (popup && popup.loadedContent) popup.loadedContent.grabToImage(function(r) { r.saveToFile(path); mark("SHOT " + path) }) }
  IpcHandler {
    target: "rigset.stage"
    function eq(name: string): void { sr.findXm4(); if (sr.xm4) sr.xm4.setKey("eq-preset", name) }
    function shot(path: string): void { sr.snap(path) }
    // `focus CLASS TITLE`: the panel believes that app has the focus (no window is opened or focused); `focusclear`: back to the desktop
    function focus(cls: string, title: string): string { sr.writeFocus(cls, title); for (var s of sr.stores) s.stageFocus(cls, title); return "focus " + cls + " stores=" + sr.stores.length }
    // "live=0|1 app=N": what the panel's per-app engine decided (autoLive, liveApp)
    function focusstate(): string { var s = sr.stores[0]; return s ? "live=" + (s.autoLive ? 1 : 0) + " app=" + s.liveApp : "no store" }
    function focusclear(): string { sr.writeFocus("", ""); for (var s of sr.stores) s.stageFocus("", ""); return "focus cleared stores=" + sr.stores.length }
    // `bctheme`: the BCORNE's "follow theme" write (Dh747Theme, the page's own path): the fake board takes the accent colour. `fit`: the window and the panel scale (a check)
    // `bctheme [RRGGBB]`: a new fake theme accent (the art fades to it) and the board is written to it
    function bctheme(hex: string): string { if (hex) Th.stageTarget = "#" + hex; Dh747Theme.setFollow(true); return "bctheme follow=" + (Dh747Theme.follow ? 1 : 0) + " accent=" + Th.stageTarget }
    // `footrect`: the foot row's box in the window (mapToItem to the scene, so the panel scale counts), as fractions of the window: "x=.. y=.. w=.. h=.. vis=0|1"
    function footrect(): string {
      var r = sr.findFoot(); if (!r || !sr.popup || !sr.popup.loadedContent || !sr.popup.loadedContent.window) return "no foot row (root " + (sr.popup && sr.popup.loadedContent ? "ok" : "missing") + ", walked, objectName unsupportedRow not found or window missing)"
      var W = sr.popup.loadedContent.window.width, H = sr.popup.loadedContent.window.height
      var a = r.mapToItem(null, 0, 0), b = r.mapToItem(null, r.width, r.height)
      return "x=" + (a.x / W).toFixed(4) + " y=" + (a.y / H).toFixed(4) + " w=" + ((b.x - a.x) / W).toFixed(4) + " h=" + ((b.y - a.y) / H).toFixed(4) + " vis=" + (r.visible ? 1 : 0)
    }
    function fit(): string { return sr.popup && sr.popup.fit ? sr.popup.fit : "no panel" }
    // "dev=<page id> frames=<frames drawn since start>": a repaint is requested, so the counter moves even on a still page
    function ready(): string {
      if (!sr.panel || !sr.popup || !sr.popup.loadedContent) return "dev= frames=0"
      var w = sr.popup.loadedContent.window; if (w) w.update()
      if (!sr.hooked) sr.frames++     // no afterRendering signal on this platform (the software raster): every poll counts as a frame, the caller adds a short settle
      return "dev=" + sr.panel.dev + " hook=" + (sr.hooked ? 1 : 0) + " frames=" + sr.frames
    }
  }
  function ids() {
    var o = {}
    for (var e of panel.deviceList) o[e.id] = { name: e.name, kind: e.kind }
    return o
  }
  // self test: every device page once, in the window, then a PNG of it
  function tour(list, i) {
    if (i >= list.length) { mark("DONE"); Qt.quit(); return }
    mark("PAGE " + list[i])
    panel.dev = list[i]
    after(2500, function() { sr.find(); popup.loadedContent.grabToImage(function(r) { r.saveToFile("@@SHOTS@@/" + list[i] + ".png"); tour(list, i + 1) }) })
  }
  Component.onCompleted: {
    var c = Qt.createComponent("BarWidget.qml", Component.PreferSynchronous)
    if (c.status !== 1) { mark("ERROR " + c.errorString()); Qt.quit(); return }
    var host = Qt.createQmlObject('import Quickshell; FloatingWindow { visible: false; implicitWidth: 200; implicitHeight: 40 }', sr)
    bw = c.createObject(host.contentItem)
    if (!bw) { mark("ERROR no BarWidget"); Qt.quit(); return }
    // the panel is built on its first open; open once, wait for the first scans (every device answers), then report the ids
    after(1500, function() {
      bw.open()
      after(7000, function() {
        sr.find()
        if (!panel || !popup) { mark("ERROR panel not found"); Qt.quit(); return }
        mark("DEVICES " + JSON.stringify(ids()))
        if (@@TOUR@@ === 0) { mark("DONE"); Qt.quit(); return }
        if (@@TOUR@@ !== -2) { var all = ["all"].concat(panel.deviceList.map(function(e) { return e.id })); tour(@@TOUR@@ > 0 ? all.slice(0, @@TOUR@@) : all, 0); return }
        // the XM4 page is found now, before the window is recorded; then back to All, and the window stays open (one window, never re-created)
        sr.hook()
        var hp = ""; for (var e of panel.deviceList) if (String(e.name).indexOf("WH-1000XM4") >= 0) hp = e.id
        if (hp) panel.dev = hp
        after(2500, function() { sr.findXm4(); panel.dev = "all"; after(1200, function() { mark("READY") }) })
      })
    })
  }
}
'''


def classify(devs):
    """The ids the story needs, found by what each device is (the mic's id is the slug of its input name)."""
    pick = lambda f: next((i for i, e in devs.items() if f(e)), "")
    return {"mic": pick(lambda e: e["kind"] == "mic"), "mx": pick(lambda e: "MX Master" in e["name"]), "hp": pick(lambda e: "WH-1000XM4" in e["name"]),
            "bc": pick(lambda e: "BCORNE" in e["name"]), "mxk": pick(lambda e: "MX Keys" in e["name"])}


def hypr(*args):
    r = subprocess.run(["hyprctl", *args], capture_output=True, text=True, timeout=5)
    return r.stdout


def monitor():
    try:
        mons = json.loads(hypr("-j", "monitors") or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    for m in mons:
        if m.get("focused"):
            return m
    return None


def want_geometry(size):
    """(x, y, w, h) in compositor units: the window's size, centred on the focused monitor."""
    m = monitor()
    if not m:
        return None
    sc = m.get("scale") or 1
    w, h = size
    mw, mh = int(m["width"] / sc), int(m["height"] / sc)
    return m["x"] + (mw - w) // 2, m["y"] + (mh - h) // 2, w, h, sc


def place_loop(size, stop):
    """Whenever the stage window exists, make it floating, the right size and at the right place (a closed and re-opened panel is a new window)."""
    while not stop.is_set():
        try:
            g = want_geometry(size)
            for c in json.loads(hypr("-j", "clients") or "[]"):
                if c.get("title") != TITLE or not g:
                    continue
                ad = "address:" + c["address"]
                x, y, w, h, _ = g
                if not c.get("floating"):
                    hypr("dispatch", "setfloating", ad)
                if list(c["size"]) != [w, h]:
                    hypr("dispatch", "resizewindowpixel", f"exact {w} {h},{ad}")
                if list(c["at"]) != [x, y]:
                    hypr("dispatch", "movewindowpixel", f"exact {x} {y},{ad}")
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            pass
        stop.wait(0.4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="1130x806")
    ap.add_argument("--offscreen", action="store_true")
    ap.add_argument("--capture", action="store_true", help="never place the window with hyprctl: the caller owns its workspace and fullscreen")
    ap.add_argument("--selftest", default="")
    ap.add_argument("--pages", type=int, default=-1, help="with --selftest: how many pages to open and save (default all, 0 = only list the devices)")
    a = ap.parse_args()
    size = tuple(int(x) for x in a.size.split("x"))
    offscreen = a.offscreen or bool(a.selftest)
    if not offscreen and not (os.environ.get("WAYLAND_DISPLAY") and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")):
        sys.exit("stage.py: no Wayland display / Hyprland session in this environment (WAYLAND_DISPLAY, HYPRLAND_INSTANCE_SIGNATURE). Run it on the desk, or --selftest for the software raster.")
    shots = os.path.abspath(a.selftest) if a.selftest else ""
    if shots:
        os.makedirs(shots, exist_ok=True)
    def term(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, term)
    d = tempfile.mkdtemp(prefix="rigset-stage.", dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
    pr = None
    stop = threading.Event()
    try:
        build(d, offscreen)
        open(f"{d}/shell.qml", "w").write(STAGE_QML.replace("@@SHOTS@@", shots).replace("@@FOCUS@@", f"{d}/focus").replace("@@TOUR@@", str(a.pages if shots else -2)))
        pr = subprocess.Popen(["quickshell", "-p", f"{d}/shell.qml"], env=env_for(d, offscreen), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        devs = {}
        log = []
        for line in pr.stdout:
            line = re.sub(r"\x1b\[[0-9;]*m", "", line.rstrip("\n"))
            log.append(line)
            if "MARK ERROR" in line:
                sys.exit("stage.py: " + line.split("MARK ", 1)[1])
            if "MARK DEVICES " in line:
                devs = json.loads(line.split("MARK DEVICES ", 1)[1])
                print("DEVICES " + json.dumps(devs), flush=True)
            elif "MARK PAGE" in line or "MARK SHOT" in line:
                print(line.split("MARK ", 1)[1], flush=True)
            elif line.endswith("MARK DONE"):
                return
            elif line.endswith("MARK READY"):
                ids = classify(devs)
                if not offscreen and not a.capture:
                    threading.Thread(target=place_loop, args=(size, stop), daemon=True).start()
                print("READY pid=%d game=%s apps=orbitedit,orbitweb %s" % (pr.pid, GAME, " ".join("%s=%s" % kv for kv in ids.items())), flush=True)
                # serve until killed; the shell's own output only matters when something broke
                for rest in pr.stdout:
                    if re.search(r"(TypeError|ReferenceError)", rest):
                        print("WARN " + rest.rstrip(), file=sys.stderr, flush=True)
                return
        sys.exit("stage.py: quickshell ended before it was ready:\n" + "\n".join(log[-30:]))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if pr:
            try:
                os.killpg(pr.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            pr.wait()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
