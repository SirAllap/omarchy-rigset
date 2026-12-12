"""scripts/dev/record-promo.sh must record a region only, never send a command that writes to a device, and never write apps.json or a rule. Its only window is an empty foot or kitty with a saved PRO X rule's class."""
import os
import re
import shutil
import subprocess
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts", "dev", "record-promo.sh")


def code():
    with open(SCRIPT) as f:
        return "\n".join(l for l in f.read().splitlines() if not l.lstrip().startswith("#"))


class RecordPromo(unittest.TestCase):
    def test_no_device_writing_verb(self):
        verbs = set(re.findall(r"(?<![-\w])(?:shell|view) (\w+)", code().replace("omarchy-shell io.github.sirallap.rigset", "")))
        self.assertIn("device", verbs)
        self.assertLessEqual(verbs, {"open", "close", "device", "tab"})
        self.assertNotRegex(code(), r"\bprofile\b|-ctl\b|\bmute\b")

    def test_records_region_or_the_stage_output_only(self):
        c = code()
        self.assertRegex(c, r"gpu-screen-recorder -w region -region")          # the live shell: the panel's rectangle
        self.assertRegex(c, r'gpu-screen-recorder -w "\$mon" ')                 # the stage: the whole dedicated output, no region maths
        self.assertNotRegex(c, r"-w (screen|monitor|focused|portal)")
        self.assertIn("RIG_MONITOR:-DP-3", c)

    def test_stage_recording_is_guarded(self):
        c = code()
        self.assertIn("stage_guard.py", c)
        # the guard runs before the recorder starts, and the recorder only starts after the window is fullscreen on its own workspace
        self.assertLess(c.index("fullscreen set"), c.index('gpu-screen-recorder -w "$mon"'))
        self.assertLess(c.index("\n  guard\n"), c.index('gpu-screen-recorder -w "$mon"'))
        self.assertIn("seg_start() { guard;", c)                                # and before every beat
        self.assertIn("movetoworkspacesilent", c)
        self.assertIn("special:$ws", c)
        self.assertIn("omarchy-shell notifications setDnd on", c)
        self.assertRegex(c, r"trap cleanup EXIT")
        self.assertRegex(c, r"setDnd off")                                       # do-not-disturb restored by the trap
        self.assertIn("togglespecialworkspace", c)
        self.assertIn("stagectl ready", c)                                       # waits for the stage's first frame before each beat

    def test_compositor_writes_are_the_stage_capture_verbs_only(self):
        c = code()
        verbs = set(re.findall(r'(?<![-\w])hy (\w+)', c))
        self.assertEqual(verbs, {"focusmonitor", "movetoworkspacesilent", "togglespecialworkspace", "focuswindow", "fullscreen"})
        self.assertEqual(len(re.findall(r"hyprctl dispatch \"\$@\"", c)), 1)      # only inside the hy_send() helper

    def _hy(self, mode, *args):
        """Run the real hy() with a mock hyprctl. mode: lua (0.57+: only hl.* works), old (only "verb arg" works), broken (always an error). -> (rc, stderr, log lines)"""
        import tempfile
        with open(SCRIPT) as f:
            src = f.read()
        fn = src[src.index("hy_lua=\"\""):src.index("guard() {")]
        with tempfile.TemporaryDirectory() as d:
            mock = os.path.join(d, "hyprctl")
            with open(mock, "w") as f:
                f.write('#!/bin/bash\necho "$2" >> "$LOG"\ncase "$MODE:$2" in\n  lua:hl.*|old:hl.*) [ "$MODE" = lua ] && { echo ok; exit 0; } ; echo "error: \'return hl.dispatch\' \')\' expected"; exit 0 ;;\n  broken:*) echo "error: boom"; exit 0 ;;\n  old:*) echo ok ;;\n  *) echo "error: unknown dispatcher" ;;\nesac\n')
            os.chmod(mock, 0o755)
            env = dict(os.environ, PATH=d + ":" + os.environ["PATH"], MODE=mode, LOG=os.path.join(d, "log"))
            r = subprocess.run(["bash", "-c", fn + "\nhy \"$@\"", "x", *args], capture_output=True, text=True, env=env)
            log = []
            if os.path.exists(env["LOG"]):
                with open(env["LOG"]) as f:
                    log = f.read().splitlines()
        return r.returncode, r.stderr, log

    def test_stage_window_is_found_once_and_used_by_address_only(self):
        c = code()
        self.assertIn('stage_find.py" "$stage_pid"', c)
        self.assertNotIn("pid:$stage_pid", c)           # the pid of the launcher is not the window's pid
        self.assertNotIn('.pid == $p', c)
        self.assertLess(c.index("stage_a=$(stage_addr)"), c.index('hy movetoworkspacesilent "special:$ws,address:$stage_a"'))
        self.assertIn("ABORT: the stage window is not in hyprctl clients", c)
        for line in c.splitlines():
            if "stage_guard.py" in line and "$stage_pid" in line:
                self.assertIn('--address "$stage_a"', line)

    def test_hy_uses_lua_form(self):
        cases = {("focusmonitor", "DP-3"): 'hl.dsp.focus({ monitor = "DP-3" })',
                 ("focuswindow", "pid:42"): 'hl.dsp.focus({ window = "pid:42" })',
                 ("movetoworkspacesilent", "special:rigstage,pid:42"): 'hl.dsp.window.move({ workspace = "special:rigstage", follow = false, window = "pid:42" })',
                 ("togglespecialworkspace", "rigstage"): 'hl.dsp.workspace.toggle_special("rigstage")',
                 ("fullscreen", "set", "address:0xab12"): 'hl.dsp.window.fullscreen({ mode = "fullscreen", action = "set", window = "address:0xab12" })',
                 ("fullscreen", "unset", "address:0xab12"): 'hl.dsp.window.fullscreen({ mode = "fullscreen", action = "unset", window = "address:0xab12" })'}
        for args, expr in cases.items():
            rc, err, log = self._hy("lua", *args)
            self.assertEqual((rc, err), (0, ""), args)
            self.assertEqual(log[-1], expr)

    def test_hy_never_dispatches_without_an_explicit_window(self):
        bad = (("fullscreen", "set"), ("fullscreen", "set", ""), ("fullscreen", "set", "active"), ("fullscreen", "toggle", "address:0x1"),
               ("fullscreen", "0"), ("focuswindow", ""), ("focuswindow", "class:foo"), ("movetoworkspacesilent", "special:rigstage,"),
               ("movetoworkspacesilent", "special:rigstage"))
        for mode in ("lua", "old"):
            for args in bad:
                rc, err, log = self._hy(mode, *args)
                self.assertNotEqual(rc, 0, (mode, args))
                self.assertNotIn("dispatch", " ".join(log), (mode, args))
                self.assertEqual([l for l in log if "fullscreen" in l or "window" in l], [], (mode, args))

    def test_no_toggle_fullscreen_and_cleanup_only_on_the_stage_address(self):
        c = code()
        self.assertNotIn('action = \\"toggle', c)
        self.assertNotIn("fullscreen 0", c)
        self.assertIn('hy fullscreen unset "address:$stage_a"', c)

    def test_hy_treats_a_warning_line_as_failure(self):
        import tempfile
        with open(SCRIPT) as f:
            src = f.read()
        fn = src[src.index("hy_lua=\"\""):src.index("guard() {")]
        with tempfile.TemporaryDirectory() as d:
            mock = os.path.join(d, "hyprctl")
            with open(mock, "w") as f:
                f.write('#!/bin/bash\nprintf "warning: hl.focus: window not found\\nok\\n"\n')
            os.chmod(mock, 0o755)
            env = dict(os.environ, PATH=d + ":" + os.environ["PATH"])
            r = subprocess.run(["bash", "-c", fn + "\nhy focuswindow address:0x1"], capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("warning:", r.stderr)

    def test_hy_falls_back_to_the_old_form_when_lua_is_unavailable(self):
        rc, err, log = self._hy("old", "focusmonitor", "DP-3")
        self.assertEqual(rc, 0, err)
        self.assertEqual(log[-1], "focusmonitor")        # $2 of `hyprctl dispatch focusmonitor DP-3`

    def test_hy_fails_loudly_on_an_error_reply(self):
        for mode, args in (("broken", ("focusmonitor", "DP-3")), ("lua", ("bogusverb", "x"))):
            rc, err, _ = self._hy(mode, *args)
            self.assertNotEqual(rc, 0, mode)
            self.assertTrue("error" in err or "no Lua form" in err, err)

    def test_story_fits_65_seconds(self):
        """The stage-mode length, estimated: cards + art + cascade + the stage-branch sleeps + 0.6 s per page wait - 3 art<->art crossfades of 0.5 s and 19 others of 0.25 s.
        The estimate runs about 6 s above a real take (take 6: estimate 62.0, measured 56 s), so 65 s real = 71 here; the 0.25 s crossfades add 1.9 s: bound 73."""
        c = code()
        cards = sum(float(x) for x in re.findall(r"^\s*card c\w+ ([\d.]+) ", c, re.M))
        arts = sum(float(x) for x in re.findall(r"^\s*artshot a\d ([\d.]+) ", c, re.M))
        cascade = float(re.search(r"-framerate 60 -t ([\d.]+) -i \"\$tmp/bg.png\"\)", c).group(1))
        body = c[c.index('marks="$tmp/marks"'):c.index("seg() {")]
        body = "\n".join(l for l in body.splitlines() if not re.match(r"^\s*sleep 3\.0$|^else sleep ", l))   # the live-shell branches
        live = sum(v for v in (float(x) for x in re.findall(r"\bsleep ([\d.]+)", body)) if v < 20)
        waits = 0.6 * len(re.findall(r"\bview ", body))
        overlap = 3 * 0.5 + 19 * 0.25        # art <-> art soft (0.5 s), the other 19 crossfades short (0.25 s)
        self.assertLessEqual(cards + arts + cascade + live + waits - overlap, 73)

    def test_every_live_beat_follows_its_card(self):
        c = code()
        j = c[c.index('join "$full" 16'):]
        j = j[:j.index("\n\n")]
        names = re.findall(r'"\$tmp/(\w+)\.mp4"', j)
        cards = {"c1", "c2", "cg1", "cg2", "cy", "cx", "cm", "ck", "c9", "c10", "c11"}
        for live in ("all", "rulesa", "rulesb", "mic", "phones", "mx", "keys", "foot"):
            self.assertIn(live, names)
            self.assertIn(names[names.index(live) - 1], cards, live)
        for card, live in (("cy", "mic"), ("cx", "phones"), ("cm", "mx"), ("ck", "keys"), ("c9", "foot")):
            self.assertEqual(names[names.index(live) - 1], card)

    def test_mx_beat_is_performance_then_apps_with_a_focus_switch(self):
        c = code()
        beat = c[c.index('view device "$mx"'):c.index("seg_end mx")]
        self.assertLess(beat.index("view tab 1"), beat.index("view tab 5"))               # Performance (DPI), then the Apps tab
        self.assertEqual(len(re.findall(r'stagectl focus "\$\{stage_apps', beat)), 2)       # two apps in turn: the fake rules' classes from READY
        self.assertNotIn("view tab 2", beat)                                                # not the Buttons tab (open dropdowns)
        self.assertNotIn("view tab 3", beat)

    def test_keys_beat_shows_the_lit_board_and_the_theme_write(self):
        c = code()
        beat = c[c.index('view device "$bcorne"'):c.index("seg_end keys")]
        self.assertIn("stagectl bctheme", beat)
        self.assertIn('[ -z "$stage" ] ||', beat)                                            # stage only
        self.assertLess(beat.index("view tab 1"), beat.index("stagectl bctheme"))            # the keys page is up first

    def test_crossfades_short_except_art_to_art(self):
        c = code()
        j = c[c.index("join() {"):c.index("make_cards() {")]
        self.assertIn("xf=0.25", j)
        self.assertRegex(j, r"a\[0-9\]\\ a\[0-9\]\) xf=0\.5")
        self.assertNotIn("xf=0.5 f", j)                                                     # no long default for card <-> live

    def test_bcorne_is_lit_tinted_and_recolours_on_camera(self):
        with open(os.path.join(os.path.dirname(SCRIPT), "stage.py")) as f:
            s = f.read()
        self.assertIn('BC_FAKE = {"mode": 2,', s)                                            # Static, lit
        self.assertRegex(s, r"readonly property color bcNormal: Dh747Theme.follow \? stageAccent")   # the art tint (the live path: Normal follows the theme)
        self.assertIn("Behavior on stageAccent", s)                                          # the recolour is animated
        self.assertRegex(code(), r"stagectl bctheme [0-9a-f]{6}")

    def _foot_zoom(self, left, right, cy):
        c = code()
        fn = c[c.index("foot_zoom() {"):]
        fn = fn[:fn.index("\n}\n") + 3]
        r = subprocess.run(["bash", "-c", fn + '\nfoot_zoom "$@"', "x", str(left), str(right), str(cy)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def _eval(self, f, on):
        """Evaluate foot_zoom's zoompan at frame `on` (iw=3840, ih=2160), as ffmpeg would: (z, box left, box right, box top, box bottom) as fractions."""
        def smooth(v): return v * v * (3 - 2 * v)
        clip = lambda v: min(max(v, 0), 1)
        zmax = 1 + float(re.search(r"z='1\+([\d.]+)\*", f).group(1))
        l0, dl = (float(v) for v in re.search(r"x='min\(max\(iw\*\(([\d.]+)\+([\d.-]+)\*", f).groups())
        y0 = float(re.search(r"y='min\(max\(ih\*([\d.]+)\*", f).group(1))
        k = smooth(clip((on - 20) / 24)) - smooth(clip((on - 200) / 36))
        p = smooth(clip((on - 44) / 150))
        z = 1 + (zmax - 1) * k
        x = min(max((l0 + dl * p) * k, 0), 1 - 1 / z)
        y = min(max(y0 * k, 0), 1 - 1 / z)
        return z, x, x + 1 / z, y, y + 1 / z

    def test_foot_zoom_is_2x_pans_left_to_right_and_stays_in_frame(self):
        f = self._foot_zoom(0.12, 0.86, 0.90)
        self.assertAlmostEqual(self._eval(f, 100)[0], 2.0)                                  # a 2.0x zoom
        z, x0, x1, y0, y1 = self._eval(f, 44)                                               # pan start: box left 0.12 (text starts at 0.16)
        self.assertAlmostEqual(x0, 0.12, places=3)
        z, x0, x1, y0, y1 = self._eval(f, 194)                                              # pan end: box right 0.86 (Request support ends at 0.83)
        self.assertAlmostEqual(x1, 0.86, places=3)
        self.assertGreaterEqual(x1, 0.83)
        lefts = [self._eval(f, on)[1] for on in range(44, 195, 5)]
        self.assertEqual(lefts, sorted(lefts))                                              # smooth, never back
        for on in range(0, 240):
            z, x0, x1, y0, y1 = self._eval(f, on)
            self.assertGreaterEqual(y0, -1e-9); self.assertLessEqual(y1, 1 + 1e-9)          # box fully inside the frame
            self.assertGreaterEqual(x0, -1e-9); self.assertLessEqual(x1, 1 + 1e-9)
        z, x0, x1, y0, y1 = self._eval(f, 100)
        self.assertLessEqual(y1, 1.0); self.assertLessEqual(y0, 0.90); self.assertGreaterEqual(y1, 0.914)   # holds the baseline at 0.914, bottom clamped
        self.assertAlmostEqual(self._eval(f, 0)[0], 1.0); self.assertAlmostEqual(self._eval(f, 239)[0], 1.0)   # eased in and out

    def test_foot_zoom_centres_on_cy_when_the_frame_allows(self):
        z, x0, x1, y0, y1 = self._eval(self._foot_zoom(0.1, 0.6, 0.40), 100)
        self.assertAlmostEqual((y0 + y1) / 2, 0.40, places=3)

    def test_foot_row_box_comes_from_the_stage(self):
        c = code()
        self.assertIn("stagectl footrect", c)
        self.assertLess(c.index("foot_box() {"), c.index("view device all; [ -z"))
        with open(os.path.join(os.path.dirname(SCRIPT), "stage.py")) as f:
            s = f.read()
        self.assertIn("function footrect(): string", s)
        self.assertIn("mapToItem(null", s)
        self.assertIn('objectName === "unsupportedRow"', s)
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(SCRIPT))), "qml", "AllHome.qml")) as f:
            self.assertIn('objectName: "unsupportedRow"', f.read())

    def test_missing_foot_row_falls_back_not_aborts(self):
        c = code()
        i = c.index("foot_box() {"); body = c[i:c.index("live_full() {")]
        self.assertIn("no usable rect", body)
        self.assertNotIn("exit 1", body)
        self.assertIn("foot_zoom \"$l\" \"$r\" \"$cy\"", body)
        self.assertIn("l=0.12 r=0.86 cy=0.90", body)

    def test_game_hold_and_foot_beat(self):
        c = code()
        i = c.index('stagectl focus "$game_class"')
        self.assertRegex(c[i:i + 400], r"sleep 2\.8")                                       # 1 s longer than the 1.8 s of take 6
        self.assertRegex(c, r"view device all; \[ -z \"\$stage\" \] \|\| foot_box; seg_start; sleep 4\.0; seg_end foot")
        self.assertIn("zoom_foot", c)                                                        # the foot drifts to the bottom row

    def test_raw_mode_writes_clean_beats_only(self):
        """--stage --raw DIR: one clip per live beat and beats.json, before any card or compositing; it needs --stage."""
        c = code()
        self.assertIn("--raw)", c)
        self.assertIn("--raw needs --stage", c)
        raw = c[c.index('if [ -n "$raw" ]; then'):c.index("seg() {")]
        self.assertIn("beats.json", raw)
        self.assertIn("exit 0", raw)
        for s in ("drawtext", "xfade", "make_cards", "make_art", "join "):
            self.assertNotIn(s, raw)
        self.assertLess(c.index('if [ -n "$raw" ]; then'), c.rindex("make_cards; make_art"))
        r = subprocess.run(["bash", SCRIPT, "--raw", "/tmp/x"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--raw needs --stage", r.stderr)

    def test_outputs(self):
        c = code()
        for s in ("rigset-promo.mp4", "rigset-promo.gif", "palettegen", "libx264", "drawtext", "fade=t=in", "fade=t=out", "zoompan", "xfade", "-f \"$fps\""):
            self.assertIn(s, c)
        self.assertIn("RIG_FPS:-60", c)           # 60 fps recording
        self.assertIn("1920x1080", c)
        self.assertNotRegex(c, r"\bconcat\b")     # crossfades between every segment, never a hard cut
        self.assertNotRegex(c, r"-an\b[^\n]*\baac\b|amix|-i [^\n]*\.(mp3|ogg|wav)")   # no music

    def test_story_cards(self):
        c = code()
        for s in ("Every device wants its own app.", "Rigset puts them all in one panel.", "Open the game...", "...ready to play.", "My mic never clips.",
                  "Headphones and EQ, same place.", "When I work, it knows too.", "My keyboard wears my theme.", "Built for my desk.", "Open for yours.",
                  "Wire your device.", "Send a PR.", "Rigset", "an Omarchy plugin", "MIT"):
            self.assertIn(s, c)
        self.assertEqual(len(re.findall(r"^\s*card c\w+ ", c, re.M)), 11)

    def test_cascade_labels_are_generic(self):
        c = code()
        m = re.search(r"^labels=\((.*?)\)(?:\s+#.*)?$", c, re.M)
        self.assertIsNotNone(m)
        labs = re.findall(r'"([^"]+)"', m.group(1))
        labs = re.findall(r'"([^"]*)"', m.group(1))
        self.assertEqual(len(labs), 10)
        named = [l for l in labs if l]
        self.assertEqual(len(named), len(set(named)))        # each kind is labelled once, no repeated "keyboard app"
        for l in named:
            self.assertRegex(l, r"^(mic|mouse|keyboard|monitor|headphones|earbuds) app$")
        arts = re.search(r"^arts=\((.*)\)$", c, re.M).group(1).split()
        self.assertEqual(len(arts), 10)
        for a in arts:
            self.assertTrue(os.path.exists(os.path.join(os.path.dirname(SCRIPT), "..", "..", "assets", "art", a + ".png")), a)

    def test_game_round_trip_is_two_segments(self):
        c = code()
        self.assertIn("seg_end rulesa", c)
        self.assertIn("seg_end rulesb", c)
        self.assertLess(c.index("seg_end rulesa"), c.index('if [ -n "$game" ]; then kill'))   # the window closes after the first segment

    def test_view_only_no_eq_or_codec_write(self):
        self.assertNotRegex(code(), r"set-preset|eq-preset|codec-set|set-codec|eq-set")

    def test_no_rule_written(self):
        # settings.json and apps.json are read only: no writer, no ctl, no redirect into them
        c = code()
        self.assertNotRegex(c, r"set-rules|games-set|logi-ctl|dh747-bcorne-ctl|rigset-ctl|>\s*\"?\$state")
        self.assertNotRegex(c, r"jq\b[^\n]*\s-i\b|\bsponge\b|\btee\b")

    def test_game_window_from_existing_rule(self):
        c = code()
        self.assertIn('settings.json', c)
        self.assertRegex(c, r'foot -a "\$game_class" -T Rigset sleep 40')
        self.assertRegex(c, r'kitty --class "\$game_class" --title Rigset -e sleep 40')
        self.assertRegex(c, r"trap cleanup EXIT")
        self.assertRegex(c, r'kill "\$game"')                       # closed after the hold, and again by the trap
        self.assertRegex(c, r"game beat: app-rules page only")      # fallback says why
        self.assertIn("BCORNE/MX", c)

    def test_apps_tab_is_profiles_and_games(self):
        # CardView.qml tabs[2] is "Profiles & Games"; IPC tab is 1-based
        self.assertIn("RIG_APPS_TAB:-3", code())

    def test_no_game_name_and_mask_and_bcorne_enabled_only(self):
        c = code()
        self.assertNotRegex(c.lower(), r"fortnite|epic")
        self.assertIn("RIG_MASK", c)
        self.assertIn("drawbox=x=iw*$mx", c)
        self.assertIn(".enabled != false", c)   # only an enabled BCORNE/MX rule blocks a class

    def test_card_text_is_generic(self):
        with open(os.path.join(os.path.dirname(SCRIPT), "..", "..", "qml", "CardView.qml")) as f:
            self.assertIn('n: "Profiles & Games"', f.read())

    def test_art_assets_and_size_limits(self):
        c = code()
        for a in ("assets/glow.png", "assets/dither.png"):
            self.assertIn(a, c)
            self.assertTrue(os.path.exists(os.path.join(os.path.dirname(SCRIPT), "..", "..", a)))
        self.assertIn("14500000", c)   # mp4 under 15 MB
        self.assertIn("7500000", c)    # gif under 8 MB

    @unittest.skipUnless(shutil.which("shellcheck"), "shellcheck not installed")
    def test_shellcheck(self):
        r = subprocess.run(["shellcheck", SCRIPT], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
