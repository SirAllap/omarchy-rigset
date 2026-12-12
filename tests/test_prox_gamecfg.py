"""PRO X per-game settings: a rule is a full editor; a game with changes runs from its own onboard slot (the fifth).

Everything runs against fakes: a fake rigset-ctl (state in a temp file) for the Store, an in-memory sector table for
rigset-ctl's slot_write. No HID, no real mouse. Skipped when quickshell or the shell's Commons are absent."""
import json
import os
import shutil
import stat
import unittest

import test_prox_optimistic as base
from helpers_load import load

rg = load("rigset-ctl")

BUTTONS = [{"kind": "mouse", "name": n, "raw": "8001%04x" % v} for n, v in (("left", 1), ("right", 2), ("middle", 4), ("back", 8), ("forward", 16))]


def slot(stage, dpi, rate=1):
    return {"rate": rate, "stage": stage, "shift": 0, "dpi": list(dpi), "buttons": [dict(b) for b in BUTTONS], "crc": True}


# 5 slots: 0-3 the profiles, 4 free. Gaming (1) has default stage 0 (400), Racing (2) default stage 3 (3200).
INIT = {"cur": 1, "dpi": 400, "rate": 1, "idx": 0, "writes": 0, "slots": [
    slot(1, [400, 800, 1600, 3200, 6400]), slot(0, [400, 800, 1600, 3200, 6400]), slot(3, [400, 800, 1600, 3200, 6400]),
    slot(1, [400, 800, 1600, 3200, 6400]), slot(0, [800, 800, 800, 800, 800])]}

FAKE = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
S = os.environ["FAKE_STATE"]
def load():
    try: return json.load(open(S))
    except Exception: return json.loads(os.environ["FAKE_INIT"])
def save(s): json.dump(s, open(S, "w"))
a = sys.argv[1:]
if a[0] == "watch":
    print(json.dumps({"ok": True, "online": True, "perm": True}), flush=True); time.sleep(3600); sys.exit(0)
if a[0] in ("load", "save"):
    os.execv(os.environ["REAL_CTL"], [os.environ["REAL_CTL"]] + a)
time.sleep(int(os.environ.get("FAKE_MS", "50")) / 1000.0)
s = load()
def out(o): print(json.dumps(o))
BTN = {1: ("mouse", "left"), 2: ("mouse", "right"), 4: ("mouse", "middle"), 8: ("mouse", "back"), 16: ("mouse", "forward")}
def raw(b):
    if b["kind"] == "key": return "8002%02x%02x" % (b["mod"], b["key"])
    if b["kind"] == "media": return "8003%04x" % b["code"]
    return b["raw"] if "raw" in b and b["kind"] == "mouse" and "name" not in b else "8001%04x" % {"left": 1, "right": 2, "middle": 4, "back": 8, "forward": 16}[b["name"]]
if a[0] == "status":
    out({"ok": True, "name": "G PRO X", "dpi": s["dpi"], "rate": s["rate"], "onboard": True, "min": 100, "max": 25600, "rates": [1, 2, 4, 8], "battery": 80, "status": "discharging", "wpid": "4093"})
elif a[0] == "onboard-read":
    out({"ok": True, "info": {"count": int(os.environ.get("FAKE_COUNT", "5")), "size": 255}, "slots": s["slots"][:int(os.environ.get("FAKE_COUNT", "5"))], "mode": 1})
elif a[0] == "onboard-slot":
    r = json.loads(a[1]); s["writes"] += 1
    sl = s["slots"][r["slot"]]
    if "stage" in r: sl["stage"] = r["stage"]
    if "dpis" in r: sl["dpi"] = list(r["dpis"])
    if "dpi" in r: sl["dpi"][r["stageIndex"]] = r["dpi"]
    if "rate" in r: sl["rate"] = r["rate"]
    for b in r.get("buttons", []) + ([r["button"]] if "button" in r else []):
        e = {"kind": b["kind"]}
        e.update({k: v for k, v in b.items() if k in ("name", "mod", "key", "code")}); e["raw"] = raw(b)
        sl["buttons"][b["index"]] = e
    save(s); out({"ok": True, "slot": r["slot"], "parsed": sl})
elif a[0] == "onboard-apply":
    # like the real mouse: selecting a slot keeps the DPI index the mouse runs on; only --stage moves it
    av = a[1:]
    if "--stage" in av:
        i = av.index("--stage"); s["idx"] = int(av[i + 1]); av = av[:i] + av[i + 2:]
    s["cur"] = int(av[0]); sl = s["slots"][s["cur"]]; s["dpi"] = sl["dpi"][s["idx"]]; s["rate"] = sl["rate"]; save(s); out({"ok": True})
elif a[0] == "apply":
    s["dpi"] = int(a[a.index("--dpi") + 1]); s["rate"] = int(a[a.index("--rate") + 1]); save(s); out({"ok": True})
else:
    out({"ok": True})
'''

HEAD = '''import QtQuick
import Quickshell
ShellRoot { Component.onCompleted: {
  var c = Qt.createComponent("qml/Store.qml")
  if (c.status !== 1) { console.log("RESULT error " + c.errorString()); Qt.quit(); return }
  var st = c.createObject(null, {})
  function say(label, extra) {
    var o = { stage: st.stage, dpi: st.dpi, cur: st.cur, rate: st.rate, shown: st.shownSlot, live: st.liveSlot, slots: st.slots.length }
    for (var k in (extra || {})) o[k] = extra[k]
    console.log("RESULT " + label + " " + JSON.stringify(o))
  }
  var rule = function(name, match) { return { name: name, match: match, cls: match, by: "class", icon: "", enabled: true, dpi: 0, rate: 0, slot: 4, cfg: st.fullCfg(null) } }
  var steps = [
'''
TAIL = '''
  ]
  var i = 0, tick = 0
  var clk = Qt.createQmlObject('import QtQuick; Timer { interval: 100; repeat: true; running: true }', st)
  clk.triggered.connect(function() {
    tick++
    if (tick % 8 === 1 && i < steps.length) { steps[i](); i++ }
    if (tick > 8 * steps.length + 12) { say("end"); Qt.quit() }
  })
} }
'''

STAGE_STEPS = '''
    function() { st.refreshAll() },
    function() { st.selectProfile(1) },
    function() { st.setStage(1); st.selectProfile(2) },
    function() { say("on-racing") },
    function() { st.selectProfile(1) },
    function() { say("back-on-gaming", { cardDpi: st.profiles[1].dpi, slotStage: st.slots[1].stage }); st.wantRead = true; st.pump() },
    function() { say("reread", { cardDpi: st.profiles[1].dpi, slotStage: st.slots[1].stage }) },
'''

GAME_STEPS = '''
    function() { st.refreshAll() },
    function() { },
    function() { st.auto = true; st.after = { mode: "previous", wait: 0, fsOnly: false }; st.apps = [rule("Acme Arena", "acmearena")]; st.selectProfile(1) },
    function() {
      var r1 = st.ruleEdit(0, { dpi: [400, 600, 1600, 3200, 6400], stage: 1 })
      var r2 = st.ruleEdit(0, { button: { index: 3, act: { kind: "key", mod: 0, key: 9 } } })
      var r3 = st.ruleEdit(0, { button: { index: 4, act: { kind: "key", mod: 0, key: 8 } } })
      var v = st.ruleView(0)
      say("edited", { r: [r1, r2, r3], slot: st.apps[0].slot, viewDpi: v.dpi, viewHz: v.hz }) },
    function() { },
    function() { say("stored", { slot4: JSON.stringify(st.slots[4]), base: JSON.stringify(st.slots[1]) }) },
    function() { st.noteWindow("acmearena") },
    function() { say("focused", { liveApp: st.liveApp, view: st.ruleView(0).dpi }) },
    function() { st.noteWindow("firefox") },
    function() { say("left") },
    function() { st.noteWindow("acmearena") },
    function() { st.noteWindow("firefox") },
    function() { st.noteWindow("acmearena") },
    function() { say("focused3") },
    function() { st.noteWindow("firefox") },
    function() {
      st.apps = st.apps.concat([rule("Other game", "othergame")])
      var r = st.ruleEdit(1, { rate: 2 })
      say("second", { r: r, slotOf1: st.apps[1].slot, slot4: JSON.stringify(st.slots[4]) }) },
    function() { },
    function() { st.noteWindow("acmearena") },
    function() { },
    function() { say("back-to-first", { slot4: JSON.stringify(st.slots[4]), live: st.liveSlot }) },
'''


def run(steps, extra_env=None, init=INIT):
    old_q, old_f = base.QML, base.FAKE
    base.QML = HEAD + steps + TAIL
    base.FAKE = FAKE
    env = {"FAKE_INIT": json.dumps(init)}
    env.update(extra_env or {})
    try:
        return base.run_scenario(fake_ms="50", extra_env=env, want_state=True)
    finally:
        base.QML, base.FAKE = old_q, old_f


def snap(lines, label):
    for l in lines:
        if l.startswith(label + " "):
            return json.loads(l.split(" ", 1)[1])
    raise AssertionError("no %s in %s" % (label, lines))


ok = unittest.skipUnless(shutil.which("quickshell") and os.path.isdir(base.SHELL), "quickshell or the shell Commons are missing")


@ok
class DefaultStageSurvivesProfileSwitch(unittest.TestCase):
    """Regression: Gaming stage 2 (800), switch profile, come back: it was 400 again."""
    @classmethod
    def setUpClass(cls):
        cls.lines, cls.raw, cls.state = run(STAGE_STEPS)

    def test_other_profile_runs_its_own_default_stage(self):
        r = snap(self.lines, "on-racing")
        self.assertEqual((r["cur"], r["dpi"], r["stage"]), (2, 3200, 3), self.raw[-800:])

    def test_gaming_comes_back_on_stage_two(self):
        r = snap(self.lines, "back-on-gaming")
        self.assertEqual((r["cur"], r["dpi"], r["stage"], r["slotStage"], r["cardDpi"]), (1, 800, 1, 1, 800), self.raw[-800:])

    def test_written_to_the_slot_and_read_back_from_it(self):
        self.assertEqual(self.state["slots"][1]["stage"], 1)
        self.assertEqual(self.state["cur"], 1)
        self.assertEqual(self.state["dpi"], 800)
        r = snap(self.lines, "reread")
        self.assertEqual((r["slotStage"], r["cardDpi"], r["dpi"]), (1, 800, 800))


@ok
class GameWithItsOwnSlot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines, cls.raw, cls.state = run(GAME_STEPS)

    def test_edit_gives_the_game_slot_five(self):
        e = snap(self.lines, "edited")
        self.assertEqual(e["r"], [True, True, True], self.raw[-800:])
        self.assertEqual(e["slot"], 4)
        self.assertEqual((e["viewDpi"], e["viewHz"]), (600, 1000))

    def test_slot_five_holds_the_games_own_values_and_the_profiles_are_untouched(self):
        st_ = snap(self.lines, "stored")
        s4, s1 = json.loads(st_["slot4"]), json.loads(st_["base"])
        self.assertEqual((s4["dpi"], s4["stage"], s4["rate"]), ([400, 600, 1600, 3200, 6400], 1, 1))
        self.assertEqual([b["raw"] for b in s4["buttons"]], ["8001%04x" % v for v in (1, 2, 4)] + ["80020009", "80020008"])
        self.assertEqual((s1["dpi"], s1["stage"]), ([400, 800, 1600, 3200, 6400], 0))
        self.assertEqual([b["raw"] for b in s1["buttons"]], [b["raw"] for b in BUTTONS])

    def test_focus_runs_slot_five_leave_restores_the_profile(self):
        f = snap(self.lines, "focused")
        self.assertEqual((f["shown"], f["live"], f["dpi"], f["stage"], f["view"], f["cur"]), (4, 4, 600, 1, 600, -1), self.raw[-800:])
        left = snap(self.lines, "left")
        self.assertEqual((left["cur"], left["live"], left["shown"], left["dpi"]), (1, -1, 1, 400), self.raw[-800:])

    def test_focus_changes_write_nothing(self):
        # 3 edits + 1 for the second game + 1 to put the first game back at the end; never one per focus change
        self.assertLessEqual(self.state["writes"], 5, self.state["writes"])

    def test_two_games_share_the_slot_each_focus_rewrites_it_with_its_own_values(self):
        r = snap(self.lines, "second")
        self.assertTrue(r["r"])
        back = json.loads(snap(self.lines, "back-to-first")["slot4"])
        self.assertEqual((back["dpi"], back["rate"]), ([400, 600, 1600, 3200, 6400], 1), self.raw[-800:])


@ok
class MouseWithoutAFifthSlot(unittest.TestCase):
    def test_four_slots_refuses(self):
        steps = '''
    function() { st.refreshAll() }, function() { },
    function() { st.apps = [rule("Acme Arena", "acmearena")] },
    function() { var r = st.ruleEdit(0, { rate: 2 }); say("four", { r: r, note: st.ruleNote.text, slot: st.apps[0].slot }) },
'''
        lines, raw, state = run(steps, extra_env={"FAKE_COUNT": "4"})
        r = snap(lines, "four")
        self.assertFalse(r["r"], raw[-600:])
        self.assertIn("no free slot", r["note"])
        self.assertIsNone(state, "a refused edit must not write to the mouse")


class OneSource(unittest.TestCase):
    def test_collapsed_row_and_editor_read_the_same_view(self):
        root = base.ROOT
        with open(os.path.join(root, "qml/ProfilesPage.qml")) as f:
            page = f.read()
        with open(os.path.join(root, "qml/RuleEditor.qml")) as f:
            editor = f.read()
        self.assertIn("st.ruleView(i)", page)      # the row summary (now drawn by AppsGamesList) reads the same view as the editor
        self.assertIn("st.ruleView(idx)", editor)
        self.assertNotIn("prof ? prof.dpi", page)


class FakeDevice:
    """Sector table in memory; ob_read/ob_write/ensure_original/ob_info of rigset-ctl are pointed at it."""
    def __init__(self):
        self.size = 255
        self.sec = {}
        for n, (st, d) in enumerate([(1, [400, 800, 1600, 3200, 6400]), (0, [800, 800, 800, 800, 800]), (0, [100] * 5)]):
            body = bytearray(b"\xff" * self.size)
            body[0], body[1], body[2] = 1, st, 0
            for i, v in enumerate(d):
                body[3 + 2 * i:5 + 2 * i] = v.to_bytes(2, "little")
            for i in range(5):
                body[32 + 4 * i:36 + 4 * i] = bytes([0x80, 0x01, 0, 1 << i])
            if n == 2:   # sector 3 is blank: the free fifth slot as the factory leaves it
                body = bytearray(b"\xff" * self.size)
            else:
                body[-2:] = rg.crc16(bytes(body[:-2])).to_bytes(2, "big")
            self.sec[n + 1] = bytes(body)


class SlotWrite(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDevice()
        self.saved = (rg.ob_read, rg.ob_write, rg.ensure_original, rg.ob_info)
        rg.ob_read = lambda dev, sector, size: self.dev.sec[sector]
        def w(dev, sector, size, data):
            body = bytearray(data[:-2]); body += rg.crc16(bytes(body)).to_bytes(2, "big")
            self.dev.sec[sector] = bytes(body); return bytes(body)
        rg.ob_write = w
        rg.ensure_original = lambda dev: "/original"
        rg.ob_info = lambda dev: {"size": 255, "count": 5, "sectors": 6}

    def tearDown(self):
        rg.ob_read, rg.ob_write, rg.ensure_original, rg.ob_info = self.saved

    def test_game_slot_is_written_whole_in_one_write(self):
        keys = [{"index": i, "kind": "mouse", "name": n} for i, n in enumerate(("left", "right", "middle"))]
        key_f = {"index": 3, "kind": "key", "mod": 0, "key": 9}
        key_e = {"index": 4, "kind": "key", "mod": 0, "key": 8}
        r = rg.slot_write(None, {"slot": 1, "stage": 1, "dpis": [400, 600, 1600, 3200, 6400], "rate": 1, "buttons": keys + [key_f, key_e]})
        self.assertTrue(r["ok"], r)
        p = r["parsed"]
        self.assertEqual((p["dpi"], p["stage"], p["crc"]), ([400, 600, 1600, 3200, 6400], 1, True))
        self.assertEqual([(b["kind"], b.get("key")) for b in p["buttons"][3:]], [("key", 9), ("key", 8)])
        self.assertEqual([b["raw"] for b in p["buttons"][:3]], ["80010001", "80010002", "80010004"])
        base0 = rg.parse_slot(self.dev.sec[1])
        self.assertEqual(base0["dpi"], [400, 800, 1600, 3200, 6400])   # the other slots never change

    def test_bad_input_changes_nothing(self):
        before = dict(self.dev.sec)
        for req in ({"slot": 1, "dpis": [100, 200]}, {"slot": 1, "buttons": [{"index": 1, "kind": "macro"}]}, {"slot": 7}):
            r = rg.slot_write(None, req)
            self.assertFalse(r["ok"], req)
        self.assertEqual(self.dev.sec, before)

    def test_old_single_field_writes_still_only_touch_that_field(self):
        r = rg.slot_write(None, {"slot": 0, "stage": 3})
        self.assertTrue(r["ok"])
        a, b = rg.parse_slot(self.dev.sec[1]), None
        self.assertEqual((a["stage"], a["dpi"][1]), (3, 800))


class SettingsKeepRuleChanges(unittest.TestCase):
    def test_own_profile_survives_and_is_clamped(self):
        rule = {"name": "Acme Arena", "match": "acmearena", "slot": 2,
                "cfg": {"dpi": [400, 630, 1600, 3200, 99999], "stage": 1, "rate": 2, "buttons": {"3": {"kind": "key", "mod": 0, "key": 9}, "9": {"kind": "key", "mod": 0, "key": 1}, "1": {"kind": "macro"}}}}
        out = rg.clean({"apps": [rule]})["apps"][0]
        self.assertNotIn("profile", out)
        self.assertEqual(out["slot"], 4)   # always its own onboard slot
        self.assertEqual(out["cfg"]["dpi"], [400, 650, 1600, 3200, 25600])
        self.assertEqual((out["cfg"]["stage"], out["cfg"]["rate"]), (1, 2))
        self.assertEqual(sorted(out["cfg"]["buttons"]), ["0", "1", "2", "3", "4"])
        self.assertEqual(out["cfg"]["buttons"]["3"], {"kind": "key", "mod": 0, "key": 9})
        self.assertEqual(out["cfg"]["buttons"]["0"], {"kind": "mouse", "name": "left"})

    def test_new_profile_defaults(self):
        out = rg.clean({"apps": [{"name": "X", "match": "x"}]})["apps"][0]
        c = out["cfg"]
        self.assertEqual((c["dpi"], c["stage"], c["rate"]), ([800] * 5, 0, 1))
        self.assertEqual([c["buttons"][str(i)]["name"] for i in range(5)], ["left", "right", "middle", "back", "forward"])

    def test_old_rule_with_a_base_is_kept_for_a_one_time_copy(self):
        out = rg.clean({"apps": [{"name": "X", "match": "x", "profile": 2}]})["apps"][0]
        self.assertEqual(out["profile"], 2)
        self.assertEqual((out["cfg"]["dpi"], out["cfg"]["stage"]), (None, -1))


if __name__ == "__main__":
    unittest.main()
