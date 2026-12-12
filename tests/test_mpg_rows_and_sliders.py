"""MPG 321UX: (1) every row keeps its y in every colour preset (Customization keeps the warm-cool bar's space), (2) a tap on a
slider knob with no movement writes nothing, (3) Advanced colour: each channel has its own column (the value never touches the next letter).
Fake ddcutil only; never touches a real monitor. `python3 tests/test_mpg_rows_and_sliders.py --render OUT.png` renders Normal above Customization."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

FAKE = r'''#!/bin/sh
echo "$@" >> "$FAKE_LOG"
S="$FAKE_DIR/v14"; [ -f "$S" ] || echo 5 > "$S"
C="$FAKE_DIR/v10"; [ -f "$C" ] || echo 70 > "$C"
case " $* " in
  *" detect "*) printf 'Display 1\n   I2C bus:  /dev/i2c-8\n   DRM_connector: card1-DP-3\n   Monitor: MSI:MPG321UX OLED:\n'; exit 0;;
  *" setvcp "*)
    set -- $(echo "$@" | sed 's/.*setvcp//')
    if [ "$1" = 14 ] || [ "$1" = "0x14" ]; then
      [ -f "$FAKE_DIR/refuse" ] && exit 0
      case "$2" in 8) echo 4 > "$S";; 5) echo 5 > "$S";; 4) echo 6 > "$S";; 11) echo 7 > "$S";; esac
    fi
    exit 0;;
esac
ans() {
  case "$1" in
    10) echo "VCP 10 C 100 100";; 12) echo "VCP 12 C $(cat $C) 100";; 14) printf 'VCP 14 SNC x%02x\n' "$(cat $S)";; DC) echo "VCP DC SNC x02";;
    60) echo "VCP 60 SNC x0f";; 62) echo "VCP 62 C 70 100";; 8D) echo "VCP 8D SNC x02";;
    16|18|1A|6C|6E|70) echo "VCP $1 C 50 100";;
    AE) echo "VCP AE C 23970 65535";; C0) echo "VCP C0 C 1559 65535";; C8) echo "VCP C8 SNC x12";; B2) echo "VCP B2 SNC x01";; DF) echo "VCP DF 2.1";;
  esac
}
case " $* " in
  *" getvcp "*) seen=0; for a in "$@"; do [ "$seen" = 1 ] && ans "$a"; [ "$a" = getvcp ] && seen=1; done; exit 0;;
esac
exit 1
'''

QML = '''import QtQuick
import Quickshell
ShellRoot { id: sr
  property var win: null
  Component.onCompleted: {
  win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1128; height: 748; color: "#14141a" }', sr, "win")
  var c = Qt.createComponent("qml/MonitorPage.qml")
  if (c.status !== 1) { console.log("RESULT load " + c.errorString()); Qt.quit(); return }
  var o = c.createObject(win.contentItem, { e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true, pollMs: 1000 })
  var step = 0
  function find(it, name) { if (!it) return null; if (it.objectName === name) return it; var k = it.children || []; for (var i = 0; i < k.length; i++) { var r = find(k[i], name); if (r) return r } return null }
  function ys() { var r = []; var names = ["slider:brightness", "slider:contrast", "slider:volume"]
    for (var i = 0; i < names.length; i++) { var s = find(o, names[i]); r.push(s ? Math.round(s.mapToItem(null, 0, 0).y) : -1) }
    return r.join(",") }
  function plain(it) { for (var q = 0; q < it.children.length; q++) { var c = it.children[q]
    if ((c.source !== undefined && /dither/.test(String(c.source))) || c.fragmentShader !== undefined || c.blurEnabled !== undefined || c.toString().indexOf("Glow") === 0 || c.toString().indexOf("DeviceFx") === 0) c.visible = false; else plain(c) } }
  var k = Qt.createQmlObject('import QtQuick; Timer { interval: 400; repeat: true; running: true }', o)
  k.triggered.connect(function() {
    step++
    if (step === 5) console.log("RESULT ys normal " + ys() + " preset=" + o.presetV)
    if (step === 3) { var s = find(o, "slider:contrast"); s.pressAt(s.posx(s.value) + 3); s.releaseNow(); console.log("RESULT tapped contrast=" + s.value) }
    if (step === 6) { plain(o); win.contentItem.grabToImage(function(r) { r.saveToFile("@@OUT@@.normal.png"); console.log("RESULT shot normal") }) }
    if (step === 8) o.kitWrite("preset", 7, function(ok, msg) { console.log("RESULT custom ok=" + ok) })
    if (step === 20) { o.advOpen = true; console.log("RESULT ys custom " + ys() + " preset=" + o.presetV) }
    if (step === 23) { plain(o); win.contentItem.grabToImage(function(r) { r.saveToFile("@@OUT@@.custom.png"); console.log("RESULT shot custom") }) }
    if (step === 27) { console.log("RESULT END"); Qt.quit() }
  })
} }
'''


def run(out):
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
        for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
            if os.path.exists(os.path.join(ROOT, x)):
                os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
        with open(os.path.join(d, "shell.qml"), "w") as fh: fh.write(QML.replace("@@OUT@@", out))
        bindir = os.path.join(d, "bin")
        os.mkdir(bindir)
        fake = os.path.join(bindir, "ddcutil")
        with open(fake, "w") as fh: fh.write(FAKE)
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
        fd = os.path.join(d, "fake")
        os.mkdir(fd)
        log = os.path.join(d, "ddc.log")
        open(log, "w").close()
        env = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], FAKE_LOG=log, FAKE_DIR=fd, QT_QPA_PLATFORM="offscreen",
                   XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
        os.makedirs(env["HOME"])
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=120)
        with open(log) as fh: return p.stdout + p.stderr, fh.read().splitlines()


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class Nits3(unittest.TestCase):
    def test_rows_keep_y_and_tap_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            out, calls = run(os.path.join(t, "s"))
        self.assertIn("RESULT END", out, out[-1500:])
        ys = [l.split(" ys ")[1].split()[1] for l in out.splitlines() if "RESULT ys " in l]
        self.assertEqual(len(ys), 2, out[-1500:])
        self.assertEqual(ys[0], ys[1], ys)
        self.assertIn("preset=7", out.split("RESULT ys custom")[1].splitlines()[0])
        self.assertIn("RESULT tapped contrast=70", out)
        self.assertEqual([c for c in calls if "setvcp 12" in c], [], calls)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--render":
        from PIL import Image
        out = os.path.abspath(sys.argv[2])
        run(out)
        a, b = Image.open(out + ".normal.png"), Image.open(out + ".custom.png")
        box = (470, 90, 1128, 520)
        a, b = a.crop(box), b.crop((470, 90, 1128, 660))
        im = Image.new("RGB", (a.width, a.height + b.height + 4), "#3a3a44")
        im.paste(a, (0, 0)); im.paste(b, (0, a.height + 4)); im.save(out)
        os.remove(out + ".normal.png"); os.remove(out + ".custom.png")
    else:
        unittest.main()
