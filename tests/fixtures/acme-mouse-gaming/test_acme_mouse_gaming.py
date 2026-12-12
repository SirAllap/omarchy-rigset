"""The FAKE acme mouse gaming wired from templates/mouse-gaming (docs/wiring.md): the same four template tests, on its own page and stub.
It is a fixture: it is not routed in the panel."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "templates", "_lib"))
import harness  # noqa: E402

SPEC = {'kit': 'mouse-gaming', 'rk': 'mouse', 'rows': [{'verb': 'dpi', 'value': 1600}], 'tabs': 4, 'num': 'dpi', 'features': ['dpi', 'stage', 'rate', 'buttons', 'autoswitch', 'games', 'profile']}


class AcmeMouseGamingFixture(harness.Kit):
    page = os.path.join(HERE, "AcmeMouseGamingPage.qml")
    stub = os.path.join(HERE, "acme-ctl")
    spec = SPEC


if __name__ == "__main__":
    unittest.main()
