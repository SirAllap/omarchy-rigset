"""The monitor page never writes on open, on load or on restore: only a user action does.

Loads MonitorPage.qml in quickshell (offscreen) with a fake `ddcutil` on PATH that answers the real values of the
monitor (0x14 = 6, 0xDC = 2) and logs every call. Opening must read only (zero setvcp). A click that lands in the
first 500 ms is ignored. A later user action writes exactly once (positive control, so the test cannot pass by the
page being dead).  Skipped when quickshell or the shell's Commons are absent."""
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
case " $* " in
  *" detect "*) printf 'Display 1\n   I2C bus:  /dev/i2c-8\n   DRM_connector: card1-DP-3\n   Monitor: MSI:MPG321UX OLED:\n'; exit 0;;
  *" setvcp "*) exit 0;;
esac
ans() {
  case "$1" in
    10) echo "VCP 10 C 100 100";; 12) echo "VCP 12 C 70 100";; 14) echo "VCP 14 SNC x06";; DC) echo "VCP DC SNC x02";;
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
  console.log("RESULT status=" + c.status + " " + (c.status === 3 ? c.errorString() : ""))
  var o = c.createObject(null, { e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true })
  var t = Qt.createQmlObject('import QtQuick; Timer { interval: 1; repeat: false }', o)
  var step = 0
  var k = Qt.createQmlObject('import QtQuick; Timer { interval: 300; repeat: true; running: true }', o)
  k.triggered.connect(function() {
    step++
    if (step === 1) { o.ask("preset", 4); o.key("2"); o.ask("volume", 10); o.ask("mute", 1); o.ask("reset50", 50) }                       // too early: must all be ignored
    if (step === 8) console.log("RESULT shown=" + o.shown + " preset=" + o.presetV + " mode=" + o.modeV + " mark=before")
    if (step === 9) o.ask("contrast", 50)                                   // a real user action, later
    if (step === 16) { console.log("RESULT done"); Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class NoWriteOnOpen(unittest.TestCase):
    def test_open_reads_only_user_action_writes(self):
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
            log = os.path.join(d, "ddc.log")
            open(log, "w").close()
            env = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], FAKE_LOG=log, QT_QPA_PLATFORM="offscreen",
                       XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            out = p.stdout + p.stderr
            calls = open(log).read().splitlines()
            sets = [c for c in calls if "setvcp" in c]
            self.assertIn("RESULT done", out, out[-1500:])
            self.assertTrue(any("getvcp" in c for c in calls), "the page never read the monitor: " + out[-800:])
            self.assertIn("shown=true preset=6 mode=2", out)           # real values, untouched by the early clicks
            # the early ask("preset", 4) and key("2") wrote nothing; the later contrast ask wrote exactly once
            self.assertEqual([c.split("setvcp")[1].split() for c in sets], [["12", "50"]], calls)


if __name__ == "__main__":
    unittest.main()
