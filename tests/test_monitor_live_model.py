"""One live model: after a write the page shows what the MONITOR holds, never a stale number, and "Saving…" ends at read-back.

Fake `ddcutil` with state (no real monitor, no real write). Contrast starts at 70. The monitor is slow: right after
`setvcp 12 40` its first read of 0x12 still says 70, so the helper's read-back differs and the set fails. The page must then
re-read the whole monitor (it now holds 40), show 40 in every view (slider value, Device, glance), and clear `saving`.
A second case sets brightness normally: 2 ddcutil calls (setvcp + getvcp), the model merges the read-back, `saving` ends."""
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
S="$FAKE_STATE"
echo "$@" >> "$FAKE_LOG"
get() { [ -f "$S/$1" ] && cat "$S/$1" || echo "$2"; }
case " $* " in
  *" detect "*) printf 'Display 1\n   I2C bus:  /dev/i2c-8\n   DRM_connector: card1-DP-3\n   Monitor: MSI:MPG321UX OLED:\n'; exit 0;;
  *" setvcp "*) set -- $(echo "$@" | sed 's/.*setvcp//'); c=$(echo "$1" | tr a-z A-Z); c=${c#0X}; v=$2
                [ "$c" = 12 ] && touch "$S/slow"
                echo "$v" > "$S/$c"; exit 0;;
esac
ans() {
  case "$1" in
    10) echo "VCP 10 C $(get 10 100) 100";;
    12) if [ -f "$S/slow" ]; then rm "$S/slow"; echo "VCP 12 C 70 100"; else echo "VCP 12 C $(get 12 70) 100"; fi;;
    14) echo "VCP 14 SNC x06";; DC) echo "VCP DC SNC x02";;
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
  var o = c.createObject(null, { e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true, pollMs: 3600000 })
  var step = 0
  var k = Qt.createQmlObject('import QtQuick; Timer { interval: 300; repeat: true; running: true }', o)
  var sawSaving = false
  k.triggered.connect(function() {
    step++
    if (o.saving) sawSaving = true
    if (step === 8) console.log("RESULT open contrast=" + o.contrast + " brightness=" + o.brightness + " saving=" + o.saving)
    if (step === 9) o.ask("contrast", 40)
    if (step === 24) { console.log("RESULT after-slow contrast=" + o.contrast + " st=" + o.st.contrast + " want=" + JSON.stringify(o.want) + " saving=" + o.saving + " sawSaving=" + sawSaving); o.ask("brightness", 55) }
    if (step === 36) { console.log("RESULT after-set brightness=" + o.brightness + " st=" + o.st.brightness + " want=" + JSON.stringify(o.want) + " saving=" + o.saving); console.log("RESULT done"); Qt.quit() }
  })
} }
'''


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(SHELL), "quickshell or the shell Commons are missing")
class LiveModel(unittest.TestCase):
    def test_no_stale_value_and_saving_ends(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(SHELL, x), os.path.join(d, x))
            for x in ("qml", "js", "helpers", "assets", "shaders", "i18n"):
                if os.path.exists(os.path.join(ROOT, x)):
                    os.symlink(os.path.join(ROOT, x), os.path.join(d, x))
            open(os.path.join(d, "shell.qml"), "w").write(QML)
            bindir, state = os.path.join(d, "bin"), os.path.join(d, "monitor-state")
            os.mkdir(bindir)
            os.mkdir(state)
            fake = os.path.join(bindir, "ddcutil")
            open(fake, "w").write(FAKE)
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
            log = os.path.join(d, "ddc.log")
            open(log, "w").close()
            env = dict(os.environ, PATH=bindir + ":" + os.environ["PATH"], FAKE_LOG=log, FAKE_STATE=state, QT_QPA_PLATFORM="offscreen",
                       XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            out = p.stdout + p.stderr
            self.assertIn("RESULT done", out, out[-1500:])
            self.assertIn("RESULT open contrast=70 brightness=100 saving=false", out)
            # slow monitor: the set failed its read-back, the page re-read the monitor and shows what it holds (40), spinner ended
            self.assertIn("RESULT after-slow contrast=40 st=40 want={} saving=false sawSaving=true", out)
            # normal set: the read-back is merged, nothing pending, spinner ended
            self.assertIn("RESULT after-set brightness=55 st=55 want={} saving=false", out)
            calls = open(log).read().splitlines()
            sets = [c.split("setvcp")[1].split() for c in calls if "setvcp" in c]
            self.assertEqual(sets, [["12", "40"], ["10", "55"]], calls)
            i = max(n for n, c in enumerate(calls) if "setvcp 10" in c or "setvcp 0x10" in c or " 10 55" in c)
            self.assertEqual(len(calls) - i, 2, calls[i - 2:])         # setvcp + one getvcp, nothing else after the brightness set


if __name__ == "__main__":
    unittest.main()
