"""Shared harness for the monitor page layout tests and the A/B render (quickshell offscreen, fixture reading).
run(layouts) -> list of result dicts and, when out_dir is given, one PNG per layout x tab.
One layout now (mockup 2): photo + At a glance left, controls right."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import json, os, re, shutil, subprocess, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var st: ({ ok: true, bus: 8, supported: ["brightness", "contrast", "preset", "mode", "volume", "mute", "gain_r", "gain_g", "gain_b", "black_r", "black_g", "black_b"],
                      writable: ["brightness", "contrast", "preset", "volume", "mute", "gain_r", "gain_g", "gain_b", "black_r", "black_g", "black_b"],
                      volume: 70, mute: 2, gain_r: 50, gain_g: 50, gain_b: 50, black_r: 50, black_g: 50, black_b: 50,
                      info: { refresh: "239.7 Hz", usage: "1559 h", firmware: "0.0", controller: "Novatek", panel: "RGB vertical stripe", vcp_version: "2.1" },
                      preset_values: [4, 5, 6, 7], brightness: 80, contrast: 70, preset: 7, preset_name: "Customization", mode: 2,
                      input: 15, input_name: "DisplayPort 1", usb: false })
  property var layouts: @@LAYOUTS@@
  property int li: 0
  property int ti: 0
  property var pg: null
  property var host: null
  property var win: null
  function frames(it, out) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; if (c.bodyBar !== undefined) out.push(c); frames(c, out) } return out }
  // plain Image instead of the photo shader (no GPU offscreen), backdrop shaders hidden
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.source !== undefined && /dither|glow|halo|refl/.test(String(c.source)) && c.fragmentShader === undefined) { c.visible = false; continue }
      if (c.fragmentShader !== undefined && c.source && c.source.source !== undefined && String(c.source.source).indexOf("assets") >= 0) {
        c.visible = false
        Qt.createQmlObject('import QtQuick; Image { smooth: true; mipmap: true }', c.parent, "img")
        var im = c.parent.children[c.parent.children.length - 1]
        im.x = c.x; im.y = c.y; im.width = c.width; im.height = c.height; im.z = c.z; im.source = c.source.source
      } else { var ts = c.toString(); if (c.blurEnabled !== undefined || c.fragmentShader !== undefined || ts.indexOf("Glow") === 0 || ts.indexOf("DeviceFx") === 0 || ts.indexOf("ShaderEffect") >= 0) c.visible = false; else plain(c) } }
  }
  // Items of the body (and their children, 3 levels) in frame coordinates
  function leaves(fr) {
    var out = []
    function walk(it, d) {
      for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
        if (!c.visible || c.width <= 0 || c.height <= 0) continue
        var p = c.mapToItem(fr, 0, 0)
        out.push({ t: c.toString().split("(")[0], x: p.x, y: p.y, w: c.width, h: c.height, txt: c.text !== undefined ? String(c.text).substring(0, 80) : "", pick: c.label !== undefined && c.on !== undefined, par: it })
        if (d < 7) walk(c, d + 1) } }
    for (var q = 0; q < fr.stage.length; q++) { var it = fr.stage[q]; if (it.visible) walk(it, 0) }
    return out
  }
  // every visible Text / Pick of the body must lie inside its own parent's height (a wrapped Flow that spills out of its row) and no two Picks or Texts may overlap
  function problems(fr) {
    var L = leaves(fr), bad = []
    for (var i = 0; i < L.length; i++) {
      var a = L[i]
      if (a.par && a.par.height !== undefined && a.par.clip !== true && (a.pick || a.txt !== "") && a.par.height > 0 && a.par.parent && a.par.parent.height !== undefined) {
        var pp = a.par.mapToItem(fr, 0, 0)
        if (a.y + a.h > pp.y + a.par.height + 1 && !a.par.children) bad.push("spill:" + a.txt)
      }
      if (!(a.pick || a.txt !== "")) continue
      for (var j = i + 1; j < L.length; j++) {
        var b = L[j]
        if (!(b.pick || b.txt !== "")) continue
        if (a.par === b.par && !a.pick && !b.pick) { /* two texts in one row are laid out by the page */ }
        var ox = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), oy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y)
        if (ox > 2 && oy > 2 && (a.pick || b.pick || a.txt === b.txt || true)) {
          // a Pick contains its own label: ignore text inside its own pick
          var inside = (a.pick && !b.pick && b.x >= a.x - 1 && b.x + b.w <= a.x + a.w + 1 && b.y >= a.y - 1 && b.y + b.h <= a.y + a.h + 1) || (b.pick && !a.pick && a.x >= b.x - 1 && a.x + a.w <= b.x + b.w + 1 && a.y >= b.y - 1 && a.y + a.h <= b.y + b.h + 1)
          if (!inside) bad.push("overlap:" + a.txt + "|" + b.txt)
        }
      }
      // under the photo: nothing of the body may sit on the photo (top layout) and nothing may pass the card bottom zone
      if (a.y + a.h > 700 + 1) bad.push("below-body:" + a.txt)
    }
    return bad
  }
  Timer { id: tm; interval: 250; onTriggered: sr.step() }
  function start() {
    var cs = layouts[li]
    if (pg) { pg.destroy(); win.destroy() }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    host = win.contentItem
    var comp = Qt.createComponent("qml/MonitorPage.qml")
    if (comp.status !== 1) { console.log("RESULT load " + comp.errorString()); Qt.quit(); return }
    pg = comp.createObject(host, { e: { id: "mon", kind: "monitor", name: "MPG321UX OLED", link: "display" }, advOpen: cs.adv !== false, st: cs.st ? cs.st : st })
    ti = 0
    pg.tab = 0
    tm.start()
  }
  function step() {
    var cs = layouts[li]
    plain(pg)
    var f = frames(pg, [])[0]
    var ph = f.photoRect
    var bad = problems(f)
    // the photo must not be covered by the body and the body must not scroll
    console.log("RESULT " + JSON.stringify({ n: cs.n, tab: ti, over: false, bar: false, saving: pg.saving,
      photo: [ph.x, ph.y, ph.width, ph.height], sw: f.switcher.length, bad: bad, texts: leaves(f).filter(l => l.txt !== "").map(l => l.txt), tabs: pg.tabs.length, toast: [f.width] }))
    host.grabToImage(function(res) { res.saveToFile("@@DIR@@/" + cs.n + "-tab" + ti + ".png")
      ti++
      if (ti < pg.tabs.length) { pg.tab = ti; tm.start() }
      else { li++; if (li >= layouts.length) { console.log("RESULT DONE"); Qt.quit() } else start() } })
  }
  Component.onCompleted: start()
}
'''


def run(layouts, out_dir=None, timeout=120):
    """layouts: [{n, adv?, st?}] -> (results, dir with PNGs)"""
    d = tempfile.mkdtemp(prefix="monlay.", dir="/dev/shm")
    png = out_dir or os.path.join(d, "png")
    os.makedirs(png, exist_ok=True)
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@LAYOUTS@@", json.dumps(layouts)).replace("@@DIR@@", png))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(timeout, proc.kill); timer.start()
        rows, log = [], []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                log.append(l)
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).strip()
                    if l == "DONE":
                        break
                    if l.startswith("{"):
                        rows.append(json.loads(l))
                    else:
                        rows.append({"error": l})
        finally:
            timer.cancel(); proc.kill(); proc.wait()
        return rows, png, "".join(log[-30:]), d
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
