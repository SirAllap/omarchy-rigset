"""Keys tab of BCORNE, Q3 and MX Keys Mini draws the stipple art with KeyOverlay on it (no grey boxes); BCORNE keeps its knob keys clickable.
Static checks on the page sources and the key geometry; nothing is read from or written to a device."""
import importlib.machinery
import importlib.util
import json
import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def src(name):
    return open(os.path.join(ROOT, "qml", name)).read()


class KeysTabArt(unittest.TestCase):
    def test_bcorne_draws_the_art_and_overlays_every_matrix_key(self):
        s = src("Dh747BcornePage.qml")
        self.assertNotIn("keysPhoto: false", s)                      # the big art (frosted body, mode colour) is drawn
        self.assertRegex(s, r'KeyOverlay\s*\{[^}]*art: "bcorne"')
        self.assertIn("pg.idxOf[id]", s)
        self.assertRegex(s, r"onPicked: function\(id\)[^\n]*pg\.sel = i")   # click selects, same index as before
        self.assertEqual(len(re.findall(r"KitKeymap\s*\{", s)), 1)    # only the knob directions keep a small key map

    def test_every_layout_key_is_in_the_art_or_is_a_knob_direction(self):
        loader = importlib.machinery.SourceFileLoader("bc", os.path.join(ROOT, "helpers", "dh747-bcorne-ctl"))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("bc", loader)); loader.exec_module(mod)
        art = {k["id"] for k in json.load(open(os.path.join(ROOT, "assets", "art", "bcorne.keys.json")))["keys"]}
        keys = mod.parse_layout(mod.FAKE_DEF)
        matrix = {"%d,%d" % (k["row"], k["col"]) for k in keys if k["enc"] < 0}
        self.assertEqual(matrix, art)                                 # all matrix keys (incl. the two knob presses) have art geometry
        self.assertEqual(sorted({k["enc"] for k in keys if k["enc"] >= 0}), [0, 1])
        self.assertEqual(len([k for k in keys if k["enc"] >= 0]), 4)  # 2 knobs x 2 directions, no art: small round keys

    def test_q3_every_tab_uses_the_art_with_layer_legends(self):
        s = src("Q3Page.qml")
        self.assertNotIn("Q3LayerLegend {", s)                        # no old bubble grid on Fn layers
        self.assertIn("box: pg.tab === 0 ? fr.keysRect : fr.photoRect", s)
        self.assertIn("pg.keymap[pg.lyr]", s)                         # legend of THIS layer
        self.assertIn("marked: pg.tab === 1 && pg.keymap && pg.lyr > 0 ? QK.diffIds(pg.keymap, pg.lyr, 0)", s)   # differs-from-L0 dot: Layers tab only
        self.assertIn("dot = different from L0", s)
        self.assertIn("faint: pg.transIds", s)                        # transparent keys faint

    def test_bcorne_layers_mark_diff_from_l0_and_fade_transparent(self):
        s = src("Dh747BcornePage.qml")
        self.assertIn("faint: pg.lyr > 0", s)
        self.assertNotIn("marked:", s)                                # no Layers tab: no differs-from-L0 mark on the Keys tab

    def test_overlay_marks_with_a_dot_never_a_fill_and_selection_uses_page_colour(self):
        o = src("KeyOverlay.qml")
        self.assertNotIn("ov.marked.indexOf(modelData.id) >= 0 ? Qt.alpha", o)   # no olive fill
        self.assertRegex(o, r"visible: ov\.marked\.indexOf\(modelData\.id\) >= 0; x: 3; y: 3; width: 6")
        self.assertIn("color: k.sel ? ov.selColor", o)
        for page in ("Q3Page.qml", "Dh747BcornePage.qml", "MxKeysPage.qml"):
            self.assertIn("selColor: pg.tone", src(page))

    def test_q3_and_mx_use_art_overlay(self):
        for page, art in (("Q3Page.qml", "q3"), ("MxKeysPage.qml", "mxkeys")):
            s = src(page)
            self.assertRegex(s, r'KeyOverlay\s*\{\s*art: "%s"\s*box: (pg\.tab === 0 \? )?fr\.keysRect' % art)
            self.assertNotIn("keysPhoto: false", s)
        self.assertIn('art/q3-art.png', src("DevArt.qml"))
        self.assertIn('art/mxkeys-art.png', src("DevArt.qml"))
        self.assertIn('art/bcorne-art.png', src("DevArt.qml"))


if __name__ == "__main__":
    unittest.main()
