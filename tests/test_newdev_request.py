"""New device card: "Request support" opens the device-request issue template with the name and the USB ID filled in.
Run: python3 -I tests/test_newdev_request.py"""
import os, re
import sys
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from helpers_load import HELPERS  # noqa: E402

sys.path.insert(0, HELPERS)
import autoreg  # noqa: E402

QML = os.path.join(HERE, "..", "qml", "NewDevCard.qml")


class RequestUrl(unittest.TestCase):
    def test_prefills_name_and_usb_id(self):
        u = autoreg.request_url({"name": "Acme Buds X2", "vid": "1a2b", "pid": "00ff"}, "https://example.org/acme/rigset/")
        base, q = u.split("?")
        self.assertEqual(base, "https://example.org/acme/rigset/issues/new")
        self.assertEqual(urllib.parse.parse_qs(q), {"template": ["device_request.yml"], "device": ["Acme Buds X2"], "usbid": ["1A2B:00FF"]})

    def test_no_usb_id_for_bluetooth_only(self):
        q = urllib.parse.parse_qs(autoreg.request_url({"name": "Acme Buds X2"}, "https://example.org/r").split("?")[1])
        self.assertNotIn("usbid", q)

    def test_no_upstream_no_url(self):
        self.assertEqual(autoreg.request_url({"name": "x"}, ""), "")

    def test_every_field_id_exists_in_the_template(self):
        tpl = open(os.path.join(HERE, "..", ".github", "ISSUE_TEMPLATE", "device_request.yml")).read()
        for field in ("id: device", "id: usbid"):
            self.assertIn(field, tpl)


class ReleaseUpstream(unittest.TestCase):
    """The shipped RIGSET_UPSTREAM is set and gives a link whose fields match the template ids."""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HELPERS, "rigset-ctl"), encoding="utf-8") as f:
            m = re.search(r'^RIGSET_UPSTREAM = "([^"]*)"', f.read(), re.M)
        cls.upstream = m.group(1) if m else ""

    def test_upstream_is_not_empty(self):
        self.assertEqual(self.upstream, "https://github.com/SirAllap/omarchy-rigset")

    def test_url_fields_match_template_ids(self):
        u = autoreg.request_url({"name": "Acme Buds X2", "vid": "1a2b", "pid": "00ff"}, self.upstream)
        base, q = u.split("?")
        self.assertEqual(base, "https://github.com/SirAllap/omarchy-rigset/issues/new")
        qs = urllib.parse.parse_qs(q)
        tpl = open(os.path.join(HERE, "..", ".github", "ISSUE_TEMPLATE", "device_request.yml")).read()
        ids = set(re.findall(r"^\s+id: (\w+)", tpl, re.M))
        self.assertEqual(qs["template"], ["device_request.yml"])
        self.assertTrue(set(qs) - {"template"} <= ids)
        self.assertIn("Acme%20Buds%20X2".replace("%20", "+"), q)

    def test_unsupported_row_link_is_per_device(self):
        with open(os.path.join(HELPERS, "rigset-ctl"), encoding="utf-8") as f:
            self.assertIn("issue_url=autoreg.request_url(d, RIGSET_UPSTREAM)", f.read())
        with open(os.path.join(HERE, "..", "qml", "AllHome.qml"), encoding="utf-8") as f:
            self.assertIn("home.unsup[0].issue_url", f.read())


class CardSource(unittest.TestCase):
    def setUp(self):
        with open(QML, encoding="utf-8") as f:
            self.src = f.read()

    def test_one_request_button_and_no_prompt(self):
        for there in ('objectName: "requestBtn"', 'Th.t("Request support")', "newdev-request", 'objectName: "moreBtn"', "Qt.openUrlExternally"):
            self.assertIn(there, self.src)
        # the card has exactly these named parts: no wiring, copy or prompt control beside the one request button
        self.assertEqual(sorted(re.findall(r'objectName: "(\w+)"', self.src)), ["actions", "bigIcon", "menu", "moreBtn", "newdevCard", "requestBtn"])
        self.assertNotIn("newdev-wire", self.src)

    def test_button_needs_an_upstream_url(self):
        self.assertIn('visible: c.issueUrl !== ""', self.src)


if __name__ == "__main__":
    unittest.main()
