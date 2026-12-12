# Folder layout and performance

Back to the [README](../README.md#more).

## Layout

| Folder | Holds |
|---|---|
| `BarWidget.qml` | Bar icon and panel entry point |
| `qml/` | All panels, pages and components (`qmldir` lists them) |
| `helpers/` | Device helpers (`rigset-ctl`, `logi-ctl`, `q3-ctl`, `xm4-ctl`, `yeti-ctl`, `audio-ctl`, ...) and the shared `common.py` |
| `shaders/` | Fragment shaders, shipped compiled (`*.frag.qsb`) |
| `js/` | Key maps and layout data used by the pages |
| `assets/` | Logo, and device drawings (`art/`, `sil/`; provenance in `NOTICE`) |
| `scripts/` | Template generator, i18n check, and `scripts/dev/` photo tools (developer only, not run by Rigset) |
| `docs/` | `wiring.md` (add a device), `requirements.md`, `ci.md`, `devices.md`, `dependencies.md`, `removal.md`, `layout.md` |
| `i18n/` | `en.json`, `es.json` |

QML reaches helpers and assets through `Th.helper("name")` (file path for commands) and `Th.asset("path")` (URL), never by hard-coded paths.

## Performance

Closed, Rigset costs ~0 % CPU (no timer under 10 s, no polling process); device pages are built on first use and warmed in idle ticks, and a page reads its device 90 ms after the first frame of a tab switch. Budgets and numbers: [performance.md](performance.md); `python3 scripts/dev/bench.py` re-measures them.
