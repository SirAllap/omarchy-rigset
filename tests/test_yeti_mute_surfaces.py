"""Yeti Nano mute: every surface says the same thing (muted = red "Muted", live = "Mic on"), no bubble, strings in i18n.
Run: python3 -I tests/test_yeti_mute_surfaces.py"""
import json, os, unittest

R = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def read(*p):
    return open(os.path.join(R, *p)).read()


def muted_text(muted, knob=False):
    """What the page switch and its label show for a Yeti state (mirrors YetiGainTab.qml)."""
    on = not (muted or knob)
    label = "Knob" if knob else ("Muted" if muted else "Live")
    return on, label


class YetiMuteSurfaces(unittest.TestCase):
    def test_page_switch_on_is_live(self):
        self.assertEqual(muted_text(False), (True, "Live"))
        self.assertEqual(muted_text(True), (False, "Muted"))
        self.assertEqual(muted_text(False, knob=True), (False, "Knob"))
        g = read("qml", "YetiGainTab.qml")
        self.assertIn("on: !(ytab.pg.micMuted || ytab.pg.knobMuted)", g)

    def test_page_key_and_switch_use_one_function(self):
        p = read("qml", "YetiPage.qml")
        self.assertIn('toggleMute()', p.split("function key(k)")[1].split("}")[0])
        self.assertIn('write("mute", ["mute", micMuted ? "off" : "on"]', p)  # muted -> off (live), live -> on (muted)
        self.assertIn("ytab.pg.toggleMute()", read("qml", "YetiGainTab.qml"))

    def test_no_bubble_on_mute(self):
        p = read("qml", "YetiPage.qml")
        line = [l for l in p.splitlines() if "function toggleMute" in l or 'run(["mute"' in l]
        self.assertTrue(all("toast" not in l for l in line))
        g = read("qml", "YetiGainTab.qml")
        self.assertNotIn("pg.toast(Th.t(\"Muted with the knob", g)
        self.assertIn('applier.state("mute")', g)

    def test_all_tile_and_bar_agree(self):
        a = read("qml", "AllHome.qml")
        self.assertIn("home.st.micMuted", a)
        self.assertIn('r.big = Th.t("Muted")', a)
        self.assertIn("store.micMuted = m", read("qml", "MicMute.qml"))
        self.assertIn("property bool micMuted", read("qml", "Store.qml"))
        t = read("qml", "TipCard.qml")
        self.assertIn("yeti && tip.micMuted", t)
        self.assertIn('muted ? Th.t("Mic state: muted") : Th.t("Mic state: on")', t)

    def test_strings_in_i18n(self):
        es = json.load(open(os.path.join(R, "i18n", "es.json")))
        for k in ("Mic on", "Muted", "Live", "Knob", "Mic muted", "Mic state: muted", "Mic state: on",
                  "Muted with the knob: press the knob to switch it on"):
            self.assertIn(k, es, k)


if __name__ == "__main__":
    unittest.main()
