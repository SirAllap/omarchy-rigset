import json
import shutil
import subprocess
import tempfile
import unittest
import unittest.mock

from helpers_load import load

load("common.py")
from yeti import voice  # noqa: E402

ROOT = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.realpath(__file__)))


class PresetDetect(unittest.TestCase):
    def test_every_preset_matches_itself(self):
        for n in voice.VORDER:
            self.assertEqual(voice.voice_match_preset(voice.voice_preset_params(n)), n)

    def test_hand_edit_is_custom_and_back(self):
        p = voice.voice_preset_params("Gaming")
        p["eq_on"] = False
        self.assertEqual(voice.voice_match_preset(p), "Custom")
        p["eq_on"] = True  # F2: EQ off then on is Gaming again
        self.assertEqual(voice.voice_match_preset(p), "Gaming")

    def test_set_cmd_redetects(self):
        d = tempfile.mkdtemp()
        try:
            o = {"state-dir": d}
            voice.voice_save({"preset": "Gaming", "params": voice.voice_preset_params("Gaming")}, o)
            voice.voice_cmd(o, ["set", "eq_on=off"])
            self.assertEqual(voice.voice_load(o)["preset"], "Custom")
            voice.voice_cmd(o, ["set", "eq_on=on"])
            self.assertEqual(voice.voice_load(o)["preset"], "Gaming")
        finally:
            shutil.rmtree(d)


@unittest.skipUnless(shutil.which("node"), "node missing")
class CardAvailable(unittest.TestCase):
    def avail(self, ids, key, has):
        src = open(ROOT + "/js/devpage.js").read().replace(".pragma library", "")
        js = src + "\nconsole.log(JSON.stringify(profileAvailable(%s, %s, %s)))" % (json.dumps(ids), json.dumps(key), json.dumps(has))
        return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)

    def test_cards_work_without_legacy_nodes(self):  # F5
        ids = {"voz": -1, "juego": -1, "stream": -1, "nat": -1}
        for k in ("voz", "juego", "stream", "natural"):
            self.assertTrue(self.avail(ids, k, True))
            self.assertFalse(self.avail(ids, k, False))


if __name__ == "__main__":
    unittest.main()


class YetiStableIds(unittest.TestCase):
    def test_degraded_ids_cover_every_text(self):
        for t in ("noise reduction (RNNoise plugin missing)", "de-esser (needs lsp-plugins-lv2)", "compressor (needs lsp-plugins-lv2)",
                  "limiter is a hard clamp (soft limiter needs lsp-plugins-lv2)"):
            self.assertIn(t, voice.DEG_IDS)

    def test_profile_parts_keep_old_fields(self):
        from yeti import alsa
        conf = ('libpipewire-module-filter-chain\nplayback.props = { node.name = "yeti_voz" node.description = "Voz" }\n'
                '{ type = ladspa name = r plugin = "x" label = noise_suppressor_mono control = { "VAD Threshold (%)" = 50 "VAD Grace Period (ms)" = 200 } }\n'
                '{ type = builtin name = h label = bq_highpass control = { "Freq" = 80 } }\n')
        with tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False) as f:
            f.write(conf)
        with unittest.mock.patch.object(alsa, "CONF", f.name):
            p = alsa.profiles()[0]
        self.assertEqual(p["tags"][0], "RNNoise 50 %")
        self.assertEqual(p["parts"][0], {"id": "rnnoise", "vad": 50.0, "grace": 200.0})
        self.assertEqual(p["parts"][1]["id"], "bq_highpass")
