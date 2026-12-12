"""Connect/disconnect bubble: debounce, no startup event, burst merge, PRO X sleep (js/connwatch.js, run with node)."""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..")


def run(script):
    src = open(os.path.join(ROOT, "js", "connwatch.js")).read().replace(".pragma library", "")
    code = src + "\n" + script
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=20)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def dev(i, on=True, **k):
    d = {"id": i, "name": i.upper(), "kind": "mouse", "on": on, "pct": 80}
    d.update(k)
    return d


@unittest.skipUnless(shutil.which("node"), "node missing")
class ConnWatch(unittest.TestCase):
    def go(self, steps):
        # steps: list of (now_ms, snapshot | None); None = settle only. Returns the events of each settle.
        s = "var st=create(),out=[];var steps=%s;" % json.dumps(steps)
        s += "steps.forEach(function(x){if(x[1]!==null)observe(st,x[0],x[1]);out.push(settle(st,x[0]))});console.log(JSON.stringify(out))"
        return run(s)

    def test_startup_baseline_is_silent(self):
        r = self.go([[0, [dev("a"), dev("b")]], [4000, None], [9000, None]])
        self.assertEqual(r, [[], [], []])

    def test_connect_shows_once_after_debounce(self):
        r = self.go([[0, [dev("a")]], [1000, [dev("a"), dev("x")]], [2500, None], [4100, None], [8000, [dev("a"), dev("x")]]])
        self.assertEqual(r[2], [])
        self.assertEqual([e["id"] for e in r[3]], ["x"])
        self.assertTrue(r[3][0]["on"])
        self.assertEqual(r[3][0]["pct"], 80)
        self.assertEqual(r[4], [])

    def test_flapping_inside_window_shows_nothing(self):
        r = self.go([[0, [dev("a")]], [1000, [dev("a", False)]], [2000, [dev("a")]], [5000, None], [9000, None]])
        self.assertEqual(r, [[], [], [], [], []])

    def test_disconnect_when_gone_from_list(self):
        r = self.go([[0, [dev("a"), dev("b")]], [1000, [dev("a")]], [4100, None]])
        self.assertEqual([(e["id"], e["on"]) for e in r[2]], [("b", False)])
        self.assertEqual(r[2][0]["pct"], -1)

    def test_burst_merges_into_one(self):
        base = [dev(c) for c in "abcde"]
        r = self.go([[0, [dev("z")]], [100, [dev("z")] + base], [3200, None]])
        self.assertEqual(len(r[2]), 1)
        self.assertEqual(r[2][0]["merged"], 5)
        self.assertIs(r[2][0]["on"], True)

    def test_prox_asleep_is_held_not_disconnected(self):
        r = self.go([[0, [dev("prox")]], [1000, [dev("prox", False, hold=True)]], [5000, [dev("prox", False, hold=True)]], [9000, None]])
        self.assertEqual(r, [[], [], [], []])

    def test_prox_unplugged_awake_disconnects(self):
        r = self.go([[0, [dev("prox")]], [1000, [dev("prox", False)]], [4200, None]])
        self.assertEqual([(e["id"], e["on"]) for e in r[2]], [("prox", False)])

    def test_new_device_seen_disconnected_is_silent(self):
        r = self.go([[0, [dev("a")]], [1000, [dev("a"), dev("p", False)]], [5000, None]])
        self.assertEqual(r, [[], [], []])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("node"), "node missing")
class ConnBattery(unittest.TestCase):
    def js(self, expr):
        return run("console.log(JSON.stringify(%s))" % expr)

    def ev(self, i, **k):
        d = {"id": i, "name": i, "kind": "mouse", "on": True, "pct": -1}
        d.update(k)
        return json.dumps(d)

    def test_mx_master_without_percent_asks_for_it(self):
        # the kernel gives the MX Master 3 a level only: pct -1 on connect
        self.assertTrue(self.js("wantsBattery(%s)" % self.ev("mx-master-3")))
        self.assertEqual(self.js("readerFor(%s)" % self.ev("mx-master-3")), "master")

    def test_every_battery_device_has_a_reader(self):
        for ev, rd in (("mx-keys-mini", "keys"), ("prox", "rigset"), ("xm4", "bluez"), ("wh-1000xm5", "bluez")):
            kind = "headphones" if rd == "bluez" else "mouse"
            self.assertTrue(self.js("wantsBattery(%s)" % self.ev(ev, kind=kind)), ev)
            self.assertEqual(self.js("readerFor(%s)" % self.ev(ev, kind=kind)), rd, ev)

    def test_known_percent_or_no_battery_device_does_not_wait(self):
        self.assertFalse(self.js("wantsBattery(%s)" % self.ev("mx-keys-mini", pct=64)))
        self.assertFalse(self.js("wantsBattery(%s)" % self.ev("q3", kind="keyboard")))
        self.assertFalse(self.js("wantsBattery(%s)" % self.ev("yeti", kind="mic")))
        self.assertFalse(self.js("wantsBattery(%s)" % self.ev("mx-master-3", on=False)))
        self.assertFalse(self.js("wantsBattery({merged:5,on:true,pct:-1,id:'*',kind:''})"))

    def test_fresh_number_replaces_never_a_bad_one(self):
        self.assertEqual(self.js("withBattery(%s, 61).pct" % self.ev("mx-master-3")), 61)
        self.assertEqual(self.js("withBattery(%s, 0).pct" % self.ev("mx-master-3")), 0)
        for bad in ("-1", "101", "null", "'x'", "55.5"):
            self.assertEqual(self.js("withBattery(%s, %s).pct" % (self.ev("mx-master-3", pct=-1), bad)), -1, bad)

    def test_wait_ends_after_four_seconds(self):
        self.assertTrue(self.js("canWait(1000, 4999)"))
        self.assertFalse(self.js("canWait(1000, 5000)"))

    def test_settled_connect_without_pct_is_marked_for_a_read(self):
        s = "var st=create();observe(st,0,[%s]);observe(st,1000,[%s]);settle(st,1000);var e=settle(st,4200);console.log(JSON.stringify([e.length,wantsBattery(e[0])]))" % (
            self.ev("mx-master-3", on=False), self.ev("mx-master-3"))
        self.assertEqual(run(s), [1, True])
