import os
import shutil
import subprocess
import unittest

CHECK = os.path.join(os.path.dirname(os.path.realpath(__file__)), "bento_auto_check.js")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class BentoAuto(unittest.TestCase):
    def test_auto_layout_has_no_holes(self):
        r = subprocess.run(["node", CHECK], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
