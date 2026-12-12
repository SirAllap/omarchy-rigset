"""The FAKE acme headphones plain wired from templates/headphones-plain (docs/wiring.md): the same four template tests, on its own page and stub.
It is a fixture: it is not routed in the panel."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "templates", "_lib"))
import harness  # noqa: E402

SPEC = {'kit': 'headphones-plain', 'rk': 'headphones', 'rows': [{'verb': 'chain', 'value': 0}], 'tabs': 3, 'num': 'battery', 'features': ['preset', 'chain', 'eq', 'pre', 'bass']}


class AcmeHeadphonesPlainFixture(harness.Kit):
    page = os.path.join(HERE, "AcmeHeadphonesPlainPage.qml")
    stub = os.path.join(HERE, "acme-ctl")
    spec = SPEC


if __name__ == "__main__":
    unittest.main()
