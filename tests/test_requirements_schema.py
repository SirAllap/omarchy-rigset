"""The requirements file format (docs/requirements.md): the validator, every shipped file, every kit template, and the new-device CI check 9."""
import copy
import glob
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "helpers"))
sys.path.insert(0, os.path.join(ROOT, "tests", "ci"))
import requirements_schema as sc  # noqa: E402
import check_new_device as c  # noqa: E402
from test_new_device_check import Fake  # noqa: E402

T = {"en": "Thing", "es": "Cosa"}
GOOD = {"device": "acme", "name": "Acme", "requirements": [
    {"id": "pkg-x", "what": T, "check": ["@which", "x"], "apply": {"kind": "pkg", "pkgs": ["x"]}, "undo": "log", "level": "required"},
    {"id": "dl", "what": T, "check": [["@file", "~/a"], ["@which", "x"]], "level": "optional", "degrades": T, "undo": "log",
     "apply": {"kind": "user", "download": {"url": "https://example.invalid/a.zip", "sha256": "a" * 64, "member": "a/b.so", "dest": "~/.local/lib/b.so"}}},
    {"id": "aur", "what": T, "check": ["@which", "y"], "apply": {"kind": "manual", "command": "yay -S y"}, "undo": "none", "level": "required"},
    {"id": "udev-acme", "what": T, "check": ["@hidraw-writable", "1234:5678"], "undo": "log", "level": "required", "shared_key": "udev:acme",
     "apply": {"kind": "file", "files": [{"dest": "/etc/udev/rules.d/61-sirallap-rigset-acme.rules", "source": "udev/61-sirallap-rigset-acme.rules"}]}}]}


def bad(**kw):
    d = copy.deepcopy(GOOD)
    for k, v in kw.items():
        if k.startswith("r0_"):
            d["requirements"][0][k[3:]] = v
        else:
            d[k] = v
    return d


class Validator(unittest.TestCase):
    def test_good_and_empty_are_valid(self):
        self.assertEqual(sc.validate(GOOD, "acme"), [])
        self.assertEqual(sc.validate({"device": "none", "name": "None", "requirements": []}, "none"), [])

    def test_missing_list_is_invalid_empty_must_be_explicit(self):
        self.assertTrue(sc.validate({"device": "a", "name": "A"}))

    def test_what_needs_en_and_es(self):
        self.assertTrue(sc.validate(bad(r0_what={"en": "only"})))
        self.assertTrue(sc.validate(bad(r0_what="plain string")))

    def test_level_and_degrades(self):
        self.assertTrue(sc.validate(bad(r0_level="maybe")))
        d = copy.deepcopy(GOOD)
        del d["requirements"][1]["degrades"]
        self.assertTrue(any("degrades" in e for e in sc.validate(d)))

    def test_undo_must_match_the_kind(self):
        self.assertTrue(sc.validate(bad(r0_undo="none")))
        d = copy.deepcopy(GOOD)
        d["requirements"][2]["undo"] = "log"
        self.assertTrue(sc.validate(d))

    def test_check_apply_and_paths_are_checked(self):
        self.assertTrue(sc.validate(bad(r0_check=[])))
        self.assertTrue(sc.validate(bad(r0_apply={"kind": "shell", "cmd": "rm -rf /"})))
        for dest in ("/etc/passwd", "/etc/udev/rules.d/99-x.rules"):
            d = copy.deepcopy(GOOD)
            d["requirements"][3]["apply"]["files"][0]["dest"] = dest
            self.assertTrue(sc.validate(d), dest)
        d = copy.deepcopy(GOOD)
        d["requirements"][1]["apply"]["download"]["url"] = "http://example.invalid/a.zip"
        self.assertTrue(sc.validate(d))
        d["requirements"][1]["apply"]["download"].update(url="https://example.invalid/a.zip", sha256="nothex")
        self.assertTrue(sc.validate(d))

    def test_duplicate_id_shared_key_device_name(self):
        d = copy.deepcopy(GOOD)
        d["requirements"][1]["id"] = "pkg-x"
        self.assertTrue(sc.validate(d))
        self.assertTrue(sc.validate(bad(r0_shared_key="lsp")))
        self.assertTrue(sc.validate(GOOD, "other"))
        self.assertTrue(sc.validate(bad(name="")))


class Shipped(unittest.TestCase):
    def test_every_helpers_file_is_valid(self):
        files = glob.glob(os.path.join(ROOT, "helpers/*.requirements.json"))
        self.assertGreater(len(files), 8)
        for p in files:
            with open(p) as fh:
                self.assertEqual(sc.validate(json.load(fh), os.path.basename(p)[:-len(".requirements.json")]), [], p)

    def test_every_kit_ships_a_valid_template(self):
        kits = [d for d in os.listdir(os.path.join(ROOT, "templates")) if d != "_lib"]
        self.assertEqual(len(kits), 9)
        for k in kits:
            p = os.path.join(ROOT, "templates", k, "requirements.template.json")
            self.assertTrue(os.path.exists(p), k)
            with open(p) as fh:
                self.assertEqual(sc.validate(json.load(fh)), [], k)
            with open(os.path.join(ROOT, "templates", k, "TODO.md")) as fh:
                self.assertIn("requirements.template.json", fh.read(), k)

    def test_the_templates_keep_a_todo_so_ci_refuses_an_unfilled_copy(self):
        with open(os.path.join(ROOT, "templates/mouse-gaming/requirements.template.json")) as fh:
            self.assertTrue(c._todo_strings(json.load(fh)))

    def test_docs_name_the_requirements(self):
        for p in ("docs/wiring.md", "docs/requirements.md", "docs/ci.md"):
            with open(os.path.join(ROOT, p)) as fh:
                self.assertIn("requirements", fh.read(), p)


class Check9(unittest.TestCase):
    def ch(self, doc=None, extra=None, text=None):
        st = {"qml/AcmePage.qml": "A", "helpers/acme-ctl": "A"}
        head = {}
        if doc is not None:
            st["helpers/acme.requirements.json"] = "A"
            head["helpers/acme.requirements.json"] = text if text is not None else json.dumps(doc)
        for k, v in (extra or {}).items():
            st[k] = "A"
            head[k] = v
        return Fake(st, head=head)

    def good(self):
        return {"device": "acme", "name": "Acme", "requirements": []}

    def test_pass_empty_list(self):
        ok, why = c.c_requirements(self.ch(self.good()))
        self.assertTrue(ok, why)

    def test_fail_no_file(self):
        ok, why = c.c_requirements(self.ch(None))
        self.assertFalse(ok)
        self.assertIn("requirements.json", why)

    def test_fail_not_json_and_schema_and_todo(self):
        self.assertFalse(c.c_requirements(self.ch(text="{nope"))[0])
        self.assertFalse(c.c_requirements(self.ch({"device": "acme", "name": "Acme"}))[0])
        self.assertFalse(c.c_requirements(self.ch({"device": "other", "name": "Acme", "requirements": []}))[0], "device must match the file name")
        d = self.good()
        d["name"] = "TODO device name"
        ok, why = c.c_requirements(self.ch(d))
        self.assertFalse(ok)
        self.assertIn("TODO", why)

    def test_fragment_must_be_in_the_pr(self):
        d = copy.deepcopy(GOOD)
        d["device"] = "acme"
        d["requirements"] = [d["requirements"][3]]
        self.assertFalse(c.c_requirements(self.ch(d))[0])
        ok, why = c.c_requirements(self.ch(d, extra={"helpers/udev/61-sirallap-rigset-acme.rules": "# rule\n"}))
        self.assertTrue(ok, why)

    def test_scope_allows_the_requirements_file_and_fragment(self):
        ok, why = c.c_scope(self.ch(self.good(), extra={"helpers/udev/61-sirallap-rigset-acme.rules": "x"}))
        self.assertTrue(ok, why)

    def test_the_gate_has_ten_checks(self):
        self.assertEqual((len(c.CHECKS), len(c.FIXES)), (9, 9))


if __name__ == "__main__":
    unittest.main()
