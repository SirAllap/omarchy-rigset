import os
import tempfile
import unittest
from unittest import mock

from helpers_load import load

common = load("common.py")
audio = load("audio-ctl")


class PrevSink(unittest.TestCase):
    def patched(self, d):
        return mock.patch.object(common, "STATE_DIR", d), mock.patch.object(common, "PREV_SINK_FILE", os.path.join(d, "prev-sink"))

    def test_roundtrip_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.patched(d)
            with a, b:
                self.assertEqual(common.prev_sink_read("chain"), "")
                self.assertFalse(common.prev_sink_write("chain", ""))
                self.assertTrue(common.prev_sink_write("chain", "alsa_output.thing"))
                self.assertEqual(common.prev_sink_read("chain"), "alsa_output.thing")

    def test_one_entry_per_feature(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.patched(d)
            with a, b:
                common.prev_sink_write("chain", "sink_a")
                common.prev_sink_write("yeti", "sink_b")
                common.prev_sink_write("chain", "sink_c")
                self.assertEqual((common.prev_sink_read("chain"), common.prev_sink_read("yeti")), ("sink_c", "sink_b"))

    def test_validated_before_use(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.patched(d)
            with a, b:
                common.prev_sink_write("yeti", "sink_gone")
                self.assertEqual(common.prev_sink_read("yeti", ["sink_a"]), "")
                self.assertEqual(common.prev_sink_read("yeti", ["sink_gone"]), "sink_gone")
                self.assertFalse(common.prev_sink_write("yeti", "rigset_output"))
                open(common.PREV_SINK_FILE, "w").write("old plain name")
                self.assertEqual(common.prev_sink_read("yeti"), "")


class SetDefault(unittest.TestCase):
    def run_set(self, name, names, saved="", prev=""):
        outs, calls = [], []
        with mock.patch.object(audio, "sink_names", return_value=names), \
             mock.patch.object(audio, "load", return_value={"saved": saved, "target": ""}), \
             mock.patch.object(audio, "default_sink", return_value="a"), \
             mock.patch.object(audio.common, "prev_sink_read", return_value=prev), \
             mock.patch.object(audio.common, "prev_sink_write"), \
             mock.patch.object(audio, "out", side_effect=outs.append), \
             mock.patch.object(audio, "setter", side_effect=calls.append):
            audio.set_default(name)
        return outs, calls

    def test_known_sink_passes(self):
        outs, calls = self.run_set("b", ["a", "b"])
        self.assertEqual(calls, [["pactl", "set-default-sink", "b"]])

    def test_stale_never_switches_to_saved(self):
        outs, calls = self.run_set("gone", ["a", "b"], saved="b", prev="a")
        self.assertEqual(calls, [])
        self.assertEqual(outs[0]["code"], "no_sink")

    def test_stale_no_fallback_gives_code(self):
        outs, calls = self.run_set("gone", ["a", "b"], saved="zzz")
        self.assertEqual(calls, [])
        self.assertEqual(outs[0]["code"], "no_sink")


class ChainStartNoDefault(unittest.TestCase):
    def test_chain_start_never_sets_default(self):
        calls = []
        with mock.patch.object(audio, "lv2_status", return_value={"present": False, "missing": []}), \
             mock.patch.object(audio, "chain_conf", return_value=("x", False)), \
             mock.patch.object(audio, "SDIR", tempfile.mkdtemp()), \
             mock.patch.object(audio, "CONF", os.path.join(tempfile.mkdtemp(), "c.conf")), \
             mock.patch.object(audio, "run", side_effect=lambda c, *a, **k: (calls.append(c), (0, ""))[1]), \
             mock.patch.object(audio, "sysd_install", return_value=(0, "")), \
             mock.patch.object(audio, "default_sink", return_value="bluez_out"), \
             mock.patch.object(audio, "sink_names", return_value=[audio.NODE, "bluez_out"]), \
             mock.patch.object(audio.time, "sleep"):
            audio.chain_start({"params": {}, "target": "bluez_out"})
        self.assertFalse([c for c in calls if "set-default-sink" in c])


class ChainInPlace(unittest.TestCase):
    P = dict(audio.defaults())

    def graph(self, p, target="alsa_out", lv2=True):
        specs = audio.chain_graph(dict(self.P, **p), target, lv2)[0]
        return [s[0] for s in specs]

    def test_preset_does_not_change_the_graph_shape(self):
        for lv2 in (True, False):
            base = self.graph({}, lv2=lv2)
            for name, extra in audio.APRESETS.items():
                self.assertEqual(self.graph(extra, lv2=lv2), base, name)
        self.assertEqual(self.graph({"lim_on": True, "bass": 5, "eq0": 3}), self.graph({}))

    def test_live_update_never_restarts(self):
        calls = []
        v = {"params": dict(self.P, bass=3), "target": "alsa_out"}
        topo = audio.chain_topo("alsa_out", True)
        d = tempfile.mkdtemp()
        with mock.patch.object(audio, "lv2_status", return_value={"present": True, "missing": []}), \
             mock.patch.object(audio, "CONF", os.path.join(d, "c.conf")), \
             mock.patch.object(audio, "conf_topo", return_value=topo), \
             mock.patch.object(audio, "chain_node_id", return_value=42), \
             mock.patch.object(audio, "bypass_reason", return_value=""), \
             mock.patch.object(audio, "run", side_effect=lambda c, *a, **k: (calls.append(c), (0, ""))[1]), \
             mock.patch.object(audio, "chain_start", side_effect=AssertionError("restart")):
            self.assertEqual(audio.chain_apply(v), (True, ""))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:5], ["pw-cli", "s", "42", "Props", calls[0][4]])
        self.assertIn('"bs_l:Gain" 3', calls[0][4])
        self.assertFalse([c for c in calls if "systemctl" in c[0]])

    def test_other_shape_restarts(self):
        v = {"params": dict(self.P), "target": "alsa_out"}
        with mock.patch.object(audio, "lv2_status", return_value={"present": True, "missing": []}), \
             mock.patch.object(audio, "conf_topo", return_value="bypass=1 lv2=1 target=x"), \
             mock.patch.object(audio, "bypass_reason", return_value=""), \
             mock.patch.object(audio, "chain_start", return_value=(True, "")) as cs:
            audio.chain_apply(v)
        cs.assert_called_once()


class OnDemandUnit(unittest.TestCase):
    def install(self, ondemand):
        d = tempfile.mkdtemp()
        with mock.patch.object(audio, "UDIR", d), \
             mock.patch.object(audio, "run", return_value=(0, "")), \
             mock.patch.object(audio, "unit_active", return_value=False):
            audio.sysd_install("u", "desc", "/bin/true", ondemand=ondemand)
        return d, open(os.path.join(d, "u.service")).read()

    def test_chain_unit_is_on_demand(self):
        d, txt = self.install(True)
        self.assertNotIn("WantedBy", txt)
        self.assertNotIn("Restart=always", txt)
        self.assertIn("Restart=no", txt)
        self.assertFalse(os.path.exists(os.path.join(d, "default.target.wants", "u.service")))

    def test_jack_unit_keeps_default_target(self):
        d, txt = self.install(False)
        self.assertIn("WantedBy=default.target", txt)
        self.assertTrue(os.path.islink(os.path.join(d, "default.target.wants", "u.service")))

    def test_chain_start_installs_on_demand(self):
        kw = {}
        with mock.patch.object(audio, "lv2_status", return_value={"present": False, "missing": []}), \
             mock.patch.object(audio, "chain_conf", return_value=("x", False)), \
             mock.patch.object(audio, "SDIR", tempfile.mkdtemp()), \
             mock.patch.object(audio, "CONF", os.path.join(tempfile.mkdtemp(), "c.conf")), \
             mock.patch.object(audio, "run", return_value=(0, "")), \
             mock.patch.object(audio, "sysd_install", side_effect=lambda *a, **k: (kw.update(k), (0, ""))[1]), \
             mock.patch.object(audio, "sink_names", return_value=[audio.NODE]), \
             mock.patch.object(audio.time, "sleep"):
            audio.chain_start({"params": {}, "target": "t"})
        self.assertEqual(kw, {"ondemand": True})


class PresetIds(unittest.TestCase):
    def test_status_ids_are_stable_and_text_kept(self):
        ids = ["flat", "gaming", "music", "movie", "voice_clarity"]
        self.assertEqual(audio.PRESET_IDLIST, ids)
        with mock.patch.object(audio, "load", return_value={"preset": "flat", "params": audio.defaults(), "target": "t", "saved": ""}), \
                mock.patch.object(audio, "lv2_status", return_value={"present": False, "missing": []}), \
                mock.patch.object(audio, "chain_active", return_value=False), mock.patch.object(audio, "sink_names", return_value=[]), \
                mock.patch.object(audio, "default_sink", return_value=""):
            r = audio.chain_status()
        self.assertEqual(r["presets"], ids)
        self.assertEqual(r["preset"], "flat")
        self.assertEqual(r["preset_text"]["voice_clarity"], "Voice clarity")
        self.assertEqual(sorted(r["preset_params"]), sorted(ids))

    def test_preset_id_accepts_old_names(self):
        self.assertEqual(audio.preset_id("Voice clarity"), "voice_clarity")
        self.assertEqual(audio.preset_id("gaming"), "gaming")
        self.assertEqual(audio.preset_id("Custom"), "custom")
        self.assertEqual(audio.preset_id("zzz"), "custom")


class ChainFollowsOutput(unittest.TestCase):
    P = dict(audio.defaults(), bass=3, eq0=2, eq1=-1, lim_on=True, lim_ceil=-1)

    def conf(self, target):
        with mock.patch.object(audio, "pactl_json", return_value=[]):
            return audio.chain_conf(self.P, target, True)[0]

    def test_bluez_target_has_no_bass_or_eq_but_keeps_limiter(self):
        txt = self.conf("bluez_output.AA_BB_CC.1")
        self.assertNotIn("bq_lowshelf", txt)
        self.assertNotIn("name = e0_l", txt)
        self.assertIn("limiter_stereo", txt)
        self.assertIn("og_l", txt)

    def test_analog_target_keeps_bass_and_eq(self):
        txt = self.conf("alsa_output.pci-0000_00_1f.3.analog-stereo")
        self.assertIn("bq_lowshelf", txt)
        self.assertIn("name = e0_l", txt)

    def test_bluetooth_bus_without_bluez_name_is_bypassed(self):
        sinks = [{"name": "odd_sink", "properties": {"device.bus": "bluetooth"}}]
        with mock.patch.object(audio, "pactl_json", return_value=sinks):
            self.assertEqual(audio.bypass_reason("odd_sink"), "bluetooth")
            self.assertEqual(audio.bypass_reason("other"), "")

    def test_saved_params_untouched(self):
        p = dict(self.P)
        self.conf("bluez_output.x")
        self.assertEqual(p, self.P)


class BluetoothLock(unittest.TestCase):
    """With a Bluetooth headset as the output, System audio changes nothing until 'shape here' is on for that device."""
    BT = "bluez_output.AA_BB_CC.1"

    def call(self, args, shape=None, default=None, active=False):
        outs, calls, saved = [], [], []
        v = {"preset": "flat", "params": audio.defaults(), "target": self.BT, "saved": self.BT, "shape": shape or {}}
        with mock.patch.object(audio, "load", return_value=v), \
             mock.patch.object(audio, "save", side_effect=lambda x: saved.append(dict(x))), \
             mock.patch.object(audio, "out", side_effect=outs.append), \
             mock.patch.object(audio, "default_sink", return_value=default or self.BT), \
             mock.patch.object(audio, "pactl_json", return_value=[]), \
             mock.patch.object(audio, "sink_names", return_value=[audio.NODE, self.BT]), \
             mock.patch.object(audio, "chain_active", return_value=active), \
             mock.patch.object(audio, "chain_start", side_effect=lambda x: (calls.append("start"), (True, ""))[1]), \
             mock.patch.object(audio, "chain_status", return_value={"ok": True}), \
             mock.patch.object(audio, "run", side_effect=lambda c, *a, **k: (calls.append(c), (0, ""))[1]):
            audio.chain_cmd(args)
        return outs[0], calls, saved

    def test_locked_refuses_set_preset_on_without_side_effects(self):
        for args in (["set", "pre=3"], ["preset", "music"], ["on"]):
            o, calls, saved = self.call(args, active=True)
            self.assertEqual((o["ok"], o.get("code")), (False, "locked"), args)
            self.assertEqual((calls, saved), ([], []), args)

    def test_shape_on_unlocks_and_is_saved_per_device(self):
        o, calls, saved = self.call(["shape", "on"])
        self.assertTrue(o["ok"])
        self.assertEqual(saved[0]["shape"], {self.BT: True})
        o, calls, saved = self.call(["preset", "music"], shape={self.BT: True})
        self.assertTrue(o["ok"])

    def test_preset_never_changes_default_or_restarts_idle_chain(self):
        # unlocked (analog output), chain off: the preset is only saved
        o, calls, saved = self.call(["preset", "music"], shape={self.BT: True}, active=False)
        self.assertEqual(calls, [])
        self.assertFalse([c for c in calls if "set-default-sink" in c])
        self.assertEqual(saved[0]["preset"], "music")

    def test_off_stays_allowed_to_undo_a_routing(self):
        with mock.patch.object(audio, "chain_stop") as stop:
            o, _, _ = self.call(["off"], default=audio.NODE, active=True)
        stop.assert_called_once()

    def test_lock_follows_target_while_chain_is_default(self):
        v = {"target": self.BT, "shape": {}}
        with mock.patch.object(audio, "default_sink", return_value=audio.NODE), mock.patch.object(audio, "pactl_json", return_value=[]):
            self.assertTrue(audio.lock_state(v)["locked"])
        v = {"target": "alsa_output.pci-x.analog-stereo", "shape": {}}
        with mock.patch.object(audio, "default_sink", return_value=audio.NODE), mock.patch.object(audio, "pactl_json", return_value=[]):
            self.assertFalse(audio.lock_state(v)["locked"])


class RestoreDefault(unittest.TestCase):
    """Fake pactl only. XM4 is the default; the ATH page turns the chain on, then off: the XM4 must come back."""
    XM4, ATH = "bluez_output.AA_BB_CC_DD_EE_FF.1", "bluez_output.00_11_22_33_44_55.1"

    def world(self, default):
        st = {"default": default, "calls": []}
        names = [audio.NODE, self.XM4, self.ATH]

        def run(c, *a, **k):
            st["calls"].append(c)
            if c[:2] == ["pactl", "set-default-sink"]:
                st["default"] = c[2]
            if c[:4] == ["pactl", "list", "short", "sink-inputs"]:
                return 0, "7\t5\tx\tfmt\n8\t9\tx\tfmt"
            return 0, ""
        return st, names, run

    def test_on_for_ath_then_off_restores_xm4_and_moves_streams(self):
        st, names, run = self.world(self.XM4)
        v = {"preset": "flat", "params": audio.defaults(), "target": "", "saved": "", "shape": {}}
        saved = []
        with mock.patch.object(audio, "load", side_effect=lambda: dict(v)), \
             mock.patch.object(audio, "save", side_effect=lambda x: (v.update(x), saved.append(dict(x)))), \
             mock.patch.object(audio, "out"), \
             mock.patch.object(audio, "default_sink", side_effect=lambda: st["default"]), \
             mock.patch.object(audio, "sink_names", return_value=names), \
             mock.patch.object(audio, "locked_reply", return_value=None), \
             mock.patch.object(audio, "chain_start", return_value=(True, "")), \
             mock.patch.object(audio, "chain_status", return_value={"ok": True}), \
             mock.patch.object(audio, "pactl_json", return_value=[{"name": audio.NODE, "index": 5}]), \
             mock.patch.object(audio, "sysd_remove"), \
             mock.patch.object(audio.common, "prev_sink_write"), \
             mock.patch.object(audio, "run", side_effect=run):
            audio.chain_cmd(["on", self.ATH])
            self.assertEqual(st["default"], audio.NODE)
            self.assertEqual((v["target"], v["saved"]), (self.ATH, self.XM4))
            self.assertNotIn(["pactl", "set-default-sink", self.ATH], st["calls"])
            audio.chain_cmd(["off"])
        self.assertEqual(st["default"], self.XM4)
        self.assertIn(["pactl", "move-sink-input", "7", self.XM4], st["calls"])
        self.assertNotIn(["pactl", "move-sink-input", "8", self.XM4], st["calls"])


class WatchDiesWithParent(unittest.TestCase):
    """audio-ctl watch must not leave a pactl subscribe behind when the shell is killed (62 orphans filled the sound server)."""

    def test_sigkill_parent_leaves_no_pactl_child(self):
        import signal, subprocess, sys, textwrap, time
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "bin")
            os.mkdir(fake)
            with open(os.path.join(fake, "pactl"), "w") as f:
                f.write('#!/bin/sh\n[ "$1" = subscribe ] || exit 1\necho $$ > %s/pid\nexec sleep 300\n' % d)
            os.chmod(os.path.join(fake, "pactl"), 0o755)
            helpers = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "helpers")
            # the "shell": a parent that runs `audio-ctl watch` and is then SIGKILLed
            shell = textwrap.dedent("""
                import os, subprocess, sys, time
                env = dict(os.environ, PATH=%r + ":" + os.environ["PATH"], XDG_STATE_HOME=%r)
                subprocess.Popen(["python3", "-I", %r, "watch"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(300)
            """ % (fake, d, os.path.join(helpers, "audio-ctl")))
            parent = subprocess.Popen([sys.executable, "-c", shell])
            pidf = os.path.join(d, "pid")
            for _ in range(100):
                if os.path.exists(pidf) and open(pidf).read().strip():
                    break
                time.sleep(0.1)
            pid = int(open(pidf).read().strip())
            os.kill(pid, 0)  # alive now
            parent.send_signal(signal.SIGKILL)
            parent.wait()
            gone = False
            for _ in range(50):
                try:
                    os.kill(pid, 0)
                    with open("/proc/%d/stat" % pid) as f:
                        if f.read().split(")")[-1].split()[0] == "Z":
                            gone = True
                            break
                except (ProcessLookupError, FileNotFoundError):
                    gone = True
                    break
                time.sleep(0.1)
            if not gone:
                os.kill(pid, signal.SIGKILL)
            self.assertTrue(gone, "pactl child survived its parent")

    def test_backoff_never_tight(self):
        calls = []
        with mock.patch.object(audio, "events", lambda: iter(())), mock.patch.object(audio.time, "sleep", lambda s: calls.append(s)):
            g = audio.events_forever(lambda d: None)
            for _ in range(7):
                if len(calls) >= 7:
                    break
                try:
                    next(g)
                except StopIteration:
                    break
                if len(calls) >= 7:
                    break
        self.assertEqual(calls[:7], [1, 2, 4, 8, 16, 30, 30])


class SinkCodec(unittest.TestCase):
    def test_bluez_codec_is_read_from_the_sink(self):
        s = {"name": "bluez_output.AA_BB.1", "description": "X", "properties": {"api.bluez5.codec": "sbc"}}
        self.assertEqual(audio.sink_info(s, "")["codec"], "sbc")
        self.assertEqual(audio.sink_info({"name": "alsa_output.x"}, "")["codec"], "")

    def test_kbps_only_when_pipewire_gives_one(self):
        base = {"name": "bluez_output.AA_BB.1", "description": "X"}
        self.assertEqual(audio.sink_info(dict(base, properties={"api.bluez5.codec": "ldac"}), "")["kbps"], 0)
        self.assertEqual(audio.sink_info(dict(base, properties={"api.bluez5.bitrate": "660000"}), "")["kbps"], 660)
        self.assertEqual(audio.sink_info(dict(base, properties={"api.bluez5.bitrate": "bad"}), "")["kbps"], 0)


class ChainOnLockOnTarget(unittest.TestCase):
    def run_on(self, want, default, bt_names, shape=None):
        outs = []
        v = {"saved": "", "target": "", "shape": shape or {}, "params": {}}
        with mock.patch.object(audio, "load", return_value=v), \
             mock.patch.object(audio, "default_sink", return_value=default), \
             mock.patch.object(audio, "sink_names", return_value=["bluez_output.xm4.1", "bluez_output.ath.1"]), \
             mock.patch.object(audio, "bypass_reason", side_effect=lambda t: "bluetooth" if t in bt_names else ""), \
             mock.patch.object(audio, "save"), mock.patch.object(audio, "run"), \
             mock.patch.object(audio, "chain_start", return_value=(True, "")), \
             mock.patch.object(audio, "chain_status", return_value={"ok": True}), \
             mock.patch.object(audio.common, "prev_sink_write"), \
             mock.patch.object(audio, "out", side_effect=outs.append):
            audio.chain_cmd(["on", want])
        return outs[0]

    def test_locked_default_does_not_block_unlocked_target(self):
        r = self.run_on("bluez_output.ath.1", "bluez_output.xm4.1", {"bluez_output.xm4.1"})
        self.assertTrue(r["ok"])

    def test_locked_target_still_locked(self):
        r = self.run_on("bluez_output.xm4.1", "bluez_output.ath.1", {"bluez_output.xm4.1"})
        self.assertEqual(r.get("code"), "locked")

    def run_preset(self, args, default, bt_names, shape=None):
        outs, saved = [], []
        v = {"saved": "", "target": "", "shape": shape or {}, "params": audio.defaults(), "preset": "flat"}
        with mock.patch.object(audio, "load", return_value=v), \
             mock.patch.object(audio, "default_sink", return_value=default), \
             mock.patch.object(audio, "sink_names", return_value=["bluez_output.xm4.1", "bluez_output.ath.1"]), \
             mock.patch.object(audio, "bypass_reason", side_effect=lambda t: "bluetooth" if t in bt_names else ""), \
             mock.patch.object(audio, "save", side_effect=lambda x: saved.append(dict(x))), \
             mock.patch.object(audio, "chain_active", return_value=False), \
             mock.patch.object(audio, "out", side_effect=outs.append):
            audio.chain_cmd(args)
        return outs[0], saved

    def test_preset_judged_on_given_sink_not_default(self):
        both = {"bluez_output.xm4.1", "bluez_output.ath.1"}
        r, saved = self.run_preset(["preset", "gaming", "bluez_output.ath.1"], "bluez_output.xm4.1", {"bluez_output.xm4.1"})
        self.assertTrue(r["ok"] if "ok" in r else True)
        self.assertEqual(saved[0]["preset"], "gaming")
        r, saved = self.run_preset(["preset", "gaming", "bluez_output.xm4.1"], "bluez_output.ath.1", {"bluez_output.xm4.1"})
        self.assertEqual((r.get("code"), saved), ("locked", []))


class StatusSinkList(unittest.TestCase):
    """status must never turn a failed pactl read into ok:true with an empty list (the page wiped its Switch output rows)."""
    SINK = '[{"name": "alsa_output.hdmi", "description": "Monitor", "mute": false, "volume": {"front-left": {"value_percent": "50%"}}, "ports": []}]'

    def status(self, rc, txt):
        outs = []
        def fake_run(cmd, timeout=10, merge=True, cwd=None):
            if cmd[:2] == ["pactl", "get-default-sink"]:
                return 0, "alsa_output.hdmi\n"
            if "list" in cmd and cmd[-1] == "sinks":
                return rc, txt
            return 1, ""
        with mock.patch.object(audio, "run", fake_run), mock.patch.object(audio, "out", outs.append), \
             mock.patch.object(audio, "chain_status", return_value={}), mock.patch.object(audio, "unit_active", return_value=False):
            audio.status()
        return outs[0]

    def test_server_down_is_not_ok(self):
        r = self.status(1, "Connection failure: Connection refused")
        self.assertFalse(r["ok"])
        self.assertNotIn("sinks", r)

    def test_not_json_is_not_ok(self):
        self.assertFalse(self.status(0, "warning: something\n")["ok"])

    def test_sinks_listed(self):
        r = self.status(0, self.SINK)
        self.assertTrue(r["ok"])
        self.assertEqual([s["name"] for s in r["sinks"]], ["alsa_output.hdmi"])


if __name__ == "__main__":
    unittest.main()
