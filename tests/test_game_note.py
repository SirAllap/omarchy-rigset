"""One notification when a game gets or loses focus, for every device that changed (PRO X profile + BCORNE layout).
Logic: js/gamenote.js through node (tests/gamenote_check.js); wiring: Store.qml / Toast.qml / GameNote.qml. Fake data only. Run: python3 -I tests/test_game_note.py"""
import json, os, re, subprocess, unittest

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.join(HERE, "..")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class GameNote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", os.path.join(HERE, "gamenote_check.js")], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        cls.o = json.loads(r.stdout)

    def test_both_devices_one_line_on_enter_and_on_leave(self):
        self.assertEqual(self.o["enter_both"], {"on": True, "title": "Gaming", "detail": "PRO X Gaming profile · BCORNE gaming layout + rainbow"})
        self.assertEqual(self.o["leave_both"], {"on": False, "title": "Back to Desktop", "detail": "PRO X Desktop · BCORNE Normal"})

    def test_a_device_that_did_not_change_is_not_named(self):
        self.assertEqual(self.o["only_prox"]["detail"], "PRO X Gaming profile")
        self.assertEqual(self.o["only_bc"]["detail"], "BCORNE gaming layout + rainbow")

    def test_a_failed_rainbow_is_not_announced_as_rainbow(self):
        self.assertEqual(self.o["rainbow_failed"]["detail"], "BCORNE gaming layout, rainbow failed")

    def test_a_busy_board_holds_the_note_back_and_the_wait_is_bounded(self):
        self.assertEqual(self.o["busy_holds"], [False, True])
        self.assertTrue(self.o["idle_ready"])
        self.assertFalse(self.o["nothing"])

    def test_one_note_per_change_never_a_second(self):
        self.assertFalse(self.o["baseline_is_silent"])            # a shell start is not a game change
        self.assertFalse(self.o["cleared_after_take"])
        self.assertFalse(self.o["game_to_game_bc_unchanged"])     # game -> game on the BCORNE: no BCORNE line
        self.assertEqual(self.o["latest_focus_wins"]["title"], "Back to Desktop")

    def test_every_piece_goes_through_the_translator(self):
        self.assertEqual(self.o["translated"], {"on": True, "title": "<Gaming>", "detail": "<PRO X Gaming profile>"})

    def test_store_has_no_second_toast_for_a_game(self):
        st = read("qml", "Store.qml")
        ev = st[st.index("function evaluateAuto"):st.index("function setAuto")]
        self.assertNotIn("toast(", ev)                             # enter: gameNote only
        self.assertEqual(ev.count("gameNote(true)"), 2)
        self.assertIn("st.gameNote(false)", ev)
        self.assertNotRegex(ev, r"selectProfile\([^)]*\)(?<!true\))")   # the restore selects are quiet: no manual profile toast on top

    def test_the_osd_shows_the_note_with_no_dpi_and_the_normal_toast_resets_it(self):
        t = read("qml", "Toast.qml")
        self.assertIn("GameNote {", t)
        self.assertIn("showDpi = false", t)
        self.assertRegex(t, r"function show\(p, text\) \{[^}]*showDpi = true[^}]*leadText = \"\"")
        self.assertIn("GameNote 1.0 GameNote.qml", read("qml", "qmldir"))

    def test_the_bcorne_half_comes_from_the_watcher_state_file_and_waits_for_busy(self):
        g = read("qml", "GameNote.qml")
        self.assertIn("bcorne-game.json", g)
        self.assertIn("cap", g)
        self.assertIn('"busy": self.busy', read("helpers", "rigset-appwatch"))

    def test_spanish_strings_exist(self):
        es = json.loads(read("i18n", "es.json"))
        for k in ("Back to Desktop", "PRO X Gaming profile", "PRO X Desktop", "BCORNE gaming layout + rainbow", "BCORNE gaming layout, rainbow failed", "BCORNE Normal"):
            self.assertIn(k, es)


if __name__ == "__main__":
    unittest.main()
