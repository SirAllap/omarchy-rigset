"""The plugin id changed (serallap.rigset -> io.github.sirallap.rigset): first run moves the old state and cache dirs once.
Run: python3 -I tests/test_state_migration.py"""
import os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
HELPERS = os.path.join(HERE, "..", "helpers")


def run(home):
    env = {"HOME": home, "XDG_STATE_HOME": home + "/state", "XDG_CACHE_HOME": home + "/cache", "PATH": os.environ["PATH"]}
    code = "import sys; sys.path.insert(0, %r); import common; print(common.STATE_DIR); print(common.CACHE_DIR)" % HELPERS
    return subprocess.run([sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, check=True).stdout.split()


class Migration(unittest.TestCase):
    def test_old_dirs_move_once_and_leave_a_link(self):
        with tempfile.TemporaryDirectory() as h:
            for root in ("state", "cache"):
                os.makedirs(h + "/%s/serallap.rigset" % root)
                open(h + "/%s/serallap.rigset/keep.json" % root, "w").write("1")
            st, ca = run(h)
            self.assertEqual(st, h + "/state/io.github.sirallap.rigset")
            self.assertTrue(os.path.isfile(st + "/keep.json") and os.path.isfile(ca + "/keep.json"))
            self.assertEqual(len(open(st + "/migrate.log").read().splitlines()), 1)
            self.assertTrue(os.path.islink(h + "/state/serallap.rigset"))     # an old systemd unit still finds its conf
            self.assertFalse(os.path.lexists(h + "/cache/serallap.rigset"))
            run(h)
            self.assertEqual(len(open(st + "/migrate.log").read().splitlines()), 1)

    def test_new_dir_present_leaves_the_old_one_alone(self):
        with tempfile.TemporaryDirectory() as h:
            os.makedirs(h + "/state/serallap.rigset"); os.makedirs(h + "/state/io.github.sirallap.rigset")
            run(h)
            self.assertTrue(os.path.isdir(h + "/state/serallap.rigset") and not os.path.islink(h + "/state/serallap.rigset"))


if __name__ == "__main__":
    unittest.main()
