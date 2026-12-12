"""All page, Edit layout: text keeps clear of the handle, rows stay whole above the Hidden bar, the size menu is a popover."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def read(n):
    with open(os.path.join(ROOT, "qml", n)) as f:
        return f.read()


class AllEdit(unittest.TestCase):
    def test_title_column_gives_up_the_handle_width(self):
        t, b = read("BentoTile.qml"), read("BentoBig.qml")
        self.assertRegex(t, r"width: t\.tw - \(t\.editing && t\.m\.ty < 42 \? Math\.max\(0, t\.m\.tx \+ t\.tw - \(t\.w - 38 - 8\)\)")
        self.assertIn("handleCut", b)                                     # the smart tiles ("In your hand · MX Master") too
        self.assertIn("editing: t.editing", t)
        self.assertRegex(b, r"b\.editing \? 46 : 24")                     # the mode chip steps left of the handle
        self.assertNotRegex(t + b, r"elide: Text\.ElideRight\s*\n\s*font\.weight: Font\.DemiBold")   # no elided title

    def test_rows_shrink_above_the_hidden_bar(self):
        a = read("AllHome.qml")
        self.assertIn("trayRoom: editing ? 72 : 0", a)
        self.assertRegex(a, r"readonly property real ch: Math\.max\(124, \(height - gridY - trayRoom")
        self.assertIn("height: home.height - home.gridY - home.trayRoom", a)

    def test_size_menu_is_a_popover_below_the_handle(self):
        a = read("AllHome.qml")
        m = a[a.index("id: menu"):]
        m = m[:m.index("id: mrow")]
        self.assertIn("r.y + dy", m)
        self.assertIn("tile.valueBottom", m)                 # never over the tile's own value
        self.assertIn("flick.contentY", m)                   # kept inside the view
        self.assertEqual(len(re.findall(r"z: -1; anchors\.fill: parent", m)), 2)   # shadow
        self.assertIn("valueBottom", read("BentoTile.qml"))
        self.assertIn("valueBottom", read("BentoBig.qml"))

    @unittest.skipUnless(shutil.which("quickshell"), "quickshell not installed")
    def test_render_fits(self):
        out = os.path.join(tempfile.mkdtemp(prefix="all-edit-"), "all-edit.png")
        self.addCleanup(shutil.rmtree, os.path.dirname(out), True)
        r = subprocess.run(["python3", os.path.join(ROOT, "tests", "render_all_edit.py"), out, "--menu", "mon"], capture_output=True, text=True, timeout=120)
        m = re.search(r"ch=([\d.]+) rows=(\d+) flickH=(\d+)", r.stdout + r.stderr)
        self.assertTrue(m, r.stdout + r.stderr)
        ch, rows, fh = float(m[1]), int(m[2]), int(m[3])
        self.assertLessEqual(8 + rows * (ch + 12) - 12 + 8, fh + 0.5)     # 3 rows end above the bar: no scroll


if __name__ == "__main__":
    unittest.main()
