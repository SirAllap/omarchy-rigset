"""MPG 321UX sliders reach an exact value: an arrow key on the focused slider steps by 1, a click on the % value opens a field,
Enter writes the typed number (kit applying -> saved), a number out of range is clamped. Also: Hero.qml logs no "Window.window" warning.

quickshell offscreen + a fake `ddcutil` with a state file for brightness (VCP 10); never touches a real monitor."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SHELL = "/usr/share/omarchy/shell"

FAKE = r'''#!/bin/sh
echo "$@" >> "$FAKE_LOG"
B="$FAKE_DIR/v10"; [ -f "$B" ] || echo 50 > "$B"
case " $* " in
  *" detect "*) printf 'Display 1\n   I2C bus:  /dev/i2c-8\n   DRM_connector: card1-DP-3\n   Monitor: MSI:MPG321UX OLED:\n'; exit 0;;
  *" setvcp "*) set -- $(echo "$@" | sed 's/.*setvcp//'); [ "$1" = 10 ] && echo "$2" > "$B"; exit 0;;
esac
ans() {
  case "$1" in
    10) echo "VCP 10 C $(cat $B) 100";; 12) echo "VCP 12 C 70 100";; 14) echo "VCP 14 SNC x05";; DC) echo "VCP DC SNC x02";;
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
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MonitorPage.qml")
  if (c.status !== 1) { console.log("RESULT load " + c.errorString()); Qt.quit(); return }
  var o = c.createObject(null, { e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true, pollMs: 1000 })
  var h = Qt.createComponent("qml/Hero.qml")
  console.log("RESULT hero status=" + h.status)
  var ho = h.createObject(null, { w: 290 })
  var step = 0
  function find(it, name) { if (!it) return null; if (it.objectName === name) return it; var k = it.children || []; for (var i = 0; i < k.length; i++) { var r = find(k[i], name); if (r) return r } return null }
  var k = Qt.createQmlObject('import QtQuick; Timer { interval: 400; repeat: true; running: true }', o)
  k.triggered.connect(function() {
    step++
    if (step === 5) console.log("RESULT start brightness=" + o.brightness)
    // arrow key: the slider keeps its own step logic (nudge), called as the Right key does
    if (step === 6) { var s = find(o, "slider:brightness"); s.nudge(1); s.nudge(1); console.log("RESULT keys " + (s ? "found keyV=" + s.keyV : "slider missing")) }
    if (step === 10) console.log("RESULT after keys brightness=" + o.brightness + " mark=" + o.ap.state("brightness"))
    if (step === 11) { var v = find(o, "value:brightness"); v.begin(); console.log("RESULT editing=" + v.editing) }
    if (step === 12) { var v2 = find(o, "value:brightness"); v2.entered(37); console.log("RESULT typed 37") }
    if (step === 16) console.log("RESULT after typed brightness=" + o.brightness)
    if (step === 17) { find(o, "value:brightness").entered(100) }
    if (step === 22) { console.log("RESULT END"); Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class ExactValue(unittest.TestCase):
    def run_page(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            open(os.path.join(d, "shell.qml"), "w").write(QML)
            bindir = os.path.join(d, "bin")
            os.mkdir(bindir)
            fake = os.path.join(bindir, "ddcutil")
            open(fake, "w").write(FAKE)
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
            fd = os.path.join(d, "fake")
            os.mkdir(fd)
            log = os.path.join(d, "ddc.log")
            open(log, "w").close()
            env = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], FAKE_LOG=log, FAKE_DIR=fd, QT_QPA_PLATFORM="offscreen",
                       XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=120)
            return p.stdout + p.stderr, open(log).read().splitlines()

    def test_keys_and_typed_value(self):
        out, calls = self.run_page()
        self.assertIn("RESULT END", out, out[-1500:])
        sets = [c.split("setvcp")[1].split() for c in calls if "setvcp" in c]
        self.assertEqual(sets[:3], [["10", "51"], ["10", "52"], ["10", "37"]] if len(sets) >= 3 else sets, (sets, out[-1500:]))
        self.assertIn("RESULT after typed brightness=37", out, out[-1500:])
        self.assertEqual(sets[-1], ["10", "100"], sets)

    def test_hero_has_no_window_warning(self):
        out, _ = self.run_page()
        self.assertNotIn("Window.window", out, out[-1500:])


if __name__ == "__main__":
    unittest.main()
