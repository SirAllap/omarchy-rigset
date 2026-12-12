"""Monitor page: brightness, contrast, colour temperature, mute show "applying" in the click's own turn with their new value, then Saved
(the helper's answer already holds the read-back: the page never re-reads after a write); a failed write reverts. The page never writes on
open (tests/test_monitor_no_write_on_open.py). monitor-ctl runs as ONE warm process (HelperLanes serve) and falls back to one process per
call when the helper has no serve mode.
Fake monitor-ctl (300 ms per call) for the clicks; the real monitor-ctl with a fake ddcutil for the lane. APPLY_ROOT=<tree> runs the same
steps on another tree (the baseline). Skipped when quickshell or the shell's Commons are absent."""
import os
import unittest

import apply_harness as H

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
D = os.environ["FAKE_DIR"]; S = os.path.join(D, "mon.json")
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + " " + str(time.time()) + "\n")
if "--cached" not in a: time.sleep(int(os.environ.get("FAKE_MS", "300")) / 1000.0)
try: s = json.load(open(S))
except Exception:
    s = {"ok": True, "bus": 8, "supported": ["brightness", "contrast", "preset", "mode", "volume", "mute"], "writable": ["brightness", "contrast", "preset", "volume", "mute"],
         "brightness": 100, "contrast": 70, "preset": 6, "preset_name": "7500 K", "mode": 2, "mode_name": "Mixed", "volume": 10, "mute": 2, "preset_values": [1, 4, 5, 6, 7, 10, 11], "info": {}, "usb": False}
def out(o): print(json.dumps(o)); sys.exit(0)
if a[0] == "read": out(s)
fail = os.environ.get("FAKE_FAIL", "").split(",")
if a[0] == "set":
    if a[1] in fail: out({"ok": False, "error": "read-back differs"})
    s[a[1]] = int(a[2]); json.dump(s, open(S, "w")); out({"ok": True, "set": a[1], a[1]: int(a[2])})
out({"ok": True})
'''

PROPS = '{ e: { id: "monitor", kind: "monitor", name: "MPG321UX OLED" }, active: true }'
STEPS = [
    dict(name="brightness", key="brightness", click='o.ask("brightness", 55)', fb='o.brightness === 55', sv_old='!o.saving && o.st.brightness === 55', sv_new='stamp("brightness").saved > 0'),
    dict(name="contrast", key="contrast", click='o.ask("contrast", 40)', fb='o.contrast === 40', sv_old='!o.saving && o.st.contrast === 40', sv_new='stamp("contrast").saved > 0'),
    dict(name="colour_temp", key="preset", click='o.ask("preset", 5)', fb='o.presetV === 5', sv_old='!o.saving && o.st.preset === 5', sv_new='stamp("preset").saved > 0'),
    dict(name="mute", key="mute", click='o.ask("mute", 1)', fb='o.muted', sv_old='!o.saving && o.st.mute === 1', sv_new='stamp("mute").saved > 0'),
]


def run(steps=None, fail="", ms="300"):
    return H.run_scenario("MonitorPage.qml", PROPS, steps or STEPS, {"monitor-ctl": FAKE}, env={"FAKE_FAIL": fail, "FAKE_MS": ms})


@H.skip_unless_shell
class MonitorApply(H.ApplyCase):
    @classmethod
    def setUpClass(cls):
        rows, cls.raw, cls.log = run()
        cls.rows = H.by_name(rows)
        if os.environ.get("APPLY_PRINT"):
            for r in rows:
                print("RESULT_ROW", r["name"], r["fb"], r["saved"])

    def test_every_click_applies_at_once_and_saves(self):
        for s in STEPS:
            with self.subTest(s["name"]):
                self.check_fast(s["name"])

    def test_no_read_after_a_write(self):
        calls = [l.split()[0] for l in self.log.splitlines()]
        first = calls.index("set")
        self.assertNotIn("read", calls[first:], "the page re-read the monitor after a good write: %s" % calls)


@H.skip_unless_shell
class MonitorFailed(H.ApplyCase):
    def test_failed_write_reverts_and_says_so(self):
        steps = [dict(name="brightness", key="brightness", click='o.ask("brightness", 55)', fb='o.brightness === 55', sv_old='true',
                      sv_new='o.brightness === 100 && key("brightness") === "failed"', failed='key("brightness") === "failed"', wantFailed=True)]
        rows, raw, _ = run(steps, fail="brightness", ms="150")
        r = H.by_name(rows).get("brightness")
        self.assertIsNotNone(r, raw[-600:])
        self.assertEqual(r["applying"], "applying")
        self.assertGreater(r["failed"], 0, r)
        self.assertGreater(r["saved"], 0, "value did not go back: %s" % r)


# ---- the lane: the REAL monitor-ctl with a fake ddcutil, wrapped so every start of the helper is logged
DDC = r'''#!/bin/sh
echo "$@" >> "$FAKE_DIR/ddc.log"
case " $* " in
  *" detect "*) printf 'Display 1\n   I2C bus:  /dev/i2c-8\n   DRM_connector: card1-DP-3\n   Monitor: MSI:MPG321UX OLED:\n'; exit 0;;
  *" setvcp "*) set -- $(echo "$@" | sed 's/.*setvcp//'); c=$(echo "$1" | tr a-z A-Z); echo "$2" > "$FAKE_DIR/v_$c"; exit 0;;
esac
get() { [ -f "$FAKE_DIR/v_$1" ] && cat "$FAKE_DIR/v_$1" || echo "$2"; }
ans() { case "$1" in
    10) echo "VCP 10 C $(get 10 100) 100";; 12) echo "VCP 12 C $(get 12 70) 100";; 14) echo "VCP 14 SNC x06";; DC) echo "VCP DC SNC x02";; 60) echo "VCP 60 SNC x0f";; 62) echo "VCP 62 C 70 100";; 8D) echo "VCP 8D SNC x02";;
    16|18|1A|6C|6E|70) echo "VCP $1 C 50 100";; esac; }
case " $* " in *" getvcp "*) seen=0; for a in "$@"; do [ "$seen" = 1 ] && ans "$a"; [ "$a" = getvcp ] && seen=1; done; exit 0;; esac
exit 1
'''


def wrapper(real, serve):
    # logs each start of the helper; serve=False pretends to be an older copy with no serve mode (answers a usage error, exits)
    return ('#!/bin/sh\necho "start $*" >> "$FAKE_DIR/starts.log"\n'
            + ('' if serve else '[ "$1" = serve ] && { echo \'{"ok":false,"error":"usage"}\'; exit 2; }\n')
            + 'exec python3 -I %s "$@"\n' % real)


LANE_STEPS = [dict(name="brightness", key="brightness", click='o.ask("brightness", 55)', fb='o.brightness === 55', sv_old='!o.saving && o.st.brightness === 55', sv_new='stamp("brightness").saved > 0'),
              dict(name="again", key="brightness", click='o.ask("brightness", 60)', fb='o.brightness === 60', sv_old='false', sv_new='stamp("brightness").saved > 0')]


def lane_run(serve):
    real = os.path.join(H.ROOT, "helpers", "monitor-ctl")
    rows, raw, _ = H.run_scenario("MonitorPage.qml", PROPS, LANE_STEPS, {"monitor-ctl": wrapper(real, serve)}, bins={"ddcutil": DDC}, limit=3000)
    return rows, raw


@H.skip_unless_shell
class MonitorLane(unittest.TestCase):
    def starts_and_sets(self, serve):
        # read the logs the wrapper and the fake ddcutil wrote (they live in the temp dir the harness removes: copy them out through FAKE_LOG)
        import tempfile
        keep = tempfile.mkdtemp(dir="/dev/shm")
        try:
            real = os.path.join(H.ROOT, "helpers", "monitor-ctl")
            w = wrapper(real, serve).replace('"$FAKE_DIR/starts.log"', '"%s/starts.log"' % keep)
            d = DDC.replace('"$FAKE_DIR/ddc.log"', '"%s/ddc.log"' % keep)
            rows, raw, _ = H.run_scenario("MonitorPage.qml", PROPS, LANE_STEPS, {"monitor-ctl": w}, bins={"ddcutil": d}, limit=3000)
            rd = lambda n: open(os.path.join(keep, n)).read().splitlines() if os.path.exists(os.path.join(keep, n)) else []
            return rows, raw, rd("starts.log"), rd("ddc.log")
        finally:
            import shutil
            shutil.rmtree(keep, ignore_errors=True)

    def test_one_warm_process_serves_reads_and_writes(self):
        rows, raw, starts, ddc = self.starts_and_sets(True)
        r = H.by_name(rows)
        self.assertIn("again", r, raw[-800:])
        self.assertTrue(all(x["saved"] > 0 for x in rows), rows)
        self.assertIn("start serve", starts)
        self.assertEqual([s for s in starts if s != "start serve" and not s.startswith("start read --cached")], [], "a helper call ran outside the serve process: %s" % starts)
        self.assertEqual(sum(1 for c in ddc if "setvcp" in c), 2, ddc)

    def test_helper_without_serve_falls_back_and_never_writes_twice(self):
        rows, raw, starts, ddc = self.starts_and_sets(False)
        self.assertIn("again", H.by_name(rows), raw[-800:])
        self.assertTrue(all(x["saved"] > 0 for x in rows), rows)
        self.assertEqual(sum(1 for c in ddc if "setvcp" in c), 2, ddc)
        self.assertTrue(any(s.startswith("start set") for s in starts), starts)


if __name__ == "__main__":
    unittest.main()
