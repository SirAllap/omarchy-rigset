"""SetupNote: every string it can show exists in en and es (manifest `what` texts too), it never raises a toast, and its command is the runner's."""
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def cat(lang):
    with open(os.path.join(ROOT, "i18n", lang + ".json")) as fh:
        return json.load(fh)


def src(p):
    with open(os.path.join(ROOT, p)) as fh:
        return fh.read()


class Strings(unittest.TestCase):
    def test_every_ui_string_is_in_both_catalogues_and_translated(self):
        en, es = cat("en"), cat("es")
        ks = set(re.findall(r'Th\.t\("([^"]+)"\)', src("qml/SetupNote.qml")))
        self.assertGreater(len(ks), 15)
        for k in ks:
            self.assertIn(k, en, k)
            self.assertIn(k, es, k)
        for k in ks - {"and", "Done"}:
            self.assertNotEqual(es[k], k, "not translated: " + k)

    def test_every_requirement_says_what_in_en_and_es(self):
        n = 0
        for p in glob.glob(os.path.join(ROOT, "helpers/*.requirements.json")):
            with open(p) as fh:
                for r in json.load(fh)["requirements"]:
                    n += 1
                    for f in ("what", "degrades"):
                        if f in r:
                            self.assertTrue(r[f]["en"] and r[f]["es"] and r[f]["en"] != r[f]["es"], (p, r["id"], f))
        self.assertGreater(n, 10)

    def test_one_button_no_toast_no_pkexec_in_the_ui(self):
        t = src("qml/SetupNote.qml")
        self.assertEqual(len(re.findall(r"^\s*Btn \{", t, re.M)), 1, "never several buttons per device")
        self.assertNotRegex(t, r"Toast|ToastBadge")
        self.assertEqual(set(re.findall(r'"(pkexec|sudo)"', t)), set(), "root goes through the runner, which owns pkexec")
        self.assertIn('"apply", info.device]', t)
        self.assertNotIn("info.steps[", t)

    def test_card_texts(self):
        t = src("qml/SetupNote.qml")
        self.assertIn('Th.t("Needs setup: %1")', t)
        self.assertIn('Th.t("It will %1.")', t)       # what the click will do, shown before the click
        self.assertIn('Th.t("Retry")', t)             # failure: Retry on the same button
        self.assertIn('Th.t("Setting up…")', t)       # progress on the control
        self.assertIn("Log out and log in again", t)

    def test_panel_scan_keeps_stderr_of_the_helpers(self):
        t = src("qml/Devices.qml")
        self.assertNotIn("registry live 2>/dev/null", t)
        self.assertIn("stderr: StdioCollector", t)


if __name__ == "__main__":
    unittest.main()
