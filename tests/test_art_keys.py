"""assets/art/<name>.keys.json: one record per cap, ids equal the keys each page knows (no device is read or written)."""
import importlib.machinery
import importlib.util
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def keys(name):
    d = json.load(open(os.path.join(ROOT, "assets", "art", name + ".keys.json")))
    return d, [k["id"] for k in d["keys"]]


def js_ids(path, pattern):
    return re.findall(pattern, open(os.path.join(ROOT, "js", path)).read(), re.M)


class ArtKeys(unittest.TestCase):
    def test_q3_ids_are_the_vial_matrix_keys(self):
        d, ids = keys("q3")
        self.assertEqual((d["w"], d["h"]), (1600, 606))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sorted(ids), sorted(js_ids("q3rects.js", r'^  "(\d+,\d+)"')))

    def test_mxkeys_ids_are_the_page_keys(self):
        d, ids = keys("mxkeys")
        self.assertEqual((d["w"], d["h"]), (1360, 602))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sorted(ids), sorted(js_ids("mxrects.js", r'^  "([^"]+)":')))

    def test_bcorne_ids_are_the_board_matrix_and_the_left_half_is_the_mirror(self):
        d, ids = keys("bcorne")
        self.assertEqual(len(ids), len(set(ids)))
        loader = importlib.machinery.SourceFileLoader("bc", os.path.join(ROOT, "helpers", "dh747-bcorne-ctl"))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("bc", loader)); loader.exec_module(mod)
        want = ["%d,%d" % (k["row"], k["col"]) for k in mod.parse_layout(mod.FAKE_DEF) if k["row"] >= 0]
        self.assertEqual(sorted(ids), sorted(want))
        by = {k["id"]: k for k in d["keys"]}
        for r in range(0, 4):
            for c in range(0, 7):
                a, b = by.get("%d,%d" % (r, c)), by.get("%d,%d" % (r + 5, 6 - c))
                if a and b and not a.get("round"):
                    self.assertAlmostEqual(a["cy"], b["cy"], delta=0.01)
                    self.assertAlmostEqual(a["a"], -b["a"], delta=0.01)
                    self.assertAlmostEqual((a["cx"] + b["cx"]) / 2, 744, delta=0.01)   # the two halves mirror around the 80 px gap

    def test_every_cap_has_a_face_inside_it(self):
        for n in ("q3", "mxkeys", "bcorne"):
            d, _ = keys(n)
            for k in d["keys"]:
                self.assertLessEqual(k["fw"], k["w"] + 0.01, (n, k["id"]))
                self.assertLessEqual(k["fh"], k["h"] + 0.01, (n, k["id"]))
                self.assertTrue(0 <= k["cx"] <= d["w"] and 0 <= k["cy"] <= d["h"], (n, k["id"]))


if __name__ == "__main__":
    unittest.main()
