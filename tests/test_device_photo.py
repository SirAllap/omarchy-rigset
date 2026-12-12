"""Every device photo is drawn by the one DevicePhoto component: no page paints a photo with a bare Image."""
import glob
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
QML = os.path.join(ROOT, "qml")
# a bare Image whose block names a device photo
PHOTO = re.compile(r"source:[^\n]*(art/|hero\.png|\.photo\b|\.src\b|\bsrc\b)")


def read(p):
    with open(p) as f:
        return f.read()


def blocks(s, head):
    """Yield the text of every `head { ... }` block."""
    for m in re.finditer(head + r"\s*\{", s):
        i, d = m.end(), 1
        while i < len(s) and d:
            d += (s[i] == "{") - (s[i] == "}")
            i += 1
        yield s[m.start():i]


class DevicePhoto(unittest.TestCase):
    def test_no_page_draws_a_device_photo_with_a_bare_image(self):
        bad = []
        for p in sorted(glob.glob(os.path.join(QML, "*.qml"))):
            n = os.path.basename(p)
            if n == "DevicePhoto.qml":
                continue
            for b in blocks(read(p), r"(?<![A-Za-z])Image"):
                if PHOTO.search(b) and "devicephoto-ok" not in b:
                    bad.append(n + ": " + b.split("\n")[0][:90])
        self.assertEqual(bad, [], "device photo drawn without DevicePhoto")

    def test_every_photo_page_uses_it(self):
        for n in ("DevArt.qml", "DeviceFrame.qml", "TipCard.qml", "Hero.qml"):
            self.assertRegex(read(os.path.join(QML, n)), r"(^|[^A-Za-z])DevicePhoto\s*\{", n)

    def test_component_is_registered_and_compiled_shader_shipped(self):
        self.assertIn("DevicePhoto 1.0 DevicePhoto.qml", read(os.path.join(QML, "qmldir")))
        self.assertTrue(os.path.getsize(os.path.join(ROOT, "shaders", "photoblend.frag.qsb")) > 0)

    def test_strength_reads_the_theme(self):
        s = read(os.path.join(QML, "DevicePhoto.qml"))
        for k in ("photoGain", "photoSat", "photoMult", "photoRim", "photoFeather"):
            self.assertIn("Th." + k, s)
            self.assertIn(k, read(os.path.join(QML, "Th.qml")))

    def test_every_art_file_has_its_box_in_photobox(self):
        """js/photobox.js is made by scripts/dev/photo-prep --box-table from assets/art/: one entry per file, equal to the file's alpha box."""
        import json
        from PIL import Image
        table = json.loads(read(os.path.join(ROOT, "js", "photobox.js")).split("var BOX =")[1])
        files = sorted(glob.glob(os.path.join(ROOT, "assets", "art", "*.png")))
        self.assertEqual(sorted(table), [os.path.basename(f) for f in files])
        for f in files:
            im = Image.open(f).convert("RGBA")
            b = im.split()[3].point(lambda v: 255 if v > 127 else 0).getbbox()
            want = [round(b[0] / im.width, 4), round(b[1] / im.height, 4), round(b[2] / im.width, 4), round(b[3] / im.height, 4)]
            self.assertEqual(table[os.path.basename(f)], want, f)


if __name__ == "__main__":
    unittest.main()
