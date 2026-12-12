"""The docs must say that "Set up" installs packages, and list every package it can install."""
import glob
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def pkgs():
    out = set()
    for f in glob.glob(os.path.join(ROOT, "helpers", "*.requirements.json")):
        with open(f, encoding="utf-8") as fh:
            reqs = json.load(fh).get("requirements", [])
        for r in reqs:
            if r["apply"]["kind"] == "pkg":
                out.update(r["apply"]["pkgs"])
    return out


class SetupPackagesDocs(unittest.TestCase):
    def test_readme_and_security_mention_package_install(self):
        self.assertTrue(pkgs())
        for name in ("README.md", "SECURITY.md"):
            self.assertIn("pacman", read(name), name)

    def test_every_package_is_listed_in_dependencies(self):
        text = read("docs", "dependencies.md")
        for p in sorted(pkgs()):
            self.assertIn("`%s`" % p, text, p)


if __name__ == "__main__":
    unittest.main()
