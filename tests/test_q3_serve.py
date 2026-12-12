"""q3-ctl serve: two requests in one process must not deadlock on the device lock.
A FIFO stands in for hidraw (no device): the fake echoes every write back as the reply."""
import importlib.machinery, importlib.util, os, sys, tempfile, threading, unittest

HELPERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "helpers")
sys.path.insert(0, HELPERS)


def load():
    loader = importlib.machinery.SourceFileLoader("q3ctl", os.path.join(HELPERS, "q3-ctl"))
    spec = importlib.util.spec_from_loader("q3ctl", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


class ServeLock(unittest.TestCase):
    def test_second_request_does_not_block(self):
        q3 = load()
        with tempfile.TemporaryDirectory() as td:
            fifo = os.path.join(td, "hidraw-fake")
            os.mkfifo(fifo)
            q3.find_node = lambda: fifo
            results = []

            def run():
                results.append(q3.one(["layer"]))
                results.append(q3.one(["layer"]))

            t = threading.Thread(target=run, daemon=True)
            t.start()
            t.join(10)
            self.assertFalse(t.is_alive(), "second serve request blocked on the device lock")
            self.assertEqual(len(results), 2)
            for r in results:
                self.assertTrue(r.get("ok"), r)

    def test_close_releases_lock_and_is_idempotent(self):
        q3 = load()
        with tempfile.TemporaryDirectory() as td:
            fifo = os.path.join(td, "hidraw-fake")
            os.mkfifo(fifo)
            q3.find_node = lambda: fifo
            d = q3.Dev()
            d.close()
            d.close()
            d2 = q3.Dev()
            d2.close()


if __name__ == "__main__":
    unittest.main()
