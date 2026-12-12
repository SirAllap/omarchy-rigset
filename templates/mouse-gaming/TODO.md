# Wiring kit: mouse-gaming

For: gaming mouse: DPI stages, report rate, onboard profiles, buttons, games. Derived from `qml/CardView.qml (the gaming mouse page)` (the page we already ship that works): same tabs, frame and components.
Open that page next to the kit when you fill it: the real layout and the real behaviour are there.

Copy list (from the plugin root, `<Vendor><Model>` = your device, e.g. `AcmeBuds`):

| From | To |
|------|----|
| `templates/mouse-gaming/TemplatePage.qml` | `qml/<Vendor><Model>Page.qml` (add it to `qml/qmldir`) |
| `templates/mouse-gaming/template-ctl` | `helpers/<name>-ctl` (`chmod +x`; it imports `common.py` next to it) |
| `templates/mouse-gaming/all-tile.snippet.js` | follow it in `qml/Devices.qml`, `qml/AllHome.qml`, `qml/RigsetPanel.qml` |
| `templates/mouse-gaming/i18n.en.json`, `i18n.es.json` | merge into `i18n/en.json`, `i18n/es.json` |
| `templates/mouse-gaming/test_template.py` | `tests/test_<name>_page.py` (point `PAGE` and `STUB` at your files) |
| `templates/mouse-gaming/requirements.template.json` | `helpers/<id>.requirements.json` (**required**: what the host needs for this device; `"requirements": []` says "nothing". Format: `docs/requirements.md`) |

## Feature blocks (optional: the helper's `features` list decides which show)

| Tab | Block (feature) | Stub verb | Comes from |
|-----|-----------------|-----------|------------|
| (top) | pills (`profile`) | `profile` | the 4 profile pills of the gaming mouse page |
| Performance | dpi (`dpi`) | `dpi` | CardView > PerfPage: PerfControls (ruler, stage strip, report rate) |
| Performance | stage (`stage`) | `stage` | CardView > PerfPage: PerfControls (ruler, stage strip, report rate) |
| Performance | Report rate (`rate`) | `rate` | CardView > PerfPage: PerfControls (ruler, stage strip, report rate) |
| Buttons | buttons (`buttons`) | `buttons` | CardView > ButtonsPage |
| Profiles & Games | Per game (`autoswitch`) | `autoswitch` | CardView > ProfilesPage |
| Profiles & Games | games (`games`) | `games` | CardView > ProfilesPage |
| Device | read-only facts (`sensor`, `weight`, `slots`) | `read` only | CardView > Device tab |

For each block your device really has: keep its name in `FEATURES` of the stub and make `read` and `set` real. For each it has not: remove the name
from `FEATURES` (the block hides) and, when you are sure, delete the block from the page. A block must be backed by a real read and a real write; never fake one.

## TODO marks (grep `TODO` in the copy; these are all of them)

| Mark | Where | What to fill |
|------|-------|--------------|
| `TODO(helper)` | page | the helper name: `Th.helper("<name>-ctl")` |
| `TODO(read)` | stub `STATE0`, `FEATURES` | what the real device reports; keep the keys, or change the page `d.<key>` reads to match; hero numeral key (`dpi`) |
| `TODO(write)` | stub `SETTINGS`, `dispatch` | the real write for each setting, then the read-back |
| `TODO(keys)` | page `key(k)` | shortcuts, if any |
| `TODO(photo)` | `qml/DevArt.qml` | one line: a photo of this model that you own or are licensed to use (`Th.asset(...)`) |
| `TODO(caption)` | page `cap2` | the line under the photo |

## Rules (the tests check them)

1. Opening the page never writes. Only `put()` sends a `set`, and only from a user action (the kit rows call it).
2. The page and the tile exist only while the device answers. Off = not shown.
3. No scroll, no overlapping text, no cut text; the kicker sits at `FrameMetrics.eyebrowY` on every tab.
4. Every string goes through `Th.t("English text")`; add it to `i18n/en.json` and `i18n/es.json`.
5. Colours and sizes come from `Th` and `FrameMetrics`. No literals.
6. The helper never sends firmware, DFU, factory reset or pairing commands. Read first, write one setting, read it back.

## Done check

`python3 -m unittest tests/test_<name>_page.py` green, then render your page and `gaming mouse page (CardView)` with
`tests/render_pages.py` and compare them side by side: same frame, same y of kicker, rows and footer keys.
