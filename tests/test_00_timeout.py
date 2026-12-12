"""Per-test timeout for the whole suite: no test (or class setUp) may hang the run.
discover imports this module first (name sorts first) and wraps unittest's TestCase.run and class set-up in a wall-clock alarm.
RIGSET_TEST_TIMEOUT seconds (default 240) per test / per class set-up; 0 turns it off. Unix main thread only."""
import os
import signal
import unittest
import unittest.suite

LIMIT = int(os.environ.get("RIGSET_TEST_TIMEOUT", "240"))


class TestTimeout(Exception):
    pass


def _alarm(signum, frame):
    raise TestTimeout("timed out after %d s (RIGSET_TEST_TIMEOUT)" % LIMIT)


def _guard(fn):
    def wrapped(*a, **k):
        old = signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(LIMIT)
        try:
            return fn(*a, **k)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)
    wrapped.__wrapped__ = fn
    return wrapped


def install():
    if LIMIT <= 0 or not hasattr(signal, "SIGALRM") or getattr(unittest.TestCase.run, "__wrapped__", None):
        return
    unittest.TestCase.run = _guard(unittest.TestCase.run)
    unittest.suite.TestSuite._handleClassSetUp = _guard(unittest.suite.TestSuite._handleClassSetUp)


install()


# ---- parallel modules: `unittest discover` runs the test modules in forked workers (each module whole, so class set-up/tear-down stay together)
JOBS = int(os.environ.get("RIGSET_TEST_JOBS", "4"))
HEAVY = ("test_perf_budgets", "test_wiring_kits", "test_prox_optimistic", "test_settings", "test_apply_q3", "test_setup_key", "test_apply_mx", "test_monitor_preset_chips")


class _Remote(unittest.TestCase):
    """Stands for a test that ran in a worker: only its id and outcome come back."""
    def __init__(self, tid):
        super().__init__("runTest")
        self._tid = tid

    def runTest(self):
        pass

    def id(self):
        return self._tid

    def __str__(self):
        return self._tid


class _Text(Exception):
    def __str__(self):
        return self.args[0]


def _worker(q, out):
    global JOBS
    JOBS = 1                   # inside a worker the suites run plain
    import queue
    import traceback

    class Rec(unittest.TestResult):
        def __init__(self):
            super().__init__()
            self.recs = []

        def addSuccess(self, t):
            self.recs.append((t.id(), "ok", ""))

        def addFailure(self, t, e):
            self.recs.append((t.id(), "fail", self._exc_info_to_string(e, t)))

        def addError(self, t, e):
            self.recs.append((t.id(), "error", self._exc_info_to_string(e, t)))

        def addSkip(self, t, why):
            self.recs.append((t.id(), "skip", why))

        def addExpectedFailure(self, t, e):
            self.recs.append((t.id(), "ok", ""))

        def addUnexpectedSuccess(self, t):
            self.recs.append((t.id(), "fail", "unexpected success"))

        def addSubTest(self, t, sub, e):
            if e is not None:
                self.recs.append((sub.id(), "fail", self._exc_info_to_string(e, t)))
    while True:
        try:
            i = q.get_nowait()
        except queue.Empty:
            break
        r = Rec()
        try:
            _SUITES[i].run(r)
        except BaseException:
            r.recs.append(("module %d" % i, "error", traceback.format_exc()))
        out.put(r.recs)
    out.put(None)


_SUITES = []
_orig_run = unittest.TestSuite.run


def _flat(s):
    for x in s:
        if isinstance(x, unittest.TestSuite):
            yield from _flat(x)
        else:
            yield x


def _parallel_run(self, result, debug=False):
    kids = list(self)
    if JOBS <= 1 or debug or getattr(result, "_par_done", False) or len(kids) < 8 or not hasattr(os, "fork"):
        return _orig_run(self, result, debug)
    result._par_done = True
    import multiprocessing as mp
    ctx = mp.get_context("fork")
    kids.sort(key=lambda k: 0 if any(h in repr(next(iter(_flat(k)), "")) for h in HEAVY) else 1)
    _SUITES[:] = kids
    q, out = ctx.Queue(), ctx.Queue()
    for i in range(len(kids)):
        q.put(i)
    procs = [ctx.Process(target=_worker, args=(q, out)) for _ in range(min(JOBS, len(kids)))]
    for p in procs:
        p.start()
    done = 0
    while done < len(procs):
        recs = out.get()
        if recs is None:
            done += 1
            continue
        for tid, kind, text in recs:
            t = _Remote(tid)
            result.startTest(t)
            if kind == "ok":
                result.addSuccess(t)
            elif kind == "skip":
                result.addSkip(t, text)
            elif kind == "fail":
                result.addFailure(t, (AssertionError, _Text(text), None))
            else:
                result.addError(t, (RuntimeError, _Text(text), None))
            result.stopTest(t)
    for p in procs:
        p.join()
    return result


if JOBS > 1 and hasattr(os, "fork"):
    unittest.TestSuite.run = _parallel_run


class TimeoutGuard(unittest.TestCase):
    def test_guard_is_installed(self):
        self.assertTrue(LIMIT <= 0 or getattr(unittest.TestCase.run, "__wrapped__", None))

    def test_a_hang_becomes_an_error(self):
        if LIMIT <= 0:
            self.skipTest("timeout off")
        import time
        old = signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_REAL, 0.2)
        try:
            with self.assertRaises(TestTimeout):
                time.sleep(5)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)


if __name__ == "__main__":
    unittest.main()
