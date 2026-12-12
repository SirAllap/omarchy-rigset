"""Unit tests for tests/ci/check_new_device.py: every check has a pass and a fail fixture. In-memory changes, no git, no quickshell."""
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "ci"))
import check_new_device as c  # noqa: E402


def png(w, h, ctype):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))


class Fake(c.Change):
    """A change set built from dicts: status {path: A|M|D}, text {path: added text}, blobs, head files, commit messages."""

    def __init__(self, status, text=None, blobs=None, head=None, msgs="", removed=None):
        self.repo, self.base, self.head = "/nowhere", "b", "h"
        self.status = dict(status)
        text = text or {}
        self.added_lines = {p: text.get(p, "").splitlines() for p in self.status}
        self.removed_lines = {p: (removed or {}).get(p, []) for p in self.status}
        self.blobs, self.files, self.msgs = blobs or {}, head or {}, msgs

    def show(self, path):
        return self.files.get(path, "")

    def show_bytes(self, path):
        return self.blobs[path]

    def messages(self):
        return self.msgs


DEV = {"qml/AcmeMousePage.qml": "A", "helpers/acme-ctl": "A", "tests/test_acme_page.py": "A", "assets/acme.png": "A",
       "qml/qmldir": "M", "i18n/en.json": "M", "i18n/es.json": "M"}


class Detect(unittest.TestCase):
    def test_device_pr(self):
        self.assertTrue(c.is_device_pr(Fake(DEV)))
        self.assertTrue(c.is_device_pr(Fake({"helpers/devices.json": "M"})))

    def test_not_device_pr(self):
        self.assertFalse(c.is_device_pr(Fake({"qml/AcmeMousePage.qml": "A"})))  # page alone, no helper
        self.assertFalse(c.is_device_pr(Fake({"README.md": "M", "qml/Hero.qml": "M"})))


class Scope(unittest.TestCase):
    def test_pass(self):
        ok, _ = c.c_scope(Fake(DEV))
        self.assertTrue(ok)

    def test_fail_other_file(self):
        ok, why = c.c_scope(Fake(dict(DEV, **{"README.md": "M"})))
        self.assertFalse(ok)
        self.assertIn("README.md", why)

    def test_fail_removed_line_in_registration_file(self):
        ok, why = c.c_scope(Fake(DEV, removed={"qml/qmldir": ["Hero 1.0 Hero.qml"]}))
        self.assertFalse(ok)
        self.assertIn("qml/qmldir", why)


class Privacy(unittest.TestCase):
    def check(self, line):
        return c.c_privacy(Fake({"helpers/acme-ctl": "A"}, {"helpers/acme-ctl": line}))[0]

    def test_pass_fake_values(self):
        self.assertTrue(self.check('mac = "AA:BB:CC:00:11:22"\nprint("ok")'))

    def test_fail_mac(self):
        self.assertFalse(self.check('mac = "3C:5A:B4:9A:01:7C"'))

    def test_fail_serial(self):
        self.assertFalse(self.check('serial = "ABC12345XYZ"'))

    def test_fail_home_path(self):
        self.assertFalse(self.check('p = "/home/someone/.cache"'))

    def test_fail_sink_with_address(self):
        self.assertFalse(self.check("sink = bluez_output.F4_73_35_9A_01_7C.1"))


class Qmldir(unittest.TestCase):
    PAGE = {"qml/AcmeMousePage.qml": "A"}

    def test_pass_line_present(self):
        r = c.c_qmldir_and_load(Fake(self.PAGE, head={"qml/qmldir": "AcmeMousePage 1.0 AcmeMousePage.qml\n"}))
        self.assertIsNone(r[0])  # no failure: the load scripts run next

    def test_fail_line_missing(self):
        ok, why = c.c_qmldir_and_load(Fake(self.PAGE, head={"qml/qmldir": "Hero 1.0 Hero.qml\n"}))
        self.assertFalse(ok)
        self.assertIn("AcmeMousePage", why)

    def test_load_scripts_pass(self):
        ch = Fake(self.PAGE, head={"qml/qmldir": "AcmeMousePage 1.0 AcmeMousePage.qml\n"})
        with mock.patch.object(c, "need_tool", return_value=True), mock.patch("os.path.isdir", return_value=True), \
                mock.patch.object(c, "run", return_value=(0, "ok")):
            self.assertTrue(c.c_load(ch, "/x")[0])

    def test_load_scripts_fail(self):
        ch = Fake(self.PAGE, head={"qml/qmldir": "AcmeMousePage 1.0 AcmeMousePage.qml\n"})
        with mock.patch.object(c, "need_tool", return_value=True), mock.patch("os.path.isdir", return_value=True), \
                mock.patch.object(c, "run", return_value=(1, "FAIL: Acme")):
            ok, why = c.c_load(ch, "/x")
        self.assertFalse(ok)
        self.assertIn("FAIL: Acme", why)

    def test_load_fails_when_tool_missing(self):
        ch = Fake(self.PAGE, head={"qml/qmldir": "AcmeMousePage 1.0 AcmeMousePage.qml\n"})
        with mock.patch.object(c, "need_tool", return_value=False):
            self.assertFalse(c.c_load(ch, "/x")[0])


class Tests(unittest.TestCase):
    def run_case(self, body):
        tree = tempfile.mkdtemp()
        os.makedirs(os.path.join(tree, "tests"))
        with open(os.path.join(tree, "tests", "test_acme_page.py"), "w") as f:
            f.write("import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n        %s\n" % body)
        res = {}
        out = c.c_tests(Fake({"tests/test_acme_page.py": "A"}), tree, tempfile.mkdtemp(), res)
        return out, res

    def test_pass(self):
        (ok, _), res = self.run_case("self.assertTrue(True)")
        self.assertTrue(ok)
        self.assertIn("test_x", res["dev_out"])

    def test_fail(self):
        (ok, why), _ = self.run_case("self.fail('boom')")
        self.assertFalse(ok)
        self.assertIn("test_acme_page.py", why)

    def test_fail_no_test_added(self):
        self.assertFalse(c.c_tests(Fake({"helpers/acme-ctl": "A"}), "/x", "/x", {})[0])


class NoWrite(unittest.TestCase):
    GOOD = "test_no_write_on_open (t.K) ... ok\ntest_absent_when_off (t.K) ... ok\n"

    def test_pass(self):
        self.assertTrue(c.c_no_write(None, {"dev_out": self.GOOD})[0])

    def test_fail_missing_or_skipped(self):
        ok, why = c.c_no_write(None, {"dev_out": "test_no_write_on_open (t.K) ... skipped 'no quickshell'\ntest_absent_when_off (t.K) ... ok\n"})
        self.assertFalse(ok)
        self.assertIn("no write on open", why)
        self.assertFalse(c.c_no_write(None, {"dev_out": ""})[0])


class Photo(unittest.TestCase):
    def check(self, blob, name="assets/acme.png"):
        return c.c_photo(Fake({name: "A"}, blobs={name: blob}))

    def test_pass(self):
        self.assertTrue(self.check(png(1024, 1024, 6))[0])

    def test_fail_size(self):
        ok, why = self.check(png(512, 1024, 6))
        self.assertFalse(ok)
        self.assertIn("512x1024", why)

    def test_fail_no_alpha(self):
        ok, why = self.check(png(1024, 1024, 2))
        self.assertFalse(ok)
        self.assertIn("alpha", why)

    def test_fail_not_png_and_none(self):
        self.assertFalse(self.check(b"JFIF", "assets/a.jpg")[0])
        self.assertFalse(c.c_photo(Fake({"helpers/acme-ctl": "A"}))[0])


class I18n(unittest.TestCase):
    def make(self, en, es, added_en="", added_es=""):
        return Fake({"qml/AcmeMousePage.qml": "A", "i18n/en.json": "M", "i18n/es.json": "M"},
                    {"qml/AcmeMousePage.qml": 'Text { text: Th.t("Hello") }', "i18n/en.json": added_en, "i18n/es.json": added_es},
                    head={"i18n/en.json": json.dumps(en), "i18n/es.json": json.dumps(es)})

    def test_pass(self):
        self.assertTrue(c.c_i18n(self.make({"Hello": "Hello"}, {"Hello": "Hola"}))[0])

    def test_fail_missing_in_es(self):
        ok, why = c.c_i18n(self.make({"Hello": "Hello"}, {}))
        self.assertFalse(ok)
        self.assertIn("es", why)

    def test_fail_key_added_to_one_file_only(self):
        ok, why = c.c_i18n(self.make({"Hello": "x", "Bye": "x"}, {"Hello": "x"}, added_en='  "Bye": "Bye",'))
        self.assertFalse(ok)
        self.assertIn("Bye", why)


class Denylist(unittest.TestCase):
    def check(self, text):
        return c.c_denylist(Fake({"helpers/acme-ctl": "A"}, {"helpers/acme-ctl": text}))

    def test_pass(self):
        self.assertTrue(self.check("# never firmware or reset here\nprint('read dpi')")[0])

    def test_fail_words(self):
        for w in ("dfu-util -D x", "enter bootloader", "factory reset", "bluetoothctl pair X", "firmware update"):
            self.assertFalse(self.check(w)[0], w)


class Render(unittest.TestCase):
    def test_table_and_counts(self):
        res = [(True, "fine")] * 8 + [(False, "bad | pipe")]
        text, failed = c.render(res)
        self.assertEqual(failed, 1)
        self.assertIn("| Check | Result | Why | How to fix |", text)
        self.assertIn("**FAIL**", text)
        self.assertIn("bad / pipe", text)
        self.assertIn("1 of 9 checks failed.", text)
        self.assertEqual(c.render([(True, "ok")] * 9)[1], 0)
        self.assertEqual(len(c.CHECKS), 9)
        self.assertEqual(len(c.FIXES), 9)


if __name__ == "__main__":
    unittest.main()
