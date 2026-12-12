#!/usr/bin/env python3
"""Frame strip of the OLED monitor backdrop (kind "pixels") next to the XM4 one: tile size and page size, 4 frames each.
Usage: tests/render_oled_anim.py OUT.png   (offscreen quickshell; photos are plain Images, no GPU shader)"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os, re, shutil, subprocess, sys, tempfile, threading
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
SHELL = "/usr/share/omarchy/shell"
TS = [1.0, 14.0, 27.0, 40.0]
QML = r'''
import QtQuick
import Quickshell
import "qml"
ShellRoot {
  id: sr
  property var cases: [@@CASES@@]
  property int ci: 0
  property var win: null
  function next() {
    if (win) win.destroy()
    if (ci >= cases.length) { console.log("RESULT DONE"); Qt.quit(); return }
    var c = cases[ci]
    win = Qt.createQmlObject('import QtQuick; import "qml"; Window { visible: true; width: ' + c.w + '; height: ' + c.h + '; color: "#14141a"
      Rectangle { id: card; anchors.fill: parent; color: "#1b1b22" }
      DeviceFx { id: fx; anchors.fill: parent; paused: true; kind: "' + c.k + '"; level: ' + c.l + '; speed: 0.25; strength: ' + c.s + '; tone: "' + c.tone + '"; t: ' + c.t + ' }
      Image { anchors.centerIn: parent; height: parent.height * 0.7; fillMode: Image.PreserveAspectFit; source: "file://@@ROOT@@/' + c.img + '" }
    }', sr, "win")
    tm.start()
  }
  Timer { id: tm; interval: 700; onTriggered: win.contentItem.grabToImage(function(r) { r.saveToFile("@@DIR@@/" + sr.cases[sr.ci].n + ".png"); sr.ci++; sr.next() }) }
  Component.onCompleted: next()
}
'''
def main():
    out = os.path.abspath(sys.argv[1]); d = tempfile.mkdtemp(prefix="oled.", dir="/dev/shm"); fr = os.path.join(d, "frames"); os.makedirs(fr)
    cases = []
    rows = [("oled", "pixels", 0.7, "#6ea8ff", "assets/art/monitor-art.png"), ("xm4", "audio", -1, "#6ea8ff", "assets/art/xm4-art.png")]
    for (name, k, l, tone, img) in rows:
        for size, (w, h, s) in (("tile", (320, 180, 0.75)), ("page", (640, 380, 0.55))):
            for i, t in enumerate(TS):
                cases.append('{n:"%s-%s-%d",w:%d,h:%d,k:"%s",l:%s,s:%s,tone:"%s",t:%s,img:"%s"}' % (name, size, i, w, h, k, l, s, tone, t, img))
    # brightness check: the same tile at 20 % and 70 %
    for l in (0.2, 0.7):
        cases.append('{n:"oled-b%d",w:320,h:180,k:"pixels",l:%s,s:0.75,tone:"#6ea8ff",t:14,img:"assets/art/monitor-art.png"}' % (int(l * 100), l))
    try:
        for x in ("Commons", "Ui", "services"): os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "assets", "shaders", "i18n"): os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        open(os.path.join(d, "shell.qml"), "w").write(QML.replace("@@CASES@@", ",".join(cases)).replace("@@DIR@@", fr).replace("@@ROOT@@", ROOT))
        env = qs_env(HOME=os.path.join(d, "home"), XDG_STATE_HOME=os.path.join(d, "state")); os.makedirs(env["HOME"])
        p = subprocess.Popen(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t = threading.Timer(90, p.kill); t.start()
        try:
            for raw in p.stdout:
                l = re.sub(r"\x1b\[[0-9;]*m", "", raw)
                if os.environ.get("RENDER_DEBUG"): print(l.rstrip())
                if "RESULT DONE" in l: break
        finally: t.cancel(); p.kill(); p.wait()
        from PIL import Image, ImageDraw
        def ld(n): return Image.open(os.path.join(fr, n + ".png")).convert("RGB")
        pad = 10; rowsimg = []
        for name in ("oled", "xm4"):
            for size in ("tile", "page"):
                ims = [ld("%s-%s-%d" % (name, size, i)) for i in range(4)]
                W = sum(i.width for i in ims) + pad * 5; H = ims[0].height + pad * 2 + 16
                r = Image.new("RGB", (W, H), (10, 10, 14)); dr = ImageDraw.Draw(r); x = pad
                dr.text((pad, 2), "%s %s: t = %s s" % (name.upper(), size, ", ".join(str(int(t)) for t in TS)), fill=(190, 190, 200))
                for im in ims: r.paste(im, (x, 16 + pad)); x += im.width + pad
                rowsimg.append(r)
        b = [ld("oled-b20"), ld("oled-b70")]
        r = Image.new("RGB", (b[0].width * 2 + pad * 3, b[0].height + pad * 2 + 16), (10, 10, 14)); ImageDraw.Draw(r).text((pad, 2), "OLED tile, brightness 20 % (left) vs 70 % (right)", fill=(190, 190, 200))
        r.paste(b[0], (pad, 16 + pad)); r.paste(b[1], (b[0].width + 2 * pad, 16 + pad)); rowsimg.append(r)
        W = max(i.width for i in rowsimg); H = sum(i.height for i in rowsimg)
        o = Image.new("RGB", (W, H), (10, 10, 14)); y = 0
        for i in rowsimg: o.paste(i, (0, y)); y += i.height
        o.save(out); print("wrote", out, o.size)
    finally: shutil.rmtree(d, ignore_errors=True)
main()
