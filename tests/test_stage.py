"""scripts/dev/stage.py (the promo stage) and `record-promo.sh --stage`.

The stage is the whole plugin in a plain window with fake devices. What must hold:
 - every registered device is present (the scan fixture + the fakes), and each fake is valid Python;
 - nothing reaches a real device or your live shell: no omarchy-shell, no session bus, the only compositor writes are
   the placement of its own window, and the PRO X rule is a made-up game no real rule can match;
 - record-promo.sh --stage drives it through the plugin's own IPC verbs, and the EQ preset is changed only on the stage.
The two quickshell tests run the real stage with the software raster (no display needed): the device list, and the IPC verbs."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.join(HERE, "..")
STAGE = os.path.join(ROOT, "scripts", "dev", "stage.py")
PROMO = os.path.join(ROOT, "scripts", "dev", "record-promo.sh")
HAVE_QS = bool(shutil.which("quickshell")) and os.path.isdir("/usr/share/omarchy/shell")
sys.path.insert(0, os.path.join(ROOT, "scripts", "dev"))
import stage  # noqa: E402


def code(path):
    with open(path) as f:
        return "\n".join(l for l in f.read().splitlines() if not l.lstrip().startswith("#"))


class Fakes(unittest.TestCase):
    def test_every_fake_is_valid_python(self):
        for n in ("LOGI", "Q3", "XM4", "YETI", "MONITOR", "AUDIO", "BT"):
            compile(getattr(stage, n), n, "exec")
        compile(stage.PROX.replace("@@REAL@@", "/x"), "PROX", "exec")

    def test_scan_lists_every_device(self):
        parts = stage.scan_text().split("\n@@@\n")
        self.assertEqual(len(parts), 10)
        for s in ("Keychron Q3", "MX Master 3", "MX Keys M Mac", "Yeti Nano", "WH-1000XM4", "ATH-M50xBT2", "MPG321UX", '"found":true'):
            self.assertTrue(any(s in p for p in parts), s)
        self.assertIn("MX Master 3", parts[2])

    def test_prox_has_four_modes_and_a_made_up_game_rule(self):
        s = stage.SETTINGS
        self.assertEqual(len(s["profiles"]), 4)
        self.assertEqual(len(s["apps"]), 1)
        self.assertEqual(s["apps"][0]["match"], "orbitstrike")
        self.assertTrue(s["apps"][0]["enabled"])
        self.assertTrue(s["auto"])

    def test_yeti_streams_a_moving_level_in_auto_mode(self):
        self.assertIn('"auto": {"active": True}', stage.YETI)
        self.assertIn("def level()", stage.YETI)
        self.assertIn("peak_db", stage.YETI)

    def test_xm4_has_a_rich_eq_and_a_codec(self):
        self.assertIn('"preset": "bright"', stage.XM4)
        self.assertIn('"bands": [3, 1, -1, 2, 4]', stage.XM4)
        self.assertIn('"codec": "ldac"', stage.XM4)
        self.assertIn('"active": "ldac"', stage.BT)

    def test_classify(self):
        d = {"a": {"name": "Blue Microphones Yeti Nano", "kind": "mic"}, "b": {"name": "MX Master 3", "kind": "mouse"},
             "c": {"name": "WH-1000XM4", "kind": "headphones"}, "d": {"name": "DH747 BCORNE", "kind": "keyboard"}, "e": {"name": "MX Keys Mini", "kind": "keyboard"}}
        self.assertEqual(stage.classify(d), {"mic": "a", "mx": "b", "hp": "c", "bc": "d", "mxk": "e"})


class Safety(unittest.TestCase):
    def test_stage_never_touches_the_live_shell_or_the_session_bus(self):
        c = code(STAGE)
        self.assertNotIn("omarchy-shell", c)
        self.assertNotRegex(c, r"DBUS|dbus")
        self.assertNotRegex(c, r"systemctl|bluetoothctl|gpu-screen-recorder|pkill|killall")
        self.assertIn("BORNE_FAKE", c)
        self.assertIn("FBP_FAKE", c)

    def test_only_its_own_window_is_moved(self):
        c = code(STAGE)
        verbs = set(re.findall(r'hypr\("dispatch", "(\w+)"', c))
        self.assertEqual(verbs, {"setfloating", "resizewindowpixel", "movewindowpixel"})
        self.assertIn('c.get("title") != TITLE', c)

    def test_panel_fills_88_percent_of_the_height_in_sixteenths(self):
        c = code(STAGE)
        self.assertIn("bgr.height * 0.88 / 806", c)
        self.assertIn("* 16) / 16", c)                                   # steps of 1/16: crisp edges
        self.assertIn('Rectangle { id: bgr; anchors.fill: parent', c)    # the size comes from the content item, not the window's own width
        self.assertNotIn("root.width > 1200", c)
        for w, h in ((1920, 1080), (2560, 1440), (3840, 2160)):                   # the same expression as the QML, on the common 16:9 outputs
            sc = round(min(w * 0.95 / 1130, h * 0.88 / 806) * 16) / 16
            self.assertTrue(0.86 <= 804 * sc / h <= 0.90, (w, h, sc, 804 * sc / h))
            self.assertLessEqual(1128 * sc / w, 0.95)

    def test_bcorne_is_static_in_the_theme_colour(self):
        self.assertEqual(stage.BC_FAKE["mode"], 2)                       # VialRGB solid = the helper's "solid" effect (Static)
        self.assertGreater(stage.BC_FAKE["v"], 0)
        self.assertTrue(stage.BC_THEME["follow"])
        self.assertIn("dh747-bcorne-fake.json", code(STAGE))
        self.assertIn("function bctheme(hex: string)", stage.STAGE_QML)
        self.assertIn("Dh747Theme.setFollow(true)", stage.STAGE_QML)
        self.assertIn("EFFECT = {\"off\": 0, \"solid\": 2", open(os.path.join(ROOT, "helpers", "dh747-bcorne-ctl")).read())

    def _run(self, src, args, env, stdin=None):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(src)
        try:
            return subprocess.run([sys.executable, f.name, *args], capture_output=True, text=True, env=dict(os.environ, **env), timeout=20, input=stdin)
        finally:
            os.unlink(f.name)

    def test_an_unsupported_device_is_detected_on_the_stage(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._run(stage.PROX.replace("@@REAL@@", "/nonexistent"), ["newdev"], {"XDG_STATE_HOME": d})
            o = json.loads(r.stdout)
        self.assertTrue(o["ok"])
        self.assertEqual(o["devices"], [])                               # no "New device" card, only the quiet row
        self.assertEqual(len(o["unsupported"]), 1)
        u = o["unsupported"][0]
        self.assertTrue(u["name"] and u["vid"] and u["pid"] and u["link"] == "usb")
        self.assertTrue(o["issue_url"].startswith("https://"))           # the Request support link shows; it is never opened by the story
        self.assertNotRegex(json.dumps(o).lower(), r"fortnite|epic")

    def test_mx_apps_tab_has_rules_and_follows_the_stage_focus(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"FAKE_DIR": d, "FAKE_STATE": d + "/st", "FAKE_LOG": d + "/log", "FAKE_MS": "0"}
            ask = lambda *a: json.loads(self._run(stage.LOGI, list(a), env).stdout.strip().splitlines()[-1])
            s = ask("apps", "status")
            self.assertTrue(s["ok"] and s["running"])
            rules = s["rules"]["mx-master"]
            self.assertEqual(len(rules), 2)
            self.assertTrue(all(r["dpi"] and r["smartshift"]["mode"] for r in rules))
            self.assertIsNone(s["status"]["devices"]["mx-master"]["last"])            # nothing applied before the first focus
            open(d + "/focus", "w").write("orbitedit\tNotes")
            s = ask("apps", "status")
            self.assertEqual(s["status"]["window"]["class"], "orbitedit")
            self.assertIn("800 DPI", s["status"]["devices"]["mx-master"]["last"]["text"])
            self.assertEqual(ask("master", "read")["dpi"]["cur"], 800)               # the Performance read follows the focused rule
            open(d + "/focus", "w").write("orbitweb\tBrowser")
            s = ask("apps", "status")
            self.assertIn("2400 DPI", s["status"]["devices"]["mx-master"]["last"]["text"])
            self.assertIn("Free-spin", s["status"]["devices"]["mx-master"]["last"]["text"])
            self.assertEqual(ask("master", "read")["smartshift"]["mode"], "free")
            open(d + "/focus", "w").write("\t")
            self.assertEqual(ask("master", "read")["dpi"]["cur"], 1600)

    def test_ready_line_names_the_fake_rules_apps(self):
        self.assertIn("apps=orbitedit,orbitweb", code(STAGE))
        for r in ("orbitedit", "orbitweb"):
            self.assertIn(r, stage.LOGI)

    def test_the_game_is_made_up(self):
        self.assertNotRegex(code(STAGE).lower(), r"fortnite|epic")

    def test_promo_stage_branch(self):
        c = code(PROMO)
        self.assertIn("--stage)", c)
        self.assertIn('stage.py', c)
        self.assertIn("quickshell ipc --pid", c)
        # the EQ preset is changed on the stage only, never on your headset
        eq = [l for l in c.splitlines() if "stagectl eq" in l]
        self.assertEqual(len(eq), 1)
        self.assertIn('[ -z "$stage" ] ||', eq[0])
        # your shell is not started or asked in stage mode
        self.assertRegex(c, r'if \[ -n "\$stage" \]; then quickshell ipc')

    def test_stage_focus_is_fed_to_the_store_and_opens_no_window(self):
        c = code(PROMO)
        self.assertIn('stagectl focus "$game_class"', c)
        self.assertIn("stagectl focusclear", c)
        self.assertNotIn('hy focuswindow "pid:', c)       # no throwaway window is focused in stage mode
        self.assertNotIn('hy focuswindow "address:$stage_a"                                  #', c)
        s = stage.STAGE_QML
        self.assertIn('target: "rigset.stage"', s)
        for v in ("function focus(", "function focusclear(", "function focusstate("):
            self.assertIn(v, s)
        self.assertIn("stagePinned", code(STAGE))


@unittest.skipUnless(HAVE_QS, "quickshell or the shell Commons are missing")
class Live(unittest.TestCase):
    def test_all_ten_devices_are_registered(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            r = subprocess.run([sys.executable, STAGE, "--selftest", d, "--pages", "0"], capture_output=True, text=True, timeout=120)
            line = next((l for l in r.stdout.splitlines() if l.startswith("DEVICES ")), "")
            self.assertTrue(line, r.stdout + r.stderr[-800:])
            devs = json.loads(line[8:])
            names = " | ".join(e["name"] for e in devs.values())
            for n in ("PRO X", "MX Master 3", "MX Keys", "Keychron Q3", "BCORNE", "Yeti", "WH-1000XM4", "ATH-M50xBT2", "FreeBuds", "MPG"):
                self.assertIn(n, names)
            self.assertEqual(len(devs), 10, names)

    def test_story_runs_through_the_plugins_own_ipc(self):
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            p = subprocess.Popen([sys.executable, STAGE, "--offscreen"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                ready = ""
                t0 = time.time()
                while time.time() - t0 < 100 and not ready:
                    l = p.stdout.readline()
                    if l.startswith("READY "):
                        ready = l.strip()
                    elif not l and p.poll() is not None:
                        break
                self.assertTrue(ready, p.stderr.read()[-800:] if p.poll() is not None else "no READY in 100 s")
                kv = dict(x.split("=", 1) for x in ready.split()[1:])
                for k in ("mic", "mx", "hp", "bc", "mxk"):
                    self.assertTrue(kv.get(k), ready)
                self.assertEqual(kv["game"], "orbitstrike")

                def ipc(target, *a):
                    return subprocess.run(["quickshell", "ipc", "--pid", kv["pid"], "call", target, *a], capture_output=True, text=True, timeout=30)
                for verb in (("open",), ("device", kv["hp"]), ("tab", "3"), ("device", kv["mic"]), ("tab", "1"), ("close",)):
                    r = ipc("io.github.sirallap.rigset", *verb)
                    self.assertEqual(r.returncode, 0, (verb, r.stderr))
                ipc("io.github.sirallap.rigset", "device", kv["hp"])
                time.sleep(4)
                r = ipc("rigset.stage", "ready")      # the first-frame signal the recorder script waits on: page id and a frame counter that moves
                self.assertRegex(r.stdout.strip(), r"^dev=\S+ hook=[01] frames=\d+$", r.stderr)
                time.sleep(1)
                r2 = ipc("rigset.stage", "ready")
                self.assertGreater(int(r2.stdout.split("frames=")[1]), int(r.stdout.split("frames=")[1]), "the stage drew no frame after a repaint request")
                self.assertEqual(ipc("rigset.stage", "eq", "vocal").returncode, 0)
                png = os.path.join(d, "xm4.png")
                self.assertEqual(ipc("rigset.stage", "shot", png).returncode, 0)
                for _ in range(20):
                    if os.path.exists(png):
                        break
                    time.sleep(0.5)
                self.assertTrue(os.path.exists(png) and os.path.getsize(png) > 20000)
                # stage focus: the fake PRO X goes to the game's own slot and back, no window involved
                fake = os.path.join(open("/proc/%s/environ" % kv["pid"], "rb").read().split(b"FAKE_DIR=")[1].split(b"\0")[0].decode(), "state", "io.github.sirallap.rigset", "stage-prox.json")

                def cur():
                    try:
                        return json.load(open(fake))["cur"]
                    except Exception:
                        return None

                def wait(want):
                    for _ in range(40):
                        if cur() == want:
                            return True
                        time.sleep(0.25)
                    return False
                self.assertEqual(ipc("rigset.stage", "focusstate").stdout.strip(), "live=0 app=-1")
                self.assertIn("focus orbitstrike", ipc("rigset.stage", "focus", "orbitstrike", "Rigset").stdout)
                self.assertTrue(wait(4), "focus did not switch the PRO X to the game slot, cur=%s" % cur())
                self.assertTrue(ipc("rigset.stage", "focusstate").stdout.startswith("live=1 app=0"))
                fd = os.path.dirname(os.path.dirname(os.path.dirname(fake)))
                def focus_file(want):
                    for _ in range(20):
                        if os.path.exists(os.path.join(fd, "focus")) and open(os.path.join(fd, "focus")).read() == want:
                            return True
                        time.sleep(0.25)
                    return False
                self.assertTrue(focus_file("orbitstrike\tRigset"))                                   # what the fake MX per-app engine reads
                bc = os.path.join(fd, "state", "io.github.sirallap.rigset", "dh747-bcorne-fake.json")
                self.assertEqual(json.load(open(bc))["mode"], 2)
                self.assertIn("bctheme follow=1", ipc("rigset.stage", "bctheme", "ff9f43").stdout)
                for _ in range(40):
                    if json.load(open(bc))["h"] != 147:
                        break
                    time.sleep(0.25)
                self.assertEqual(json.load(open(bc))["mode"], 2)                                      # still Static, now in the accent
                self.assertNotEqual(json.load(open(bc))["h"], 147, "the fake BCORNE did not take the theme colour")
                self.assertIn("win=", ipc("rigset.stage", "fit").stdout)
                self.assertIn("focus cleared", ipc("rigset.stage", "focusclear").stdout)
                self.assertTrue(focus_file("\t"))
                self.assertTrue(wait(0), "focus-clear did not restore the previous profile, cur=%s" % cur())
                self.assertTrue(ipc("rigset.stage", "focusstate").stdout.startswith("live=0"))
            finally:
                p.terminate()
                try:
                    p.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    unittest.main()
