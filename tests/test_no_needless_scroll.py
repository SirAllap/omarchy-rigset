"""Layout audit of every device page x tab, rendered offscreen (quickshell, fixture data):
 - no needless scroll: the body of EVERY tab must fit its viewport (no scrollbar, not draggable, content <= height);
 - no elided text: no visible text may be cut with "..." or be wider than its box;
 - no overlap: on System audio no two texts / chips may sit on top of each other; the Sound tab is not half empty;
 - one kicker y: the section kicker sits at FrameMetrics.eyebrowY on every tab;
 - Yeti: one clip line, every switchable voice row has its switch, all voice labels share one x.
Needs quickshell and /usr/share/omarchy/shell; skipped without them."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"

QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: [
    { n: "XM4", c: "Xm4Page", p: { e: { id: "xm4", kind: "headphones", name: "WH-1000XM4" }, st: { ok: true, mode: "anc", battery: 80, ambient_level: 10, verified: ["mode"] } } },
    { n: "XM4-ambient", c: "Xm4Page", p: { e: { id: "xm4", kind: "headphones", name: "WH-1000XM4" }, st: { ok: true, mode: "ambient", battery: 80, ambient_level: 10, verified: ["mode"] } } },
    { n: "XM4-wait", c: "Xm4Page", p: { e: { id: "xm4", kind: "headphones", name: "WH-1000XM4" } } },
    { n: "SystemAudio", c: "SystemAudioPage", p: { xm4Id: "" } },
    { n: "SystemAudioBT", c: "SystemAudioPage", p: { xm4Id: "xm4" }, lateProps: { xm: { ok: true, mode: "ambient", codec: "LDAC", stc: false, eq: { preset: "bright", bass: 2, bands: [3, -1, 0, 2.5, 3] } } }, late: { default: "bt", sinks: [ { name: "bt", label: "WH-1000XM4", default: true, vol: 50, mute: false, ports: [], active_port: "" } ], jack: { plugged: false }, autoswitch: { active: false }, chain: { active: false, default: false, preset: "flat", presets: ["flat", "gaming", "music", "movie", "voice_clarity"], target: "", lock: { device: "bt", bluetooth: true, shape: false, locked: true } } } },
    { n: "SystemAudioBTRoute", c: "SystemAudioPage", p: { xm4Id: "xm4" }, late: { default: "bt", sinks: [ { name: "bt", label: "WH-1000XM4", default: true, vol: 50, mute: false, ports: [], active_port: "" } ], jack: { plugged: false }, autoswitch: { active: false }, chain: { active: true, default: true, preset: "flat", presets: ["flat", "gaming", "music", "movie", "voice_clarity"], target: "bt", lock: { device: "bt", bluetooth: true, shape: true, locked: false } } } },
    { n: "ATM50", c: "Atm50Page", p: { e: { id: "atm", kind: "headphones", name: "LE_ATH-M50xBT2", address: "00:11:22:33:44:55", power: { pct: 80 } }, bt: { ok: true, address: "00:11:22:33:44:55", battery: 80, active: "ldac", active_label: "LDAC", codecs: [ { id: "sbc", label: "SBC", active: false }, { id: "sbc_xq", label: "SBC-XQ", active: false }, { id: "aac", label: "AAC", active: false }, { id: "ldac", label: "LDAC", active: true } ], ldac: { offered: true, quality: "auto", options: ["auto", "hq", "sq", "mq"] }, lowlat: { target: "sbc", on: false }, latency_ms: 190, services: ["a", "b"], firmware: "" } }, late: { default: "bluez_output.00_11_22_33_44_55.1", sinks: [ { name: "bluez_output.00_11_22_33_44_55.1", label: "LE_ATH-M50xBT2", default: true, vol: 50, mute: false, ports: [], active_port: "", codec: "ldac" } ], jack: { plugged: false }, autoswitch: { active: false }, chain: { active: true, default: true, preset: "flat", presets: ["flat", "gaming", "music", "movie", "voice_clarity"], target: "bluez_output.00_11_22_33_44_55.1", params: { pre: 0, bass: 0, eq_on: true, eq0: 0, eq1: 0, eq2: 0, eq3: 0, eq4: 0 }, lock: { device: "x", bluetooth: false, shape: false, locked: false } } } },
    { n: "ATM50-chainoff", c: "Atm50Page", p: { e: { id: "atm", kind: "headphones", name: "LE_ATH-M50xBT2", address: "00:11:22:33:44:55", power: { pct: 80 } }, bt: { ok: true, address: "00:11:22:33:44:55", battery: 80, active: "ldac", active_label: "LDAC", codecs: [ { id: "sbc", label: "SBC", active: false }, { id: "sbc_xq", label: "SBC-XQ", active: false }, { id: "aac", label: "AAC", active: false }, { id: "ldac", label: "LDAC", active: true } ], ldac: { offered: true, quality: "auto", options: ["auto", "hq", "sq", "mq"] }, lowlat: { target: "sbc", on: false }, latency_ms: 190, services: ["a", "b"], firmware: "" } }, late: { default: "bluez_output.00_11_22_33_44_55.1", sinks: [ { name: "bluez_output.00_11_22_33_44_55.1", label: "LE_ATH-M50xBT2", default: true, vol: 50, mute: false, ports: [], active_port: "", codec: "ldac" } ], jack: { plugged: false }, autoswitch: { active: false }, chain: { active: false, default: false, preset: "music", presets: ["flat", "gaming", "music", "movie", "voice_clarity"], target: "bluez_output.00_11_22_33_44_55.1", params: { pre: 0, bass: 0, eq_on: true, eq0: 0, eq1: 0, eq2: 0, eq3: 0, eq4: 0 }, lock: { device: "x", bluetooth: false, shape: false, locked: false } } } },
    { n: "ATM50-off", c: "Atm50Page", p: { e: { id: "atm", kind: "headphones", name: "LE_ATH-M50xBT2", address: "00:11:22:33:44:55" } } },
    { n: "Yeti", c: "YetiPage", p: { e: { id: "yeti", kind: "mic", name: "Blue Yeti Nano" } }, lateProps: { vs: { ok: true, active: true, preset: "Gaming", presets: ["Voice", "Gaming", "Streaming", "Natural"], lv2: { present: true, missing: [], package: "lsp-plugins-lv2" }, params: { in_gain: 0, hpf_on: true, hpf_freq: 120, nr_on: true, nr_vad: 85, gate_on: true, gate_thr: -42, gate_release: 120, deess_on: false, deess_freq: 6500, deess_amt: 4, comp_on: true, comp_thr: -18, comp_ratio: 4, comp_attack: 10, comp_release: 120, comp_makeup: 5, lim_on: true, lim_ceil: -2, eq_on: true, eq0: -3, eq1: -1, eq2: 0, eq3: 2.5, eq4: 0, out_gain: 0 } } } },
    { n: "Q3", c: "Q3Page", p: { e: { id: "q3", kind: "keyboard", name: "Keychron Q3" } } },
    { n: "MxMaster", c: "MxMasterPage", p: { e: { id: "mxm", kind: "mouse", name: "MX Master 3", link: "bluetooth" } } },
    { n: "MxKeysPinned", c: "MxKeysPage", wait: 2500, p: { logiHelper: "@@ROOT@@/tests/fake/logi-ctl", remapHelper: "", e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } }, lateProps: { active: true, selId: "emo" } },
    { n: "MxKeys", c: "MxKeysPage", p: { e: { id: "mxk", kind: "keyboard", name: "MX Keys Mini", link: "bluetooth" } } },
    { n: "Device", c: "DevPage", p: { e: { id: "dev", kind: "mouse", name: "Fixture mouse" } } }
  ]
  function frames(it, out) {
    for (var k = 0; k < it.children.length; k++) {
      var c = it.children[k]
      if (c.bodyBar !== undefined) out.push(c)
      frames(c, out)
    }
    return out
  }
  // rect of an item in frame coordinates
  function box(fr, it) { var p = it.mapToItem(fr, 0, 0); return { x: p.x, y: p.y, w: it.width, h: it.height } }
  // visible text / card rects of the body that overlap the hero block (kicker + big name + sub line)
  function heroClashes(fr) {
    var hero = []
    var ex = fr.headExtra
    for (var k = 0; k < ex.length; k++) { var c = ex[k]; if (c.visible && c.height > 0 && c.width > 0) hero.push(box(fr, c)) }
    var out = []
    // the body viewport starts at bodyY (column coordinates = frame y); content at contentY 0
    var items = fr.bodyView.contentItem.children[0].children
    for (var i = 0; i < items.length; i++) {
      var it = items[i]
      if (!it.visible || it.width <= 0 || it.height <= 0) continue
      var by = fr.bodyY + it.y, bh = it.height
      // cards or text of the body: a nested card / text counts too (first level of children)
      var parts = [{ y: by, h: bh }]
      for (var j = 0; j < it.children.length; j++) { var g = it.children[j]; if (g.visible && g.height > 0 && g.width > 0) parts.push({ y: by + g.y, h: g.height }) }
      for (var q = 0; q < parts.length; q++)
        for (var h = 0; h < hero.length; h++)
          if (parts[q].y < hero[h].y + hero[h].h - 0.5 && parts[q].y + parts[q].h > hero[h].y + 0.5 && parts[q].y >= fr.bodyY - 0.5) out.push(Math.round(parts[q].y) + "/" + Math.round(hero[h].y) + "-" + Math.round(hero[h].y + hero[h].h))
    }
    return out
  }
  // like the live shell: each step waits for the event loop, so a page is read the way it is painted (no manual measure)
  property var pg: null
  property var host: null
  property int ci: 0
  property int ti: 0
  Timer { id: tm; interval: 60; onTriggered: sr.step() }
  function finish() { console.log("RESULT DONE"); Qt.quit() }
  function nextCase() {
    if (pg) { pg.destroy(); host.destroy(); pg = null }
    if (ci >= cases.length) { finish(); return }
    var cs = cases[ci]
    var comp = Qt.createComponent("qml/" + cs.c + ".qml")
    if (comp.status !== 1) { console.log("RESULT " + cs.n + " load " + comp.errorString()); ci++; nextCase(); return }
    host = Qt.createQmlObject('import QtQuick; Item { width: 1144; height: 810 }', sr, "host")
    pg = comp.createObject(host, cs.p)
    ti = cs.late ? -1 : 0
    tm.interval = cs.wait || 60
    tm.start()
  }
  function step() {
    var cs = cases[ci]
    if (ti < 0) { pg.st = cs.late; ti = 0; tm.start(); return }   // the status lands after the first paint
    if (ti === 0 && cs.lateProps && !cs.lateDone) { for (var k in cs.lateProps) pg[k] = cs.lateProps[k]; cs.lateDone = true; tm.interval = cs.wait || 600; tm.start(); return }
    var nt = pg.tabs ? pg.tabs.length : 1
    if (ti > 0 || pg.tab !== 0) {
      // read the tab that was just opened
      var f = frames(pg, [])
      if (!f.length) console.log("RESULT " + cs.n + " tab" + (ti - 1) + " noframe")
      else report(cs, ti - 1, f[0])
    }
    if (ti >= nt) { ci++; nextCase(); return }
    pg.tab = ti
    ti++
    tm.start()
  }
  // pages that lay their tab out in the frame's stage slot (System audio) have an empty body: measure what the stage
  // really shows, i.e. the bottom of every visible item of the open tab, against the bottom of the body viewport
  function stageOverflow(fr) {
    var lim = fr.bodyView.mapToItem(fr, 0, fr.bodyView.height).y
    var worst = 0, n = 0
    function walk(it, depth) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible || c.width <= 0 || c.height <= 0) continue
        if (depth > 0) { var b = c.mapToItem(fr, 0, c.height).y; n++; if (b - lim > worst) worst = b - lim }
        if (depth < 1) walk(c, depth + 1)
      }
    }
    var kids = fr.stage
    for (var i = 0; i < kids.length; i++) if (kids[i].visible && kids[i].width !== undefined) walk(kids[i], 0)
    return { over: Math.round(worst), n: n }
  }
  // every visible Text of the page: none may be cut with "…" (truncated) or be wider than its box at the real size
  function cutTexts(root) {
    var out = []
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible) continue
        if (c.truncated !== undefined && c.elide !== undefined && c.text !== "" && c.width > 0) {
          if (c.truncated || (c.elide !== Text.ElideNone && c.implicitWidth > c.width + 0.5 && c.wrapMode === Text.NoWrap))
            out.push(c.text.substring(0, 24).replace(/[ ,]/g, "_"))
        }
        walk(c)
      }
    }
    walk(root)
    return out
  }
  // texts and chips of the page, in page coordinates
  function texts(root, out) {
    for (var k = 0; k < root.children.length; k++) {
      var c = root.children[k]
      if (!c.visible || c.opacity === 0) continue
      if (c.truncated !== undefined && c.text !== undefined && c.text !== "" && c.width > 0 && c.height > 0) {
        var p = c.mapToItem(pg, 0, 0)
        out.push({ t: c.text.substring(0, 22).replace(/[ ,]/g, "_"), x: p.x, y: p.y, w: c.contentWidth !== undefined ? Math.min(c.width, c.contentWidth) : c.width, h: c.height })
      }
      texts(c, out)
    }
    return out
  }
  // pairs of texts that sit on top of each other (more than a hairline of both overlaps)
  function overlaps(root) {
    var a = texts(root, []), out = []
    for (var i = 0; i < a.length; i++) for (var j = i + 1; j < a.length; j++) {
      var u = a[i], v = a[j]
      var ox = Math.min(u.x + u.w, v.x + v.w) - Math.max(u.x, v.x), oy = Math.min(u.y + u.h, v.y + v.h) - Math.max(u.y, v.y)
      if (ox > 3 && oy > 5) out.push(u.t + "/" + v.t)
    }
    return out
  }
  // a chip on top of the drawn EQ (a 14 px handle dot or a long hairline): that is what hid the curve
  function chipClashes(root) {
    var chips = [], marks = [], out = []
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible || c.opacity === 0) continue
        var p = c.mapToItem(pg, 0, 0)
        if (c.tinted !== undefined && c.h !== undefined) chips.push({ t: String(c.text).substring(0, 20).replace(/ /g, "_"), x: p.x, y: p.y, w: c.width, h: c.height })
        else if (c.radius !== undefined && ((c.width === 14 && c.height === 14 && c.radius === 7) || (c.height === 1 && c.width > 200))) marks.push({ x: p.x, y: p.y, w: c.width, h: c.height })
        walk(c)
      }
    }
    walk(root)
    for (var i = 0; i < chips.length; i++) for (var j = 0; j < marks.length; j++) {
      var u = chips[i], v = marks[j]
      if (Math.min(u.x + u.w, v.x + v.w) - Math.max(u.x, v.x) > 1 && Math.min(u.y + u.h, v.y + v.h) - Math.max(u.y, v.y) > 0) out.push(u.t + "/mark")
    }
    return out
  }
  // right edge of the widest visible text of the open tab (frame coordinates, scaled boxes included)
  function maxRight(fr) {
    var m = 0
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible || c.opacity === 0) continue
        if (c.truncated !== undefined && c.text !== undefined && c.text !== "" && c.width > 0) {
          var w = Math.min(c.width, c.contentWidth !== undefined ? c.contentWidth : c.width)
          var r = c.mapToItem(fr, w, 0).x
          if (c.horizontalAlignment === Text.AlignRight) r = c.mapToItem(fr, c.width, 0).x
          m = Math.max(m, r)
        }
        walk(c)
      }
    }
    walk(fr)
    return m
  }
  // Q3 Macros footer (a mono path in a scaled box): it must be broken into lines of its own, not left to run to the edge
  function q3Footer(root) {
    var r = "none"
    function walk(it) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; if (c.visible && c.text !== undefined && c.truncated !== undefined && c.text.indexOf(".local/state") >= 0) r = c.text.split("\n").map(function (x) { return x.length }).join("+"); walk(c) } }
    walk(root)
    return r
  }
  // ATH: the preset pills show the preset that would apply, also while Rigset Output is off
  function athInfo() {
    var idx = -9
    function walk(it) { for (var k = 0; k < it.children.length; k++) { var c = it.children[k]; if (c.visible && c.picked !== undefined && c.index !== undefined && c.model !== undefined && idx === -9) idx = c.index; walk(c) } }
    walk(pg)
    return " seg=" + idx + " routing=" + (pg.routing ? 1 : 0) + " pidx=" + pg.presetIdx
  }
  // y of the kicker (the accent text of the eyebrow row) in frame coordinates, -1 when the tab has none
  function kickerY(fr) {
    if (fr.eyebrow === undefined || fr.eyebrow === "") return -1
    var found = -1
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (c.visible && c.text === fr.eyebrow && c.truncated !== undefined && c.px === FrameMetrics.eyebrowPx) { found = c.mapToItem(fr, 0, 0).y; return }
        walk(c); if (found >= 0) return
      }
    }
    walk(fr)
    return found
  }
  // Yeti: the one clip line, and the switch slot of every voice module row
  function yetiInfo() {
    var clips = 0, rows = 0, rowsNoTog = 0, labXs = []
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible) continue
        if (c.text !== undefined && c.truncated !== undefined && /clip/i.test(c.text)) clips++
        if (c.tk !== undefined && c.dep !== undefined && c.half !== undefined) {
          if (c.dep === "") {
            rows++
            var hasTog = false, lx = -1
            for (var q = 0; q < c.children.length; q++) {
              var ch = c.children[q]
              if (ch.visible && ch.toggled !== undefined) hasTog = true
              if (ch.visible && ch.text !== undefined && ch.truncated !== undefined && lx < 0) lx = Math.round(ch.x)
            }
            // a row that has a module key must have its switch; a gain row (no key) may have none
            if (c.tk !== "" && !hasTog) rowsNoTog++
            if (labXs.indexOf(lx) < 0) labXs.push(lx)
          }
        }
        walk(c)
      }
    }
    walk(pg)
    return " clips=" + clips + " vrows=" + rows + " vnotog=" + rowsNoTog + " labx=" + labXs.join("+")
  }
  // footer strip: the hints own everything from FrameMetrics.hintsY down, as wide as the hint row; no drawn item of any
  // page (text or card, after clipping by its ancestors) may reach into it. The card's own spec caption (bottom left) is
  // frame furniture, not page content, and sits left of the hints. Returns "text@top-bottom" of every offender.
  function footerClashes(fr) {
    var top = FrameMetrics.hintsY, out = [], hx = fr.width
    for (var h = 0; h < fr.children.length; h++) if (fr.children[h].spacing === FrameMetrics.hintsSpacing) hx = fr.children[h].x
    if (hx >= fr.width) return ["no hint row"]
    function eff(c) { for (var a = c; a && a !== fr; a = a.parent) if (a.opacity < 0.05) return false; return true }
    function vis(c) {
      var p = c.mapToItem(fr, 0, 0), x0 = p.x, y0 = p.y, x1 = p.x + c.width, y1 = p.y + c.height
      for (var a = c.parent; a && a !== fr; a = a.parent) if (a.clip) {
        var q = a.mapToItem(fr, 0, 0)
        x0 = Math.max(x0, q.x); y0 = Math.max(y0, q.y); x1 = Math.min(x1, q.x + a.width); y1 = Math.min(y1, q.y + a.height)
      }
      return { x0: x0, y0: y0, x1: x1, y1: y1 }
    }
    function walk(it) {
      for (var k = 0; k < it.children.length; k++) {
        var c = it.children[k]
        if (!c.visible || c.width <= 0 || c.height <= 0) continue
        var ts = c.toString()
        if (it === fr && c.spacing === FrameMetrics.hintsSpacing) continue          // the hints themselves
        if (c.fillMode === Image.Tile || c.fragmentShader !== undefined || ts.indexOf("Glow") === 0 || ts.indexOf("DeviceFx") === 0) continue
        var drawn = (c.truncated !== undefined && c.text !== undefined && c.text !== "")
          || (c.radius !== undefined && c.border !== undefined && (c.color.a > 0.02 || c.border.width > 0) && c.width < FrameMetrics.cardW - 2 && c.height < FrameMetrics.cardH - 2)
        if (drawn && eff(c)) {
          var r = vis(c)
          if (r.x1 > hx && r.y1 > r.y0 && r.y1 > top + 0.5) out.push((c.text !== undefined ? String(c.text).substring(0, 14).replace(/[ ,]/g, "_") : "card") + "@" + Math.round(r.y0) + "-" + Math.round(r.y1))
        }
        walk(c)
      }
    }
    walk(fr)
    return out
  }
  function stageBottom(fr) {
    var b = 0
    var kids = fr.stage
    for (var i = 0; i < kids.length; i++) if (kids[i].visible && kids[i].width !== undefined)
      for (var k = 0; k < kids[i].children.length; k++) { var c = kids[i].children[k]; if (c.visible && c.height > 0) b = Math.max(b, c.mapToItem(fr, 0, c.height).y) }
    return b
  }
  function report(cs, t, fr) {
    var cut = cutTexts(pg)
    var so = stageOverflow(fr)
    var clash = heroClashes(fr)
    var v = fr.bodyView, b = fr.bodyBar
    var over = v.contentHeight > v.height + 1
    console.log("RESULT " + cs.n + " tab" + t + " y=" + fr.bodyY + " content=" + Math.round(fr.measured) + " h=" + v.height + " over=" + over + " bar=" + b.visible + " inter=" + v.interactive + " clash=[" + clash.join(",") + "] stageN=" + so.n + " stageOver=" + so.over + " cut=[" + cut.join(",") + "] kick=" + Math.round(kickerY(fr)) + " ov=[" + (cs.c === "SystemAudioPage" && pg.tab === 1 ? overlaps(pg).concat(chipClashes(pg)).join(",") : "") + "] eyeY=" + FrameMetrics.eyebrowY + (cs.c === "YetiPage" ? yetiInfo() : "") + (cs.c === "Atm50Page" && t === 0 ? athInfo() : "") + " maxr=" + Math.round(maxRight(fr)) + (cs.c === "Q3Page" && t === 4 ? " q3f=" + q3Footer(pg) : "") + " sbot=" + Math.round(stageBottom(fr)) + " foot=[" + footerClashes(fr).join(",") + "]")
  }
  Component.onCompleted: nextCase()
}
'''


def run_cases():
    d = tempfile.mkdtemp(prefix="no-scroll.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        os.symlink(os.path.join(ROOT, "qml"), os.path.join(d, "qml"))
        os.symlink(os.path.join(ROOT, "js"), os.path.join(d, "js"))
        os.symlink(os.path.join(ROOT, "assets"), os.path.join(d, "assets"))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@ROOT@@", ROOT))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"), FAKE_LOG=os.path.join(d, "calls.log"))
        os.makedirs(env["HOME"])
        # quickshell does not exit on Qt.quit(): read until the DONE line, then stop it
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        timer = threading.Timer(150, proc.kill)
        timer.start()
        lines = []
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if "RESULT " in l:
                    l = re.sub(r".*RESULT ", "", l).rstrip()
                    if l == "DONE":
                        break
                    lines.append(l)
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
        return lines
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "needs quickshell + omarchy shell")
class NoNeedlessScroll(unittest.TestCase):
    def test_scrollbar_only_when_content_overflows(self):
        lines = run_cases()
        self.assertTrue(lines, "harness printed nothing")
        bad, over = [], []
        for l in lines:
            if " load " in l or "noframe" in l:
                bad.append(l)
                continue
            m = re.search(r"over=(true|false) bar=(true|false) inter=(true|false)", l)
            if not m:
                bad.append(l)
                continue
            o, b, i = (x == "true" for x in m.groups())
            if o:
                over.append(l.split(" y=")[0])
                bad.append(l.split(" y=")[0] + " body overflows: scrolls although it must fit")
            if (b != o) or (i != o):
                bad.append(l)
            so = re.search(r"stageOver=(-?\d+)", l)
            if so and int(so.group(1)) > 0:
                bad.append(l.split(" y=")[0] + " stage content runs " + so.group(1) + "px below the body bottom")
            cu = re.search(r"cut=\[([^\]]*)\]", l)
            if cu and cu.group(1):
                bad.append(l.split(" y=")[0] + " text is cut or wider than its box: " + cu.group(1))
            k = re.search(r" kick=(-?\d+) .* eyeY=(\d+)", l)
            if k and int(k.group(1)) >= 0 and int(k.group(1)) != int(k.group(2)):
                bad.append(l.split(" y=")[0] + " kicker at y=" + k.group(1) + ", must be " + k.group(2) + " on every tab")
            ov = re.search(r" ov=\[([^\]]*)\]", l)
            if ov and ov.group(1):
                bad.append(l.split(" y=")[0] + " texts overlap: " + ov.group(1))
            at = re.search(r"seg=(-1) routing=0", l)
            if at:
                bad.append(l.split(" y=")[0] + " preset pills show no preset while Rigset Output is off")
            mr = re.search(r" maxr=(\d+)", l)
            qf = re.search(r"q3f=(\S+)", l)
            if qf and (qf.group(1) == "none" or max(int(x) for x in qf.group(1).split("+")) > 40):
                bad.append("Q3 tab4 footer is not broken into short lines: " + qf.group(1))
            yi = re.search(r"clips=(\d+) vrows=(\d+) vnotog=(\d+) labx=(\S+)", l)
            if yi:
                if int(yi.group(1)) > 1:
                    bad.append(l.split(" y=")[0] + " more than one clip counter: " + yi.group(1))
                if int(yi.group(3)) > 0:
                    bad.append(l.split(" y=")[0] + " voice rows with a module key but no switch: " + yi.group(3))
                if "+" in yi.group(4):
                    bad.append(l.split(" y=")[0] + " voice row labels not in one column (label x): " + yi.group(4))
            ft = re.search(r" foot=\[([^\]]*)\]", l)
            if ft and ft.group(1):
                bad.append(l.split(" y=")[0] + " content reaches into the footer-hint strip (y >= 709): " + ft.group(1))
            c = re.search(r"clash=\[([^\]]*)\]", l)
            if c and c.group(1):
                bad.append(l.split(" y=")[0] + " body overlaps the hero title block: " + c.group(1))
        # the pinned-key case must really show the picker, or the footer check above would pass for nothing
        pk = [l for l in lines if l.startswith("MxKeysPinned tab0 ")]
        if not pk or "foot=[" not in pk[0]:
            bad.append("MxKeysPinned tab0 not measured")
        # System audio lives in the stage: the test must see it (a body of 0 items would pass for nothing)
        for n in ("SystemAudio tab0", "SystemAudio tab1"):
            k = [int(re.search(r"stageN=(\d+)", l).group(1)) for l in lines if l.startswith(n + " ")]
            if not k or k[0] < 2:
                bad.append(n + " stage measured " + str(k) + " items: the test does not see the page")
        # System audio Sound is not half empty: the stage reaches down the card
        for n in ("SystemAudioBT tab1", "SystemAudioBTRoute tab1"):
            sb = [int(re.search(r" sbot=(\d+)", l).group(1)) for l in lines if l.startswith(n + " ")]
            if not sb or sb[0] < 600:
                bad.append(n + " content ends at y=" + str(sb) + ": the tab is half empty")
        # no empty band: a hero made of title + sub line only (no numeral) lets the controls start right under it
        for n in ("XM4 tab0", "XM4-ambient tab0", "SystemAudio tab0"):
            y = [int(re.search(r" y=(\d+)", l).group(1)) for l in lines if l.startswith(n + " ")]
            if not y or y[0] >= 300:
                bad.append(n + " body starts at " + str(y) + ", the hero leaves an empty band")
        print("OVERFLOW (still scroll): " + (", ".join(over) or "none"))
        for l in lines:
            print("  " + l)
        self.assertEqual(bad, [], "scrollbar or drag without overflow, or a page that did not load")


if __name__ == "__main__":
    unittest.main()
