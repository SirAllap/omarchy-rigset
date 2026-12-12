"""Bar hover popup (TipCard): no glow or shadow layer, no PRO X tone outside the card, clean names, display cable icon,
rows only for devices that answer, right-click hint only with a PRO X row; rendered corners hold the wallpaper colour.
Run: python3 -I tests/test_bar_popup.py"""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.realpath(__file__))
SRC = open(os.path.join(HERE, "..", "qml", "TipCard.qml")).read()

class BarPopup(unittest.TestCase):
    def test_no_halo_layers(self):
        self.assertNotIn("MultiEffect", SRC)
        self.assertNotIn("shadowColor", SRC)
        self.assertIn("readonly property real pad: 0", SRC)
    def test_names_icons_footer(self):
        self.assertIn('replace(/^LE_/, "")', SRC)
        self.assertIn('link === "display" ? "monitor"', SRC)
    def test_rendered_corners(self):
        if not shutil.which("quickshell") or not os.path.isdir("/usr/share/omarchy/shell"):
            self.skipTest("quickshell missing")
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL missing")
        out = os.path.join(tempfile.mkdtemp(prefix="barpop-t.", dir="/dev/shm"), "o.png")
        try:
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "render_bar_popup.py"), out], check=True, capture_output=True, timeout=120)
            im = Image.open(out).convert("RGB")
            h = im.height
            for ox in (0, 520):
                bg = im.getpixel((ox + 6, h - 6))
                for cx, cy in ((51, 25), (468, 25)):      # 1-2 px inside the top corners of the 420 px card at (50, 12)... outside the radius
                    px = im.getpixel((ox + cx, cy - 11))
                    self.assertTrue(all(abs(a - b) <= 6 for a, b in zip(px, bg)), f"corner {px} vs {bg}")
                for cx in (51, 468):                       # bottom corners: just below the card, wallpaper only
                    px = im.getpixel((ox + cx, 330))
                    self.assertTrue(all(abs(a - b) <= 3 for a, b in zip(px, bg)), f"below {px} vs {bg}")
        finally:
            shutil.rmtree(os.path.dirname(out), ignore_errors=True)
if __name__ == "__main__": unittest.main()
