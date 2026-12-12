"""One equaliser in Rigset: System audio > Sound. No output device page (headphones, speakers, ATH, XM4...) holds an EqBox
or a KitEq. The Yeti voice tab is the mic voice EQ and stays. The ATH page points at System audio > Sound instead (signal openSound).
Run: python3 -I tests/test_one_eq.py"""
import glob, os, re, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
QML = os.path.join(HERE, "..", "qml")
ALLOWED = {"SystemAudioPage.qml", "KitEq.qml", "EqBox.qml", "YetiVoiceTab.qml"}   # the one EQ, its parts, the mic voice EQ
EQ = re.compile(r"\b(EqBox|KitEq|EqCurve)\s*\{")


def read(f):
    with open(os.path.join(QML, f), encoding="utf-8") as fh:
        return fh.read()


class OneEq(unittest.TestCase):
    def test_no_output_device_page_holds_an_eq(self):
        for p in sorted(glob.glob(os.path.join(QML, "*.qml"))):
            f = os.path.basename(p)
            if f in ALLOWED:
                continue
            self.assertIsNone(EQ.search(read(f)), "%s holds a second equaliser; the only one is System audio > Sound" % f)

    def test_the_one_eq_is_still_in_system_audio(self):
        self.assertRegex(read("SystemAudioPage.qml"), r"\bEqBox\s*\{")

    def test_ath_page_points_to_system_audio_sound(self):
        a = read("Atm50Page.qml")
        self.assertIn("signal openSound()", a)
        self.assertIn("pg.openSound()", a)
        self.assertRegex(read("RigsetPanel.qml"), r'onOpenSound:.*"sysaudio".*item\.setTab\(1\)')


if __name__ == "__main__":
    unittest.main()
