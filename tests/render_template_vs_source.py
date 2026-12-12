#!/usr/bin/env python3
"""Render a FAKE Acme fixture page (tests/fixtures/<name>, wired from a kit in templates/) next to the page it comes from, offscreen, side by side.
Usage: tests/render_template_vs_source.py mouse-gaming OUT.png        (fixture acme-mouse-gaming vs the gaming mouse page)
       tests/render_template_vs_source.py headphones-plain OUT.png   (fixture acme-headphones-plain vs the ATH-M50xBT2 page)
The source page runs on fixture data (PRO X: a fake Store whose helper answers nothing; ATH: bt and sink data set by hand), the Acme page on
its stub. No device is touched. Plain Image instead of the photo shader (no GPU offscreen), like tests/render_pages.py."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
KITS = {"mouse-gaming": ("acme-mouse-gaming", "AcmeMouseGamingPage", "gaming mouse page (CardView)", "prox"),
        "headphones-plain": ("acme-headphones-plain", "AcmeHeadphonesPlainPage", "plain headphones page (Atm50Page)", "atm")}
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property int ci: 0
  property var pg: null
  property var win: null
  property var store: null
  function plain(it) {
    for (var k = 0; k < it.children.length; k++) { var c = it.children[k]
      if (c.source !== undefined && /dither|glow|halo|refl|shadow/.test(String(c.source)) && c.fragmentShader === undefined) { c.visible = false; continue }
      if (c.fragmentShader !== undefined && c.source && c.source.source !== undefined && String(c.source.source).indexOf("assets") >= 0) {
        c.visible = false
        Qt.createQmlObject('import QtQuick; Image { smooth: true; mipmap: true }', c.parent, "img")
        var im = c.parent.children[c.parent.children.length - 1]
        im.x = c.x; im.y = c.y; im.width = c.width; im.height = c.height; im.z = c.z; im.source = c.source.source
      } else { var ts = c.toString(); if (c.blurEnabled !== undefined || c.fragmentShader !== undefined || ts.indexOf("Glow") === 0 || ts.indexOf("DeviceFx") === 0 || ts.indexOf("ShaderEffect") >= 0) c.visible = false; else plain(c) } }
  }
  // the fake helper fails every call: keep the fake Store awake and with its values, like a mouse that answers
  Timer { id: keep; interval: 40; repeat: true; onTriggered: { if (store) { store.failures = 0; store.hasData = true; store.battery = 80; store.dpi = 800 } } }
  Timer { id: tm; interval: 2500; onTriggered: sr.shot() }
  function nextCase() {
    if (pg) { pg.destroy(); win.destroy(); pg = null }
    if (ci >= 2) { console.log("RESULT DONE"); Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
    if (ci === 0 && "@@SRC@@" === "atm") {
      var ac = Qt.createComponent("qml/Atm50Page.qml")
      pg = ac.createObject(win.contentItem, { e: { id: "atm", kind: "headphones", name: "LE_ATH-M50xBT2", address: "00:11:22:33:44:55", power: { pct: 80 } }, bt: { ok: true, address: "00:11:22:33:44:55", battery: 80, active: "ldac", active_label: "LDAC", codecs: [ { id: "sbc", label: "SBC", active: false }, { id: "aac", label: "AAC", active: false }, { id: "ldac", label: "LDAC", active: true } ], ldac: { offered: true, quality: "auto", options: ["auto", "hq", "sq", "mq"] }, lowlat: { target: "sbc", on: false }, latency_ms: 190, services: ["a", "b"], firmware: "" } })
      pg.st = { default: "bluez_output.00_11_22_33_44_55.1", sinks: [ { name: "bluez_output.00_11_22_33_44_55.1", label: "LE_ATH-M50xBT2", default: true, vol: 50, mute: false, ports: [], active_port: "", codec: "ldac" } ], jack: { plugged: false }, autoswitch: { active: false }, chain: { active: true, default: true, preset: "flat", presets: ["flat", "gaming", "music", "movie", "voice_clarity"], target: "bluez_output.00_11_22_33_44_55.1", params: { pre: 0, bass: 0, eq_on: true, eq0: 0, eq1: 0, eq2: 0, eq3: 0, eq4: 0 }, lock: { device: "x", bluetooth: false, shape: false, locked: false } } }
    } else if (ci === 0) {
      var cc = Qt.createComponent("qml/CardView.qml")
      var sc = Qt.createComponent("qml/Store.qml")
      store = sc.createObject(win.contentItem, { hasData: true, deviceName: "G PRO X SUPERLIGHT", battery: 80, dpi: 800, rate: 1, onboard: false, cur: 1, dpiMin: 100, dpiMax: 25600, perm: "ok", spec: { model: "G PRO X SUPERLIGHT" } })
      pg = cc.createObject(win.contentItem, { st: store, width: 1128, height: 748, receiverPresent: true })
      keep.start()
    } else {
      var comp = Qt.createComponent("qml/@@PAGE@@.qml")
      pg = comp.createObject(win.contentItem, { e: { id: "acme", kind: "@@RK@@", name: "@@NAME@@", link: "@@LINK@@" }, helper: "@@STUB@@" })
      pg.active = true
    }
    tm.start()
  }
  function shot() {
    plain(pg)
    win.contentItem.grabToImage(function(res) { keep.stop(); res.saveToFile("@@DIR@@/" + (ci === 0 ? "src" : "acme") + ".png"); console.log("RESULT " + (ci === 0 ? "src" : "acme") + " ok"); ci++; nextCase() })
  }
  Component.onCompleted: nextCase()
}
'''


def main():
    kit, out = sys.argv[1], os.path.abspath(sys.argv[2])
    fx, page, label, src = KITS[kit]
    FIX = os.path.join(ROOT, "tests", "fixtures", fx)
    meta = {"mouse-gaming": ("mouse", "Acme Gaming Mouse", "usb"), "headphones-plain": ("headphones", "Acme Studio Headphones", "bluetooth")}[kit]
    d = tempfile.mkdtemp(prefix="vsprox.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "qml"))
        for f in os.listdir(os.path.join(ROOT, "qml")):
            os.symlink(os.path.join(ROOT, "qml", f), os.path.join(d, "qml", f))
        os.symlink(os.path.join(FIX, page + ".qml"), os.path.join(d, "qml", page + ".qml"))
        os.mkdir(os.path.join(d, "helpers"))     # the fake Store helper answers nothing: no device is touched
        for f in os.listdir(os.path.join(ROOT, "helpers")):
            os.symlink(os.path.join(ROOT, "helpers", f), os.path.join(d, "helpers", f))
        os.unlink(os.path.join(d, "helpers", "rigset-ctl"))
        with open(os.path.join(d, "helpers", "rigset-ctl"), "w") as f:
            f.write('#!/bin/sh\necho \'{"ok": false, "error": "fake", "code": "no_device"}\'\n')
        os.chmod(os.path.join(d, "helpers", "rigset-ctl"), 0o755)
        shot_dir = os.path.join(d, "shots")
        os.mkdir(shot_dir)
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML.replace("@@STUB@@", os.path.join(FIX, "acme-ctl")).replace("@@DIR@@", shot_dir).replace("@@SRC@@", src).replace("@@PAGE@@", page)
                    .replace("@@RK@@", meta[0]).replace("@@NAME@@", meta[1]).replace("@@LINK@@", meta[2]))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state"))
        os.makedirs(env["HOME"])
        proc = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(120, proc.kill)
        t.start()
        try:
            for raw in proc.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG") and "RESULT" not in l:
                    print(l.rstrip())
                if "RESULT " in l:
                    print(re.sub(r".*RESULT ", "", l).strip())
                    if "DONE" in l:
                        break
        finally:
            t.cancel(); proc.kill(); proc.wait()
        from PIL import Image, ImageDraw
        ims = []
        for n in ("src", "acme"):
            im = Image.open(os.path.join(shot_dir, n + ".png")).convert("RGBA")
            bg = Image.new("RGBA", im.size, (20, 20, 26, 255))
            bg.alpha_composite(im)
            ims.append(bg.convert("RGB"))
        w, h = ims[0].size
        sheet = Image.new("RGB", (w * 2 + 30, h + 50), (10, 10, 14))
        dr = ImageDraw.Draw(sheet)
        for i, (im, name) in enumerate(zip(ims, (label, "Acme fixture (templates/%s, fake)" % kit))):
            sheet.paste(im, (10 + i * (w + 10), 40))
            dr.text((14 + i * (w + 10), 14), name, fill=(220, 220, 230))
        sheet.save(out)
        print("saved", out, sheet.size)
    finally:
        shutil.rmtree(d, ignore_errors=True)


main()
