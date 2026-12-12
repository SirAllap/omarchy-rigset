"""rigset-appwatch BCORNE section: --dry-run PLAN lines from a fake Hyprland socket. Nothing is written to any board:
dry-run runs no helper at all, and BORNE_FAKE=1 is set for every subprocess anyway."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
WATCH = os.path.join(HERE, "..", "helpers", "rigset-appwatch")
ENV = dict(os.environ, BORNE_FAKE="1")


class Appwatch(unittest.TestCase):
    def setUp(self):
        self.assertEqual(ENV.get("BORNE_FAKE"), "1")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name

    def run_watch(self, cfg, script, games=None, workspace=2):
        """script: [(delay_s, event line)]. Returns the PLAN lines (list of tab-split fields)."""
        rules = os.path.join(self.d, "apps.json")
        with open(rules, "w") as f:
            json.dump({"bcorne": cfg}, f)
        clients = os.path.join(self.d, "clients.json")
        with open(clients, "w") as f:
            json.dump([{"address": "0xabc", "pid": 4242, "class": "steam_app_620", "workspace": {"id": 1}}], f)
        ws = os.path.join(self.d, "workspace.json")
        with open(ws, "w") as f:
            json.dump({"id": workspace}, f)
        gf = os.path.join(self.d, "games.json")
        with open(gf, "w") as f:
            json.dump(games or {}, f)
        path = os.path.join(self.d, "s%d.sock" % time.monotonic_ns())
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(path)
        srv.listen(1)

        def serve():
            c, _ = srv.accept()
            for delay, line in script:
                time.sleep(delay)
                c.sendall((line + "\n").encode())
            time.sleep(0.8)
            c.close()
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        p = subprocess.run(["python3", "-I", WATCH, "--dry-run", "--socket", path, "--rules", rules, "--clients", clients, "--workspace", ws, "--games", gf,
                            "--exit-on-eof"], capture_output=True, text=True, timeout=30, env=dict(ENV, XDG_STATE_HOME=self.d))
        t.join(5)
        srv.close()
        return [l.split("\t") for l in p.stdout.splitlines() if l.startswith("PLAN\tbcorne")]

    @staticmethod
    def focus(cls, title="t", addr="abc"):
        return [(0, "activewindow>>%s,%s" % (cls, title)), (0, "activewindowv2>>%s" % addr)]

    QUAKE = {"name": "Quake", "match": "^steam_app_620$"}

    def test_game_focus_applies_and_leaving_restores(self):
        plan = self.run_watch({"rules": [self.QUAKE]}, self.focus("steam_app_620") + [(0.6, "activewindow>>kitty,shell")])
        self.assertEqual([p[3] for p in plan], ["dh747-bcorne-ctl profile-apply", "dh747-bcorne-ctl profile-restore"], plan)
        self.assertEqual(plan[0][2], "Quake")
        self.assertEqual(plan[0][4], "keys={}", plan)

    def test_a_game_that_is_not_in_the_list_is_not_a_game(self):
        self.assertEqual(self.run_watch({"rules": [self.QUAKE]}, self.focus("some_other_game")), [])

    def test_apply_is_immediate_like_the_prox_game_profile(self):
        """No 300 ms wait: the PRO X profile (Store.qml evaluateAuto) switches on the focus event. Even a 100 ms focus writes."""
        plan = self.run_watch({"rules": [self.QUAKE]}, self.focus("steam_app_620") + [(0.1, "activewindow>>rofi,launcher")])
        self.assertEqual([p[3] for p in plan], ["dh747-bcorne-ctl profile-apply", "dh747-bcorne-ctl profile-restore"], plan)

    def test_leaving_restores_at_once(self):
        s = self.focus("steam_app_620") + [(0.3, "activewindow>>rofi,launcher"), (0.1, "activewindow>>steam_app_620,g")]
        plan = self.run_watch({"rules": [self.QUAKE]}, s)
        self.assertEqual([p[3] for p in plan], ["dh747-bcorne-ctl profile-apply", "dh747-bcorne-ctl profile-restore", "dh747-bcorne-ctl profile-apply"], plan)

    def test_no_games_does_nothing(self):
        self.assertEqual(self.run_watch({"rules": []}, self.focus("steam_app_620")), [])

    def test_disabled_rule_does_nothing(self):
        cfg = {"rules": [{"name": "Quake", "match": "^steam_app_620$", "enabled": False}]}
        self.assertEqual(self.run_watch(cfg, self.focus("steam_app_620")), [])

    def test_disabled_rule_does_not_block_a_later_enabled_rule(self):
        cfg = {"rules": [{"name": "Chrome", "match": "^chrome$", "enabled": False}, {"name": "Chrome game", "match": "^chrome$"}]}
        plan = self.run_watch(cfg, self.focus("chrome"))
        self.assertEqual([p[2] for p in plan], ["Chrome game"], plan)

    def test_each_game_passes_its_own_keys(self):
        cfg = {"rules": [{"name": "Quake", "match": "^quake$", "keys": {"1.2": 4}}, {"name": "Doom", "match": "^doom$"}]}
        plan = self.run_watch(cfg, self.focus("quake") + [(0.6, "activewindow>>doom,x")])
        self.assertEqual([(p[2], p[4]) for p in plan], [("Quake", 'keys={"1.2": 4}'), ("Doom", "keys={}")], plan)

    def test_all_detected_games_switch_without_a_rule_and_a_rule_that_is_off_blocks_it(self):
        det = {"steam_app_620": True, "chrome": True}
        cfg = {"all_games": True, "rules": []}
        plan = self.run_watch(cfg, self.focus("steam_app_620"), games=det)
        self.assertEqual([(p[2], p[3], p[4]) for p in plan], [("steam_app_620", "dh747-bcorne-ctl profile-apply", "keys={}")], plan)
        self.assertEqual(self.run_watch(dict(cfg, all_games=False), self.focus("steam_app_620"), games=det), [], "switch off: no catch-all")
        self.assertEqual(self.run_watch(cfg, self.focus("kitty"), games=det), [], "not a game")
        off = {"all_games": True, "rules": [{"name": "Chrome", "match": "^chrome$", "enabled": False}]}
        self.assertEqual(self.run_watch(off, self.focus("chrome"), games=det), [], "an off rule blocks the catch-all")
        self.assertEqual(self.run_watch({"enabled": False, "all_games": True}, self.focus("steam_app_620"), games=det), [], "old master switch off stays off")

    def test_empty_workspace_restores(self):
        plan = self.run_watch({"rules": [self.QUAKE]}, self.focus("steam_app_620") + [(0.6, "activewindow>>,")])
        self.assertEqual([p[3] for p in plan], ["dh747-bcorne-ctl profile-apply", "dh747-bcorne-ctl profile-restore"], plan)

    def test_stay_keeps_the_game_layout_when_focus_leaves(self):
        plan = self.run_watch({"after": "stay", "rules": [self.QUAKE]}, self.focus("steam_app_620") + [(0.6, "activewindow>>kitty,shell")])
        self.assertEqual([p[3] for p in plan], ["dh747-bcorne-ctl profile-apply"], plan)

    def test_title_rule(self):
        cfg = {"rules": [{"name": "Emu", "match": "retro", "by": "title"}]}
        plan = self.run_watch(cfg, self.focus("mgba", "my Retro game"))
        self.assertEqual(len(plan), 1, plan)


CTL = os.path.join(HERE, "..", "helpers", "dh747-bcorne-ctl")
GAME = {"rules": [{"name": "Quake", "match": "^steam_app_620$"}]}


class AppwatchLive(unittest.TestCase):
    """Real run (no --dry-run) against the simulated keyboard: the watcher sets RIGSET_BCORNE_LIVE=1 for its helper, BORNE_FAKE=1 keeps it off USB."""

    def setUp(self):
        self.env = dict(ENV)
        self.assertEqual(self.env["BORNE_FAKE"], "1")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env["XDG_STATE_HOME"] = self.tmp.name
        self.sd = os.path.join(self.tmp.name, "io.github.sirallap.rigset")
        os.makedirs(self.sd)
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump({"keys": {"0.0.1": 0x2204, "0.0.2": 0x4207}}, f)
        self.fake = os.path.join(self.sd, "dh747-bcorne-fake.json")
        self.workspace = 2                                  # the workspace on screen; the game window is on 1
        self.heldf = os.path.join(self.tmp.name, "held")    # stands in for the board's pressed keys (the real watcher asks evdev)

    def board(self):
        with open(self.fake) as f:
            return json.load(f)["keys"]

    def backup(self):
        return os.path.exists(os.path.join(self.sd, "bcorne-layer0.json"))

    def watch(self, script, cfg, extra=None, tail=0.8, ctl=None, initial=False):
        extra = list(extra or [])
        rules = os.path.join(self.sd, "apps.json")
        with open(rules, "w") as f:
            json.dump({"bcorne": cfg}, f)
        with open(os.path.join(self.sd, "clients.json"), "w") as f:
            json.dump([{"address": "0xabc", "pid": 4242, "class": "steam_app_620", "workspace": {"id": 1}}], f)
        with open(os.path.join(self.sd, "workspace.json"), "w") as f:
            json.dump({"id": self.workspace}, f)
        with open(self.heldf, "w") as f:
            f.write("")
        path = os.path.join(self.tmp.name, "s.sock")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(path)
        srv.listen(1)

        def serve():
            c, _ = srv.accept()
            for delay, line in script:
                time.sleep(delay)
                if callable(line):
                    line()
                else:
                    c.sendall((line + "\n").encode())
            time.sleep(tail)
            c.close()
        t = threading.Thread(target=serve, daemon=True)
        t.start()
        hid = os.path.join(self.tmp.name, "hidraw")
        os.makedirs(os.path.join(hid, "hidraw0", "device"))
        with open(os.path.join(hid, "hidraw0", "device", "uevent"), "w") as f:      # the board is plugged in
            f.write("HID_ID=0003:00006401:000045D4\n")
        self.proc = subprocess.Popen(["python3", "-I", WATCH, "--socket", path, "--rules", rules, "--clients", os.path.join(self.sd, "clients.json"), "--workspace", os.path.join(self.sd, "workspace.json"), "--held", self.heldf,
                                      "--bcorne-ctl", ctl or CTL, "--hidraw", hid, "--exit-on-eof"]
                                     + (["--initial"] if initial else []) + extra, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)
        self.proc.communicate(timeout=40)
        t.join(5)
        srv.close()

    def test_game_focus_writes_plain_keys_then_leaving_restores(self):
        seen = {}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, lambda: seen.update(mid=dict(self.board()), bk=self.backup())),
                  (0, "activewindow>>kitty,sh")]
        self.watch(script, GAME)
        self.assertEqual((seen["mid"]["0.0.1"], seen["mid"]["0.0.2"], seen["bk"]), (0x04, 0x07, True), seen)
        self.assertEqual((self.board()["0.0.1"], self.board()["0.0.2"], self.backup()), (0x2204, 0x4207, False))
        with open(os.path.join(self.sd, "bcorne-game.json")) as f:
            st = json.load(f)
        self.assertEqual((st["applied"], st["rev"] >= 2, st["watcherPid"]), (False, True, None), st)

    def test_the_game_row_adds_its_own_keys_on_top_of_the_gaming_layout(self):
        seen = {}
        cfg = {"rules": [{"name": "Quake", "match": "^steam_app_620$", "keys": {"0.2": 0x0010}}]}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, lambda: seen.update(mid=dict(self.board()))), (0, "activewindow>>kitty,sh")]
        self.watch(script, cfg)
        self.assertEqual((seen["mid"]["0.0.1"], seen["mid"]["0.0.2"]), (0x04, 0x0010), seen)      # hold behaviour off everywhere, the game's key on top
        self.assertEqual((self.board()["0.0.1"], self.board()["0.0.2"]), (0x2204, 0x4207))

    def test_crash_guard_restores_on_start(self):
        subprocess.run([CTL, "profile-apply"], check=True, capture_output=True, env=self.env)      # a watcher that died while gaming
        self.assertTrue(self.backup())
        self.watch([(0, "activewindow>>kitty,sh")], GAME)
        self.assertFalse(self.backup())
        self.assertEqual(self.board()["0.0.1"], 0x2204)

    def test_section_off_while_applied_restores(self):
        rules = os.path.join(self.sd, "apps.json")

        def off():
            with open(rules, "w") as f:
                json.dump({"bcorne": {"rules": [{"name": "Quake", "match": "^steam_app_620$", "enabled": False}]}}, f)
            os.utime(rules, (time.time() + 5, time.time() + 5))
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, off), (2.3, "activewindow>>steam_app_620,g2")]
        self.watch(script, GAME)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def test_missed_restore_is_retried_every_few_seconds_with_the_section_off(self):
        subprocess.run([CTL, "profile-apply"], check=True, capture_output=True, env=self.env)
        self.env["BORNE_FAKE_FAIL_ONCE"] = os.path.join(self.tmp.name, "once")      # the first restore write is refused; the retry works
        self.watch([(0, "activewindow>>kitty,sh")], {"rules": []}, tail=6.5)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def lights(self):
        with open(self.fake) as f:
            st = json.load(f)
        return {k: st.get(k) for k in ("mode", "speed", "h", "s", "v")}

    def set_lights(self, **kw):
        with open(self.fake) as f:
            st = json.load(f)
        st.update(kw)
        with open(self.fake, "w") as f:
            json.dump(st, f)

    OLD = {"mode": 2, "speed": 40, "h": 10, "s": 200, "v": 30}

    def test_gaming_on_is_rainbow_and_a_closed_game_gives_the_old_lighting_back(self):
        self.set_lights(**self.OLD)
        seen = {}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, lambda: seen.update(mid=self.lights())), (0, "activewindow>>kitty,sh")]
        self.watch(script, GAME)
        self.assertEqual((seen["mid"]["mode"], seen["mid"]["speed"], seen["mid"]["v"]), (14, 128, 50), seen)
        self.assertEqual(self.lights(), self.OLD)

    def test_the_watcher_retries_a_rainbow_that_failed(self):
        self.set_lights(**self.OLD)
        path = os.path.join(self.tmp.name, "light-fail")
        with open(path, "w") as f:
            f.write("3")                                                     # all the tries of the first apply
        self.env["BORNE_FAKE_FAIL_LIGHT"] = path
        seen = {}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (1.0, lambda: seen.update(first=self.lights()["mode"])),
                  (6.0, lambda: seen.update(later=self.lights()["mode"])), (0, "activewindow>>kitty,sh")]
        self.watch(script, GAME)
        self.assertEqual(seen, {"first": 2, "later": 14})
        self.assertEqual(self.lights(), self.OLD)

    def test_a_replugged_board_gets_the_rainbow_again(self):
        self.set_lights(**self.OLD)
        node = os.path.join(self.tmp.name, "hidraw", "hidraw0", "device", "uevent")
        seen = {}

        def plug(text):
            with open(node, "w") as f:
                f.write(text)

        def unplug():
            plug("")
            self.set_lights(mode=6)                                          # it comes back with other saved lighting
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (1.0, unplug), (2.5, lambda: plug("HID_ID=0003:00006401:000045D4\n")),
                  (2.5, lambda: seen.update(back=self.lights()["mode"])), (0, "activewindow>>kitty,sh")]
        self.watch(script, GAME)
        self.assertEqual(seen, {"back": 14})
        self.assertEqual(self.lights(), self.OLD)

    def test_state_file_says_busy_while_a_profile_call_runs_and_the_game_flips_applied(self):
        """The one notification waits on `busy`; `applied` flipping is the BCORNE half of it."""
        seen = []
        stub = os.path.join(self.tmp.name, "slowctl")
        self.serve_stub(stub, "time.sleep(0.6)")

        def snap():
            with open(os.path.join(self.sd, "bcorne-game.json")) as f:
                d = json.load(f)
            seen.append((d.get("busy"), d.get("applied")))
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.3, snap), (0.9, snap), (0, "activewindow>>kitty,sh"), (0.3, snap), (0.9, snap)]
        self.watch(script, GAME, ctl=stub, tail=1.0)
        self.assertEqual(seen, [("on", False), (None, True), ("off", True), (None, False)])

    def test_switch_latency_on_enter_and_leave(self):
        """Measured on the fake board: focus event -> keys written. The PRO X path adds 0 ms (event) and a 1 ms timer (leave)."""
        t = {}
        stamp = {}

        def mark(name):
            return lambda: stamp.__setitem__(name, time.monotonic())

        def poll(name, want):
            def f():
                end = time.monotonic() + 3
                while time.monotonic() < end and self.board()["0.0.1"] != want:
                    time.sleep(0.005)
                t[name] = time.monotonic() - stamp[name]
            return f
        script = [(0.2, mark("enter")), (0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0, poll("enter", 0x04)),
                  (0.3, mark("leave")), (0, "activewindow>>kitty,sh"), (0, poll("leave", 0x2204))]
        self.watch(script, GAME, tail=0.5)
        print("switch latency (s):", {k: round(v, 3) for k, v in t.items()})
        self.assertLess(t["enter"], 0.3, t)         # the old debounce alone was 0.3 s before the helper even started
        self.assertLess(t["leave"], 0.3, t)

    def log(self):
        with open(os.path.join(self.sd, "appwatch.log")) as f:
            return f.read()

    def held(self, on):
        def f():
            with open(self.heldf, "w") as h:
                h.write("125" if on else "")
        return f

    # a long game session: Wine/anti-cheat windows without a class and the _eac_eos window grab focus every second or two
    FLAP = [(0, "activewindow>>fortniteclient-win64-shipping_eac_eos.exe,EAC"), (0, "activewindowv2>>e1"),
            (0.2, "activewindow>>fortniteclient-win64-shipping.exe,Fortnite"), (0, "activewindowv2>>f1"),
            (0.2, "activewindow>>,"), (0, "activewindowv2>>"), (0.2, "activewindow>>fortniteclient-win64-shipping.exe,Fortnite"), (0, "activewindowv2>>f1"),
            (0.2, "activewindow>>fortniteclient-win64-shipping_eac_eos.exe,EAC"), (0, "activewindowv2>>e1"),
            (0.2, "activewindow>>fortniteclient-win64-shipping.exe,Fortnite - lobby"), (0, "activewindowv2>>f1"),
            (0.2, "activewindow>>,"), (0, "activewindowv2>>"), (0.2, "activewindow>>,"), (0, "activewindowv2>>"),
            (0.2, "activewindow>>fortniteclient-win64-shipping.exe,Fortnite"), (0, "activewindowv2>>f1")]

    def test_a_fortnite_session_is_one_apply_and_one_restore(self):
        with open(os.path.join(self.sd, "clients.json"), "w") as f:
            f.write("[]")
        fort = {"rules": [], "all_games": True}
        games = os.path.join(self.tmp.name, "games.json")
        with open(games, "w") as f:
            json.dump({"fortniteclient-win64-shipping.exe": True, "fortniteclient-win64-shipping_eac_eos.exe": True}, f)
        self.workspace = 1                                    # the game's workspace stays on screen all session
        clients = [{"address": "0xf1", "pid": 1, "class": "fortniteclient-win64-shipping.exe", "workspace": {"id": 1}}]

        def write_clients():
            with open(os.path.join(self.sd, "clients.json"), "w") as f:
                json.dump(clients, f)

        def leave():                                          # Super+1 to workspace 1 ... here: workspace 2
            with open(os.path.join(self.sd, "workspace.json"), "w") as f:
                json.dump({"id": 2}, f)
        script = [(0, write_clients)] + self.FLAP + [(0.3, leave), (0, "activewindow>>,"), (0, "activewindowv2>>")]
        self.watch(script, fort, extra=["--games", games], tail=0.6)
        log = self.log()
        self.assertEqual(log.count("game layout for"), 1, log)
        self.assertEqual(log.count("normal layout restored"), 1, log)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def test_a_key_down_holds_the_switch_until_it_is_up_then_the_focus_of_that_moment_decides(self):
        """Super held (gaming layout), the focus leaves the game, 1 down/up, Super up: exactly one restore, after Super up, not before."""
        seen = {}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.5, self.held(True)),
                  (0, "activewindow>>kitty,sh"), (0, "activewindowv2>>k1"),
                  (0.4, lambda: seen.update(down1=self.board()["0.0.1"])),          # still the game map: nothing written under a held key
                  (0, self.held(True)), (0.1, self.held(True)),                    # 1 down, 1 up, Super still down
                  (0.2, lambda: seen.update(down2=self.board()["0.0.1"])),
                  (0, lambda: seen.update(up=time.monotonic())), (0, self.held(False))]
        self.watch(script, GAME, tail=0.8)
        self.assertEqual((seen["down1"], seen["down2"]), (0x04, 0x04), seen)
        log = self.log()
        self.assertEqual((log.count("game layout for"), log.count("normal layout restored")), (1, 1), log)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def test_the_switch_that_waited_follows_the_focus_at_release_time(self):
        """Focus leaves the game and comes back while a key is down: nothing is written, the game map stays, no restore."""
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.5, self.held(True)),
                  (0, "activewindow>>kitty,sh"), (0, "activewindowv2>>k1"), (0.3, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"),
                  (0.3, self.held(False))]
        self.watch(script, GAME, tail=0.8)
        log = self.log()
        self.assertEqual((log.count("game layout for"), log.count("normal layout restored")), (1, 0), log)
        self.assertTrue(self.backup())

    def test_a_game_window_that_still_exists_never_restores_on_empty_focus_but_a_closed_one_does(self):
        self.workspace = 1
        seen = {}
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.3, "activewindow>>,"), (0, "activewindowv2>>"),
                  (0.5, lambda: seen.update(log=self.log(), backup=self.backup()))]
        self.watch(script, GAME, tail=0.3)
        self.assertEqual((seen["log"].count("normal layout restored"), seen["backup"]), (0, True), seen)

    def test_a_closed_game_window_restores_on_empty_focus(self):
        self.workspace = 1

        def close():
            with open(os.path.join(self.sd, "clients.json"), "w") as f:
                f.write("[]")
        script = [(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.3, close), (0, "activewindow>>,"), (0, "activewindowv2>>")]
        self.watch(script, GAME, tail=0.6)
        self.assertFalse(self.backup())

    def serve_stub(self, path, before):
        """A `serve` helper that runs `before` for every request line, then hands the line to the real helper (one-shot per request)."""
        with open(path, "w") as f:
            f.write("#!/usr/bin/env python3\nimport json, subprocess, sys, time\nfor line in sys.stdin:\n    %s\n"
                    "    p = subprocess.run([\"%s\"] + json.loads(line), capture_output=True, text=True)\n"
                    "    sys.stdout.write(p.stdout.strip().splitlines()[-1] + \"\\n\"); sys.stdout.flush()\n" % (before.replace("\n", "\n    "), CTL))
        os.chmod(path, 0o755)

    def hyprctl_stub(self, body):
        d = os.path.join(self.tmp.name, "bin")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "hyprctl"), "w") as f:
            f.write("#!/bin/sh\n" + body + "\n")
        os.chmod(os.path.join(d, "hyprctl"), 0o755)
        self.env["PATH"] = d + os.pathsep + os.environ["PATH"]

    def test_empty_workspace_after_the_game_closes_restores(self):
        """Finding 1: `activewindow>>,` (no focus) is a window change."""
        self.watch([(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, "activewindow>>,")], GAME, tail=1.0)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def test_watcher_start_mid_game_keeps_the_game_map(self):
        """Finding 2: the game already has focus when the watcher starts (restart-appwatch, crash): nothing is restored."""
        subprocess.run([CTL, "profile-apply"], check=True, capture_output=True, env=self.env)
        self.hyprctl_stub('echo \'{"class":"steam_app_620","title":"g","address":"0xabc","pid":4242}\'')
        self.watch([], GAME, tail=1.5, initial=True)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (True, 0x04))

    def test_hyprctl_failure_at_start_does_not_restore_a_game_map(self):
        subprocess.run([CTL, "profile-apply"], check=True, capture_output=True, env=self.env)
        self.hyprctl_stub("exit 1")
        self.watch([], GAME, tail=1.5, initial=True)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (True, 0x04))

    def test_sigterm_restores_the_game_map(self):
        """Finding 3: `apps off`, systemctl stop and restart-appwatch send SIGTERM while a game map is on the board."""
        seen = {}

        def term():
            seen["mid"] = self.board()["0.0.1"]
            self.proc.terminate()
        self.watch([(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc"), (0.9, term)], GAME, tail=3.0)
        self.assertEqual(seen["mid"], 0x04)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))

    def test_apply_that_dies_after_writing_is_retried_while_the_game_keeps_focus(self):
        """Finding 4: helper crash/timeout after the writes (no code 'rollback'): the backup is restored by the tick."""
        stub = os.path.join(self.tmp.name, "ctl-stub")
        self.serve_stub(stub, 'if "profile-apply" in line:\n            subprocess.run(["%s"] + json.loads(line), capture_output=True)\n            print("garbage", flush=True); sys.exit(1)' % CTL)
        self.watch([(0, "activewindow>>steam_app_620,g"), (0, "activewindowv2>>abc")], GAME, tail=3.0, ctl=stub)
        self.assertEqual((self.backup(), self.board()["0.0.1"]), (False, 0x2204))


if __name__ == "__main__":
    unittest.main()
