#!/usr/bin/env python3
"""Render every device page, tip card and the System audio page with the stipple art (offscreen quickshell, fake data,
no helper, no device is ever touched). Usage: tests/render_art_wiring.py OUT_DIR [case-name-prefix ...]
There is no GPU offscreen, so MultiEffect cannot colour the art. The harness draws the art as a plain white Image
(stub DevicePhoto), grabs the case twice (art shown, art hidden), and paints the art alpha with the Th.pc the page
logged: the picture is the page as it is laid out, in the colour it asks for. The colorization itself is checked
on the live shell by the user.
Writes OUT_DIR/<case>.png and OUT_DIR/art.json ({case: {tint, log lines}}). Needs quickshell + pillow."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

STUB = '''import QtQuick
import qs.Commons
import "../js/photobox.js" as PB
Item {
  id: p
  property url source
  property real tone: 0
  property color tint: "transparent"
  readonly property bool art: tint.a > 0
  property bool blend: true
  property int fillMode: Image.PreserveAspectFit
  property bool asynchronous: false
  property int sourceWidth: 0
  property int sourceHeight: 0
  readonly property var opBox: PB.BOX[String(source).split("/").pop()] || [0, 0, 1, 1]
  readonly property real opW: opBox[2] - opBox[0]
  readonly property real opH: opBox[3] - opBox[1]
  readonly property alias status: img.status
  readonly property alias paintedWidth: img.paintedWidth
  readonly property alias paintedHeight: img.paintedHeight
  implicitWidth: img.implicitWidth
  implicitHeight: img.implicitHeight
  default property alias content: over.data
  Image { id: img; objectName: p.art ? "artimg" : "photo"; anchors.fill: parent; source: p.source; fillMode: p.fillMode; smooth: true; mipmap: true
    asynchronous: p.asynchronous; sourceSize.width: p.sourceWidth; sourceSize.height: p.sourceHeight }
  Item { id: over; anchors.fill: parent }
}
'''

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: @@CASES@@
  property int ci: 0
  property int pass: 0
  property var win: null
  property var pg: null
  function all(it, out) { for (var k = 0; k < it.children.length; k++) { out.push(it.children[k]); all(it.children[k], out) } return out }
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.source !== undefined && /dither|glow|halo|refl|shadow/.test(String(c.source)) && c.fragmentShader === undefined) { c.visible = false; continue }
      var ts = c.toString()
      if (c.blurEnabled !== undefined || c.fragmentShader !== undefined || ts.indexOf("Glow") === 0 || ts.indexOf("DeviceFx") === 0 || ts.indexOf("ShaderEffect") >= 0) c.visible = false
      else plain(c) }
  }
  Timer { id: tm; interval: 1500; onTriggered: sr.shot() }
  function nextCase() {
    if (pg) { pg.destroy(); win.destroy(); pg = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var cs = cases[ci]
    var comp = Qt.createComponent(cs.c, Component.PreferSynchronous)
    for (var tries = 0; comp.status === 3 && tries < 12; tries++) comp = Qt.createComponent(cs.c, Component.PreferSynchronous)
    if (comp.status !== 1) { console.log("RESULT " + JSON.stringify({ n: cs.n, error: comp.errorString() })); ci++; nextCase(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: ' + (cs.w || 1128) + '; height: ' + (cs.h || 748) + '; color: "#14141a" }', sr, "win")
    Th.prof = 1
    var p = cs.p || {}
    if (cs.page !== false) p.active = true
    pg = comp.createObject(win.contentItem, p)
    if (cs.page !== false) { pg.width = cs.w || 1128; pg.height = cs.h || 748 }
    if (cs.tab !== undefined) pg.tab = cs.tab
    if (cs.js) { try { eval(cs.js) } catch (e) { console.log("RESULT " + JSON.stringify({ n: cs.n, error: "js " + e })) } }
    pass = 0
    tm.interval = cs.wait || 1500
    tm.start()
  }
  function shot() {
    var cs = cases[ci]
    plain(pg)
    var imgs = all(pg, []).filter(function(x) { return x.objectName === "artimg" && x.status === Image.Ready && x.visible })
    for (var i = 0; i < imgs.length; i++) imgs[i].visible = pass === 0
    win.contentItem.grabToImage(function(res) {
      res.saveToFile("@@DIR@@/" + cs.n + (pass === 0 ? ".png" : ".base.png"))
      if (pass === 0) {
        var bad = all(pg, []).filter(function(x) { return x.objectName === "artimg" && x.status === Image.Error }).length
        console.log("RESULT " + JSON.stringify({ n: cs.n, tint: String(Th.pc), art: imgs.length, bad: bad }))
        pass = 1; tm.interval = 250; tm.start()
      } else { ci++; nextCase() }
    })
  }
  Component.onCompleted: nextCase()
}
'''

D = {
    "q3": {"id": "q3", "kind": "keyboard", "name": "Keychron Q3", "detected": True, "link": "usb"},
    "mxk": {"id": "mxk", "kind": "keyboard", "name": "MX Keys Mini", "detected": True, "link": "bluetooth"},
    "mxm": {"id": "mxm", "kind": "mouse", "name": "MX Master 3", "detected": True, "link": "bluetooth"},
    "xm4": {"id": "xm4", "kind": "headphones", "name": "WH-1000XM4", "detected": True, "link": "bluetooth"},
    "yeti": {"id": "yeti", "kind": "mic", "name": "Yeti Nano", "detected": True, "link": "usb"},
    "ath": {"id": "ath", "kind": "headphones", "name": "LE_ATH-M50xBT2", "detected": True, "link": "bluetooth"},
    "hw": {"id": "hw", "kind": "headphones", "name": "HUAWEI FreeBuds Pro", "detected": True, "link": "bluetooth"},
    "mon": {"id": "mon", "kind": "monitor", "name": "MPG321UX OLED", "detected": True, "link": "display"},
    "bc": {"id": "bc", "kind": "keyboard", "name": "DH747 BCORNE", "detected": True, "link": "usb"},
}
PAGES = {"q3": "Q3Page", "mxk": "MxKeysPage", "mxm": "MxMasterPage", "xm4": "Xm4Page", "yeti": "YetiPage", "ath": "Atm50Page", "hw": "HuaweiFreeBudsProPage",
         "mon": "MonitorPage", "bc": "Dh747BcornePage"}
# the Q3 keymap as the page reads it: 4 layers, 6 rows, 17 columns of QMK codes (a fake, nothing is read from a keyboard)
KEYMAP = ("(function() { var km = [[], [], [], []]; for (var l = 0; l < 4; l++) for (var r = 0; r < 6; r++) { km[l].push([]); for (var c = 0; c < 17; c++) km[l][r].push(l % 2 ? 1 : 0) }"
          " var L = function(ch) { return 0x04 + ch.charCodeAt(0) - 97 }; var b = km[0];"
          " b[0][0] = 0x29; for (var i = 1; i <= 12; i++) b[0][i] = 0x39 + i;"
          " for (var i = 1; i <= 9; i++) b[1][i] = 0x1D + i; b[1][10] = 0x27; b[1][13] = 0x2A; b[2][0] = 0x2B; b[3][0] = 0x39; b[4][0] = 0xE1; b[2][13] = 0x28;"
          " 'qwertyuiop'.split('').forEach(function(ch, i) { b[2][1 + i] = L(ch) }); 'asdfghjkl'.split('').forEach(function(ch, i) { b[3][1 + i] = L(ch) });"
          " 'zxcvbnm'.split('').forEach(function(ch, i) { b[4][2 + i] = L(ch) }); b[5][6] = 0x2C;"
          " for (var i = 0; i < 17; i++) for (var r = 0; r < 6; r++) { km[2][r][i] = b[r][i] } km[1][0][1] = 0x3A; km[1][0][2] = 0x3B; km[1][3][7] = 0x4F; return km })()")


def sinks(default):
    s = [{"name": "bluez_output.AC.1", "label": "WH-1000XM4", "desc": "WH-1000XM4", "vol": 62, "mute": False, "ports": [], "active_port": ""},
         {"name": "bluez_output.AC.2", "label": "LE_ATH-M50xBT2", "desc": "LE_ATH-M50xBT2", "vol": 50, "mute": False, "ports": [], "active_port": ""},
         {"name": "alsa_output.usb-Yeti", "label": "Yeti Nano", "desc": "Yeti Nano", "vol": 55, "mute": False, "ports": [], "active_port": ""},
         {"name": "alsa_output.hdmi", "label": "Studio monitor", "desc": "Studio monitor", "vol": 70, "mute": False, "ports": [], "active_port": ""}]
    s.append({"name": "rigset_output", "label": "Rigset Output", "desc": "Rigset Output", "chain": True, "default": True, "vol": 40, "mute": False, "ports": [], "active_port": ""})
    return {"ok": True, "default": "rigset_output", "sinks": s, "jack": {"plugged": False}, "autoswitch": {"active": False},
            "chain": {"active": True, "default": True, "preset": "flat", "presets": ["flat"], "target": default, "lv2": {"present": True},
                      "params": {"pre": 0, "bass": 0, "eq_on": True, "eq0": 0, "eq1": 0, "eq2": 0, "eq3": 0, "eq4": 0, "lim_on": False, "lim_ceil": -1, "bal": 0},
                      "lock": {"device": default, "bluetooth": False, "shape": False, "locked": False}}}


def cases():
    out = []
    for k, c in PAGES.items():
        out.append({"n": "page-" + k, "c": "qml/%s.qml" % c, "p": {"e": D[k]}, "h": 810, "w": 1144,
                    **({"js": "pg.keymap = %s; pg.loaded = true" % KEYMAP} if k == "q3" else {})})
    out.append({"n": "tip-all", "c": "qml/TipCard.qml", "page": False, "w": 560, "h": 520,
                "p": {"devices": [dict(D[k], short=D[k]["name"][:9], power={"pct": 80, "level": "", "state": "battery"}) for k in ("mxm", "yeti", "xm4", "ath", "hw", "q3", "mxk", "bc", "mon")], "ready": True, "shown": True, "x": 20, "y": 12, "position": "top"}})
    for n, d in (("xm4", "bluez_output.AC.1"), ("ath", "bluez_output.AC.2"), ("yeti", "alsa_output.usb-Yeti")):
        out.append({"n": "sysaudio-" + n, "c": "qml/SystemAudioPage.qml", "p": {"xm4Id": "xm4", "st": sinks(d)}, "tab": 0})
    # scripted: theme colour (second Th.prof), Yeti muted / unmuted / back, XM4 front / back, Q3 hover J + selected F3
    hero = lambda k, extra: {"c": "qml/DevArt.qml", "page": False, "w": 460, "h": 560, "p": dict({"e": D[k], "hero": True, "width": 460, "height": 560}, **extra)}
    out.append({"n": "theme-q3-a", "c": "qml/Q3Page.qml", "p": {"e": D["q3"]}, "w": 1144, "h": 810, "js": "pg.keymap = %s; pg.loaded = true; Th.prof = 1" % KEYMAP})
    out.append({"n": "theme-q3-b", "c": "qml/Q3Page.qml", "p": {"e": D["q3"]}, "w": 1144, "h": 810, "js": "pg.keymap = %s; pg.loaded = true; Th.prof = 3" % KEYMAP})
    out.append(dict(hero("yeti", {"alert": True}), n="yeti-muted"))
    out.append(dict(hero("yeti", {"alert": False}), n="yeti-unmuted"))
    out.append(dict(hero("yeti", {"back": True, "pattern": "cardioid"}), n="yeti-back", wait=1800))
    out.append(dict(hero("xm4", {}), n="xm4-front"))
    out.append({"n": "q3-hover", "c": "qml/Q3Page.qml", "p": {"e": D["q3"]}, "w": 1144, "h": 810,
                "js": "pg.keymap = %s; pg.loaded = true; pg.selR = 0; pg.selC = 3; (function f(it) { for (var k = 0; k < it.children.length; k++) { var x = it.children[k]; if (x.hovKey !== undefined) x.hovKey = '3,7'; f(x) } })(pg)" % KEYMAP})
    # legend debug at 2x: the art scaled 2x, every key with its legend (Q3 layer 0 with the fake keymap, MX Keys as the page, BCORNE by matrix id)
    out.append({"n": "legends-q3", "c": "tests/fixtures/qml/ArtLegends.qml", "page": False, "w": 3200, "h": 1212, "p": {"art": "q3", "mode": "q3", "width": 3200, "height": 1212}, "js": "pg.keymap = %s" % KEYMAP})
    out.append({"n": "legends-mxkeys", "c": "tests/fixtures/qml/ArtLegends.qml", "page": False, "w": 2720, "h": 1204, "p": {"art": "mxkeys", "mode": "mx", "width": 2720, "height": 1204}})
    out.append({"n": "legends-bcorne", "c": "tests/fixtures/qml/ArtLegends.qml", "page": False, "w": 2976, "h": 1204, "p": {"art": "bcorne", "width": 2976, "height": 1204}})
    out.append({"n": "page-bc-lighting", "c": "qml/Dh747BcornePage.qml", "p": {"e": D["bc"]}, "h": 810, "w": 1144, "tab": 1})
    return out


def main():
    out = os.path.abspath(sys.argv[1]); only = sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    cs = [c for c in cases() if not only or any(c["n"].startswith(o) for o in only)]
    d = tempfile.mkdtemp(prefix="artwire.", dir="/dev/shm")
    log = {}
    try:
        for x in ("Commons", "Ui", "services"): os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n", "tests"): os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        shutil.copytree(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        open(os.path.join(d, "qml", "DevicePhoto.qml"), "w").write(STUB)
        # the bar popup is a PopupWindow: offscreen it becomes a plain Item (as tests/render_bar_popup.py does)
        tp = os.path.join(d, "qml", "TipCard.qml"); t = open(tp).read()
        t = t.replace("PopupWindow {\n    id: win\n    visible: tip.shown && tip.ready && tip.target !== null\n    color: \"transparent\"\n    mask: Region {}\n", "Item {\n    id: win\n    x: 0; y: 0\n", 1)
        t = re.sub(r"    readonly property var barWin.*?\n    \}\n\n", "\n", t, count=1, flags=re.S)
        open(tp, "w").write(t)
        open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@CASES@@", json.dumps(cs)).replace("@@DIR@@", out))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state")); os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(300, proc.kill); t.start()
        bad = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw).rstrip()
                if "Cannot open" in l or "Error decoding" in l or "Failed to load" in l: bad.append(l)
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).strip()
                    if l == "DONE": break
                    r = json.loads(l); log[r["n"]] = r; print(l)
        finally:
            t.cancel(); proc.kill(); proc.wait()
        log["_image_errors"] = bad
        print("image errors:", len(bad))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    from PIL import Image
    for c in cs:
        f, b = os.path.join(out, c["n"] + ".png"), os.path.join(out, c["n"] + ".base.png")
        if not (os.path.exists(f) and os.path.exists(b)): continue
        pane = (20, 20, 26, 255)
        A = Image.new("RGBA", Image.open(f).size, pane); A.alpha_composite(Image.open(f).convert("RGBA"))
        B = Image.new("RGBA", A.size, pane); B.alpha_composite(Image.open(b).convert("RGBA"))
        tint = log.get(c["n"], {}).get("tint", "#ffffff")
        h = tint.lstrip("#"); h = h[-6:]
        tc = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        # art alpha = how far the art-shown grab is from the art-hidden one (the art is white on a dark page)
        from PIL import ImageChops
        dr = ImageChops.difference(A.convert("RGB"), B.convert("RGB"))
        mask = ImageChops.lighter(ImageChops.lighter(dr.getchannel(0), dr.getchannel(1)), dr.getchannel(2)).point(lambda v: min(255, round(v * 255 / 225)))
        o = Image.composite(Image.new("RGB", A.size, tc), B.convert("RGB"), mask)
        o.save(f)
        mask.save(os.path.join(out, c["n"] + ".mask.png"))
    # outline match: the art alpha of the render vs the approved art on black (devices5-black), both scaled to the same width, IoU
    REF = {"page-mxm": "mx", "page-xm4": "xm4", "page-yeti": "yeti", "page-ath": "ath", "page-hw": "huawei", "page-mon": "monitor", "page-q3": "q3", "page-mxk": "mxkeys",
           "yeti-back": "yeti-back", "yeti-unmuted": "yeti", "xm4-front": "xm4"}
    black = os.environ.get("ART_BLACK", "devices5-black")
    for n, r in REF.items():
        from PIL import ImageFilter, ImageDraw, ImageChops
        mf = os.path.join(out, n + ".mask.png")
        rf = os.path.join(black, r + ".png")
        if not (os.path.exists(mf) and os.path.exists(rf)): continue
        # the art is stipple (dots and thin lines): compare SILHOUETTES (gaps closed, outside flood-filled), so the test measures
        # the shape and the placement, not whether single dots land on single dots after scaling
        def sil(im, k):
            im = im.point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(k))
            pad = Image.new("L", (im.width + 2, im.height + 2), 0); pad.paste(im, (1, 1))
            ImageDraw.floodfill(pad, (0, 0), 128)
            return pad.point(lambda v: 255 if v != 128 else 0).crop((1, 1, im.width + 1, im.height + 1))
        m = Image.open(mf).point(lambda v: 255 if v > 90 else 0)
        # keep the biggest blob only (a spinner or a blinking marker that moved between the two grabs is not art)
        small = m.filter(ImageFilter.MaxFilter(15)).resize((m.width // 4, m.height // 4)).point(lambda v: 255 if v > 0 else 0)
        best, bbest = 0, None
        work = small.copy()
        for yy in range(0, work.height, 2):
            for xx in range(0, work.width, 2):
                if work.getpixel((xx, yy)) == 255:
                    ImageDraw.floodfill(work, (xx, yy), 100)
                    comp = work.point(lambda v: 255 if v == 100 else 0); n_ = comp.histogram()[255]
                    if n_ > best: best, bbest = n_, comp.getbbox()
                    work = work.point(lambda v: 0 if v == 100 else v)
        if not bbest: continue
        bb = tuple(v * 4 for v in bbest)
        m = m.crop((max(0, bb[0] - 8), max(0, bb[1] - 8), bb[2] + 8, bb[3] + 8))
        m = m.crop(m.getbbox())
        k = max(3, (m.width // 60) | 1)
        ref = Image.open(rf).convert("L").point(lambda v: 255 if v > 24 else 0)
        rb = ref.getbbox(); ref = ref.crop(rb)
        ref = ref.resize((m.width, max(1, round(ref.height * m.width / ref.width))), Image.LANCZOS)
        ca, cb = sil(m, k), sil(ref, k)
        W, H = m.width, max(ca.height, cb.height)
        A_, B_ = Image.new("L", (W, H)), Image.new("L", (W, H)); A_.paste(ca, (0, 0)); B_.paste(cb, (0, 0)); ca, cb = A_, B_
        inter = ImageChops.multiply(ca, cb).point(lambda v: 255 if v else 0).histogram()[255]
        uni = ImageChops.lighter(ca, cb).histogram()[255]
        log.setdefault(n, {})["iou"] = round(inter / max(1, uni), 3)
        log[n]["box_aspect"] = [round(m.width / m.height, 3), round(ref.width / ref.height, 3)]
    json.dump(log, open(os.path.join(out, "art.json"), "w"), indent=1)


main()
