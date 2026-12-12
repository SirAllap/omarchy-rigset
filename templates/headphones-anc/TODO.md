# Wiring kit: headphones-anc

For: noise-cancelling headphones: listening modes, ambient level, EQ, controls. Derived from `qml/Xm4Page.qml` (the page we already ship that works): same tabs, frame and components.
Open that page next to the kit when you fill it: the real layout and the real behaviour are there.

Copy list (from the plugin root, `<Vendor><Model>` = your device, e.g. `AcmeBuds`):

| From | To |
|------|----|
| `templates/headphones-anc/TemplatePage.qml` | `qml/<Vendor><Model>Page.qml` (add it to `qml/qmldir`) |
| `templates/headphones-anc/template-ctl` | `helpers/<name>-ctl` (`chmod +x`; it imports `common.py` next to it) |
| `templates/headphones-anc/all-tile.snippet.js` | follow it in `qml/Devices.qml`, `qml/AllHome.qml`, `qml/RigsetPanel.qml` |
| `templates/headphones-anc/i18n.en.json`, `i18n.es.json` | merge into `i18n/en.json`, `i18n/es.json` |
| `templates/headphones-anc/test_template.py` | `tests/test_<name>_page.py` (point `PAGE` and `STUB` at your files) |
| `templates/headphones-anc/requirements.template.json` | `helpers/<id>.requirements.json` (**required**: what the host needs for this device; `"requirements": []` says "nothing". Format: `docs/requirements.md`) |

## Feature blocks (optional: the helper's `features` list decides which show)

| Tab | Block (feature) | Stub verb | Comes from |
|-----|-----------------|-----------|------------|
| (top) | pills (`mode`) | `mode` | the 3 mode pills of Xm4Page (keys 1-3) |
| Sound | Ambient (`ambient`) | `ambient` | Xm4Page Sound: ambient level, EQ preset, 5-band EQ |
| Sound | EQ preset (`preset`) | `preset` | Xm4Page Sound: ambient level, EQ preset, 5-band EQ |
| Sound | Equaliser (`eq`) | `eq` | Xm4Page Sound: ambient level, EQ preset, 5-band EQ |
| Controls | Chat (`stc`) | `stc` | Xm4Page Controls |
| Controls | Wear sensor (`wear`) | `wear` | Xm4Page Controls |
| Controls | Touch panel (`touch`) | `touch` | Xm4Page Controls |
| Controls | Multipoint (`multipoint`) | `multipoint` | Xm4Page Controls |
| Connection | codec, LDAC quality, low delay (`qml/BtCodecRow.qml`, kept as it is) | `helpers/bt-ctl` | Xm4Page Connection: BtCodecRow (codec, LDAC quality, low delay) |
| Device | read-only facts (`codec`, `fw`) | `read` only | Xm4Page Device |

For each block your device really has: keep its name in `FEATURES` of the stub and make `read` and `set` real. For each it has not: remove the name
from `FEATURES` (the block hides) and, when you are sure, delete the block from the page. A block must be backed by a real read and a real write; never fake one.

## TODO marks (grep `TODO` in the copy; these are all of them)

| Mark | Where | What to fill |
|------|-------|--------------|
| `TODO(helper)` | page | the helper name: `Th.helper("<name>-ctl")` |
| `TODO(read)` | stub `STATE0`, `FEATURES` | what the real device reports; keep the keys, or change the page `d.<key>` reads to match; hero numeral key (`battery`) |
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

`python3 -m unittest tests/test_<name>_page.py` green, then render your page and `qml/Xm4Page.qml` with
`tests/render_pages.py` and compare them side by side: same frame, same y of kicker, rows and footer keys.
