"""HUAWEI FreeBuds Pro page (from the headphones-anc kit): load, no overlap, no scroll, no write on open, absent when off.
Runs on helpers/huawei-freebuds-pro-ctl with its simulated earbud (FBP_FAKE=1): the same frames as the real device, no Bluetooth."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "templates", "_lib"))
import harness  # noqa: E402

PAGE = os.path.join(HERE, "..", "qml", "HuaweiFreeBudsProPage.qml")
STUB = os.path.join(HERE, "..", "helpers", "huawei-freebuds-pro-ctl")
SPEC = {'kit': 'headphones-anc', 'rk': 'headphones', 'rows': [{'verb': 'mode', 'value': 'ambient'}], 'tabs': 4, 'num': 'battery', 'features': ['mode', 'level', 'ambient', 'wear', 'touch']}


class HuaweiFreeBudsProPage(harness.Kit):
    page, stub, spec = PAGE, STUB, SPEC

    @classmethod
    def setUpClass(cls):
        os.environ["FBP_FAKE"] = "1"
        try:
            super().setUpClass()
        finally:
            os.environ.pop("FBP_FAKE", None)


if __name__ == "__main__":
    unittest.main()
