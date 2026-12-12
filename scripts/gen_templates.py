#!/usr/bin/env -S python3 -I
"""Writes templates/<kit>/ for every kind of device from ONE source (this file), so the kits stay identical in frame and rules.
Run from anywhere:  python3 scripts/gen_templates.py        (tests/test_templates_in_sync.py fails if the folders drift)

Each kit is derived from a page we already ship (SOURCE below): the same tabs, the same feature sections, the same frame and metrics, built
from the same components (MxSlider, ASlider, Seg, Tog, EqBox, DeviceFrame switcher, InfoRows). A feature section is an OPTIONAL block: the helper's
`read` answer lists the features the device has (`features`), a block whose feature is missing is hidden and leaves no gap.
Each kit: TemplatePage.qml, template-ctl (fake helper stub), all-tile.snippet.js, i18n.en.json, i18n.es.json, TODO.md, test_template.py, requirements.template.json. Fake names only (Acme)."""
import json
import os

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
OUT = os.path.join(ROOT, "templates")

ES = {"Saved": "Guardado", "Display": "Pantalla", "DEVICE": "DISPOSITIVO", "Device": "Dispositivo", "Read from the device": "Leído del dispositivo",
      "Model": "Modelo", "Connection": "Conexión", "Vendor : product": "Fabricante : producto", "on": "sí", "off": "no", "Battery": "Batería",
      "Profile": "Perfil", "Host": "Anfitrión", "This PC": "Este PC", "Mode": "Modo"}


def seg(verb, label, opts, value=None):
    return dict(t="seg", verb=verb, label=label, opts=opts, h=34, default=opts[0][1] if value is None else value)


def tog(verb, label, default=0):
    return dict(t="tog", verb=verb, label=label, h=34, default=default)


def slider(verb, label, lo, hi, step=1, default=None):
    return dict(t="slider", verb=verb, label=label, lo=lo, hi=hi, step=step, h=34, default=lo if default is None else default)


def ruler(verb, lo, hi, step, ticks, log=False, default=None):
    return dict(t="ruler", verb=verb, label="", lo=lo, hi=hi, step=step, ticks=ticks, log=log, h=70, default=lo if default is None else default)


def presets(verb, values, default=None):
    return dict(t="presets", verb=verb, label="", values=values, h=54, default=values[0] if default is None else default)


def lst(key, rows, title=""):
    return dict(t="list", verb=key, label=title, rows=rows, h=38 * len(rows), default=rows)


def eq(prefix="eq", curve=52):
    return dict(t="eq", verb=prefix, label="Equaliser", curve=curve, h=curve + 80, default=0)


def codec():
    """The codec controls of any Bluetooth headphones: the ONE shared qml/BtCodecRow.qml (chips from the card's profiles, LDAC quality, low delay,
    a codec another device holds). Driven by helpers/bt-ctl, not by the kit's helper, so it adds no verb to the stub."""
    return dict(t="codec", verb="codec", label="", h=150, default=0)


def tab(icon, name, blocks, meta="", info=None, src=""):
    return dict(icon=icon, name=name, blocks=blocks, meta=meta, info=info, src=src)


def info_tab(rows, src=""):
    return dict(icon="chip", name="Device", blocks=[], meta="Read from the device", info=rows, src=src)


# kit -> spec. src = the page we already ship that the kit comes from.
KITS = {
    "mouse-gaming": dict(
        rk="mouse", title="Acme Gaming Mouse", link="usb", num="dpi", unit="DPI", battery=True, source="qml/CardView.qml (the gaming mouse page)", sib="gaming mouse page (CardView)",
        what="gaming mouse: DPI stages, report rate, onboard profiles, buttons, games",
        switcher=dict(verb="profile", values=[1, 2, 3, 4], ic=["mouse"] * 4, labels=["Profile 1", "Profile 2", "Profile 3", "Profile 4"], readonly=False, src="the 4 profile pills of the gaming mouse page"),
        perf=True,     # tab 0 is qml/PerfControls.qml, the very component of the gaming mouse page (ruler, stage strip, report rate), not a re-drawn copy
        tabs=[tab("dpi", "Performance", [ruler("dpi", 100, 25600, 50, [], True, 800),
                                         presets("stage", [400, 800, 1600, 3200, 6400], 800),
                                         seg("rate", "Report rate", [("125", 125), ("250", 250), ("500", 500), ("1000", 1000)], 1000)], src="CardView > PerfPage: PerfControls (ruler, stage strip, report rate)"),
              tab("mouse", "Buttons", [lst("buttons", [["Left", "Click"], ["Right", "Context menu"], ["Middle", "Scroll click"], ["Back", "Back"], ["Forward", "Forward"]])],
                  "Buttons reported by the mouse", src="CardView > ButtonsPage"),
              tab("layers", "Profiles & Games", [tog("autoswitch", "Per game"), lst("games", [["Game A", "Profile 2"], ["Game B", "Profile 3"]])],
                  "Profiles that follow the focused window", src="CardView > ProfilesPage"),
              info_tab([("Sensor", "sensor", "Acme S1"), ("Weight", "weight", "60 g"), ("Memory", "slots", "5 slots")], src="CardView > Device tab")],
        state=dict(battery=80), test=("dpi", 1600)),
    "mouse-productivity": dict(
        rk="mouse", title="Acme Office Mouse", link="bluetooth", num="dpi", unit="DPI", battery=True, source="qml/MxMasterPage.qml", sib="qml/MxMasterPage.qml",
        what="productivity mouse: DPI, SmartShift wheel, thumb wheel, gestures, Easy-Switch, apps",
        switcher=dict(verb="host", values=[1, 2, 3], ic=["monitor"] * 3, labels=["Host 1", "Host 2", "Host 3"], readonly=True, src="the Easy-Switch pills of MxMasterPage"),
        tabs=[tab("dpi", "Performance", [ruler("dpi", 200, 4000, 50, [(200, "200"), (400, "400"), (800, "800"), (1600, "1.6k"), (3200, "3.2k"), (4000, "4k")], True, 1600),
                                         presets("stage", [400, 800, 1600, 2400, 4000], 1600),
                                         seg("smartshift", "Wheel mode", [("Ratchet", "ratchet"), ("Free-spin", "free")]),
                                         slider("threshold", "Threshold", 1, 50, 1, 10)], src="MxMasterPage Performance: ruler, presets, SmartShift"),
              tab("mouse", "Buttons", [seg("gesture", "Gestures", [("Off", "off"), ("Desktops", "desktops"), ("Apps", "apps")]),
                                       lst("controls", [["Back", "Back"], ["Forward", "Forward"], ["Gesture", "Desktops"], ["Mode shift", "SmartShift"]])],
                  "Controls reported by the mouse", src="MxMasterPage Buttons"),
              tab("mouse", "Wheels", [tog("hires", "Smooth"), tog("invert", "Invert"), seg("thumb", "Thumb wheel", [("Scroll", "scroll"), ("Zoom", "zoom"), ("Volume", "volume")])],
                  "Scroll wheel and thumb wheel", src="MxMasterPage Wheels"),
              info_tab([("Firmware", "fw", "1.0"), ("Protocol", "proto", "HID++ 4.5")], src="MxMasterPage Device"),
              tab("layers", "Apps", [lst("apps", [["App A", "DPI 800"], ["App B", "Free-spin"]])], "Settings that follow the focused window", src="MxMasterPage Apps")],
        state=dict(battery=70), test=("dpi", 1600)),
    "keyboard-mechanical": dict(
        rk="keyboard", title="Acme Mechanical Keyboard", link="usb", num="layer", unit="LAYER", battery=False, source="qml/Q3Page.qml", sib="qml/Q3Page.qml", glance=True,
        what="mechanical keyboard with QMK/VIA: keymap, layers, lighting, macros, knob",
        switcher=None,
        tabs=[tab("kbd", "Keys", [seg("layer", "Layer", [("1", 0), ("2", 1), ("3", 2), ("4", 3)]),
                                  seg("knob", "Knob", [("Volume", "volume"), ("Scroll", "scroll"), ("Zoom", "zoom")]),
                                  tog("winlock", "Win lock"), lst("keymap", [["Esc", "Esc"], ["Caps", "Ctrl"], ["Fn + 1", "Layer 2"]])], src="Q3Page Keys (the key map overlay stays in Q3Page: KeyOverlay)"),
              tab("layers", "Layers", [lst("layers", [["Layer 1", "Base"], ["Layer 2", "Media"], ["Layer 3", "Mouse keys"], ["Layer 4", "Off"]])], "Layers stored in the keyboard", src="Q3Page Layers"),
              tab("bolt", "Lighting", [seg("effect", "Effect", [("Off", "off"), ("Solid", "solid"), ("Breathe", "breathe"), ("Rainbow", "rainbow")], "solid"),
                                       slider("brightness", "Brightness", 0, 100, 5, 60), slider("hue", "Hue", 0, 255, 5, 120)], "Lighting effect of the keys", src="Q3Page Lighting"),
              info_tab([("Layout", "layout", "ANSI"), ("Protocol", "proto", "VIA 3"), ("Firmware", "fw", "QMK")], src="Q3Page Device"),
              tab("play", "Macros", [lst("macros", [["Macro 1", "Ctrl+C"], ["Macro 2", "Ctrl+V"]])], "Macros stored in the keyboard", src="Q3Page Macros")],
        state=dict(layout="ANSI"), test=("layer", 1)),
    "keyboard-productivity": dict(
        rk="keyboard", title="Acme Office Keyboard", link="bluetooth", num="battery", unit="% BATTERY", battery=True, source="qml/MxKeysPage.qml", sib="qml/MxKeysPage.qml", glance=True,
        what="productivity keyboard: backlight, Fn keys, Easy-Switch, apps",
        switcher=dict(verb="host", values=[1, 2, 3], ic=["monitor"] * 3, labels=["Host 1", "Host 2", "Host 3"], readonly=True, src="the Easy-Switch pills of MxKeysPage"),
        tabs=[tab("kbd", "Keys", [seg("fn", "Fn keys", [("Media", "media"), ("Function", "function")]), tog("swap", "Swap Alt")], src="MxKeysPage Keys"),
              tab("bolt", "Backlight", [seg("backlight", "Backlight", [("Off", "off"), ("Auto", "auto"), ("On", "on")], "auto"), slider("level", "Level", 0, 6, 1, 3), tog("proximity", "Hands near")],
                  "Backlight of the keys", src="MxKeysPage Backlight"),
              tab("bt", "Easy-Switch", [lst("hosts", [["Host 1", "This PC"], ["Host 2", "Laptop"], ["Host 3", "Tablet"]])], "Hosts the keyboard remembers", src="MxKeysPage Easy-Switch"),
              info_tab([("Layout", "layout", "ISO"), ("Firmware", "fw", "1.0")], src="MxKeysPage Device"),
              tab("layers", "Apps", [lst("apps", [["App A", "Backlight on"], ["App B", "Fn media"]])], "Settings that follow the focused window", src="MxKeysPage Apps")],
        state=dict(battery=70, layout="ISO"), test=("fn", "function")),
    "headphones-anc": dict(
        rk="headphones", title="Acme ANC Headphones", link="bluetooth", num="battery", unit="% BATTERY", battery=True, source="qml/Xm4Page.qml", sib="qml/Xm4Page.qml",
        what="noise-cancelling headphones: listening modes, ambient level, EQ, controls",
        switcher=dict(verb="mode", values=["anc", "ambient", "off"], ic=["headphones", "waves", "hp-off"], labels=["Noise cancelling", "Ambient", "Off"], readonly=False, src="the 3 mode pills of Xm4Page (keys 1-3)"),
        tabs=[tab("note", "Sound", [slider("ambient", "Ambient", 0, 20, 1, 10), seg("preset", "EQ preset", [("Flat", "flat"), ("Bright", "bright"), ("Bass", "bass"), ("Vocal", "vocal")]), eq()],
                  src="Xm4Page Sound: ambient level, EQ preset, 5-band EQ"),
              tab("gear", "Controls", [tog("stc", "Chat"), tog("wear", "Wear sensor"), seg("touch", "Touch panel", [("Play", "play"), ("Noise", "noise"), ("Assistant", "assistant")]), tog("multipoint", "Multipoint")],
                  "What the headphones do on touch", src="Xm4Page Controls"),
              tab("bt", "Connection", [codec()], "Codec and delay", src="Xm4Page Connection: BtCodecRow (codec, LDAC quality, low delay)"),
              info_tab([("Codec", "codec", "LDAC"), ("Firmware", "fw", "1.0")], src="Xm4Page Device")],
        state=dict(battery=85), test=("mode", "ambient")),
    "headphones-plain": dict(
        rk="headphones", title="Acme Studio Headphones", link="bluetooth", num="battery", unit="% BATTERY", battery=True, source="qml/Atm50Page.qml", sib="qml/Atm50Page.qml",
        what="plain Bluetooth headphones: Rigset Output chain, EQ, codec, low latency",
        switcher=None,
        hero=False,
        flat=True,     # the Sound tab is laid out like Atm50Page: rows on their own pitch, no Column gap
        tone='pg.d.chain ? Th.athMode(Math.max(0, pg.presetValues.indexOf(pg.d.preset))) : Th.athBase',
        meta0='pg.d.chain ? Th.t("Rigset Output") + " \u00b7 " + Th.t(pg.presetLabels[Math.max(0, pg.presetValues.indexOf(pg.d.preset))]) : Th.t("Sound goes straight to the headphones")',
        raw_eyebrow=True, cap2_field="codec",
        frame_extra='    artBack: false\n    fxKind: "audio"      // the animated sound backdrop of the headphone pages\n    fxSpeed: 0.4',
        extra_values='  readonly property var presetLabels: ["Flat", "Gaming", "Music", "Movie", "Voice clarity"]',
        tabs=[tab("note", "Sound", [dict(seg("preset", "Preset", [("Flat", "flat"), ("Gaming", "gaming"), ("Music", "music"), ("Movie", "movie"), ("Voice clarity", "voice")]), pills=True),
                                    dict(tog("chain", "Rigset Output", 1), inline=True),
                                    dict(eq("eq", 260), dim="chain", below=6), dict(slider("pre", "Preamp", -12, 12, 0.5, 0), readout=True, unit="dB", dim="chain"),
                                    dict(slider("bass", "Bass boost", 0, 12, 0.5, 0), readout=True, unit="dB", dim="chain")],
                  "Rigset Output chain: preset, EQ, preamp, bass", src="Atm50Page Sound: preset pills, Rigset Output chain, 5-band EQ, preamp, bass boost"),
              tab("bt", "Connection", [codec()],
                  "Bluetooth link and codec", src="Atm50Page Connection: BtCodecRow (codec, LDAC quality, low delay)"),
              info_tab([("Latency", "latency", "190 ms"), ("Services", "services", "A2DP, AVRCP")], src="Atm50Page Device")],
        state=dict(battery=80), test=("chain", 0)),
    "microphone": dict(
        rk="mic", title="Acme Microphone", link="usb", num="gain", unit="% GAIN", battery=False, source="qml/YetiPage.qml", sib="qml/YetiPage.qml",
        what="USB microphone: input gain, profiles, voice chain, check",
        switcher=None,
        tabs=[tab("mic", "Input", [slider("gain", "Gain", 0, 100, 1, 60), tog("mute", "Mute"), seg("pattern", "Pattern", [("Cardioid", "cardioid"), ("Stereo", "stereo"), ("Omni", "omni")])],
                  src="YetiPage Input: gain, mute, pattern"),
              tab("layers", "Profiles", [seg("profile", "Profile", [("Voice", "voice"), ("Gaming", "gaming"), ("Stream", "streaming"), ("Natural", "natural")]),
                                         lst("profiles", [["Voice", "Noise cut, gate"], ["Gaming", "Noise cut, limiter"]])], "Voice profiles", src="YetiPage Profiles"),
              tab("dpi", "Voice", [tog("nr", "Noise cut"), tog("gate", "Gate"), tog("comp", "Compressor"), tog("limiter", "Limiter"), tog("voiceeq", "EQ")], "The voice chain, module by module", src="YetiPage Voice (YetiVoiceTab)"),
              tab("eye", "Check", [lst("check", [["Level", "OK"], ["Noise floor", "OK"], ["Clipping", "None"]])], "A short test of the microphone", src="YetiPage Check (YetiCheckTab)"),
              info_tab([("Card", "card", "Acme Mic"), ("Rate", "rate", "48 kHz")], src="YetiPage Device")],
        state=dict(), test=("gain", 40)),
    "monitor": dict(
        rk="monitor", title="Acme Monitor", link="display", num="brightness", unit="% BRIGHTNESS", battery=False, source="qml/MonitorPage.qml", sib="qml/MonitorPage.qml",
        what="monitor over DDC/CI: picture, colour, sound, read-only data",
        switcher=None,
        tabs=[tab("eye", "Picture", [slider("contrast", "Contrast", 0, 100, 1, 50), seg("preset", "Colour", [("Standard", "standard"), ("Warm", "warm"), ("Cool", "cool")]),
                                     seg("mode", "Mode", [("Standard", "standard"), ("Game", "game"), ("Movie", "movie")]), slider("volume", "Volume", 0, 100, 1, 30), tog("mute", "Mute")],
                  src="MonitorPage Picture: brightness, contrast, colour preset, display mode, sound"),
              tab("bolt", "Colour", [slider("gain_r", "Red", 0, 100, 1, 50), slider("gain_g", "Green", 0, 100, 1, 50), slider("gain_b", "Blue", 0, 100, 1, 50)],
                  "Colour gain, one DDC/CI code each", src="MonitorPage Advanced colour"),
              info_tab([("Input", "input", "DisplayPort 1"), ("Signal", "signal", "3840x2160 60 Hz"), ("DDC/CI", "ddc", "2.1")], src="MonitorPage Device (read only)")],
        state=dict(brightness=70), test=("contrast", 40)),
    "generic": dict(
        rk="other", title="Acme Device", link="usb", num="battery", unit="% BATTERY", battery=True, source="qml/DevPage.qml", sib="qml/DevPage.qml",
        what="any other device: battery, connection, one switch",
        switcher=None,
        tabs=[tab("bat", "Status", [tog("led", "Power LED", 1)], src="DevPage overview"), info_tab([("Firmware", "fw", "1.0")], src="DevPage Device")],
        state=dict(battery=60), test=("led", 0)),
}

PAGE = r'''import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE @@KIT@@: @@WHAT@@.
// Derived from @@SOURCE@@ (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
// qml/<Vendor><Model>Page.qml and fill the TODO marks (TODO.md here, docs/wiring.md).
// Every feature section is an OPTIONAL block: it shows only when the helper's `read` lists its name in `features`; a hidden block leaves no gap.
// Built only from the shared kit (qml/Kit*.qml): every control has the same states (idle / applying / saved / failed + Retry / disabled / absent) on every device;
// the page only passes values and the write function put(). Rules baked in: it never writes on open (a write goes through put(): ignored in the first 500 ms and for a device that is not there);
// it exists only while the device answers (present); every string goes through Th.t().
Item {
  id: pg
  property var e: ({})                 // the device-list entry: { id, kind, name, link }
  property bool active: false          // the panel is open on this page
  property int tab: 0
  // TODO(helper): the name of your helper in helpers/ (a copy of template-ctl). The tests point this at the stub.
  property string helper: Th.helper("TODO-ctl")
  width: FrameMetrics.cardW; height: FrameMetrics.cardH

  readonly property var tabs: [ @@TABS@@ ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
@@KEYFN@@
@@TONE@@
  readonly property string linkText: e.link === "bluetooth" ? "Bluetooth" : (e.link === "display" ? Th.t("Display") : "USB")
  readonly property string linkIcon: e.link === "bluetooth" ? "bt" : (e.link === "display" ? "monitor" : "usb")

  // ---- state: the last answer of `read`. present = the device answered; when it stops answering the page is not shown.
  property var d: ({})
  property bool loaded: false
  property string error: ""
  readonly property bool present: loaded
  // a feature block shows only when the device reports it
  function has(f) { return present && Array.isArray(d.features) && d.features.indexOf(f) >= 0 }
  property double openedAt: 0
  readonly property var meta: ["ok", "set", "error", "code", "features"]
  HelperQueue { id: hq; helper: pg.helper; timeout: 20000 }
  // The ONE applying state of the page (idle / applying / saved / failed + Retry): the kit rows and the keys below drive it, nothing else does.
  ApplyState { id: apState }
  readonly property var ap: apState
  // Opening the page only READS. Never put a `set` here.
  onActiveChanged: if (active) { openedAt = Date.now(); read() }
  function read() {
    hq.run(["read"], function(r) {
      if (r.ok) { d = r; loaded = true; error = "" }
      else { loaded = false; d = ({}); error = Th.err(r) }
    })
  }
  // The write function the kit rows call: write(name, value, done). Returns false when it refuses (nothing is sent); done(ok, message) when the device answered.
  // It is the ONLY place a `set` is sent: ignored in the first 500 ms and for a device that is not there. The helper answers with the value read back.
  function put(name, v, done) {
    if (!active || !present || Date.now() - openedAt < 500) return false
    hq.run(["set", name, String(v)], function(r) {
      if (r.ok) { const n = Object.assign({}, d); for (const k in r) if (meta.indexOf(k) < 0) n[k] = r[k]; d = n; if (done) done(true, "") }
      else { if (done) done(false, Th.err(r)) }
    }, { write: true })
    return true
  }
  // A write that does not come from a kit row (a key): same states, same flow.
  function ask(name, v) { return KF.send(ap, name, function(val, done) { return pg.put(name, val, done) }, v) }
@@VALUES@@
  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "@@TITLE@@").toUpperCase()
    cap2: @@CAP2@@   // TODO(caption)
@@STATUS@@
@@SWITCHER@@
    hints: @@HINTS@@
@@GLANCE@@
    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: @@LISTMODE@@
    eyebrow: [ @@EYE0@@@@EYEBROWS@@ ][pg.tab]
    eyebrowMeta: [ @@META0@@@@METAS@@ ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
@@NUMBER@@
@@BODY@@
  }
@@AFTER@@}
'''

STUB = r'''#!/usr/bin/env python3
"""template-ctl: FAKE helper stub for @@WHAT@@. Copy it to helpers/<name>-ctl and replace the fake parts (TODO).
One JSON line out, in the common.py shape: {"ok": true, ...} or {"ok": false, "error": "...", "code": "..."} (code from common.fail).

  template-ctl detect              {ok, found}      is the device there? Read only. Presence rule: found false = the device has no tile and no page.
  template-ctl read                {ok, features, <state>}  read only. `features` lists the sections this device has; the page hides the others.
                                   Fails with code no_device when the device does not answer.
  template-ctl set <name> <value>  {ok, set, <state>}  writes ONE setting, reads it back, answers the value read back.
  template-ctl serve               persistent mode (common.serve): one JSON request per line.

Rules for the real helper: never firmware / DFU / factory reset / pairing; read before write; one write per user action;
nothing runs a write at start-up. Test switches (stub only): STUB_OFF=1 = the device is off, STUB_LOG=<file> = log every call.
"""
import json
import os
import sys

here = os.path.dirname(os.path.realpath(__file__))
for p in (here, os.path.join(here, "..", "..", "helpers"), os.path.join(here, "..", "..", "..", "helpers")):    # in helpers/, in templates/<kit>/, or a fixture
    if os.path.exists(os.path.join(p, "common.py")):
        sys.path.insert(0, p)
        break
import common  # noqa: E402
from common import fail, out  # noqa: E402

# TODO(read): the real state comes from the device. These fake values only let the page and the tests run.
STATE0 = @@STATE@@
# TODO(read): `features` = the sections this device really has. Drop a name and its block disappears from the page.
FEATURES = @@FEATURES@@
# TODO(write): one entry per setting the page may write: name -> list of allowed values, or {"min": a, "max": b}. Anything else is refused.
SETTINGS = @@SETTINGS@@
STATE_FILE = os.path.join(common.STATE_DIR, "template-stub-@@KIT@@.json")


def _log(args):
    if os.environ.get("STUB_LOG"):
        with open(os.environ["STUB_LOG"], "a") as f:
            f.write(" ".join(args) + "\n")


def _state():
    try:
        with open(STATE_FILE) as f:
            return dict(STATE0, **json.load(f))
    except (OSError, ValueError):
        return dict(STATE0)


def _off():
    return os.environ.get("STUB_OFF") == "1"


def _allowed(name, val):
    a = SETTINGS[name]
    if isinstance(a, dict):
        return isinstance(val, int) and a["min"] <= val <= a["max"]
    return val in a


def dispatch(args):
    args = list(args)
    _log(args)
    cmd = args[0] if args else ""
    if cmd == "detect":
        return {"ok": True, "found": not _off()}
    if cmd == "read":
        if _off():
            return fail("device not found")
        return dict(_state(), ok=True, features=FEATURES)
    if cmd == "set":
        if len(args) != 3:
            return fail("usage: set <name> <value>")
        if _off():
            return fail("device not found")
        name, raw = args[1], args[2]
        if name not in SETTINGS:
            return fail("unknown setting: %s" % name)
        val = int(raw) if raw.lstrip("-").isdigit() else raw
        if not _allowed(name, val):
            return fail("bad value for %s: %s" % (name, raw))
        st = _state()
        st[name] = val                       # TODO(write): send it to the device here, then read it back
        try:
            common.ensure_state_dir()
            with open(STATE_FILE, "w") as f:
                json.dump({k: st[k] for k in SETTINGS}, f)
        except OSError:
            pass
        return dict(st, ok=True, set=name, features=FEATURES)
    return fail("unknown command: %s" % cmd)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        common.die_with_parent()
        common.serve(dispatch)
        return
    res = dispatch(sys.argv[1:])
    out(res, code=0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
'''

TILE = r'''// All tile entry for @@WHAT@@. The All bento draws one tile per entry of Devices.list (qml/Devices.qml) with detected true.
// Presence rule: add the entry ONLY while the helper's `detect` says found. Off = no entry = no tile, no rail pill, no page.
// 1) qml/Devices.qml, command of `proc`: append   printf '\\n@@@\\n'; timeout 20 python3 -I "$N" detect 2>/dev/null   and pass Th.helper("<name>-ctl") as $N
//    (the next free part number, K below; the monitor is part 5).
// 2) qml/Devices.qml, parseDevices(), next to the monitor block:
//
//    let ac = null
//    try { ac = JSON.parse(String(parts.length > K ? parts[K] : "{}").trim() || "{}") } catch (x) { ac = null }
//    if (ac && ac.found) out.push({ id: "acme-@@KIT@@", name: "@@TITLE@@", short: "@@TITLE@@", kind: "@@RK@@", link: "@@LINK@@", detected: true })
//
//    TODO: id = a slug of the model (stable), name = what the device calls itself, short = the tile title. Add the kind to `rank` if it is new.
// 3) qml/AllHome.qml, info(e, size): the tile shows a big text and a sub line. Add a branch only if the default (name + link) is not enough:
//
//    } else if (e.id === "acme-@@KIT@@") {
//      r.big = e.short; r.sub = r.connText
//    }
//
// 4) The page routing (qml/RigsetPanel.qml): one line, like the others:  Acme@@CLS@@Page { id: acmepage; y: 56; visible: root.isAcme; active: visible && root.opened; e: root.curDev }
//    plus `isAcme` (curDev.id === "acme-@@KIT@@"), the term in pageView, and `!root.isAcme` in the DevRoute visible line.
//    The page's `present` stays false until the helper answered, so a stale page never shows data of a device that left.
'''

TODO = r'''# Wiring kit: @@KIT@@

For: @@WHAT@@. Derived from `@@SOURCE@@` (the page we already ship that works): same tabs, frame and components.
Open that page next to the kit when you fill it: the real layout and the real behaviour are there.

Copy list (from the plugin root, `<Vendor><Model>` = your device, e.g. `AcmeBuds`):

| From | To |
|------|----|
| `templates/@@KIT@@/TemplatePage.qml` | `qml/<Vendor><Model>Page.qml` (add it to `qml/qmldir`) |
| `templates/@@KIT@@/template-ctl` | `helpers/<name>-ctl` (`chmod +x`; it imports `common.py` next to it) |
| `templates/@@KIT@@/all-tile.snippet.js` | follow it in `qml/Devices.qml`, `qml/AllHome.qml`, `qml/RigsetPanel.qml` |
| `templates/@@KIT@@/i18n.en.json`, `i18n.es.json` | merge into `i18n/en.json`, `i18n/es.json` |
| `templates/@@KIT@@/test_template.py` | `tests/test_<name>_page.py` (point `PAGE` and `STUB` at your files) |
| `templates/@@KIT@@/requirements.template.json` | `helpers/<id>.requirements.json` (**required**: what the host needs for this device; `"requirements": []` says "nothing". Format: `docs/requirements.md`) |

## Feature blocks (optional: the helper's `features` list decides which show)

| Tab | Block (feature) | Stub verb | Comes from |
|-----|-----------------|-----------|------------|
@@BLOCKS@@

For each block your device really has: keep its name in `FEATURES` of the stub and make `read` and `set` real. For each it has not: remove the name
from `FEATURES` (the block hides) and, when you are sure, delete the block from the page. A block must be backed by a real read and a real write; never fake one.

## TODO marks (grep `TODO` in the copy; these are all of them)

| Mark | Where | What to fill |
|------|-------|--------------|
| `TODO(helper)` | page | the helper name: `Th.helper("<name>-ctl")` |
| `TODO(read)` | stub `STATE0`, `FEATURES` | what the real device reports; keep the keys, or change the page `d.<key>` reads to match; hero numeral key (`@@NUM@@`) |
| `TODO(write)` | stub `SETTINGS`, `dispatch` | the real write for each setting, then the read-back |
| `TODO(keys)` | page `key(k)` | shortcuts, if any |
| `TODO(photo)` | `qml/DevArt.qml` | one line: a photo of this model that you own or are licensed to use (`Th.asset(...)`) |
| `TODO(caption)` | page `cap2` | the line under the photo |

## Rules (the tests check them)

1. Opening the page never writes. Only `put()` sends a `set`, and only from a user action (the kit rows call it).
2. The page and the tile exist only while the device answers. Off = not shown.
3. No scroll, no overlapping text, no cut text; the kicker sits at `FrameMetrics.eyebrowY` on every tab.
4. Every string goes through `Th.t("English text")`; add it to `i18n/en.json` and `i18n/es.json`.
5. Colours and sizes come from `Th` and `FrameMetrics`. No literals.
6. The helper never sends firmware, DFU, factory reset or pairing commands. Read first, write one setting, read it back.

## Done check

`python3 -m unittest tests/test_<name>_page.py` green, then render your page and `@@SIB@@` with
`tests/render_pages.py` and compare them side by side: same frame, same y of kicker, rows and footer keys.
'''

TEST = r'''"""Template tests for @@KIT@@: load, no overlap, no scroll, no write on open, absent when off. All on the fake stub.
Copy to tests/test_<name>_page.py and point PAGE and STUB at your page and helper (keep SPEC)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "_lib"))
import harness  # noqa: E402

PAGE = os.path.join(HERE, "TemplatePage.qml")
STUB = os.path.join(HERE, "template-ctl")
SPEC = @@SPEC@@


class TemplateKit(harness.Kit):
    page, stub, spec = PAGE, STUB, SPEC


if __name__ == "__main__":
    unittest.main()
'''


PERF = r"""
  // ---- Performance: the controls of the gaming mouse page (qml/PerfControls.qml: ruler with stage dots and +/-, stage strip with numbers and star, report rate and its note).
  // PerfControls reads a Store; this adapter gives it the same members from the helper's `read` and sends every change through ask() (the kit's applying / saved / failed states).
  readonly property var stageValues: [400, 800, 1600, 3200, 6400]
  readonly property var rateValues: [125, 250, 500, 1000]
  readonly property var swValues: [1, 2, 3, 4]
  QtObject {
    id: perf
    property bool dragging: false
    property int dragDpi: 0
    property int stage: 0
    readonly property int want: pg.stageValues.indexOf(pg.d.stage)
    onWantChanged: if (want >= 0) stage = want
    readonly property bool held: dragging || pg.ap.state("dpi") === "applying"
    readonly property int dpi: held ? dragDpi : Math.round(pg.d.dpi || 0)
    readonly property var stages: { const a = pg.stageValues.slice(); if (dpi > 0 && stage >= 0 && stage < a.length) a[stage] = dpi; return a }
    readonly property int cur: pg.d.profile > 0 ? pg.d.profile - 1 : -1
    readonly property int slotCount: parseInt(pg.d.slots) > 0 ? parseInt(pg.d.slots) : 5
    readonly property int rate: pg.d.rate > 0 ? Math.round(1000 / pg.d.rate) : 1
    readonly property string meta: Th.t("Onboard slot %1 / %2").arg((cur >= 0 ? cur : 0) + 1).arg(slotCount) + "  " + Th.t("Stage %1 / 5").arg(stage + 1)
    function clamp(v) { return Math.max(100, Math.min(25600, Math.round(v / 50) * 50)) }
    function previewDpi(v) { }
    function dragTo(v) { dragging = true; dragDpi = clamp(v) }
    function commitDpi() { if (!dragging) return; dragging = false; if (!pg.ask("dpi", dragDpi)) dragDpi = Math.round(pg.d.dpi || 0) }
    function nudge(dd) { dragDpi = clamp((dpi > 0 ? dpi : 800) + dd); dragging = true; commitDpi() }
    function setStage(i) { if (i < 0 || i >= pg.stageValues.length) return; stage = i; pg.ask("stage", pg.stageValues[i]); if (pg.has("dpi")) pg.ask("dpi", pg.stageValues[i]) }
    function setRate(ms) { pg.ask("rate", Math.round(1000 / ms)) }
  }
"""
AFTER = r"""
  // the Performance controls sit over the frame at the column's own origin (the same place as on the gaming mouse page)
  PerfControls {
    x: FrameMetrics.colX
    visible: pg.tab === 0 && pg.has("dpi")
    st: perf
    c: pg.tone
  }
  // a failed write: red ring on the control and a Retry pill (the idle / applying / saved look is the source page's own: "Saving…" / "Saved" next to the numeral)
  Repeater {
    model: [ { k: "dpi", y: 352, h: 110 }, { k: "stage", y: 480, h: 54 }, { k: "rate", y: 578, h: 34 } ]
    Item {
      required property var modelData
      x: FrameMetrics.colX; y: modelData.y; width: 600; height: modelData.h; visible: pg.tab === 0
      ApplyMark { state: pg.ap.state(parent.modelData.k) === "failed" ? "failed" : ""; message: pg.ap.msg(parent.modelData.k); radius: 14; onRetry: pg.ap.retry(parent.modelData.k) }
    }
  }
  // "?": what this page answers to
  property bool keysOverlay: false
  KitKeys { shown: pg.keysOverlay; rows: [ [Th.t("Switch profile"), "1 - 4"], [Th.t("Next section"), "Tab"], [Th.t("All keys"), "?"] ]; onClosed: pg.keysOverlay = false }
"""


def q(s):
    return json.dumps(s, ensure_ascii=False)


def vals_name(verb):
    return verb + "Values"


def block_qml(b):
    """QML of one optional block, inside a Column. Built ONLY from the shared kit (qml/Kit*.qml): the page passes values and the write function.
    Absent (the device does not report the feature) = nothing drawn, no gap; disabled = the device is not answering."""
    v, t = b["verb"], b["t"]
    common = 'key: "%s"; ap: pg.ap; write: pg.put; absent: !pg.has("%s"); disabled: !pg.present' % (v, v)
    if b.get("dim"):
        common += '; opacity: pg.d.%s ? 1 : 0.6' % b["dim"]       # the chain is off: the rows show that they will apply later
    if t == "codec":
        return ('        // the shared codec controls (qml/BtCodecRow.qml, helpers/bt-ctl): pass the address and keep the last status; never copy its rows\n'
                '        BtCodecRow { id: codecRow; address: pg.e.address || ""; active: pg.active; tone: pg.tone; bt: pg.bt; onUpdated: function(r) { pg.bt = r } }')
    if t == "seg" and b.get("pills"):
        return ('        KitPills { %s\n'
                '          model: [%s]; values: pg.%s; value: pg.d.%s }' % (common, ", ".join('Th.t("%s")' % l for l, _ in b["opts"]), vals_name(v), v))
    if t == "seg":
        return ('        KitSegRow { label: Th.t("%s"); %s\n'
                '          model: [%s]; values: pg.%s; value: pg.d.%s }' % (b["label"], common, ", ".join('Th.t("%s")' % l for l, _ in b["opts"]), vals_name(v), v))
    if t == "tog":
        return '        KitToggleRow { label: Th.t("%s"); %s; tone: pg.tone; value: pg.d.%s%s }' % (b["label"], common, v, "; inline: true" if b.get("inline") else "")
    if t == "slider":
        return ('        KitSliderRow { label: Th.t("%s"); %s\n'
                '          from: %s; to: %s; step: %s; tone: pg.tone; value: pg.d.%s%s }' % (b["label"], common, b["lo"], b["hi"], b["step"], v, '; readout: true; unit: "%s"' % b["unit"] if b.get("readout") else ""))
    if t == "ruler":
        ticks = ", ".join('{ v: %s, t: "%s" }' % (a, c) for a, c in b["ticks"])
        return ('        KitRuler { %s\n'
                '          from: %s; to: %s; step: %s; log: %s; tone: pg.tone; value: pg.d.%s\n'
                '          ticks: [ %s ] }' % (common, b["lo"], b["hi"], b["step"], "true" if b["log"] else "false", v, ticks))
    if t == "presets":
        return '        KitStagePicker { %s; tone: pg.tone; values: pg.%s; value: pg.d.%s }' % (common, vals_name(v), v)
    if t == "list":
        return '        InfoRows { visible: pg.has("%s"); rows: pg.d.%s || [] }' % (v, v)
    if t == "eq":
        return ('        KitEq { %s\n'
                '          prefix: "%s"; curveH: %s;%s tone: pg.tone; bands: pg.bandSpec; sig: pg.eqSig; eqOn: pg.d.%s_on\n'
                '          gains: [pg.d.%s0, pg.d.%s1, pg.d.%s2, pg.d.%s3, pg.d.%s4] }' % (common, v, b["curve"], " below: %d;" % b["below"] if b.get("below") else "", v, v, v, v, v, v))
    raise ValueError(t)


def build(kit, s):
    blocks = [b for t_ in s["tabs"] for b in t_["blocks"]]
    hero = s.get("hero", True)
    # ---- page
    values = []
    for b in blocks:
        if b["t"] in ("seg", "presets"):
            vals = [v for _, v in b["opts"]] if b["t"] == "seg" else b["values"]
            values.append("  readonly property var %s: %s" % (vals_name(b["verb"]), q(vals)))
    if any(b["t"] == "codec" for b in blocks):
        values.append("  property var bt: null    // the last helpers/bt-ctl status, fed back by BtCodecRow")
    if any(b["t"] == "eq" for b in blocks):
        values.append('  readonly property var bandSpec: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }]')
        values.append('  readonly property string eqSig: [d.eq_on, d.eq0, d.eq1, d.eq2, d.eq3, d.eq4].join("|")')
    perf = s.get("perf", False)
    sw = s["switcher"]
    keyfn = "  // TODO(keys): digit and letter shortcuts of the panel land here (call ask() from them, like a click; ask() runs the same applying / saved / failed states). No keys: leave empty.\n  function key(k) { }"
    switcher = ""
    hints = '[ { k: "Tab", t: "section" } ]'
    if s.get("extra_values"):
        values.append(s["extra_values"])
    if perf:
        values = [PERF]       # stageValues, rateValues, swValues and the adapter of PerfControls
    if sw:
        if not perf:
            values.append("  readonly property var swValues: %s" % q(sw["values"]))
        n = len(sw["values"])
        items = ", ".join('{ ic: "%s", n: Th.t("%s"), tc: Th.mode(%d), num: %d, on: pg.present && pg.d.%s === pg.swValues[%d] }' % (sw["ic"][i], sw["labels"][i], i, 0 if sw["readonly"] else i + 1, sw["verb"], i) for i in range(n))
        switcher = "    // %s (the same pills, the same call)\n    switcher: [ %s ]\n" % (sw["src"], items)
        if sw["readonly"]:
            switcher += "    switchReadOnly: true"
        else:
            switcher += "    onSwitchPick: function(i) { pg.ask(\"%s\", pg.swValues[i]) }" % sw["verb"]
            keyfn = ('  // digit keys pick a pill, like the source page; TODO(keys): more shortcuts\n'
                     '  function key(k) { const i = parseInt(k) - 1; if (i >= 0 && i < swValues.length) ask("%s", swValues[i]) }' % sw["verb"])
            hints = '[ { k: "1-%d", t: "%s" }, { k: "Tab", t: "section" } ]' % (n, sw["verb"])
            if perf:
                keyfn = ('  // digit keys pick a pill, "?" lists the keys (like the source page); TODO(keys): more shortcuts\n'
                         '  function key(k) { if (k === "?") { keysOverlay = !keysOverlay; return } const i = parseInt(k) - 1; if (i >= 0 && i < swValues.length) ask("%s", swValues[i]) }' % sw["verb"])
                hints = '[ { k: "1-%d", t: "%s" }, { k: "Tab", t: "section" }, { k: "?", t: "all keys" } ]' % (n, sw["verb"])
    if s["battery"]:
        status = ('    // TODO(read): battery. statusKind "battery" shows the pill with the percent; a device without battery uses "chip".\n'
                  '    statusKind: pg.present && pg.d.battery !== undefined ? "battery" : "chip"\n'
                  '    batteryPct: pg.present && pg.d.battery !== undefined ? pg.d.battery : -1\n'
                  '    statusIcon: pg.linkIcon\n    statusText: pg.linkText\n    statusTone: Th.good')
    else:
        status = '    statusKind: "chip"\n    statusIcon: pg.linkIcon\n    statusText: pg.linkText\n    statusTone: pg.present ? Th.good : Th.mu'
    glance = s.get("frame_extra", "")
    if s.get("glance"):
        glance = ('    // keyboards: the "At a glance" card under the photo, [{ k, v, tone }]\n'
                  '    glance: [ { k: Th.t("Layout"), v: pg.present ? String(pg.d.layout || "–") : "–" }, { k: Th.t("Battery"), v: pg.present && pg.d.battery !== undefined ? pg.d.battery + " %" : "–" } ]')
    eyes = "".join(', Th.t("%s")' % t_["name"].upper() for t_ in s["tabs"][1:])
    metas = "".join(', Th.t("%s")' % (t_["meta"] or t_["name"]) for t_ in s["tabs"][1:])
    body = []
    for i, t_ in enumerate(s["tabs"]):
        if t_["info"] is not None:
            rows = ['          [Th.t("Model"), pg.e.name || "–"],', '          [Th.t("Connection"), pg.linkText],']
            for lab, key, _ in t_["info"]:
                rows.append('          [Th.t("%s"), pg.present && pg.d.%s !== undefined ? String(pg.d.%s) : "–"],' % (lab, key, key))
            rows.append("          // TODO(read): more facts the helper reads (firmware, serial...). Read only.")
            rows.append('          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]')
            body.append('    // ---- tab %d: %s (%s)\n    Item {\n      visible: pg.tab === %d; width: 600; height: FrameMetrics.listRow(%d)\n      InfoRows {\n        y: FrameMetrics.listRow(0)\n        rows: [\n%s\n        ]\n      }\n    }'
                        % (i, t_["name"], t_["src"], i, len(rows) + 1, "\n".join(rows)))
        elif perf and i == 0:
            continue       # drawn by PerfControls over the frame (see @@AFTER@@)
        else:
            y = "FrameMetrics.row(0)" if (i == 0 and hero) else ("0" if (i == 0 and s.get("flat")) else "FrameMetrics.listRow(0)")
            body.append('    // ---- tab %d: %s (from %s)\n    Item {\n      visible: pg.tab === %d; width: 600; height: col%d.y + col%d.height + 8\n      Column {\n        id: col%d\n        y: %s; width: 600; spacing: %d\n%s\n      }\n    }'
                        % (i, t_["name"], t_["src"], i, i, i, i, y, 0 if (i == 0 and s.get("flat")) else 16, "\n".join(block_qml(b) for b in t_["blocks"])))
    tabs = ", ".join('{ ic: "%s", n: "%s" }' % (t_["icon"], t_["name"]) for t_ in s["tabs"])
    number = ('    numValue: pg.tab === 0 && pg.present && pg.d.%s !== undefined ? Math.round(pg.d.%s) : -1\n'
              '    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""\n    numColor: pg.present ? Th.fg : Th.mu\n'
              '    unit: pg.tab === 0 && pg.present ? "%s" : ""' % (s["num"], s["num"], s["unit"])) if hero else '    numValue: -1    // no numeral on this page: every tab is a list, like the source page'
    page = PAGE
    tone = "  readonly property color tone: pg.present && pg.d.profile > 0 ? Th.mode(pg.d.profile - 1) : Th.neutral    // one colour per profile, like the source page" if perf else ("  readonly property color tone: %s    // the colour of the Rigset Output preset, like the source page" % s["tone"] if s.get("tone") else "  readonly property color tone: Th.neutral")
    for k, v in (("@@TONE@@", tone), ("@@CAP2@@", '(pg.linkText + (pg.present && pg.d.%s ? " \u00b7 " + String(pg.d.%s) : "")).toUpperCase()' % (s["cap2_field"], s["cap2_field"]) if s.get("cap2_field") else "pg.linkText.toUpperCase()"), ("@@EYE0@@", 'String(pg.e.name || "%s")' % s["title"] + ("" if s.get("raw_eyebrow") else ".toUpperCase()")), ("@@META0@@", "perf.meta" if perf else s.get("meta0", "pg.linkText")), ("@@AFTER@@", AFTER if perf else ""), ("@@NUMBER@@", number), ("@@LISTMODE@@", "pg.tab !== 0" if hero else "true"), ("@@VALUES@@", "\n".join(values) + ("\n" if values else "")), ("@@STATUS@@", status), ("@@GLANCE@@", glance + ("\n" if glance else "")),
                 ("@@SWITCHER@@", switcher), ("@@HINTS@@", hints), ("@@KEYFN@@", keyfn), ("@@TABS@@", tabs), ("@@EYEBROWS@@", eyes), ("@@METAS@@", metas),
                 ("@@BODY@@", "\n\n".join(body)), ("@@NUM@@", s["num"]), ("@@UNIT@@", s["unit"]), ("@@TITLE@@", s["title"]), ("@@KIT@@", kit),
                 ("@@WHAT@@", s["what"]), ("@@SOURCE@@", s["source"])):
        page = page.replace(k, v)
    # ---- stub: every block verb is a setting; every block is a feature
    state, settings, features = {}, {}, []
    for t_ in s["tabs"]:
        for lab, key, val in (t_["info"] or []):
            state[key] = val
    for b in blocks:
        v = b["verb"]
        if b["t"] == "codec":
            continue       # read and written by helpers/bt-ctl, not by this kit's helper: no feature, no setting
        features.append(v)
        if b["t"] == "list":
            state[v] = b["rows"]
        elif b["t"] == "eq":
            for i in range(5):
                state["%s%d" % (v, i)] = 0
                settings["%s%d" % (v, i)] = dict(min=-15, max=15)
            state[v + "_on"] = 1
            settings[v + "_on"] = [0, 1]
        elif b["t"] == "tog":
            state[v] = b["default"]
            settings[v] = [0, 1]
        elif b["t"] == "seg":
            state[v] = b["default"]
            settings[v] = [x for _, x in b["opts"]]
        elif b["t"] == "presets":
            state[v] = b["default"]
            settings[v] = b["values"]
        else:  # slider, ruler
            state[v] = b["default"]
            settings[v] = dict(min=b["lo"], max=b["hi"])
    if s["switcher"]:
        state[s["switcher"]["verb"]] = s["switcher"]["values"][0]
        settings[s["switcher"]["verb"]] = s["switcher"]["values"]
        features.append(s["switcher"]["verb"])
    if s["num"] != "layer" and s["num"] not in state:
        state[s["num"]] = {"battery": 80}.get(s["num"], 60)
    state.update(s["state"])
    state = {k: state[k] for k in sorted(state)}
    # the verb a test writes: first writable block, a value that differs from the stub's
    tv, tval = s["test"]
    spec = dict(kit=kit, rk=s["rk"], rows=[dict(verb=tv, value=tval)], tabs=len(s["tabs"]), num=s["num"], features=features)
    stub = STUB
    for k, v in (("@@STATE@@", json.dumps(state, ensure_ascii=False)), ("@@FEATURES@@", json.dumps(features)), ("@@SETTINGS@@", json.dumps(settings)),
                 ("@@KIT@@", kit), ("@@WHAT@@", s["what"])):
        stub = stub.replace(k, v)
    cls = "".join(w.capitalize() for w in kit.split("-"))
    tile = TILE
    for k, v in (("@@KIT@@", kit), ("@@TITLE@@", s["title"]), ("@@RK@@", s["rk"]), ("@@LINK@@", s["link"]), ("@@CLS@@", cls), ("@@WHAT@@", s["what"])):
        tile = tile.replace(k, v)
    rows = []
    for t_ in s["tabs"]:
        for b in t_["blocks"]:
            if b["t"] == "codec":
                rows.append("| %s | codec, LDAC quality, low delay (`qml/BtCodecRow.qml`, kept as it is) | `helpers/bt-ctl` | %s |" % (t_["name"], t_["src"]))
                continue
            rows.append("| %s | %s (`%s`) | `%s` | %s |" % (t_["name"], b["label"] or b["verb"], b["verb"], b["verb"], t_["src"]))
        if t_["info"] is not None:
            rows.append("| %s | read-only facts (`%s`) | `read` only | %s |" % (t_["name"], "`, `".join(k for _, k, _ in t_["info"]), t_["src"]))
    if sw:
        rows.insert(0, "| (top) | pills (`%s`) | `%s` | %s |" % (sw["verb"], sw["verb"], sw["src"]))
    todo = TODO
    for k, v in (("@@KIT@@", kit), ("@@NUM@@", s["num"]), ("@@SIB@@", s["sib"]), ("@@WHAT@@", s["what"]), ("@@SOURCE@@", s["source"]), ("@@BLOCKS@@", "\n".join(rows))):
        todo = todo.replace(k, v)
    test = TEST.replace("@@KIT@@", kit).replace("@@SPEC@@", repr(spec))
    names = {"Saved", "Display", "DEVICE", "Device", "Read from the device", "Model", "Connection", "Vendor : product", "on", "off"}
    if s.get("glance"):
        names |= {"Layout", "Battery"}
    for t_ in s["tabs"]:
        names |= {t_["name"], t_["name"].upper(), t_["meta"] or t_["name"]}
        for lab, _, _ in (t_["info"] or []):
            names.add(lab)
        for b in t_["blocks"]:
            if b["label"]:
                names.add(b["label"])
            names |= {l for l, _ in b.get("opts", [])}
    if sw:
        names |= set(sw["labels"])
    if perf:
        names |= {"Keyboard shortcuts", "Switch profile", "Next section", "All keys", "Onboard slot %1 / %2", "Stage %1 / 5"}
    en = {n: n for n in sorted(names)}
    es = {k: ES.get(k, k) for k in en}
    return {"TemplatePage.qml": page, "template-ctl": stub, "all-tile.snippet.js": tile, "TODO.md": todo, "test_template.py": test, "requirements.template.json": requirements_template(kit),
            "i18n.en.json": json.dumps(en, indent=2, ensure_ascii=False) + "\n", "i18n.es.json": json.dumps(es, indent=2, ensure_ascii=False) + "\n"}


# requirements.template.json per kit: a starter list that already passes helpers/requirements_schema.py. Every placeholder says TODO: CI refuses a PR that keeps one.
def _t(en, es):
    return {"en": en, "es": es}


def _udev_req(what_en, what_es, ids):
    return {"id": "udev-todo-device", "what": _t(what_en, what_es), "check": ["@hidraw-writable", ids],
            "apply": {"kind": "file", "files": [{"dest": "/etc/udev/rules.d/61-sirallap-rigset-todo-device.rules", "source": "udev/61-sirallap-rigset-todo-device.rules"}], "trigger": ["hidraw"]},
            "undo": "log", "level": "required"}


REQ_START = {
    "mouse-gaming": [_udev_req("TODO permission to talk to the mouse", "TODO permiso para hablar con el ratón", "TODO:VID:PID")],
    "mouse-productivity": [_udev_req("TODO permission to talk to the mouse", "TODO permiso para hablar con el ratón", "TODO:VID:PID")],
    "keyboard-mechanical": [_udev_req("TODO permission to talk to the keyboard", "TODO permiso para hablar con el teclado", "TODO:VID:PID")],
    "keyboard-productivity": [_udev_req("TODO permission to talk to the keyboard", "TODO permiso para hablar con el teclado", "TODO:VID:PID")],
    "microphone": [{"id": "pkg-alsa-utils", "what": _t("TODO audio tools package (alsa-utils)", "TODO paquete de herramientas de audio (alsa-utils)"), "check": ["@which", "amixer"],
                    "apply": {"kind": "pkg", "pkgs": ["alsa-utils"]}, "undo": "log", "level": "required", "shared_key": "pkg:alsa-utils"}],
    "monitor": [{"id": "pkg-ddcutil", "what": _t("TODO monitor control package (ddcutil)", "TODO paquete de control del monitor (ddcutil)"), "check": ["@which", "ddcutil"],
                 "apply": {"kind": "pkg", "pkgs": ["ddcutil"]}, "undo": "log", "level": "required"}],
}


def requirements_template(kit):
    """Bluetooth headphones and the generic kit need nothing on the host: an empty list, said out loud. The others start from the usual need."""
    doc = {"_todo": "TODO(requirements): copy to helpers/<id>.requirements.json. Keep only what this device really needs on the host; [] means nothing. "
                    "Prefer a uaccess udev rule over a group (a group needs a new login). level: required = the device does not work without it; optional = a feature gets worse, say which in `degrades`. "
                    "A udev fragment goes in helpers/udev/. Format: docs/requirements.md",
           "device": "todo-device", "name": "TODO device name", "requirements": REQ_START.get(kit, [])}
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


# fixtures: a FAKE device wired from a kit (the proof of the kit); never routed in the panel
FIXTURES = {"mouse-gaming": ("acme-mouse-gaming", "AcmeMouseGaming"), "headphones-plain": ("acme-headphones-plain", "AcmeHeadphonesPlain")}


def fixture_files(kit):
    """The files of tests/fixtures/<name>: the kit's page and stub with the helper renamed and the TODO marks turned into done marks."""
    import re
    fx, cls = FIXTURES[kit]
    k = build(kit, KITS[kit])
    page = re.sub(r"// TEMPLATE .*\n// Derived from.*\n// qml/<Vendor>.*\n", "// FIXTURE: a FAKE Acme device wired from templates/%s (docs/wiring.md). Not routed in the panel: only tests and the render use it.\n" % kit, k["TemplatePage.qml"], count=1)
    page = page.replace('Th.helper("TODO-ctl")', 'Th.helper("acme-ctl")').replace("TODO(helper): the name of your helper in helpers/ (a copy of template-ctl). The tests point this at the stub.",
                                                                           "the helper of this device (the tests point this at the stub next to the fixture)").replace("TODO(", "done(")
    stub = k["template-ctl"].replace("template-ctl", "acme-ctl").replace("template-stub-%s" % kit, "template-stub-%s" % fx)
    spec = re.search(r"^SPEC = (.*)$", k["test_template.py"], re.M).group(1)
    test = ('"""The FAKE %s wired from templates/%s (docs/wiring.md): the same four template tests, on its own page and stub.\n'
            'It is a fixture: it is not routed in the panel."""\nimport os\nimport sys\nimport unittest\n\n'
            'HERE = os.path.dirname(os.path.realpath(__file__))\nsys.path.insert(0, os.path.join(HERE, "..", "..", "..", "templates", "_lib"))\n'
            'import harness  # noqa: E402\n\nSPEC = %s\n\n\nclass %sFixture(harness.Kit):\n    page = os.path.join(HERE, "%sPage.qml")\n'
            '    stub = os.path.join(HERE, "acme-ctl")\n    spec = SPEC\n\n\nif __name__ == "__main__":\n    unittest.main()\n' % (fx.replace("-", " "), kit, spec, cls, cls))
    return fx, {"%sPage.qml" % cls: page, "acme-ctl": stub, "test_%s.py" % fx.replace("-", "_"): test}


def main():
    import shutil
    for d in os.listdir(OUT) if os.path.isdir(OUT) else []:       # kits that no longer exist
        if d not in KITS and d != "_lib":
            shutil.rmtree(os.path.join(OUT, d))
    for kit, s in KITS.items():
        d = os.path.join(OUT, kit)
        os.makedirs(d, exist_ok=True)
        for name, text in build(kit, s).items():
            p = os.path.join(d, name)
            with open(p, "w") as f:
                f.write(text)
            if name == "template-ctl":
                os.chmod(p, 0o755)
    for kit in FIXTURES:
        fx, files = fixture_files(kit)
        d = os.path.join(ROOT, "tests", "fixtures", fx)
        os.makedirs(d, exist_ok=True)
        for name, text in files.items():
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
            if name == "acme-ctl":
                os.chmod(os.path.join(d, name), 0o755)
    print("wrote %d kits in %s" % (len(KITS), OUT))


if __name__ == "__main__":
    main()
