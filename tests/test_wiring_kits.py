"""Runs the four template tests of every wiring kit (templates/<kind>/test_template.py) and of the Acme fixture, in the main suite.
Each kit is its own file so it can be run alone: python3 -m unittest templates/mouse/test_template.py"""
import importlib.util
import concurrent.futures
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
PATHS = [os.path.join(ROOT, "templates", k, "test_template.py") for k in ("mouse-gaming", "mouse-productivity", "keyboard-mechanical", "keyboard-productivity", "headphones-anc", "headphones-plain", "microphone", "monitor", "generic")]
PATHS.append(os.path.join(ROOT, "tests", "fixtures", "acme-mouse-gaming", "test_acme_mouse_gaming.py"))
PATHS.append(os.path.join(ROOT, "tests", "fixtures", "acme-headphones-plain", "test_acme_headphones_plain.py"))


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    kits = []
    for i, p in enumerate(PATHS):
        spec = importlib.util.spec_from_file_location("wiring_kit_%d" % i, p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for name in dir(m):
            c = getattr(m, name)
            if isinstance(c, type) and issubclass(c, unittest.TestCase) and getattr(c, "page", None):
                suite.addTests(loader.loadTestsFromTestCase(c))
                kits.append(c)
    # every kit needs two quickshell runs (~15 s each): the first class set-up starts them all in one pool, the tests then only read the results
    class Start(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("RIGSET_KIT_WORKERS", "6")))
            for c in kits:
                c.start(pool)

        def test_start_every_kit(self):
            pass

    first = unittest.TestSuite()
    first.addTests(loader.loadTestsFromTestCase(Start))
    first.addTests(suite)
    return first
