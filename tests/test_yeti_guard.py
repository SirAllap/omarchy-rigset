"""yeti-ctl guard: the analyser (yeti-level.json writer) runs only while another app records from the Yeti.

Fake pactl (state in a json file, events from a fifo-like log) and a fake analyser; no PipeWire, no Yeti. Run: python3 tests/test_yeti_guard.py"""
import json, os, signal, subprocess, sys, tempfile, threading, time, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTL = os.path.join(ROOT, "helpers", "yeti-ctl")
SRC = "alsa_input.usb-Fake_Mics_Yeti_Nano_0000-00.analog-stereo"

PACTL = r'''#!/usr/bin/env python3
import json, os, sys, time
D = os.environ["FAKE_DIR"]
a = sys.argv[1:]
if a[:1] == ["subscribe"]:
    pos = 0
    while True:
        try:
            with open(os.path.join(D, "events")) as f:
                f.seek(pos); chunk = f.read(); pos = f.tell()
        except OSError:
            chunk = ""
        sys.stdout.write(chunk); sys.stdout.flush()
        time.sleep(0.05)
elif a[:3] == ["list", "short", "sources"]:
    print("7\t" + os.environ["FAKE_SRC"] + "\tPipeWire\ts24le 2ch 48000Hz\tIDLE")
elif a[:4] == ["-f", "json", "list", "source-outputs"]:
    print(open(os.path.join(D, "outputs.json")).read())
'''
MON = r'''#!/usr/bin/env python3
import os, time, json, sys
D = os.environ["FAKE_DIR"]
import signal
signal.signal(signal.SIGTERM, lambda *a: (os.path.exists(os.path.join(D, "mon.pid")) and os.remove(os.path.join(D, "mon.pid")), os._exit(0)))
open(os.path.join(D, "mon.starts"), "a").write("x")   # before the pid file: a SIGTERM right after start cannot leave a pid with no start counted
open(os.path.join(D, "mon.pid"), "w").write(str(os.getpid()))
while True:
    json.dump({"ok": True, "ts": time.time()}, open(os.path.join(D, "yeti-level.json"), "w"))
    time.sleep(0.1)
'''
PRB = r'''#!/usr/bin/env python3
import os, time, signal
D = os.environ["FAKE_DIR"]
open(os.path.join(D, "probe.pid"), "w").write(str(os.getpid()))
open(os.path.join(D, "probe.starts"), "a").write("x")
signal.signal(signal.SIGTERM, lambda *a: (os.remove(os.path.join(D, "probe.pid")), os._exit(0)))
while True:
    time.sleep(0.1)
'''


def so(source, corked=False, app="firefox"):
    return {"index": 1, "source": source, "corked": corked, "properties": {"application.name": app}}


class Guard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for n, t in (("pactl", PACTL), ("mon", MON), ("probe", PRB)):
            p = os.path.join(self.d, n)
            open(p, "w").write(t)
            os.chmod(p, 0o755)
        self.set_outputs([])
        self.g = self.start_guard()
        self.addCleanup(self.stop)
        time.sleep(0.5)

    def start_guard(self):
        env = dict(os.environ, FAKE_DIR=self.d, FAKE_SRC=SRC)
        return subprocess.Popen([sys.executable, "-I", CTL, "guard", "--source", SRC, "--state-dir", self.d, "--pactl", os.path.join(self.d, "pactl"),
                                 "--monitor-cmd", os.path.join(self.d, "mon"), "--probe-cmd", os.path.join(self.d, "probe"), "--seconds", "30"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        if self.g.poll() is None:
            self.g.send_signal(signal.SIGTERM)
            self.g.wait(5)
        for n in ("mon.pid", "probe.pid"):
            pid = os.path.join(self.d, n)
            if os.path.exists(pid):
                try:
                    os.kill(int(open(pid).read()), signal.SIGKILL)
                except (OSError, ValueError):
                    pass

    def set_outputs(self, o):
        json.dump(o, open(os.path.join(self.d, "outputs.json"), "w"))
        open(os.path.join(self.d, "events"), "a").write("Event 'change' on source-output #1\n")

    def running(self):
        return os.path.exists(os.path.join(self.d, "mon.pid"))

    def probing(self):
        return os.path.exists(os.path.join(self.d, "probe.pid"))

    def wait(self, want, secs=2.0, what=None):
        what = what or self.running
        t = time.time()
        while time.time() - t < secs:
            if what() == want:
                return True
            time.sleep(0.05)
        return False

    def test_idle_runs_only_the_probe(self):
        # nobody records, Yeti connected: the full analyser sleeps, the cheap probe keeps the knob mute visible
        self.assertTrue(self.wait(True, 2.0, self.probing), "probe must run while the Yeti is connected and idle")
        time.sleep(0.5)
        self.assertFalse(self.running())

    def test_recorder_swaps_probe_for_analyser_and_back(self):
        self.assertTrue(self.wait(True, 2.0, self.probing))
        self.set_outputs([so(7)])
        self.assertTrue(self.wait(True), "analyser must take over when a recorder comes")
        self.assertTrue(self.wait(False, 2.0, self.probing), "never two level-file writers")
        self.set_outputs([])
        self.assertTrue(self.wait(False))
        self.assertTrue(self.wait(True, 2.0, self.probing), "probe must come back when the recorder leaves")

    def test_yeti_unplugged_stops_the_probe(self):
        self.assertTrue(self.wait(True, 2.0, self.probing))
        pa = os.path.join(self.d, "pactl")
        txt = open(pa).read().replace('print("7\\t" + os.environ["FAKE_SRC"]', 'print("7\\tother_source"')
        open(pa, "w").write(txt)
        open(os.path.join(self.d, "events"), "a").write("Event 'remove' on source #7\n")
        self.assertTrue(self.wait(False, 2.0, self.probing), "probe must stop when the Yeti is gone")

    def test_follows_the_recorder(self):
        self.set_outputs([so(7)])
        self.assertTrue(self.wait(True), "analyser must start within 2 s of a recorder")
        self.set_outputs([])
        self.assertTrue(self.wait(False), "analyser must stop when the recorder leaves")
        self.set_outputs([so(7)])
        self.assertTrue(self.wait(True))

    def test_ignores_corked_other_source_and_own_analyser(self):
        self.set_outputs([so(7, corked=True), so(8), so(7, app="rigset-yeti-analyser")])
        time.sleep(1)
        self.assertFalse(self.running())

    def noise(self, secs):
        """Other apps' clients come and go all the time on a real desktop (every pactl call is one): a steady trickle of events."""
        stop = time.time() + secs
        while time.time() < stop:
            open(os.path.join(self.d, "events"), "a").write("Event 'new' on client #%d\n" % int(time.time() * 1000))
            time.sleep(0.05)

    def test_recorder_start_buried_in_event_noise(self):
        # real desktop: the stream event is not the first line of its burst and client events never stop; the guard must still see it
        threading.Thread(target=self.noise, args=(4,), daemon=True).start()
        time.sleep(0.3)
        json.dump([so(7)], open(os.path.join(self.d, "outputs.json"), "w"))
        open(os.path.join(self.d, "events"), "a").write("Event 'new' on client #1\nEvent 'new' on source-output #1\nEvent 'change' on client #1\n")
        self.assertTrue(self.wait(True, 2.0), "analyser must start although the stream event is not first and events never pause")
        json.dump([], open(os.path.join(self.d, "outputs.json"), "w"))
        open(os.path.join(self.d, "events"), "a").write("Event 'remove' on client #2\nEvent 'remove' on source-output #1\n")
        self.assertTrue(self.wait(False, 2.0), "analyser must stop when the recorder leaves, in the same noise")

    def test_rechecks_without_any_event_while_noise_never_pauses(self):
        # a missed event is healed by the periodic recheck even when client noise keeps the event pipe busy
        threading.Thread(target=self.noise, args=(6,), daemon=True).start()
        time.sleep(0.3)
        json.dump([so(7)], open(os.path.join(self.d, "outputs.json"), "w"))     # no event at all
        self.assertTrue(self.wait(True, 5.0), "periodic recheck must run despite the noise")

    def restart_guard(self, sig=signal.SIGTERM):
        """Shell restart: the old guard goes, a new one starts at once."""
        self.g.send_signal(sig)
        self.g.wait(5)
        self.g = self.start_guard()

    def test_cold_start_with_recorder_already_running(self):
        self.stop()
        self.set_outputs([so(7)])                      # recorder exists BEFORE the guard starts, no event will ever come for it
        self.g = self.start_guard()
        self.assertTrue(self.wait(True, 2.0), "analyser must start within 2 s of a guard that starts while somebody records")

    def test_cold_start_right_after_the_old_guard_wrote_the_level_file(self):
        # shell restart while recording: the old analyser wrote the file a moment ago; that must not make the new guard hold back
        self.set_outputs([so(7)])
        self.assertTrue(self.wait(True))
        self.restart_guard()
        self.assertTrue(self.wait(True, 0.0) or self.wait(True, 2.0))
        starts = open(os.path.join(self.d, "mon.starts")).read()
        self.assertEqual(len(starts), 2, "the new guard must run its own analyser (old one stopped, new one started)")
        self.assertTrue(self.wait(True, 2.0))

    def test_killed_guard_leaves_no_analyser_behind(self):
        # SIGKILL on the guard (shell crash): its analyser must not live on, writing the file and costing CPU with nobody recording
        self.set_outputs([so(7)])
        self.assertTrue(self.wait(True))
        self.g.send_signal(signal.SIGKILL)
        self.g.wait(5)
        self.assertTrue(self.wait(False, 2.0), "analyser must die with its guard")

    def test_other_analyser_stream_present_means_no_second_one(self):
        # the page or auto unit is measuring (its stream is on the Yeti): the guard leaves the file to it, however old the file is
        self.stop()
        self.set_outputs([so(7), so(7, app="rigset-yeti-analyser")])
        self.g = self.start_guard()
        time.sleep(1.2)
        self.assertFalse(self.running())
        self.assertFalse(self.probing(), "the page's analyser writes the file: no probe next to it")


class Probe(unittest.TestCase):
    """yeti-ctl probe with a fake recorder: exact zeros = verdict silent, anything else = live."""

    def run_probe(self, script, secs=2.2):
        d = tempfile.mkdtemp()
        rec = os.path.join(d, "rec")
        open(rec, "w").write(script)
        os.chmod(rec, 0o755)
        subprocess.run([sys.executable, "-I", CTL, "probe", "--source", SRC, "--state-dir", d, "--record-cmd", rec, "--seconds", str(secs)],
                       timeout=20, capture_output=True)
        return json.load(open(os.path.join(d, "yeti-level.json")))

    REC = "#!/usr/bin/env python3\nimport sys, time\nfor i in range(40):\n    sys.stdout.buffer.write(%s * 6400); sys.stdout.buffer.flush(); time.sleep(0.2)\n"

    def test_exact_zeros_are_the_knob(self):
        o = self.run_probe(self.REC % "b'\\x00'")
        self.assertEqual((o["ok"], o["verdict"], o["mode"]), (True, "silent", "probe"))
        self.assertLess(time.time() - o["ts"], 4)

    def test_sound_is_live(self):
        o = self.run_probe(self.REC % "b'\\x00\\x01'")
        self.assertEqual(o["verdict"], "live")


if __name__ == "__main__":
    unittest.main()
