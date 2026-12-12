"""All desk: an app profile (AcmeArena focused) is not a tile of its own; it shows as the app icon + name in the PRO X card chip,
the MX Master chip shows its live per-app rule, and the freed slot is filled. Fake helpers and files only."""
import os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))


@unittest.skipUnless(shutil.which("quickshell"), "quickshell not installed")
class DeskAppChip(unittest.TestCase):
    def test_app_profile_is_a_chip_not_a_tile(self):
        out = tempfile.mkdtemp(prefix="desk-app-chip-out.", dir="/dev/shm")
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tests", "render_desk_app_chip.py"), out], capture_output=True, text=True, timeout=120)
            t = r.stdout
            m = re.search(r"RESULT tiles=(\S+) labels=(.*?) prox=(\S+) proximg=(\S+) tone=(\S+) mx=(\S+) cells=(\d+) rows=(\d+) cols=(\d+)", t)
            self.assertTrue(m, t[-800:])
            tiles, labels, prox, img, tone, mx, cells, rows, cols = m.groups()
            self.assertNotIn("top:live", tiles)                         # no separate Live tile (no mic here, so none at all)
            self.assertNotIn("AUTO DPI", labels.upper())
            self.assertEqual(prox, "AcmeArena")                          # the chip says the app, where the mode was
            self.assertTrue(img.endswith(".png"))                       # with the app icon
            c = [int(tone[i:i + 2], 16) for i in (1, 3, 5)]               # accent auto-read from the icon: cyan, not grey and not a fixed colour
            self.assertTrue(c[2] > 180 and c[1] > 150 and c[0] < 120, tone)
            self.assertEqual(mx, "Kitty")                               # MX Master: its live rule
            self.assertEqual(int(cells), int(cols) * int(rows))         # the layout fills the freed slot: no hole
            self.assertRegex(t, r"RESULT idle prox=Gaming")             # app gone: the mode chip is back
        finally:
            shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
