#!/usr/bin/env python3
"""Proportion check (offscreen, quickshell): renders the XM4, Q3 and monitor pages and the All grid with fixture
devices, saves a PNG (default: a temp dir), and prints the opaque-photo share of each hero frame and All tile.
The opaque box of each photo comes from js/photobox.js (made by scripts/dev/photo-prep --box-table), the same table
DevArt uses to size every photo. Usage: tests/proportion_render.py [OUT.png]   Needs quickshell + pillow."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, sys, tempfile, threading
from PIL import Image

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "monitor-proportion.png")

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var devs: [
    { id: "q3", kind: "keyboard", name: "Keychron Q3", detected: true, link: "usb" },
    { id: "xm4", kind: "headphones", name: "WH-1000XM4", detected: true, link: "bluetooth" },
    { id: "mxm", kind: "mouse", name: "MX Master 3", detected: true, link: "bluetooth" },
    { id: "mon", kind: "monitor", name: "MPG321UX OLED", detected: true, link: "display" } ]
  property var cases: [
    { n: "hero-monitor", c: "MonitorPage", p: { e: devs[3] } },
    { n: "hero-xm4", c: "Xm4Page", p: { e: devs[1], st: { ok: true, mode: "anc", battery: 80, ambient_level: 10, verified: ["mode"] } } },
    { n: "hero-q3", c: "Q3Page", p: { e: devs[0] } },
    { n: "hero-mx", c: "MxMasterPage", p: { e: devs[2] } },
    { n: "all", c: "AllHome", p: { st: ({}), devs: devs } } ]
  property int ci: 0
  property var host: null
  property var win: null
  property var pg: null
  function arts(it, out) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.picRect !== undefined && c.visible) out.push(c)
      arts(c, out) }
    return out
  }
  Timer { id: tm; interval: 900; onTriggered: sr.shot() }
  function nextCase() {
    if (pg) { pg.destroy(); win.destroy(); pg = null }
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var cs = cases[ci]
    var comp = Qt.createComponent("qml/" + cs.c + ".qml")
    if (comp.status !== 1) { console.log("RESULT " + cs.n + " load " + comp.errorString()); ci++; nextCase(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 810; color: "#14141a" }', sr, "win")
    host = win.contentItem
    pg = comp.createObject(host, cs.p)
    pg.width = 1144; pg.height = 810
    tm.start()
  }
  // no GPU offscreen: the photo shader draws noise, so each ShaderEffect is swapped for a plain Image of the same file and rect
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.fragmentShader !== undefined && c.source && c.source.source !== undefined && String(c.source.source).indexOf("assets") >= 0) {
        c.visible = false
        Qt.createQmlObject('import QtQuick; Image { smooth: true; mipmap: true }', c.parent, "img")
        var im = c.parent.children[c.parent.children.length - 1]
        im.x = c.x; im.y = c.y; im.width = c.width; im.height = c.height; im.z = c.z; im.source = c.source.source; im.opacity = 0.9
      } else { if (c.blurEnabled !== undefined || c.fragmentShader !== undefined) c.visible = false; plain(c) } }
  }
  function shot() {
    var cs = cases[ci]
    plain(pg)
    if (cs.c === "AllHome") console.log("RESULT PLAN " + JSON.stringify(pg.sizesEff) + JSON.stringify(pg.autoPlan) + JSON.stringify(pg.autoTiles.map(t => t.kind)))
    var a = arts(pg, [])
    for (var i = 0; i < a.length; i++) {
      var d = a[i], p = d.mapToItem(host, 0, 0), r = d.picRect
      console.log("RESULT " + JSON.stringify({ n: cs.n, name: d.e.name || "", src: String(d.src), art: [p.x, p.y, d.width, d.height], pic: [p.x + r.x, p.y + r.y, r.width, r.height] }))
    }
    host.grabToImage(function(res) { res.saveToFile("@@DIR@@/" + cs.n + ".png"); ci++; nextCase() })
  }
  Component.onCompleted: nextCase()
}
'''


def main():
    d = tempfile.mkdtemp(prefix="proportion.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@DIR@@", d))
        os.makedirs(os.path.join(d, "state"))
        env = qs_env(XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "state"))   # no saved bento layout: the default (auto) plan
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(120, proc.kill); timer.start()
        rows = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).strip()
                    if l == "DONE": break
                    if l.startswith("{"): rows.append(json.loads(l))
                    else: print(l)
        finally:
            timer.cancel(); proc.kill(); proc.wait()
        box = json.loads(open(os.path.join(ROOT, "js/photobox.js")).read().split("var BOX =")[1])
        for r in rows:
            f = os.path.basename(r["src"]); b = box.get(f)
            px, py, pw, ph = r["pic"]
            if b:   # opaque box (fractions of the file) -> pixels on screen
                ow, oh = (b[2] - b[0]) * pw, (b[3] - b[1]) * ph
            else: ow, oh = pw, ph
            r["opaque"] = [round(ow), round(oh)]
            r["share_w"] = round(ow / r["art"][2], 3); r["share_h"] = round(oh / r["art"][3], 3)
            print("SHARE %-13s %-16s frame %4dx%-4d opaque %4dx%-4d  w %.0f%%  h %.0f%%" % (r["n"], f, r["art"][2], r["art"][3], ow, oh, 100 * r["share_w"], 100 * r["share_h"]))
        # contact sheet: heroes side by side (crop each to its photo frame) + the All grid underneath
        # hero panels are drawn from the measured rects (the page backdrop shaders draw noise without a GPU): the art frame
        # (grey line), the photo at its real rect, the opaque box (accent line)
        from PIL import ImageDraw
        def hero(n):
            r = next(x for x in rows if x["n"] == n)
            x0, y0, w, h = r["art"]; px, py, pw, ph = r["pic"]
            pad = 90; im = Image.new("RGB", (int(w + 2 * pad + 160), int(h + 20)), (20, 20, 26)); ox = pad + 80
            ph_im = Image.open(os.path.join(ROOT, "assets", "art", os.path.basename(r["src"]))).convert("RGBA").resize((round(pw), round(ph)), Image.LANCZOS)
            im.paste(ph_im, (round(ox + px - x0), round(10 + py - y0)), ph_im)
            dr = ImageDraw.Draw(im); dr.rectangle([ox, 10, ox + w, 10 + h], outline=(90, 90, 104))
            b = box[os.path.basename(r["src"])]
            dr.rectangle([ox + px - x0 + b[0] * pw, 10 + py - y0 + b[1] * ph, ox + px - x0 + b[2] * pw, 10 + py - y0 + b[3] * ph], outline=(122, 162, 255))
            dr.text((8, 14), "%s  opaque %dx%d = %.0f%% w, %.0f%% h of frame" % (n[5:], r["opaque"][0], r["opaque"][1], 100 * r["share_w"], 100 * r["share_h"]), fill=(200, 200, 210))
            return im
        heroes = [hero(n) for n in ("hero-monitor", "hero-xm4", "hero-q3")]
        grid = Image.open(os.path.join(d, "all.png")).convert("RGB")
        W = max(sum(h.width for h in heroes), grid.width)
        sheet = Image.new("RGB", (W, max(h.height for h in heroes) + grid.height), (20, 20, 26))
        x = 0
        for h in heroes: sheet.paste(h, (x, 0)); x += h.width
        sheet.paste(grid, (0, max(h.height for h in heroes)))
        os.makedirs(os.path.dirname(OUT), exist_ok=True); sheet.save(OUT, optimize=True); print("WROTE", OUT, sheet.size)
    finally:
        shutil.rmtree(d, ignore_errors=True)


main()
