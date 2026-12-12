# Performance

A release gate: `python3 scripts/dev/bench.py` (about 3 minutes) runs the whole plugin (bar widget + panel) in its own offscreen
quickshell with fake devices and fake helpers, prints the tables below and exits 1 when a budget is broken.
`tests/test_perf_budgets.py` runs it as a test (skipped when quickshell or the Omarchy shell is missing, or with `RIGSET_BENCH=0`).
`python3 scripts/dev/bench.py --shots DIR` also saves a PNG of each page, to see what was measured.

The bench never touches a device or your shell: private HOME and XDG dirs, every helper in a temp copy is a fake, the device scan reads a fixture.
`tests/perf_pages.py` is the older per-page creation timer.

## Budgets (checked by the test)

| What | Budget |
|---|---|
| Tab switch, page already built (warm), QML work to the first frame | < 100 ms |
| Tab switch, page built on the switch (cold) | < 250 ms |
| Panel closed: timers ticking faster than every 10 s, running animations | 0 (slower polls are listed) |
| Panel closed: Rigset idle CPU over 30 s (minus an empty shell) | < 1 % |
| RSS growth per 50 tab switches (slope over 150) | < 20 MB |

## Measured (offscreen, software renderer, 9 fake devices on the rail)

| | Before (`7b8b867`) | After |
|---|---|---|
| Panel open, first frame | 94 ms | 15 ms |
| Panel closed, after the panel was used: CPU, whole process tree | **1.23 %** | **0.17 %** |
| Panel closed, fresh: CPU | 0.0 % | 0.0 % |
| Timers under 10 s with the panel closed | 1 (`FxState` 5 s) fresh, 2 after use (+ 1 s) | 0 |
| Child processes with the panel closed, after use | 4 (logi, q3, rigset watch, yeti guard) | 3 (q3, rigset watch, yeti guard; idle `serve` processes stop after 20 s) |
| quickshell RSS: empty shell / plugin closed, fresh / after use | 51 / 116 / 332 MB | 52 / 116 / 335 MB |
| RSS growth per 50 switches | 1.5 MB | 3.1 MB |
| QML `TypeError`/`ReferenceError` lines in the run | 265 | 38 (fake helper answers; the rest is the pages' own empty-state reads) |
| Tab switch to a page, QML work to the first frame (cold / warm) | 2-7 / 2-6 ms | 2-24 / 2-6 ms |

Cold tab switches got slower on purpose (Q3 3 -> 24 ms, BCORNE 7 -> 20 ms): the page is built on its first visit instead of at open, which is
what makes the panel open in 15 ms and keeps pages of absent devices from being built. A page of a present device is built in idle ticks after the open frame,
so a click normally finds it warm.

Per page, after (ms, QML work to the first frame; in brackets: until the frame is swapped, software raster):

| Switch to | cold | warm |
|---|---|---|
| all | 3 (10) | 5 (13) |
| MX Master | 4 (9) | 6 (19) |
| BCORNE | 20 (30) | 6 (11) |
| Keychron Q3 | 24 (43) | 3 (13) |
| Yeti | 8 (19) | 3 (9) |
| ATH-M50x | 5 (9) | 4 (14) |
| FreeBuds Pro | 3 (13) | 3 (8) |
| XM4 | 2 (8) | 2 (14) |
| Monitor | 3 (24) | 4 (8) |
| System audio | 4 (16) | 4 (19) |
| Settings | 3 (14) | 4 (10) |

## What was wrong

1. **The panel read the sound sink every second, forever.** The device rail asked `FxState` for a 1 s `audio-ctl status` poll when it was built and
   never let go: after the first open, a Python process started every ~2.7 s with the panel closed (1.23 % CPU). The rail now reads only while the panel is open.
2. **Every device page was built when the panel opened** (934 ms of QML for 11 pages, memory for devices that are not there). Pages are now built on first
   use and warmed in idle ticks for present devices (`qml/PageSlot.qml`).
3. **Device reads started in the same tick as the first frame** of a switch. Pages now take `active` 90 ms after the switch.
4. **`serve` helper processes (logi, monitor, q3) stayed alive for ever** (about 15 MB each); they stop after 20 s without a request and restart on the next one.
5. **A failed startup probe was asked again at every device-list change.** It now waits 30 s.
6. A missing `bcorne-game.json` was polled every 5 s; now every 30 s (it is written by the first game session).

## What this bench cannot see

- **GPU and shaders.** Offscreen quickshell has only the software scene graph: shader effects, blur and the full-size device art are not drawn
  (see `--shots`), so the real first-frame cost of the art pages is not measured. The numbers are the QML work (polish + sync), which is the same on any GPU.
  For the desk: `QSG_RENDER_TIMING=1` in the shell's environment, and `top -p $(pgrep -x quickshell)` idle versus switching tabs.
- **Real helpers.** They are fakes here (their RSS is the fake's). Real helper RSS after import only: `rigset-ctl` 16 MB, `yeti-ctl` 15 MB.
- **The layer-shell popup**: a plain window stands in for Omarchy's `KeyboardPanel`.
- The 30 s idle window is short for polls slower than 30 s; they are listed in the bench output (`Timers closed`).

## GPU bench (manual, not a test)

`scripts/dev/bench_gpu.sh` runs the plugin in its own quickshell, inside a headless sway on the real GPU. The live shell is not touched.
It needs sway, quickshell and the Omarchy shell. It prints, per tab switch, the frames and gaps, and the plugin's own GPU time.
It exits 1 when a switch has a gap over 45 ms, or the open idle panel uses 2 % GPU or more.

**GPU frame numbers: not measured yet.**

To cut GPU work, the device art decodes off the GUI thread, mask decode sizes step in 128 px buckets, and the frosted
body redraws its blurred backdrop 4 times a second, not every frame. The effect of these changes is not measured yet.
