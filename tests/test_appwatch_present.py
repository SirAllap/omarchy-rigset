"""rigset-appwatch sees an MX Master 3 over BLE (hid-generic, zero HID_ID, matched by HID_NAME) like logi-ctl does."""
import os
import tempfile
import unittest

from helpers_load import load

aw = load("rigset-appwatch")


def tree(nodes):
    root = tempfile.mkdtemp()
    for name, hid_id, hid_name in nodes:
        d = os.path.join(root, name, "device")
        os.makedirs(d)
        with open(os.path.join(d, "uevent"), "w") as f:
            f.write("DRIVER=x\nHID_ID=%s\nHID_NAME=%s\n" % (hid_id, hid_name))
    return root


class Present(unittest.TestCase):
    spec = aw.DEVICES["mx-master"]

    def here(self, *nodes):
        return aw.hidraw_present(self.spec, tree(nodes), ids=lambda m: None)

    def test_ble_zero_id_by_name(self):
        self.assertTrue(self.here(("hidraw11", "0005:00000000:00000000", "MX Master 3")))

    def test_ble_with_ids(self):
        self.assertTrue(self.here(("hidraw12", "0005:0000046D:0000B023", "MX Master 3")))

    def test_receiver(self):
        self.assertTrue(self.here(("hidraw15", "0003:0000046D:00004082", "Logitech MX Master 3")))

    def test_other_devices_do_not_count(self):
        self.assertFalse(self.here(("hidraw10", "0005:0000046D:0000B36A", "MX Keys M Mac"),
                                   ("hidraw13", "0003:0000046D:00004093", "Logitech PRO X"),
                                   ("hidraw14", "0005:00000000:00000000", "Some Other Mouse")))

    def test_keys_unchanged(self):
        self.assertTrue(aw.hidraw_present(aw.DEVICES["mx-keys"], tree([("hidraw10", "0005:0000046D:0000B36A", "MX Keys M Mac")]), ids=lambda m: None))

    def test_keys_ble_variant_names(self):
        for name in ("MX Keys M Mac", "MX Keys Mini", "MX Keys S"):
            self.assertTrue(aw.hidraw_present(aw.DEVICES["mx-keys"], tree([("hidraw11", "0005:00000000:00000000", name)]), ids=lambda m: None), name)
        self.assertFalse(aw.hidraw_present(aw.DEVICES["mx-keys"], tree([("hidraw12", "0005:00000000:00000000", "MX Master 3")]), ids=lambda m: None))

    def test_no_node_asleep(self):
        self.assertFalse(self.here())


if __name__ == "__main__":
    unittest.main()
