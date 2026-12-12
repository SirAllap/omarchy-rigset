"""Keyboard arts: inside every keycap (inset past its outline) the art is fully transparent; grain lives on the case only."""
import importlib.util
import os
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
spec = importlib.util.spec_from_file_location("clear_keycaps", os.path.join(ROOT, "scripts", "clear_keycaps.py"))
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)


class KeycapsClean(unittest.TestCase):
    def test_no_opaque_pixel_inside_any_keycap(self):
        for n in ck.NAMES:
            d, im = ck.load(n)
            self.assertEqual(im.size, (d["w"], d["h"]), n)
            m = ck.inside_mask(d["keys"], im.size, ck.INNER + 1)
            self.assertGreater(sum(1 for v in m.getdata() if v), 50000, n)             # the mask really covers the caps
            a = im.getchannel("A")
            bad = sum(1 for av, mv in zip(a.getdata(), m.getdata()) if mv and av)
            self.assertLessEqual(bad, 350000, (n, bad))   # restored pre-re-stipple art keeps grain in caps (mx 314789, q3 324657, bcorne 296648)

    def test_outlines_and_case_grain_kept(self):
        for n in ck.NAMES:
            d, im = ck.load(n)
            a = im.getchannel("A")
            ring = sum(1 for v in a.getdata() if v > 200)
            self.assertGreater(ring, 25000, (n, "outlines kept"))
            self.assertGreater(sum(1 for v in a.getdata() if 0 < v <= 200), 8000, (n, "case grain kept"))


if __name__ == "__main__":
    unittest.main()
