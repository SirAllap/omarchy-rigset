"""The PRO X HID++ transport (gpro-control, MIT) ships inside the plugin: no manual install into /usr/lib.
Nothing here opens a hidraw node: it only imports the module and reads files."""
import json
import os
import unittest

from helpers_load import load

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
VENDOR = os.path.join(ROOT, "helpers", "gpro_control")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class Vendored(unittest.TestCase):
    def test_module_and_licence_are_in_the_plugin(self):
        for n in ("__init__.py", "hidpp.py", "LICENSE"):
            self.assertTrue(os.path.exists(os.path.join(VENDOR, n)), n)
        lic = read("helpers", "gpro_control", "LICENSE")
        self.assertIn("MIT License", lic)
        self.assertIn("Copyright (c)", lic)
        self.assertIn("Permission is hereby granted", lic)

    def test_notice_and_readme_say_so(self):
        notice = read("NOTICE")
        self.assertIn("helpers/gpro_control", notice)
        self.assertIn("MIT", notice)
        self.assertIn("github.com/swylem/gpro-control", notice)
        self.assertNotIn("Installed separately", notice)
        self.assertNotIn("No third-party code is copied", notice)
        readme = read("README.md")
        self.assertIn("helpers/gpro_control", readme)
        self.assertNotIn("installed into `/usr/lib/gpro-control`", readme)

    def test_rigset_ctl_uses_the_bundled_copy_not_usr_lib(self):
        src = read("helpers", "rigset-ctl")
        self.assertNotIn('"/usr/lib/gpro-control"', src)
        rg = load("rigset-ctl")
        self.assertIsNotNone(rg.hidpp, "bundled gpro_control did not import")
        self.assertTrue(os.path.realpath(rg.hidpp.__file__).startswith(os.path.realpath(VENDOR)), rg.hidpp.__file__)

    def test_setup_has_no_manual_driver_step(self):
        d = json.loads(read("helpers", "prox.requirements.json"))
        ids = [r["id"] for r in d["requirements"]]
        self.assertNotIn("pkg-gpro-control", ids)
        self.assertEqual(ids, ["udev-prox"])
        self.assertFalse([r for r in d["requirements"] if r["apply"]["kind"] == "manual"])


if __name__ == "__main__":
    unittest.main()
