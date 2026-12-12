"""The tall output card on System audio must be cut to its own rounded corners: the fill, glow and photo
may not poke out past the border radius. Renders the page (tests/render_sysaudio.py, quickshell offscreen)
and checks the pixels just inside each corner of the card box, outside the radius, are the page background.
Skips when quickshell or PIL is missing. Run: python3 -I tests/test_card_corners.py"""
import os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
X, Y, W, H = 32, 80, 400, 616      # outCard box in the 1128 x 748 render (padX, topY, 400, cardBot - topY)


class CardCorners(unittest.TestCase):
    def test_corner_pixels_are_page_background(self):
        if not shutil.which("quickshell") or not os.path.isdir("/usr/share/omarchy/shell"):
            self.skipTest("quickshell or omarchy shell missing")
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL missing")
        out = tempfile.mkdtemp(prefix="card-corners.", dir="/dev/shm")
        try:
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "render_sysaudio.py"), out], check=True, capture_output=True, timeout=180)
            for name in ("out-open", "out-locked"):
                im = Image.open(os.path.join(out, name + ".png")).convert("RGB")
                bg = im.getpixel((6, 6))
                # 2 px in from each corner of the box: ~17 px from the radius-14 arc centre, so outside the rounded shape
                for cx, cy in ((X + 1, Y + 1), (X + W - 2, Y + 1), (X + 1, Y + H - 2), (X + W - 2, Y + H - 2)):
                    px = im.getpixel((cx, cy))
                    self.assertTrue(all(abs(a - b) <= 3 for a, b in zip(px, bg)), f"{name} corner ({cx},{cy}) is {px}, page background is {bg}")
                # the card itself must show: its centre is not the page background (a card that renders transparent fails)
                cpx = im.getpixel((X + W // 2, Y + H - 40))
                self.assertFalse(all(abs(a - b) <= 2 for a, b in zip(cpx, bg)), f"{name} card centre {cpx} equals page background {bg}: card invisible")
                art = im.crop((X + 40, Y + 40, X + W - 40, Y + H - 40)).getcolors(1 << 20)
                self.assertGreater(len(art), 20, f"{name} card interior is flat: card invisible")
        finally:
            shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
