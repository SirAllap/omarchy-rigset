"""Q3 key layout: original data, every key unique and inside the 6x16 matrix, no copied definition left."""
import json, pathlib, subprocess, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
JS = "const fs=require('fs');const s=fs.readFileSync(process.argv[1],'utf8').replace('.pragma library','');" \
     "const m=new Function(s+';return {KEYS,bounds,KNOB}')();console.log(JSON.stringify({k:m.KEYS,b:m.bounds(),n:m.KNOB}))"


class Q3Layout(unittest.TestCase):
    def test_layout(self):
        out = subprocess.run(["node", "-e", JS, str(ROOT / "js/q3keys.js")], capture_output=True, text=True, check=True).stdout
        d = json.loads(out)
        keys = d["k"]
        ids = {(k["r"], k["c"]) for k in keys}
        self.assertEqual(len(keys), 89)
        self.assertEqual(len(ids), 89)
        self.assertTrue(all(0 <= r < 6 and 0 <= c < 16 for r, c in ids))
        self.assertIn((d["n"]["r"], d["n"]["c"]), ids)
        self.assertEqual(d["b"], {"w": 18.25, "h": 6.25})
        self.assertEqual(sum(1 for k in keys if k["w2"]), 1)  # one ISO enter

    def test_no_copied_data(self):
        t = (ROOT / "js/q3keys.js").read_text()
        for bad in ("the-via", "GPL-3.0", "KLE"):
            self.assertNotIn(bad, t.split("// ---- keycode names")[0].replace("\"keymap\"", ""))
