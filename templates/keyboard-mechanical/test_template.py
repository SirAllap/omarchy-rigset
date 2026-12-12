"""Template tests for keyboard-mechanical: load, no overlap, no scroll, no write on open, absent when off. All on the fake stub.
Copy to tests/test_<name>_page.py and point PAGE and STUB at your page and helper (keep SPEC)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "_lib"))
import harness  # noqa: E402

PAGE = os.path.join(HERE, "TemplatePage.qml")
STUB = os.path.join(HERE, "template-ctl")
SPEC = {'kit': 'keyboard-mechanical', 'rk': 'keyboard', 'rows': [{'verb': 'layer', 'value': 1}], 'tabs': 5, 'num': 'layer', 'features': ['layer', 'knob', 'winlock', 'keymap', 'layers', 'effect', 'brightness', 'hue', 'macros']}


class TemplateKit(harness.Kit):
    page, stub, spec = PAGE, STUB, SPEC


if __name__ == "__main__":
    unittest.main()
