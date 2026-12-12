"""Accent scope: switching the PRO X profile recolours only the PRO X tone (Th.pc); the panel accent Th.c (rail, Auto toggle, buttons, new-device card) stays fixed."""
import os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))


@unittest.skipUnless(shutil.which("quickshell"), "quickshell not installed")
class AccentScope(unittest.TestCase):
    def test_profile_switch_keeps_panel_accent(self):
        out = tempfile.mkdtemp(prefix="accent-scope-out.", dir="/dev/shm")
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "render_accent_scope.py"), out], capture_output=True, text=True, timeout=120)
            m = re.search(r"RESULT before=(\S+),(\S+) after=(\S+),(\S+)", r.stdout)
            self.assertTrue(m, r.stdout[-800:])
            c0, p0, c1, p1 = m.groups()
            self.assertEqual(c0, c1)       # panel accent did not move
            self.assertNotEqual(p0, p1)    # the PRO X tone did
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def test_no_global_use_of_profile_tone(self):
        th = open(os.path.join(ROOT, "qml", "Th.qml")).read()
        self.assertRegex(th, r"readonly property color c: light \? Qt.darker\(Commons.Color.accent, 1.3\) : Commons.Color.accent")   # the theme accent, never a mode slot


if __name__ == "__main__":
    unittest.main()
