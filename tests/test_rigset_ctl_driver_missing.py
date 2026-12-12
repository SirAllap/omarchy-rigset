"""rigset-ctl without the gpro_control package: HID++ commands fail with one JSON line, the rest keep working."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

CTL = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "helpers", "rigset-ctl")
# gpro_control = None in sys.modules makes `import gpro_control` raise ImportError, whatever the host has installed
RUN = "import sys, runpy; sys.modules['gpro_control'] = None; sys.argv = ['rigset-ctl'] + sys.argv[1:]; runpy.run_path(%r, run_name='__main__')" % CTL


def run(*args):
    env = dict(os.environ, HOME=tempfile.mkdtemp(), XDG_STATE_HOME=tempfile.mkdtemp(), XDG_CONFIG_HOME=tempfile.mkdtemp())
    p = subprocess.run([sys.executable, "-c", RUN, *args], capture_output=True, text=True, timeout=30, env=env)
    return p


class DriverMissing(unittest.TestCase):
    def test_hidpp_commands_give_one_json_error(self):
        for cmd in ("status", "ping", "apply", "onboard-read", "perm"):
            p = run(cmd)
            self.assertEqual(p.returncode, 0, (cmd, p.stderr))
            self.assertNotIn("Traceback", p.stderr)
            lines = p.stdout.strip().splitlines()
            self.assertEqual(len(lines), 1, cmd)
            o = json.loads(lines[0])
            self.assertFalse(o["ok"])
            self.assertEqual(o["code"], "pro_x_driver_missing")
            self.assertIn("gpro-control", o["error"])

    def test_registry_live_does_not_need_the_driver(self):
        p = run("registry", "list")
        self.assertNotIn("Traceback", p.stderr)
        self.assertTrue(json.loads(p.stdout.strip().splitlines()[-1])["ok"])


if __name__ == "__main__":
    unittest.main()
