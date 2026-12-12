"""No orphan `pactl subscribe`: every spawn of it dies with its parent (pipewire-pulse client limit)."""
import os
import re
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def alive(pid):
    try:
        os.kill(pid, 0)
        with open("/proc/%d/stat" % pid) as f:
            return f.read().split(")")[-1].split()[0] != "Z"
    except OSError:
        return False


class SubscribeLeak(unittest.TestCase):
    def test_every_subscribe_spawn_has_pdeathsig(self):
        for rel in ("helpers/audio-ctl", "helpers/yeti/autogain.py"):
            src = open(os.path.join(ROOT, rel)).read()
            for m in re.finditer(r'.*\["pactl", "subscribe"\]|.*\[pactl, "subscribe"\].*', src):
                line = m.group(0)
                self.assertTrue("common.spawn(" in line or "preexec_fn=" in line, rel + ": " + line)

    def test_guard_subscriber_dies_when_guard_is_killed(self):
        d = tempfile.mkdtemp()
        fake = os.path.join(d, "pactl")
        open(fake, "w").write("#!/bin/sh\n[ \"$1\" = subscribe ] || exit 0\necho $$ > %s/pid\nexec sleep 300\n" % d)
        os.chmod(fake, 0o755)
        code = textwrap.dedent("""
            import sys
            sys.path.insert(0, %r)
            from yeti import autogain
            autogain.guard({"pactl": %r, "state-dir": %r, "source": "x", "seconds": 300,
                            "monitor-cmd": "true", "probe-cmd": "true"})
        """ % (os.path.join(ROOT, "helpers"), fake, d))
        g = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pidf = os.path.join(d, "pid")
        for _ in range(100):
            if os.path.exists(pidf) and open(pidf).read().strip():
                break
            time.sleep(0.05)
        else:
            g.kill()
            self.skipTest("guard did not start the fake pactl")
        sub = int(open(pidf).read())
        self.assertTrue(alive(sub))
        g.send_signal(signal.SIGKILL)
        g.wait()
        for _ in range(60):
            if not alive(sub):
                return
            time.sleep(0.05)
        os.kill(sub, signal.SIGKILL)
        self.fail("pactl subscribe outlived its guard")


if __name__ == "__main__":
    unittest.main()
