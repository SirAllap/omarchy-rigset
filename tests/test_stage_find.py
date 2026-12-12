"""scripts/dev/stage_find.py: the stage window is found by exact title AND a pid under the stage's process tree; its address is then the only handle."""
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
PATH = os.path.join(HERE, "..", "scripts", "dev", "stage_find.py")
spec = importlib.util.spec_from_file_location("stage_find", PATH)
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)

STAGE = {"address": "0xaa11", "pid": 200, "class": "org.quickshell", "title": "Rigset stage"}
USER_WIN = {"address": "0xbb22", "pid": 999, "class": "foot", "title": "Rigset stage"}   # same title, foreign pid: must never match
OTHER = {"address": "0xcc33", "pid": 200, "class": "org.quickshell", "title": "bar"}


def fake_proc(d, tree):
    for pid, kids in tree.items():
        t = os.path.join(d, str(pid), "task", str(pid))
        os.makedirs(t, exist_ok=True)
        with open(os.path.join(t, "children"), "w") as f:
            f.write(" ".join(map(str, kids)))


class Pure(unittest.TestCase):
    def test_descendants_walk_children_files(self):
        with tempfile.TemporaryDirectory() as d:
            fake_proc(d, {100: [150, 160], 150: [200], 160: [], 200: []})
            self.assertEqual(F.descendants(100, d), {100, 150, 160, 200})
            self.assertEqual(F.descendants(150, d), {150, 200})
            self.assertEqual(F.descendants(7, d), {7})

    def test_finds_a_child_process_window_by_exact_title(self):
        self.assertEqual(F.find([USER_WIN, OTHER, STAGE], {100, 200}), "0xaa11")

    def test_a_foreign_pid_with_the_same_title_is_not_the_stage(self):
        self.assertIsNone(F.find([USER_WIN], {100, 200}))

    def test_a_partial_title_is_not_the_stage(self):
        self.assertIsNone(F.find([dict(STAGE, title="Rigset stage 2"), dict(STAGE, title="")], {200}))

    def test_nonsense_input(self):
        for c in (None, {}, [None, 3, {}]):
            self.assertIsNone(F.find(c, {200}))

    def test_related_lists_class_title_pid_of_the_tree_only(self):
        self.assertEqual(F.related([STAGE, USER_WIN, OTHER], {200}), [("org.quickshell", "Rigset stage", 200), ("org.quickshell", "bar", 200)])


class Cli(unittest.TestCase):
    def run_find(self, clients, pid, timeout="0.3"):
        with tempfile.TemporaryDirectory() as d:
            mock = os.path.join(d, "hyprctl")
            with open(mock, "w") as f:
                f.write("#!/bin/bash\ncat <<'EOF'\n%s\nEOF\n" % json.dumps(clients))
            os.chmod(mock, os.stat(mock).st_mode | stat.S_IXUSR)
            env = dict(os.environ, PATH=d + ":" + os.environ["PATH"])
            return subprocess.run([sys.executable, "-I", PATH, str(pid), "--timeout", timeout], capture_output=True, text=True, env=env)

    def test_prints_the_address_of_a_window_owned_by_a_descendant(self):
        # this test process is the "stage pid"; a real child of it owns the window
        child = subprocess.Popen(["sleep", "5"])
        try:
            r = self.run_find([dict(STAGE, pid=child.pid), USER_WIN], os.getpid())
        finally:
            child.kill()
            child.wait()
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "0xaa11"), r.stderr)

    def test_aborts_and_lists_the_tree_when_not_found(self):
        r = self.run_find([dict(OTHER, pid=os.getpid()), USER_WIN], os.getpid())
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")
        self.assertIn("ABORT", r.stderr)
        self.assertIn("('org.quickshell', 'bar', %d)" % os.getpid(), r.stderr)
        self.assertNotIn("foot", r.stderr)   # not a descendant: not listed


if __name__ == "__main__":
    unittest.main()
