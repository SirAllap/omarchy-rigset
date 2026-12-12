"""Each colour-temperature chip of the monitor page calls `set preset N` (N = 4/5/6/7), a write the monitor does not
take shows failed (never silence), and the page re-reads on an interval (no writes) so a change made on the OSD shows.

quickshell offscreen + a fake `ddcutil` with a state file (0x14 write codes 8/5/4/11 -> read 4/5/6/7); the fake never
touches a real monitor."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from qs_env import qs_env
import os
import shutil
import stat
import subprocess
import tempfile
import threading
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
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/MonitorPage.qml")
  if (c.status !== 1) { console.log("RESULT load " + c.errorString()); Qt.quit(); return }
  var o = c.createObject(null, { e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true, pollMs: 1000 })
  var step = 0, order = [6, 7, 4, 5], seen = []
  var k = Qt.createQmlObject('import QtQuick; Timer { interval: 400; repeat: true; running: true }', o)
  k.triggered.connect(function() {
    step++
    if (step === 5) console.log("RESULT start preset=" + o.presetV)
    // chips: 6 Warm, 7 Customization, 4 Cool, 5 Normal, one every 2 s, through the page's own write path (the kit's)
    if (step >= 6 && step < 6 + 5 * order.length && (step - 6) % 5 === 0) {
      var v = order[(step - 6) / 5]
      var taken = o.kitWrite("preset", v, function(ok, msg) { console.log("RESULT done v=" + v + " ok=" + ok) })
      console.log("RESULT click v=" + v + " taken=" + taken)
    }
    if (step >= 6 + 5 * order.length && step < 6 + 5 * order.length + 2) {
      if (step === 6 + 5 * order.length) console.log("RESULT after preset=" + o.presetV)
    }
    if (step === 40) { console.log("RESULT poll preset=" + o.presetV + " contrast=" + o.contrast) }
    if (step === 41) { console.log("RESULT END"); Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class PresetChips(unittest.TestCase):
    def run_page(self, refuse=False, outside=False):
        """outside: at 11 s something else (OSD) sets the monitor to Warm (0x14 read 6) and contrast 69."""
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
            if refuse:
                open(os.path.join(fd, "refuse"), "w").close()
            log = os.path.join(d, "ddc.log")
            open(log, "w").close()
            env = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], FAKE_LOG=log, FAKE_DIR=fd, QT_QPA_PLATFORM="offscreen",
                       XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            if outside:
                def osd():
                    open(os.path.join(fd, "v14"), "w").write("6\n")
                    open(os.path.join(fd, "v10"), "w").write("69\n")
                t = threading.Timer(11, osd)
                t.start()
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=120)
            if outside:
                t.cancel()
            return p.stdout + p.stderr, open(log).read().splitlines()

    def test_each_chip_calls_set_preset(self):
        out, calls = self.run_page()
        self.assertIn("RESULT END", out, out[-1500:])
        sets = [c.split("setvcp")[1].split() for c in calls if "setvcp" in c]
        # the monitor write codes of Warm, Customization, Cool, Normal (Normal is already 5 only at start: it is last, after Cool)
        self.assertEqual(sets, [["14", "4"], ["14", "11"], ["14", "8"], ["14", "5"]], (sets, out[-1500:]))
        for v in (6, 7, 4, 5):
            self.assertIn("done v=%d ok=true" % v, out)

    def test_outside_change_is_read_back_without_writes(self):
        out, calls = self.run_page(outside=True)
        self.assertIn("RESULT poll preset=6 contrast=69", out, out[-1500:])
        self.assertEqual(len([c for c in calls if "setvcp" in c]), 4, calls)       # the 4 chip clicks only; the poll wrote nothing

    def test_refused_write_shows_failed(self):
        out, _ = self.run_page(refuse=True)
        self.assertIn("done v=6 ok=false", out, out[-1500:])


if __name__ == "__main__":
    unittest.main()
