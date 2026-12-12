"""Performance budgets (scripts/dev/bench.py): the whole plugin in an offscreen quickshell with fake devices.
The run takes about 3 minutes; it is skipped when quickshell or the Omarchy shell is missing. RIGSET_BENCH=0 skips it too."""
import importlib.util
import os
import shutil
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")
spec = importlib.util.spec_from_file_location("bench", os.path.join(ROOT, "scripts", "dev", "bench.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


def result(**over):
    r = {"switch_ms": {"cold": {"q3": 30}, "warm": {"q3": 5}}, "closed_fresh": {"cpu_pct": 0.0}, "closed_after_use": {"cpu_pct": 0.2},
         "empty_shell": {"cpu_pct": 0.0}, "timers_fresh": ["120000r in Store"], "timers_closed": ["120000r in Store"], "rss_growth_mb": 3.0}
    r.update(over)
    return r


class Budgets(unittest.TestCase):
    def test_clean_run_breaks_nothing(self):
        self.assertEqual(bench.broken(result()), [])

    def test_each_budget_is_enforced(self):
        self.assertTrue(bench.broken(result(switch_ms={"cold": {"q3": 30}, "warm": {"q3": 101}})))
        self.assertTrue(bench.broken(result(switch_ms={"cold": {"q3": 251}, "warm": {"q3": 5}})))
        self.assertTrue(bench.broken(result(switch_ms={"cold": {"q3": -1}, "warm": {"q3": 5}})))  # a frame that never came
        self.assertTrue(bench.broken(result(closed_after_use={"cpu_pct": 1.5})))
        self.assertTrue(bench.broken(result(timers_closed=["1000r in FxState"])))
        self.assertTrue(bench.broken(result(timers_closed=["0 animation PropertyAnimation in X loops=-2"])))
        self.assertTrue(bench.broken(result(rss_growth_mb=20)))

    def test_a_slow_poll_is_not_a_tick(self):
        self.assertEqual(bench.broken(result(timers_closed=["30000r in FxState"])), [])

    def test_empty_shell_cpu_is_subtracted(self):
        self.assertEqual(bench.broken(result(closed_after_use={"cpu_pct": 1.4}, empty_shell={"cpu_pct": 0.9})), [])


@unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(bench.SHELL) and os.environ.get("RIGSET_BENCH") != "0", "no quickshell / Omarchy shell")
class Live(unittest.TestCase):
    def test_budgets_hold(self):
        res = bench.measure(30)
        self.assertEqual(res["errors"], [])
        self.assertEqual(bench.broken(res), [], bench.report(res))


if __name__ == "__main__":
    unittest.main()
