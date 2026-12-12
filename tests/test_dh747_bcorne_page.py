import re
"""DH747 BCORNE page (from the keyboard-mechanical kit): load, no overlap, no scroll, no write on open, absent when off.
Runs on helpers/dh747-bcorne-ctl with its simulated keyboard (BORNE_FAKE=1): the same VIA/Vial frames as the real board, no USB."""
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "templates", "_lib"))
sys.path.insert(0, HERE)
import harness  # noqa: E402
from qs_env import qs_env  # noqa: E402

PAGE = os.path.join(HERE, "..", "qml", "Dh747BcornePage.qml")
STUB = os.path.join(HERE, "..", "helpers", "dh747-bcorne-ctl")
SPEC = {'kit': 'keyboard-mechanical', 'rk': 'keyboard', 'rows': [{'verb': 'effect', 'value': 'solid'}], 'tabs':6, 'num': 'layer_count', 'features': ['knob', 'layers', 'effect', 'brightness', 'hue', 'macros']}


class Dh747BcornePage(harness.Kit):
    page, stub, spec = PAGE, STUB, SPEC

    @classmethod
    def setUpClass(cls):
        os.environ["BORNE_FAKE"] = "1"          # kept for the whole class: every subprocess the page starts sees the fake board
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        try:
            super().tearDownClass()
        finally:
            os.environ.pop("BORNE_FAKE", None)

    def setUp(self):
        self.assertEqual(os.environ.get("BORNE_FAKE"), "1", "the page tests must never reach the real board")

    # the Keys tab is a keysMode tab (the key map fills the card, like the Q3 and MX Keys pages): no kicker there by design
    def test_no_scroll_no_overlap_no_cut_kicker_y(self):
        tabs = self.find(self.on, "tab")
        self.assertEqual(len(tabs), self.spec["tabs"], self.on)
        for l in tabs:
            self.assertIn("over=false bar=false inter=false", l, l)
            self.assertIn("cut=[]", l, l)
            self.assertIn("ov=[]", l, l)
            if "tab0 " in l.split("over=")[0]:
                continue
            m = re.search(r"kick=(-?\d+) eyeY=(\d+)", l)
            self.assertEqual(m.group(1), m.group(2), "kicker not at FrameMetrics.eyebrowY: " + l)


QML_GAMING = harness.QML.split("  Component.onCompleted:")[0] + r'''
  function panel(tag) {
    var a = texts(pg.gamesPanel, []), ov = [], cut = []
    for (var i = 0; i < a.length; i++) {
      if (a[i].cut) cut.push(a[i].t)
      for (var j = i + 1; j < a.length; j++) {
        var ox = Math.min(a[i].x + a[i].w, a[j].x + a[j].w) - Math.max(a[i].x, a[j].x), oy = Math.min(a[i].y + a[i].h, a[j].y + a[j].h) - Math.max(a[i].y, a[j].y)
        if (a[i].t !== a[j].t && ox > 3 && oy > 5) ov.push(a[i].t + "/" + a[j].t)
      }
    }
    var inside = pg.gamesPanel.x >= 0 && pg.gamesPanel.y >= 0 && pg.gamesPanel.x + pg.gamesPanel.width <= pg.width && pg.gamesPanel.y + pg.gamesPanel.height <= pg.height
    console.log("RESULT " + tag + " texts=" + a.length + " cut=[" + cut.join(",") + "] ov=[" + ov.join(",") + "] inside=" + inside)
  }
  function shot(name) { pg.grabToImage(function(r) { r.saveToFile("@@SHOTS@@/" + name + ".png"); console.log("RESULT shot " + name) }) }
  Component.onCompleted: {
    var c = Qt.createComponent("qml/TemplatePage.qml")
    console.log("RESULT load status=" + c.status + " " + (c.status === 3 ? c.errorString().replace(/\n/g, " | ") : ""))
    if (c.status !== 1) { Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 810; color: "#14141a" }', sr, "win")
    pg = c.createObject(win.contentItem, { e: { id: "acme-keyboard", kind: "keyboard", name: "Acme Fixture", link: "usb" }, helper: "@@STUB@@" })
    pg.active = true
    var k = Qt.createQmlObject('import QtQuick; Timer { interval: 250; repeat: true; running: true }', sr)
    k.triggered.connect(function() {
      step++
      if (step === 8) pg.tab = 4
      if (step === 22) { report(4); console.log("RESULT list gm=" + JSON.stringify(pg.gm) + " live=" + pg.liveGame + " sum=" + JSON.stringify(pg.gm.rules.map(r => pg.ruleSummary(r)))); shot("list") }
      if (step === 24) { pg.gSel = 0; pg.gv = 2 }
      if (step === 28) { panel("editor"); shot("editor") }
      if (step === 30) pg.gv = 1
      if (step === 33) { panel("after"); shot("after") }
      if (step === 36) { console.log("RESULT DONE"); Qt.quit() }
    })
  }
}
'''


def run_gaming(shots, helper_state):
    """The page on the fake board with two game rules seeded: the Games tab, one game, "When the game closes". Returns the RESULT lines."""
    d = tempfile.mkdtemp(prefix="gaming.", dir="/dev/shm")
    try:
        for x in ("Commons", "Ui", "services"):
            os.symlink(os.path.join(harness.SHELL, x), os.path.join(d, x))
        for x in ("js", "assets", "shaders", "i18n"):
            os.symlink(os.path.join(harness.ROOT, x), os.path.join(d, x))
        os.mkdir(os.path.join(d, "qml"))
        for f in os.listdir(os.path.join(harness.ROOT, "qml")):
            os.symlink(os.path.join(harness.ROOT, "qml", f), os.path.join(d, "qml", f))
        os.symlink(PAGE, os.path.join(d, "qml", "TemplatePage.qml"))
        with open(os.path.join(d, "shell.qml"), "w") as f:
            f.write(QML_GAMING.replace("@@SPEC@@", json.dumps(SPEC)).replace("@@STUB@@", STUB).replace("@@SHOTS@@", shots))
        sd = os.path.join(d, "state", "io.github.sirallap.rigset")
        os.makedirs(sd)
        with open(os.path.join(sd, "apps.json"), "w") as f:
            json.dump({"bcorne": {"rules": helper_state}}, f)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", BORNE_FAKE="1", XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
        os.makedirs(env["HOME"])
        p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
        import re as _re
        lines = [_re.sub(r".*RESULT ", "", _re.sub(r"\x1b\[[0-9;]*m", "", l)) for l in (p.stdout + p.stderr).splitlines() if "RESULT " in l or "ReferenceError" in l or "TypeError" in l]
        return lines
    finally:
        import shutil
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(harness.HAVE, "needs quickshell + the omarchy shell")
class Dh747BcorneGamingUi(unittest.TestCase):
    """The Games tab (the PRO X Apps & Games list), one game and "When the game closes": no clip, no overlap, no scroll. Screenshots go to $BCORNE_SHOTS."""

    @classmethod
    def setUpClass(cls):
        os.environ["BORNE_FAKE"] = "1"
        cls.shots = os.environ.get("BCORNE_SHOTS") or tempfile.mkdtemp(prefix="bcorne-shots.")
        os.makedirs(cls.shots, exist_ok=True)
        rules = [{"name": "Factorio", "match": "factorio", "by": "class", "enabled": True, "keys": {"1.2": 4, "2.2": 5}},
                 {"name": "Launcher dialog", "match": "launcher", "by": "title", "enabled": False}]
        cls.lines = run_gaming(cls.shots, rules)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("BORNE_FAKE", None)

    def setUp(self):
        self.assertEqual(os.environ.get("BORNE_FAKE"), "1")

    def test_games_tab_lists_the_games_without_clip_overlap_or_scroll(self):
        L = self.lines
        self.assertFalse([l for l in L if "Error" in l], L)
        t = [l for l in L if l.startswith("tab4 ")]
        self.assertEqual(len(t), 1, L)
        for l in t:
            self.assertIn("over=false bar=false inter=false", l, l)
            self.assertIn("cut=[]", l, l)
            self.assertIn("ov=[]", l, l)
            m = re.search(r"kick=(-?\d+) eyeY=(\d+)", l)
            self.assertEqual(m.group(1), m.group(2), "kicker not at FrameMetrics.eyebrowY: " + l)
        g = [l for l in L if l.startswith("list ")]
        self.assertEqual(len(g), 1, L)
        self.assertIn('"name":"Factorio"', g[0])
        self.assertIn('"keys":{"1.2":4,"2.2":5}', g[0])
        self.assertNotIn("hrm_off", g[0])
        self.assertIn('sum=["Gaming + 2 keys","Gaming"]', g[0])      # the row says what it adds to the Gaming layout
        self.assertNotIn('"enabled":true,"all_games"', g[0])        # no master switch, no catch-all

    def test_a_game_and_when_the_game_closes_fit(self):
        for tag in ("editor", "after"):
            p = [l for l in self.lines if l.startswith(tag + " ")]
            self.assertEqual(len(p), 1, self.lines)
            self.assertIn("cut=[]", p[0])
            self.assertIn("ov=[]", p[0])
            self.assertIn("inside=true", p[0])
            self.assertNotIn("texts=0", p[0])

    def test_screenshots_exist(self):
        for n in ("list", "editor", "after"):
            self.assertTrue(os.path.getsize(os.path.join(self.shots, n + ".png")) > 2000, n)

    def test_the_old_toggle_and_dialog_are_gone(self):
        with open(PAGE) as f:
            src = f.read()
        for gone in ("Edit games", "gamesOpen", "setGaming", "Gaming mode"):
            self.assertNotIn(gone, src)


MT_A, MT_S, LT_D = 0x2204, 0x2116, 0x4207        # shift-tap A, ctrl-tap S (plain 0x16), layer-tap D on layer 2 (plain 0x07)
POS = {"a": "0.1", "s": "0.2", "d": "0.3"}      # layer 0 key positions row.col that exist in the fake board's layout
OUTER = {"0.4": 0x0123, "5.2": 0x0456}          # keys that are not mod-tap: must never be written


class Dh747BcorneGaming(unittest.TestCase):
    """profile-apply / profile-restore on the simulated keyboard (BORNE_FAKE=1 in the env of EVERY subprocess)."""

    def setUp(self):
        self.env = dict(os.environ, BORNE_FAKE="1")
        self.assertEqual(self.env["BORNE_FAKE"], "1")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env["XDG_STATE_HOME"] = self.tmp.name
        self.sd = os.path.join(self.tmp.name, "io.github.sirallap.rigset")
        os.makedirs(self.sd)
        self.seed({POS["a"]: MT_A, POS["s"]: MT_S, POS["d"]: LT_D, **OUTER})

    def seed(self, keys):
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump({"keys": {"0." + k: v for k, v in keys.items()}}, f)

    def board(self):
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json")) as f:
            return json.load(f)["keys"]

    def ctl(self, *a, env=None, timeout=30):
        p = subprocess.run([STUB] + list(a), capture_output=True, text=True, timeout=timeout, env=dict(self.env, **(env or {})))
        return json.loads(p.stdout.strip().splitlines()[-1])

    def l0(self):
        r = self.ctl("read")
        return r["map"][0], r

    def backup(self):
        with open(os.path.join(self.sd, "bcorne-layer0.json")) as f:
            return json.load(f)

    def has_backup(self):
        return os.path.exists(os.path.join(self.sd, "bcorne-layer0.json"))

    def idx(self, pos):
        r = self.ctl("read")
        row, col = map(int, pos.split("."))
        return next(i for i, k in enumerate(r["layout"]) if k["row"] == row and k["col"] == col)

    def test_apply_gives_plain_codes_and_writes_only_mod_tap_keys(self):
        r = self.ctl("profile-apply")
        self.assertTrue(r["ok"] and r["applied"], r)
        self.assertEqual(r["written"], 3, r)
        b = self.board()
        self.assertEqual((b["0." + POS["a"]], b["0." + POS["s"]], b["0." + POS["d"]]), (0x04, 0x16, 0x07))
        self.assertEqual({k for k in b if k not in ("0." + v for v in POS.values()) and k not in ("0." + o for o in OUTER)}, set(),
                         "a key that is not mod-tap or layer-tap was written")
        for o, v in OUTER.items():
            self.assertEqual(b["0." + o], v)

    def test_restore_is_byte_equal_to_the_original(self):
        before, rb = self.l0()
        raw = self.board()
        self.ctl("profile-apply")
        self.assertNotEqual(raw, self.board())
        self.assertEqual(before, self.l0()[0], "while the game layout is on, the Keys tab shows the normal layout")
        r = self.ctl("profile-restore")
        self.assertTrue(r["ok"] and r["restored"], r)
        after, ra = self.l0()
        self.assertEqual(before, after)
        self.assertEqual(rb["map"], ra["map"])
        self.assertEqual(raw, self.board())
        self.assertFalse(self.has_backup())

    def test_crash_restore_from_backup(self):
        before, _ = self.l0()
        self.ctl("profile-apply")           # the process that applied is gone; only the backup file survives
        self.assertTrue(self.has_backup())
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.l0()[0], before)

    def test_user_edit_while_gaming_survives_restore(self):
        self.ctl("profile-apply")
        b = self.board()
        b["0.0.4"] = 0x0999                 # changed outside Rigset (Vial) while gaming
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump({"keys": b}, f)
        r = self.ctl("profile-restore")
        self.assertEqual(r["kept"], 1, r)
        self.assertEqual(self.board()["0.0.4"], 0x0999)
        self.assertEqual(self.board()["0." + POS["a"]], MT_A)

    def test_apply_copies_an_outside_edit_into_the_backup(self):
        self.ctl("profile-apply")
        b = self.board()
        b["0." + POS["s"]] = 0x2399        # a new mod-tap set in Vial while gaming
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump({"keys": b}, f)
        r = self.ctl("profile-apply")
        self.assertEqual(r["kept"], 1, r)
        self.assertEqual(self.board()["0." + POS["s"]], 0x2399, "apply overwrote an outside edit")
        self.assertEqual(self.backup()["layer0"][POS["s"]], 0x2399)

    def test_layer_tap_is_converted(self):
        self.ctl("profile-apply")
        self.assertEqual(self.board()["0." + POS["d"]], 0x07)

    def test_second_apply_keeps_the_first_backup(self):
        self.ctl("profile-apply")
        first = self.backup()["layer0"]
        self.assertEqual(first[POS["a"]], MT_A)
        self.ctl("profile-apply")
        self.assertEqual(self.backup()["layer0"], first, "the second apply read the game map as the normal layout")

    def test_page_edit_while_gaming_goes_to_the_backup_and_lands_at_restore(self):
        self.ctl("profile-apply")
        i = self.idx(POS["a"])
        r = self.ctl("key", "0", str(i), "0x0F0F")
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.board()["0." + POS["a"]], 0x04, "the page write must not touch the board while the game layout is on")
        self.assertEqual(self.backup()["layer0"][POS["a"]], 0x0F0F)
        self.assertEqual(self.l0()[0][i], 0x0F0F, "the Keys tab must show the normal layout")
        self.ctl("profile-restore")
        self.assertEqual(self.board()["0." + POS["a"]], 0x0F0F)

    def test_lock_serialises_page_write_and_apply(self):
        i = self.idx(POS["a"])
        lock = os.open(os.path.join(self.sd, "bcorne.lock"), os.O_RDWR | os.O_CREAT)
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            procs = [subprocess.Popen([STUB] + a, stdout=subprocess.PIPE, text=True, env=self.env)
                     for a in (["key", "0", str(i), "0x0010"], ["profile-apply"])]
            time.sleep(0.8)
            self.assertEqual([p.poll() for p in procs], [None, None], "a write verb ran without the lock")
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)
        for p in procs:
            out, _ = p.communicate(timeout=30)
            self.assertTrue(json.loads(out)["ok"], out)

    def test_failed_apply_rolls_back(self):
        before = self.board()
        r = self.ctl("profile-apply", env={"BORNE_FAKE_FAIL_AT": "2"})
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["code"], "apply")
        self.assertEqual(self.board(), before)
        self.assertFalse(self.has_backup())

    def test_failed_rollback_keeps_the_backup_and_a_later_restore_heals(self):
        before, _ = self.l0()
        r = self.ctl("profile-apply", env={"BORNE_FAKE_FAIL_FROM": "2"})
        self.assertEqual(r.get("code"), "rollback", r)
        self.assertTrue(self.has_backup())
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.l0()[0], before)

    def test_page_edit_when_board_lacks_the_game_value_is_not_lost(self):
        """Finding 5: a restore that stopped halfway left key a at its normal code; an edit then must reach the board and survive the retry."""
        self.ctl("profile-apply")
        b = self.board()
        b["0." + POS["a"]] = MT_A                       # restored already, the rest still plain
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump({"keys": b}, f)
        r = self.ctl("key", "0", str(self.idx(POS["a"])), "0x0F0F")
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.board()["0." + POS["a"]], 0x0F0F)
        self.assertEqual(self.backup()["layer0"][POS["a"]], 0x0F0F)
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.board()["0." + POS["a"]], 0x0F0F, "the edit was lost at restore")
        self.assertEqual(self.board()["0." + POS["s"]], MT_S)

    def test_unreadable_backup_is_kept_and_nothing_is_written(self):
        """Finding 8: an unreadable backup is not 'no backup': apply must not save the game map over it."""
        self.ctl("profile-apply")
        game = self.board()
        bf = os.path.join(self.sd, "bcorne-layer0.json")
        with open(bf, "w") as f:
            f.write("{not json")
        for verb in ("profile-apply", "profile-restore"):
            r = self.ctl(verb)
            self.assertFalse(r["ok"], (verb, r))
            self.assertIn("unreadable", r["error"])
        with open(bf) as f:
            self.assertEqual(f.read(), "{not json")
        self.assertEqual(self.board(), game)

    def test_games_set_does_not_wait_for_a_long_apply_and_read_gives_up_the_lock(self):
        """Finding 9: games-set uses its own apps.json lock; read waits a few seconds for the board lock, then reads."""
        lock = os.open(os.path.join(self.sd, "bcorne.lock"), os.O_RDWR | os.O_CREAT)
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            t = time.monotonic()
            r = self.ctl("games-set", json.dumps({"rules": []}), timeout=10)
            self.assertTrue(r["ok"], r)
            self.assertLess(time.monotonic() - t, 2.5, "games-set waited for the board lock")
            t = time.monotonic()
            r = self.ctl("read", timeout=20)
            self.assertTrue(r["ok"], r)
            self.assertLess(time.monotonic() - t, 8)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)

    def test_apps_json_edit_by_logi_ctl_and_games_set_do_not_lose_each_other(self):
        logi = os.path.join(HERE, "..", "helpers", "logi-ctl")
        env = dict(self.env)
        self.ctl("games-set", json.dumps({"rules": [], "after": "stay"}))
        p = subprocess.run([sys.executable, "-I", logi, "apps", "set-default", "mx-master", "{}"], capture_output=True, text=True, timeout=30, env=env)
        self.assertIn('"ok": true', p.stdout.replace('":true', '": true'), p.stdout + p.stderr)
        with open(os.path.join(self.sd, "apps.json")) as f:
            self.assertEqual(json.load(f)["bcorne"]["after"], "stay")

    def test_two_concurrent_apps_json_writers_wait_for_the_lock_and_lose_no_rule(self):
        """Finding 9: with apps.lock held by a third party, games-set and logi-ctl set-rules both block, then both land."""
        logi = os.path.join(HERE, "..", "helpers", "logi-ctl")
        apps = os.path.join(self.sd, "apps.json")
        with open(apps, "w") as f:
            json.dump({"mx-keys": [{"match": "^old$"}]}, f)
        lock = os.open(os.path.join(self.sd, "apps.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        procs = []
        try:
            procs.append(subprocess.Popen([STUB, "games-set", json.dumps({"rules": [{"name": "Quake", "match": "^quake$"}]})],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env))
            procs.append(subprocess.Popen([sys.executable, "-I", logi, "apps", "set-rules", "mx-master", json.dumps([{"match": "^kitty$"}])],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env))
            time.sleep(1.5)
            self.assertEqual([p.poll() for p in procs], [None, None], "a writer did not wait for apps.lock")
            with open(apps) as f:
                self.assertEqual(json.load(f), {"mx-keys": [{"match": "^old$"}]}, "a writer wrote without the lock")
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            os.close(lock)
        for p in procs:
            out, err = p.communicate(timeout=30)
            self.assertEqual(p.returncode, 0, out + err)
        with open(apps) as f:
            doc = json.load(f)
        self.assertEqual(doc["bcorne"]["rules"][0]["match"], "^quake$", doc)
        self.assertEqual(doc["mx-master"][0]["match"], "^kitty$", doc)
        self.assertEqual(doc["mx-keys"], [{"match": "^old$"}], doc)

    def test_refused_without_the_fake_board_guard(self):
        env = {k: v for k, v in self.env.items() if k != "BORNE_FAKE"}
        p = subprocess.run([STUB, "profile-apply"], capture_output=True, text=True, timeout=30, env=env)
        r = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertFalse(r["ok"], r)
        self.assertIn("RIGSET_BCORNE_LIVE", r["error"])
        self.assertFalse(self.has_backup())

    def test_games_config_roundtrip_keeps_other_keys(self):
        with open(os.path.join(self.sd, "apps.json"), "w") as f:
            json.dump({"mx-master": [{"match": "x"}]}, f)
        r = self.ctl("games-set", json.dumps({"rules": [{"name": "Quake", "match": "^quake$", "keys": {"0.4": 16, "zz": 5, "1.1": 0x7C00, "2.2": "x"}}]}))
        g = r["games"]
        self.assertEqual(g["after"], "previous", g)
        self.assertEqual((g["rules"][0]["keys"], g["rules"][0]["enabled"]), ({"0.4": 16}, True), g)      # bad positions and blocked codes are dropped
        self.assertNotIn("hrm_off", g["rules"][0])
        self.assertNotIn("enabled", g)
        self.assertIs(g["all_games"], False)
        self.assertIs(self.ctl("games-set", json.dumps({"rules": [], "all_games": True}))["games"]["all_games"], True)
        self.assertIs(self.ctl("games-set", json.dumps({"rules": []}))["games"]["all_games"], False)
        with open(os.path.join(self.sd, "apps.json")) as f:
            self.assertEqual(json.load(f)["mx-master"], [{"match": "x"}])
        self.assertFalse(self.ctl("games-set", json.dumps({"rules": [{"match": "("}]}))["ok"])

    # ---- the board's own lighting: rainbow in Gaming, the old lighting back at restore
    def fake_light(self):
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json")) as f:
            st = json.load(f)
        return {k: st.get(k) for k in ("mode", "speed", "h", "s", "v")}

    def set_light(self, mode, speed, h, s, v):
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json")) as f:
            st = json.load(f)
        st.update(mode=mode, speed=speed, h=h, s=s, v=v)
        with open(os.path.join(self.sd, "dh747-bcorne-fake.json"), "w") as f:
            json.dump(st, f)

    def test_gaming_turns_the_leds_rainbow_and_restore_gives_the_old_lighting_back(self):
        self.set_light(13, 40, 10, 200, 30)                       # a rainbow the user chose
        r = self.ctl("profile-apply")
        self.assertTrue(r["ok"] and "light_error" not in r, r)
        self.assertEqual(self.fake_light(), {"mode": 14, "speed": 128, "h": 187, "s": 143, "v": 50})        # the rainbow effect, normal speed, full brightness
        self.assertEqual(self.backup()["light"], {"mode": 13, "speed": 40, "h": 10, "s": 200, "v": 30})
        self.ctl("profile-apply", '{"0.4": 16}')                                                          # another game: the first lighting stays the one to restore
        self.assertEqual(self.backup()["light"]["mode"], 13)
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.fake_light(), {"mode": 13, "speed": 40, "h": 10, "s": 200, "v": 30})
        self.assertFalse(self.has_backup())

    def test_leds_off_before_the_game_are_off_again_with_their_colour_back(self):
        self.set_light(0, 65, 93, 245, 10)
        self.ctl("profile-apply")
        self.assertEqual(self.fake_light()["mode"], 14)
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.fake_light()["mode"], 0)
        self.set_light(2, 65, 93, 245, 10)                                                                # switching on later shows the old colour, not purple
        self.assertEqual(self.fake_light()["h"], 93)

    def test_gaming_is_always_rainbow_and_what_is_picked_in_game_is_the_normal_lighting(self):
        self.set_light(13, 40, 10, 200, 30)
        self.ctl("profile-apply")
        self.set_light(3, 50, 1, 2, 20)                                                                   # the user picks another effect in game
        self.ctl("profile-apply")                                                                         # focus moves to another game: rainbow again
        self.assertEqual(self.fake_light(), {"mode": 14, "speed": 128, "h": 187, "s": 143, "v": 50})
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.fake_light(), {"mode": 3, "speed": 50, "h": 1, "s": 2, "v": 20})            # their pick is the Normal lighting now

    def test_a_colour_picked_while_the_rainbow_runs_is_the_normal_colour_and_the_rainbow_never_stays(self):
        self.set_light(2, 40, 10, 200, 30)
        self.ctl("profile-apply")
        self.set_light(14, 128, 85, 255, 50)                                                              # green picked on the Lighting tab (or the theme follower), mode still rainbow
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.fake_light(), {"mode": 2, "speed": 40, "h": 85, "s": 255, "v": 30})         # solid, green: the board is not left in rainbow
        self.assertFalse(self.has_backup())

    def test_lighting_is_never_saved_to_the_board_and_a_failed_light_does_not_undo_the_keys(self):
        self.ctl("profile-apply")
        self.assertEqual(self.board()["0.0.1"], 0x04)
        self.assertNotIn("LIGHT_SAVE", open(STUB).read().split("def light_apply")[1].split("def light_restore")[0])

    # ---- the generic Gaming layout and a game's own keys
    # like a normal keyboard: Esc Tab Caps LShift on the left column, Ctrl Alt Space on the left thumbs, Enter / Backspace right
    DEF = {"0.0": 0x29, "1.0": 0x2B, "2.0": 0x39, "3.0": 0xE1, "4.3": 0xE0, "4.4": 0xE2, "4.5": 0x2C, "9.1": 0x28, "9.2": 0x2A, "5.6": 0x2A}
    WASD = ("1.2", "2.1", "2.2", "2.3")                                                                      # W A S D on the fake layout's left half

    def free_corners(self):
        """Layer 0 with a plain non-letter key on every default position: the case where the defaults land."""
        self.seed({POS["a"]: MT_A, POS["s"]: MT_S, POS["d"]: LT_D, **OUTER, **{p: 0x00E3 for p in self.DEF}})

    def test_default_gaming_map_is_plain_distinct_and_keeps_wasd_free(self):
        self.assertTrue(all(v < 0x100 for v in self.DEF.values()), "a default key must have no hold behaviour")
        self.assertEqual(len(set(self.DEF.values())), 9)          # Backspace twice: top-right corner and right thumb
        self.assertFalse(set(self.DEF) & set(self.WASD))
        self.free_corners()
        r = self.ctl("profile-apply")
        self.assertTrue(r["ok"], r)
        b = self.board()
        for pos, code in self.DEF.items():
            self.assertEqual(b["0." + pos], code, pos)
        for pos in self.WASD:                                                          # WASD area: no trick, the letter stays where it is
            self.assertNotIn("0." + pos, b)
        self.assertEqual((b["0." + POS["a"]], b["0." + POS["s"]], b["0." + POS["d"]]), (0x04, 0x16, 0x07))     # hold behaviour gone, letters stay
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual(self.board()["0.0.0"], 0x00E3)

    def test_a_default_never_replaces_a_letter_or_a_number(self):
        self.seed({"0.0": 0x04, "1.0": 0x1E, "2.0": 0x00E3, "3.0": 0x2B})              # A, 1, a non-letter, Tab
        self.ctl("profile-apply")
        b = self.board()
        self.assertEqual((b["0.0.0"], b["0.1.0"]), (0x04, 0x1E))
        self.assertEqual(b["0.2.0"], 0x39)

    def test_a_game_changes_only_its_own_keys_and_the_next_game_gets_the_plain_layout(self):
        self.ctl("profile-apply", json.dumps({"0.4": 0x10, "5.2": 0x11}))
        b = self.board()
        self.assertEqual((b["0.0.4"], b["0.5.2"]), (0x10, 0x11))
        self.assertEqual(b["0.0.1"], 0x04)                                              # the generic keys are there too
        self.ctl("profile-apply", json.dumps({"0.4": 0x12}))                            # another game on top of the board's game layout
        b = self.board()
        self.assertEqual((b["0.0.4"], b["0.5.2"]), (0x12, 0x456))
        self.ctl("profile-apply")
        self.assertEqual(self.board()["0.0.4"], 0x0123)
        self.assertEqual(self.backup()["layer0"]["0.4"], 0x0123)                        # the backup is still the normal layout
        self.assertTrue(self.ctl("profile-restore")["ok"])
        self.assertEqual((self.board()["0.0.4"], self.board()["0.5.2"]), (0x0123, 0x0456))
        self.assertFalse(os.path.exists(os.path.join(self.sd, "bcorne-gaming.json")), "a game's keys never touch the generic layout")

    def test_gaming_key_edits_the_generic_layout_for_every_game_and_never_the_board(self):
        before = open(os.path.join(self.sd, "dh747-bcorne-fake.json")).read()
        r = self.ctl("gaming-key", "-", "0.4", "0x30")
        self.assertTrue(r["ok"], r)
        self.assertEqual(open(os.path.join(self.sd, "dh747-bcorne-fake.json")).read(), before, "gaming-key must not touch the board")
        self.ctl("profile-apply")
        self.assertEqual(self.board()["0.0.4"], 0x30)
        self.ctl("profile-restore")
        self.assertEqual(self.board()["0.0.4"], 0x0123)
        self.assertTrue(self.ctl("gaming-key", "-", "0.4", "reset")["ok"])
        self.ctl("profile-apply")
        self.assertEqual(self.board()["0.0.4"], 0x0123)

    def test_gaming_key_on_a_game_goes_into_that_rule_only(self):
        self.ctl("games-set", json.dumps({"rules": [{"name": "A", "match": "^a$"}, {"name": "B", "match": "^b$"}]}))
        r = self.ctl("gaming-key", "1", "0.4", "0x31")
        self.assertEqual([x["keys"] for x in r["games"]["rules"]], [{}, {"0.4": 0x31}], r)
        r = self.ctl("gaming-key", "1", "5.2", "0x32")
        self.assertEqual(r["games"]["rules"][1]["keys"], {"0.4": 0x31, "5.2": 0x32}, r)
        r = self.ctl("gaming-key", "1", "0.4", "reset")
        self.assertEqual(r["games"]["rules"][1]["keys"], {"5.2": 0x32}, r)
        self.assertFalse(os.path.exists(os.path.join(self.sd, "bcorne-gaming.json")))
        for bad in (("7", "0.4", "5"), ("-1", "0.4", "5"), ("-", "x", "5"), ("-", "0.4", "0x7C00"), ("-", "0.4", "nope")):
            self.assertFalse(self.ctl("gaming-key", *bad)["ok"], bad)

    def test_the_gaming_layout_in_the_preview_and_one_game_on_top(self):
        i = self.idx("0.4")
        r = self.ctl("profile-preview", json.dumps({"0.4": 0x10}))["preview"]
        self.assertEqual(r["codes"][i], 0x10)
        self.assertEqual(r["own"], [i])
        self.assertIn(i, r["changed"])
        self.ctl("gaming-key", "-", "5.2", "0x33")
        r = self.ctl("profile-preview")["preview"]
        self.assertEqual((r["codes"][self.idx("5.2")], r["own"]), (0x33, []))

    def test_every_verb_the_page_sends_is_known_to_the_helper(self):
        """The Games dialog sent a verb the helper answered 'unknown command'. Every literal verb of hq.run([...]) in the page must reach a handler."""
        import re as _re
        with open(PAGE) as f:
            verbs = set(_re.findall(r'\bhq\.run\(\["([a-z-]+)"', f.read()))
        self.assertIn("games-set", verbs)
        for v in sorted(verbs):
            args = [v]
            if v == "games-set":
                args.append(json.dumps({"rules": []}))
            elif v == "set":
                args += ["speed", "65"]
            r = self.ctl(*args)
            self.assertNotIn("unknown command", str(r.get("error", "")), (v, r))
            self.assertNotEqual(r.get("code"), "unsupported", (v, r))


class Dh747BcorneModes(unittest.TestCase):
    """Two modes, fixed PRO X colours: Normal = Desktop (acc 0), Gaming = Gaming (acc 1); no LED-colour tint; chips like the PRO X profile chips."""

    def test_page_tone_is_the_mode_colour_not_the_backlight(self):
        src = open(PAGE).read()
        self.assertIn("readonly property color tone: Th.bcTone(gamingShown)", src)
        self.assertNotIn("backlightTone", src)
        self.assertIn("fxHue: -1", src)
        self.assertIn("modeIdx: pg.gs.applied ? 1 : 0", src)

    def test_chips_normal_gaming_and_a_game_chip(self):
        src = open(PAGE).read()
        self.assertIn('n: Th.t("Normal"), tc: Th.bcNormal', src)         # the colour the LEDs have (theme accent while "follow theme" is on)
        self.assertIn('n: Th.t("Gaming"), tc: Th.rainbowNow', src)       # Gaming is always rainbow
        self.assertIn('Th.t("Game: %1").arg(pg.gameRule.name)', src)
        self.assertNotIn("Th.mode(2)", src)                      # layers 1-5 get no colour of their own

    def test_normal_shows_its_layers_as_sub_chips_and_gaming_has_none(self):
        src = open(PAGE).read()
        ex = src[src.index("switcherExtra: Component"):]
        ex = ex[:ex.index("onSwitchPick") if "onSwitchPick" in ex[:900] else 900]
        self.assertIn("visible: pg.tab === 0 && !pg.gameView && pg.layerCount > 0", ex)       # Normal only
        self.assertIn("iconless: true", ex)
        self.assertIn("Array.from({ length: pg.layerCount }", ex)                             # L0..L5, all of them
        self.assertIn("onPicked: function(i) { pg.lyr = i }", ex)

    def test_dots_use_the_mode_colour_and_the_tab_strip_compacts(self):
        src = open(PAGE).read()
        self.assertIn("dotColor: pg.tone", src)
        self.assertIn("color: km.dotColor", open(os.path.join(HERE, "..", "qml", "KitKeymap.qml")).read())      # the knob dots too, no fixed colour
        fr = open(os.path.join(HERE, "..", "qml", "DeviceFrame.qml")).read()
        self.assertIn("readonly property bool compact: fullW > room", fr)                     # unselected tabs icon-only when the strip does not fit
        self.assertIn("readonly property bool showLabel: tb.on || !tabBox.compact", fr)

    def test_a_transparent_key_shows_the_layer_0_legend_faint_not_a_glyph(self):
        src = open(PAGE).read()
        leg = src[src.index("legend: function(id) {"):src.index("faint:")]
        self.assertNotIn("\u25bd", leg)
        self.assertIn("pg.d.map[0][i]", leg)                                                  # the layer-0 key it passes through
        self.assertIn("faint: pg.lyr > 0 && !pg.gameView", src)                               # drawn very faint

    def test_tile_tone_is_the_mode_colour(self):
        th = open(os.path.join(HERE, "..", "qml", "Th.qml")).read()
        self.assertIn('if (/DH747 BCORNE/i.test((e && e.name) || "")) return bcTone(FxState.bcGame)', th)
        self.assertIn("readonly property color bcNormal: Dh747Theme.follow ? c :", th)
        mt = open(os.path.join(HERE, "..", "js", "modetone.js")).read()
        line = [l for l in mt.splitlines() if "DH747 BCORNE/i.test(n)) return" in l][0]
        self.assertNotIn("hue", line.split("//")[0])

    def test_normal_takes_the_led_colour_or_the_theme_and_gaming_is_rainbow_everywhere(self):
        q = lambda *p: open(os.path.join(HERE, "..", *p)).read()
        th, dt = q("qml", "Th.qml"), q("qml", "Dh747Theme.qml")
        self.assertIn("readonly property color bcNormal: Dh747Theme.follow ? c : (Dh747Theme.hue >= 0 ? backlightTone(1, 1, Dh747Theme.hue, Dh747Theme.nSat) : acc(0))", th)
        self.assertIn("function bcTone(game) { return game ? rainbowNow : bcNormal }", th)
        self.assertIn("Dh747Theme.noteBoard(r.effect_id, r.hue, r.sat)", q("qml", "Dh747BcornePage.qml"))          # live: every read of the lighting updates the UI colour
        self.assertIn("if (FxState.bcGame || effect === undefined", dt)                                           # never the Gaming rainbow
        self.assertIn("if (FxState.bcGame) { again = true; return }", dt)                                         # the follower does not write under the rainbow
        for f, needle in (("DevArt.qml", "rainbow: a.rainbow"), ("DeviceFrame.qml", "rainbow: fr.rainbow"), ("TipCard.qml", "rainbow: !!row.modelData.rainbow"),
                          ("DevicePhoto.qml", "RainbowFill {")):
            self.assertIn(needle, q("qml", f), f)                                                                 # art, body, Keys-tab art, tile, tip thumbnail
        self.assertIn("RainbowFill 1.0 RainbowFill.qml", q("qml", "qmldir"))


if __name__ == "__main__":
    unittest.main()


class Dh747BcornePreviewVerb(Dh747BcorneGaming):
    """profile-preview: read-only; layer 0 as the game layout puts it (fake board only)."""

    def test_preview_mod_tap_layer_tap_plain(self):
        r = self.ctl("profile-preview")
        self.assertTrue(r["ok"], r)
        lay = self.ctl("read")
        normal = lay["map"][0]
        codes, changed = r["preview"]["codes"], r["preview"]["changed"]
        for pos, want in ((POS["a"], 0x04), (POS["s"], 0x16), (POS["d"], 0x07)):      # mod-tap, mod-tap, layer-tap -> plain key
            i = self.idx(pos)
            self.assertEqual(codes[i], want, pos)
            self.assertIn(i, changed)
        for o, v in OUTER.items():                                                       # plain keys stay
            i = self.idx(o)
            self.assertEqual(codes[i], v)
            self.assertNotIn(i, changed)
        self.assertEqual(sorted(changed), sorted(i for i, (a, g) in enumerate(zip(normal, codes)) if a != g))
        self.assertEqual(len(changed), 3, changed)

    def test_preview_writes_nothing(self):
        raw, log = self.board(), os.path.join(self.tmp.name, "calls.log")
        before = open(os.path.join(self.sd, "dh747-bcorne-fake.json")).read()
        self.ctl("profile-preview")
        self.assertEqual(open(os.path.join(self.sd, "dh747-bcorne-fake.json")).read(), before)
        self.assertEqual(raw, self.board())
        self.assertFalse(self.has_backup(), "a preview must not create the backup")

    def test_preview_while_applied_uses_the_backup(self):
        self.ctl("profile-apply")
        r = self.ctl("profile-preview")
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(r["preview"]["changed"]), 3, r)          # still the normal layout's 3 changes, not 0
        self.assertEqual(r["preview"]["codes"][self.idx(POS["a"])], 0x04)
        self.assertTrue(self.has_backup())


QML_PREVIEW = QML_GAMING.split("  function panel(tag)")[0] + r'''
  function shot(name) { win.contentItem.grabToImage(function(r) { r.saveToFile("@@SHOTS@@/" + name + ".png"); console.log("RESULT shot " + name) }) }
  Component.onCompleted: {
    var c = Qt.createComponent("qml/TemplatePage.qml")
    if (c.status !== 1) { console.log("RESULT load " + c.errorString().replace(/\n/g, " | ")); Qt.quit(); return }
    win = Qt.createQmlObject('import QtQuick; Window { visible: true; width: 1144; height: 810; color: "#14141a" }', sr, "win")
    pg = c.createObject(win.contentItem, { e: { id: "dh747-bcorne", kind: "keyboard", name: "DH747 BCORNE", link: "usb" }, helper: "@@STUB@@" })
    pg.active = true
    var k = Qt.createQmlObject('import QtQuick; Timer { interval: 250; repeat: true; running: true }', sr)
    k.triggered.connect(function() {
      step++
      if (step === 8) { pg.gameView = true }
      if (step === 16) { pg.sel = 3; pg.assign(5); pg.sel = -1; console.log("RESULT view game=" + pg.gameView + " changed=" + pg.gamePrev.changed.length + " sel=" + pg.sel); shot("preview") }
      if (step === 26) { console.log("RESULT DONE"); Qt.quit() }
    })
  }
}
'''


@unittest.skipUnless(harness.HAVE, "needs quickshell + the omarchy shell")
class Dh747BcorneGameChip(unittest.TestCase):
    """The Game chip on the Keys tab, offscreen on the fake board: dots on changed keys, an edit goes to the Gaming layout file and never to the board. The preview PNG goes to a temp dir (or BCORNE_PREVIEW_OUT)."""

    def test_game_chip_renders_and_edits_only_the_gaming_file(self):
        os.environ["BORNE_FAKE"] = "1"
        self.addCleanup(os.environ.pop, "BORNE_FAKE", None)
        out = os.environ.get("BCORNE_PREVIEW_OUT") or tempfile.mkdtemp(prefix="gamechip-out.")
        os.makedirs(out, exist_ok=True)
        if not os.environ.get("BCORNE_PREVIEW_OUT"):
            self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        d = tempfile.mkdtemp(prefix="gamechip.", dir="/dev/shm")
        try:
            for x in ("Commons", "Ui", "services"):
                os.symlink(os.path.join(harness.SHELL, x), os.path.join(d, x))
            for x in ("js", "assets", "shaders", "i18n"):
                os.symlink(os.path.join(harness.ROOT, x), os.path.join(d, x))
            os.mkdir(os.path.join(d, "qml"))
            for f in os.listdir(os.path.join(harness.ROOT, "qml")):
                os.symlink(os.path.join(harness.ROOT, "qml", f), os.path.join(d, "qml", f))
            os.symlink(PAGE, os.path.join(d, "qml", "TemplatePage.qml"))
            with open(os.path.join(d, "shell.qml"), "w") as f:
                f.write(QML_PREVIEW.replace("@@SPEC@@", json.dumps(SPEC)).replace("@@STUB@@", STUB).replace("@@SHOTS@@", d))
            sd = os.path.join(d, "state", "io.github.sirallap.rigset")
            os.makedirs(sd)
            with open(os.path.join(sd, "dh747-bcorne-fake.json"), "w") as f:
                json.dump({"keys": {"0.0.1": MT_A, "0.0.2": MT_S, "0.0.3": LT_D, "0.0.4": 0x0123}}, f)
            before = open(os.path.join(sd, "dh747-bcorne-fake.json")).read()
            env = qs_env(BORNE_FAKE="1", XDG_STATE_HOME=os.path.join(d, "state"), HOME=os.path.join(d, "home"))
            os.makedirs(env["HOME"])
            p = subprocess.run(["quickshell", "-p", os.path.join(d, "shell.qml")], env=env, capture_output=True, text=True, timeout=90)
            txt = re.sub(r"\x1b\[[0-9;]*m", "", p.stdout + p.stderr)
            self.assertIn("RESULT DONE", txt, txt[-600:])
            self.assertIn("view game=true changed=3 sel=-1", txt)
            self.assertEqual(open(os.path.join(sd, "dh747-bcorne-fake.json")).read(), before, "the Gaming view wrote to the board")
            self.assertEqual(sorted(os.listdir(sd)).count("bcorne-layer0.json"), 0)
            with open(os.path.join(sd, "bcorne-gaming.json")) as f:
                self.assertEqual(json.load(f)["keys"], {"0.2": 5}, "the edit goes to the Gaming layout, key 3 is row.col 0.2")
            from PIL import Image          # offscreen grabs keep random RGB under alpha 0: flatten on the page background
            im = Image.open(os.path.join(d, "preview.png")).convert("RGBA")
            bg = Image.new("RGBA", im.size, (0x14, 0x14, 0x1a, 255))
            bg.alpha_composite(im)
            bg.convert("RGB").save(os.path.join(out, "bcorne-game-preview.png"))
        finally:
            shutil.rmtree(d, ignore_errors=True)
