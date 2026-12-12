"""First run of a stranger (folder io.github.sirallap.rigset, empty HOME, no device, no ddcutil/bluez/audio tools): the All page loads
without a QML error and says "No supported devices yet" with the list of supported devices, never a blank page.
Needs quickshell + the Omarchy shell + bwrap (hides the host's USB devices); skips without them. Run: python3 -I tests/test_first_run.py"""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
SHELL = "/usr/share/omarchy/shell"


class FirstRun(unittest.TestCase):
    @unittest.skipUnless(shutil.which("quickshell") and shutil.which("bwrap") and os.path.isdir(SHELL), "quickshell, bwrap or the Omarchy shell not installed")
    def test_all_page_says_no_supported_devices(self):
        try:
            from PIL import Image  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        out = os.path.join(tempfile.mkdtemp(prefix="first-run-png."), "first-run.png")
        env = dict(os.environ, BORNE_FAKE="1", FBP_FAKE="1")
        r = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--proc", "/proc", "--bind", "/dev/shm", "/dev/shm",
                            "--bind", os.path.dirname(out), os.path.dirname(out), "--tmpfs", "/sys/bus/usb/devices",
                            sys.executable, "-I", os.path.join(HERE, "render_first_run.py"), out],
                           env=env, capture_output=True, text=True, timeout=90)
        if "Creating new namespace failed" in r.stderr or "bwrap:" in r.stderr:
            self.skipTest("bwrap cannot make a namespace here: " + r.stderr[:100])
        lines = r.stdout.splitlines()
        logs = [l for l in lines if l.startswith("QMLLOG") and "HYPRLAND_INSTANCE_SIGNATURE" not in l]
        self.assertEqual(logs, [], "\n".join(logs))
        res = next((json.loads(l[7:]) for l in lines if l.startswith("RESULT ")), None)
        self.assertIsNotNone(res, r.stdout[-400:] + r.stderr[-400:])
        self.assertNotIn("error", res, res)
        self.assertTrue(res["empty"])
        self.assertIn("No supported devices yet", res["texts"])
        for name in ("Logitech PRO X", "HUAWEI FreeBuds Pro", "DH747 BCORNE"):
            self.assertIn(name, res["texts"])
        self.assertNotIn("No device connected.", res["texts"])  # the big text already says it
        self.assertTrue(os.path.getsize(out) > 5000)
        shutil.rmtree(os.path.dirname(out), ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
