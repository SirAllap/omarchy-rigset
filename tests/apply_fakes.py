"""Fake audio-ctl and bt-ctl for tests/test_apply_ath.py and test_apply_audio.py: no pactl, no BlueZ, no PipeWire. Each call sleeps
FAKE_MS, logs "args time" to FAKE_LOG and keeps its state in FAKE_DIR/audio.json (bt.json). FAKE_FAIL=cmd,cmd makes those commands answer ok:false."""

AUDIO = r'''#!/usr/bin/env python3
import json, os, sys, time
D = os.environ["FAKE_DIR"]; S = os.path.join(D, "audio.json")
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + " " + str(time.time()) + "\n")
if a[:1] in (["meter"], ["watch"]):
    time.sleep(25); sys.exit(0)
time.sleep(int(os.environ.get("FAKE_MS", "300")) / 1000.0)
BT = "bluez_output.AA_BB_CC_DD_EE_FF.1"
def fresh():
    prm = {"eq_on": False, "eq0": 0, "eq1": 0, "eq2": 0, "eq3": 0, "eq4": 0, "pre": 0, "bass": 0, "lim_on": True, "lim_ceil": -3, "bal": 0}
    return {"default": "alsa_out", "sinks": [
        {"name": "alsa_out", "label": "Line Out", "desc": "Line Out", "default": True, "vol": 60, "mute": False, "alc": True, "active_port": "analog-output-lineout",
         "ports": [{"n": "analog-output-lineout", "d": "Line Out"}, {"n": "analog-output-headphones", "d": "Headphones"}]},
        {"name": "usb_sink", "label": "USB DAC", "desc": "USB DAC", "default": False, "vol": 40, "mute": False},
        {"name": BT, "label": "ATH-M50xBT2", "desc": "ATH-M50xBT2", "default": False, "vol": 50, "mute": False}],
        "autosw": False,
        "chain": {"ok": True, "active": False, "default": False, "target": "", "preset": "flat", "presets": ["flat", "gaming", "music", "movie", "voice_clarity"], "params": prm,
                  "lock": {"device": "", "bluetooth": False, "shape": False, "locked": False}, "bypassed": False, "lv2": {"present": True}}}
try: s = json.load(open(S))
except Exception: s = fresh()
def save(): json.dump(s, open(S, "w"))
def out(o): print(json.dumps(o)); sys.exit(0)
def status():
    for x in s["sinks"]: x["default"] = x["name"] == s["default"]
    return {"ok": True, "default": s["default"], "sinks": s["sinks"], "jack": {"plugged": True}, "chain": s["chain"], "autoswitch": {"active": s["autosw"]}}
fail = [f for f in os.environ.get("FAKE_FAIL", "").split(",") if f]
if a and (a[0] in fail or (len(a) > 1 and a[0] + " " + a[1] in fail)):
    out({"ok": False, "error": "write failed"})
c = a[0] if a else "status"
ch = s["chain"]
if c == "status": out(status())
if c == "vol":
    for x in s["sinks"]:
        if x["name"] == a[1]: x["vol"] = int(a[2])
    save(); out(status())
if c == "mute":
    for x in s["sinks"]:
        if x["name"] == a[1]: x["mute"] = a[2] == "on"
    save(); out(status())
if c == "default": s["default"] = a[1]; save(); out(status())
if c == "port":
    for x in s["sinks"]:
        if x["name"] == a[1]: x["active_port"] = a[2]
    save(); out(status())
if c == "autoswitch": s["autosw"] = a[1] == "on"; save(); out(status())
if c == "chain":
    sub = a[1]
    if sub == "preset": ch["preset"] = a[2]; save(); out(ch)
    if sub == "set":
        for kv in a[2:]:
            k, x = kv.split("=", 1); ch["params"][k] = (x == "on") if x in ("on", "off") else float(x)
        ch["preset"] = "custom"; save(); out(ch)
    if sub == "on": ch["active"] = ch["default"] = True; ch["target"] = a[2] if len(a) > 2 else s["default"]; save(); out(ch)
    if sub == "off": ch["active"] = ch["default"] = False; save(); out(ch)
    if sub == "shape": ch["lock"]["shape"] = a[2] == "on"; ch["lock"]["locked"] = ch["lock"]["bluetooth"] and a[2] != "on"; save(); out(ch)
    out(ch)
out({"ok": True})
'''

BT = r'''#!/usr/bin/env python3
import json, os, sys, time
D = os.environ["FAKE_DIR"]; S = os.path.join(D, "bt.json")
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + " " + str(time.time()) + "\n")
time.sleep(int(os.environ.get("FAKE_MS", "300")) / 1000.0)
try: s = json.load(open(S))
except Exception: s = {"codec": "ldac", "q": "auto", "low": False}
def out(o): print(json.dumps(o)); sys.exit(0)
fail = [f for f in os.environ.get("FAKE_FAIL", "").split(",") if f]
if a and a[0] in fail: out({"ok": False, "error": "write failed"})
c = a[0] if a else "status"
if c == "codec": s["codec"] = a[2]
if c == "ldac": s["q"] = a[2]
if c == "lowlat": s["low"] = a[2] == "on"
json.dump(s, open(S, "w"))
L = {"ldac": "LDAC", "aac": "AAC", "sbc": "SBC"}
out({"ok": True, "address": a[1] if len(a) > 1 else "", "active": s["codec"], "active_label": L[s["codec"]], "codecs": [{"id": k, "label": v, "active": k == s["codec"]} for k, v in L.items()],
     "ldac": {"offered": True, "quality": s["q"], "options": ["auto", "hq", "sq", "mq"]}, "lowlat": {"target": "sbc", "on": s["low"]}, "latency_ms": 0, "battery": 80})
'''
