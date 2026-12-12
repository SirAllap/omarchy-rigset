"""System audio Output: every known sink maps to its photo (or none on purpose). photoFor is read out of the QML and run in node."""
import json
import os
import re
import shutil
import subprocess
import unittest

QML = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "qml", "SystemAudioPage.qml")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class SinkPhoto(unittest.TestCase):
    def photos(self, labels):
        src = open(QML).read()
        m = re.search(r"function photoFor\(label\) \{.*\}\n", src)
        self.assertTrue(m, "photoFor not found")
        js = m.group(0).replace("\n", "") + "console.log(JSON.stringify(%s.map(photoFor)))" % json.dumps(labels)
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_known_sinks(self):
        got = self.photos(["WH-1000XM4", "ATH-M50xBT2", "Audio-Technica ATH-M50xBT2", "Yeti Nano", "Yeti X",
                           "Family 17h/19h HD Audio Controller Line Out", "Generic Analog", "Studio monitor", "", None])
        self.assertEqual(got[0], "art/xm4-art.png")
        self.assertEqual(got[1], "art/ath-art.png")
        self.assertEqual(got[2], "art/ath-art.png")
        self.assertEqual(got[3:5], ["art/yeti-art.png"] * 2)
        self.assertEqual(got[5:], [""] * 5)

    def test_asset_exists(self):
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(QML), "..", "assets", "art", "ath-art.png")))


if __name__ == "__main__":
    unittest.main()
