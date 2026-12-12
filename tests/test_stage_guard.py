"""scripts/dev/stage_guard.py: record-promo.sh --stage must never record anything but the stage window (pid and title), fullscreen on its own workspace."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
GUARD = os.path.join(HERE, "..", "scripts", "dev", "stage_guard.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts", "dev"))
import stage_guard as G  # noqa: E402

PID, TITLE, WS = 4242, "Rigset stage", "special:rigstage"
STAGE_WIN = {"pid": PID, "title": TITLE, "class": "org.quickshell", "fullscreen": 2, "monitor": 1, "workspace": {"name": WS}}
USER_TERM = {"pid": 999, "title": "editor: refactor", "class": "foot", "fullscreen": 0, "monitor": 1, "workspace": {"name": "3"}}
MONS = [{"id": 0, "name": "DP-1", "specialWorkspace": {"name": ""}}, {"id": 1, "name": "DP-3", "specialWorkspace": {"name": WS}}]


def check(active, clients=None, monitors=MONS, extra=(), setup=False, monitor="DP-3", ws=WS):
    return G.check(PID, TITLE, set(extra), monitor, ws, active, [STAGE_WIN] if clients is None else clients, monitors, setup)


class Pure(unittest.TestCase):
    def test_address_identifies_a_stage_whose_pid_is_a_child(self):
        child = dict(STAGE_WIN, pid=555, address="0xaa11")
        ok = lambda active, **kw: G.check(PID, TITLE, set(), "DP-3", WS, active, [child], MONS, address="0xaa11", **kw)
        self.assertEqual(ok(child), (True, "ok"))
        self.assertFalse(ok(USER_TERM)[0])
        self.assertFalse(ok(dict(child, address="0xbeef"))[0])
        self.assertFalse(G.check(PID, TITLE, set(), "DP-3", WS, child, [dict(child, fullscreen=0)], MONS, address="0xaa11")[0])

    def test_ok_when_the_stage_is_focused_and_fullscreen_on_its_workspace(self):
        self.assertEqual(check(STAGE_WIN), (True, "ok"))

    def test_aborts_when_the_active_window_is_the_users_terminal(self):
        ok, why = check(USER_TERM)
        self.assertFalse(ok)
        self.assertIn("not the stage", why)

    def test_aborts_without_any_active_window(self):
        for a in ({}, None, {"pid": 0}, []):
            self.assertFalse(check(a)[0], a)

    def test_aborts_when_the_pid_matches_but_the_title_does_not(self):
        self.assertFalse(check(dict(STAGE_WIN, title="something else"))[0])

    def test_aborts_when_the_title_matches_but_the_pid_does_not(self):
        self.assertFalse(check(dict(STAGE_WIN, pid=1))[0])

    def test_our_own_throwaway_window_may_hold_the_focus_only_when_listed(self):
        game = {"pid": 77, "title": "Rigset", "class": "orbitstrike"}
        self.assertFalse(check(game)[0])
        self.assertTrue(check(game, extra=[77])[0])
        self.assertFalse(check(USER_TERM, extra=[77])[0])

    def test_aborts_when_the_stage_is_not_fullscreen(self):
        for f in (0, 1, False, None):
            self.assertFalse(check(STAGE_WIN, clients=[dict(STAGE_WIN, fullscreen=f)])[0], f)
        self.assertTrue(check(STAGE_WIN, clients=[dict(STAGE_WIN, fullscreen=True)])[0])   # older Hyprland: a bool

    def test_aborts_when_the_stage_is_on_another_workspace_or_monitor(self):
        self.assertFalse(check(STAGE_WIN, clients=[dict(STAGE_WIN, workspace={"name": "2"})])[0])
        self.assertFalse(check(STAGE_WIN, clients=[dict(STAGE_WIN, monitor=0)])[0])
        self.assertFalse(check(STAGE_WIN, monitors=[MONS[0], dict(MONS[1], specialWorkspace={"name": ""})])[0])   # workspace not shown
        self.assertFalse(check(STAGE_WIN, monitor="DP-9")[0])

    def test_aborts_when_the_stage_window_is_gone(self):
        self.assertFalse(check(STAGE_WIN, clients=[USER_TERM])[0])

    def test_setup_only_tests_the_focus(self):
        self.assertTrue(check(STAGE_WIN, clients=[], setup=True)[0])
        self.assertFalse(check(USER_TERM, setup=True)[0])


class Cli(unittest.TestCase):
    """The real script against a fake hyprctl on PATH."""

    def run_guard(self, active, clients=None, monitors=MONS, hypr_fails=False, *extra):
        with tempfile.TemporaryDirectory() as d:
            for n, v in (("activewindow", active), ("clients", [STAGE_WIN] if clients is None else clients), ("monitors", monitors)):
                json.dump(v, open(os.path.join(d, n + ".json"), "w"))
            p = os.path.join(d, "hyprctl")
            open(p, "w").write('#!/bin/sh\n[ -z "$FAIL" ] || exit 1\ncat "%s/$2.json"\n' % d)
            os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
            env = dict(os.environ, PATH=d + ":" + os.environ["PATH"], FAIL="1" if hypr_fails else "")
            return subprocess.run([sys.executable, "-I", GUARD, str(PID), "--monitor", "DP-3", "--workspace", WS, *extra], capture_output=True, text=True, env=env)

    def test_exit_0_and_ok(self):
        r = self.run_guard(STAGE_WIN)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"), r.stderr)

    def test_exit_1_when_the_users_terminal_is_focused(self):
        r = self.run_guard(USER_TERM)
        self.assertEqual(r.returncode, 1)
        self.assertIn("ABORT", r.stderr)
        self.assertEqual(r.stdout, "")

    def test_exit_1_when_hyprctl_fails(self):
        self.assertEqual(self.run_guard(STAGE_WIN, hypr_fails=True).returncode, 1)

    def test_exit_1_when_hyprctl_is_missing(self):
        env = dict(os.environ, PATH="/nonexistent")
        r = subprocess.run([sys.executable, "-I", GUARD, str(PID)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("ABORT", r.stderr)

    def test_extra_pid_flag(self):
        game = {"pid": 77, "title": "Rigset", "class": "orbitstrike"}
        self.assertEqual(self.run_guard(game).returncode, 1)
        self.assertEqual(self.run_guard(game, None, MONS, False, "--extra", "77").returncode, 0)


if __name__ == "__main__":
    unittest.main()
