"""Rigset Settings page + the New device card, rendered offscreen with fake helpers (tests/render_settings.py), plus the prefs helper.
 - the gear sits in the rail at the far right and picks "settings"; the page has Ignored devices (Show again per row), New devices, Language (no autostart: Rigset is an omarchy-shell plugin, it starts with the shell);
 - Ignored devices is not on the card any more (Settings only);
 - the New device card shows one "Request support" button;
 - every new string is in es.json; no text is elided; no toast.
Run: python3 -I tests/test_settings.py    (render cases skipped without quickshell)"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from helpers_load import HELPERS  # noqa: E402

sys.path.insert(0, HELPERS)
os.environ["XDG_STATE_HOME"] = tempfile.mkdtemp()
import prefs  # noqa: E402


def src(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class Prefs(unittest.TestCase):
    def setUp(self):
        prefs.PREFS_FILE = os.path.join(tempfile.mkdtemp(), "prefs.json")

    def test_defaults(self):
        self.assertEqual(prefs.read(), {"newdev": True, "language": ""})

    def test_set_and_read_back(self):
        self.assertEqual(prefs.set_pref("newdev", "off"), (True, ""))
        self.assertEqual(prefs.set_pref("language", "es"), (True, ""))
        self.assertEqual(prefs.read(), {"newdev": False, "language": "es"})
        self.assertEqual(prefs.set_pref("language", "auto"), (True, ""))
        self.assertEqual(prefs.read()["language"], "")

    def test_bad_values_refused(self):
        self.assertFalse(prefs.set_pref("language", "fr")[0])
        self.assertFalse(prefs.set_pref("newdev", "maybe")[0])
        self.assertFalse(prefs.set_pref("nope", "on")[0])
        self.assertFalse(prefs.set_pref("autostart", "on")[0])


class Source(unittest.TestCase):
    def test_gear_far_right_next_to_volume(self):
        r = src("qml", "DevRail.qml")
        self.assertIn('rail.pick("settings")', r)
        self.assertRegex(r, r'name: "gear"')
        self.assertRegex(r, r"id: gear\s+readonly[^\n]+\n\s+anchors\.right: parent\.right; anchors\.rightMargin: 22;")
        self.assertIn("anchors.rightMargin: 22 + 44", r)   # the volume icon moved one slot left

    def test_page_sections_and_kit(self):
        s = src("qml", "SettingsPage.qml")
        for k in ("Ignored devices", "New devices", "Language", "Show again"):
            self.assertIn('Th.t("%s")' % k, s)
        for k in ("KitToggleRow", "KitSegRow", "ApplyState"):
            self.assertIn(k, s)
        self.assertNotRegex(s, r"ElideRight|Toast")
        self.assertNotRegex(s, r"(?i)autostart|Start with the session")

    def test_card_opens_the_ignored_section(self):
        self.assertNotIn("Ignored devices", src("qml", "NewDevCard.qml"))   # Ignored devices left the card: it lives in Settings
        self.assertRegex(src("qml", "RigsetPanel.qml"), r'onOpenIgnored: \{ root\.dev = "settings"; setpage\.item\.showSection\("ignored"\) \}')

    def test_new_strings_in_es(self):
        es = json.loads(src("i18n", "es.json"))
        for k in ("Copied", "Settings", "Ignored devices", "Show again", "New devices", "Show new-device cards", "Language", "System", "No ignored devices."):
            self.assertTrue(es.get(k), k)

    def test_t_override_follows_the_language_setting(self):
        t = src("qml", "Th.qml")
        self.assertIn('property string lang: ""', t)
        self.assertIn('if (lang !== "")', t)

    def test_every_qml_string_has_a_spanish_entry(self):
        """Lists every Th.t()/Th.tn() literal in qml/ that i18n/es.json lacks."""
        import glob
        es = json.loads(src("i18n", "es.json"))
        miss = set()
        for f in glob.glob(os.path.join(ROOT, "qml", "*.qml")):
            for k in re.findall(r'Th\.tn?\("((?:[^"\\]|\\.)*)"', open(f, encoding="utf-8").read()):
                k = k.replace('\\"', '"')
                k = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), k)
                if k not in es:
                    miss.add(k)
        self.assertEqual(sorted(miss), [], "missing from i18n/es.json")

    def test_t_depends_on_the_language_revision(self):
        t = src("qml", "Th.qml")
        self.assertIn("property int langRev", t)
        self.assertRegex(t, r"function t\(key\) \{\n\s+const rev = langRev")


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir("/usr/share/omarchy/shell"), "needs quickshell and /usr/share/omarchy/shell")
class Rendered(unittest.TestCase):
    def test_card_shows_the_request_button(self):
        import render_settings
        out = os.path.join(tempfile.mkdtemp(dir="/dev/shm"), "c.png")
        got = " ".join(render_settings.run("card", out))
        self.assertRegex(got, r"request visible=true text=Request_support old=false")

    def test_settings_page_renders_with_gear(self):
        import render_settings
        out = os.path.join(tempfile.mkdtemp(dir="/dev/shm"), "s.png")
        got = " ".join(render_settings.run("settings", out))
        self.assertIn("gear=true", got)
        self.assertIn("saved=true", got)
        self.assertNotRegex(got, r"Error|load ")

    def test_every_control_end_to_end_with_the_fake(self):
        """Show again, Show new-device cards (off, on), Language (es, en, auto): each through the real control, the fake refuses what helpers/prefs.py refuses."""
        import render_settings
        got = "\n".join(render_settings.run("e2e", "/dev/shm/unused.png"))
        self.assertNotRegex(got, r"Error|load ")
        self.assertIn("sessionText=false", got)
        for tag, want in (("start", "ignored=3 newdev=true lang=[]"), ("showAgain", "ignored=2 newdev=true"), ("newdevOff", "ignored=2 newdev=false"),
                          ("newdevOn", "newdev=true lang=[] "), ("langEs", "lang=[es] Th.lang=[es] title=Ajustes"), ("langEn", "lang=[en] Th.lang=[en] title=Settings"),
                          ("langAuto", "lang=[] Th.lang=[]"), ("reread", "ignored=2 newdev=true lang=[]")):
            self.assertRegex(got, r"RESULT %s [^\n]*%s" % (tag, re.escape(want)), tag)
        self.assertNotIn("auto=present", got)

    def test_toggle_writes_on_off_not_0_1(self):
        self.assertIn('name === "newdev" ? (value ? "on" : "off")', src("qml", "SettingsPage.qml"))

    def test_same_page_english_then_spanish_live(self):
        import render_settings
        out = "/dev/shm/lang-test-%d" % os.getpid()
        got = "\n".join(render_settings.run("lang", out))
        for f in (out + ".en.png", out + ".es.png"):
            self.assertTrue(os.path.exists(f)); os.remove(f)
        self.assertRegex(got, r'RESULT en texts=[^\n]*"Settings"[^\n]*"Show again"[^\n]*"Language"')
        self.assertRegex(got, r'RESULT es texts=[^\n]*"Ajustes"[^\n]*"Mostrar otra vez"[^\n]*"Idioma"[^\n]*"Sistema"')


if __name__ == "__main__":
    unittest.main()
