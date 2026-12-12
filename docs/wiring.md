# Wiring a new device

A new unknown device gets a "New device" card on All. The card has one "Request support" button that opens a prefilled device-request issue. This page is the guide
for wiring it yourself. Every device is wired the same way, from a **kit** in `templates/<kind>/`.

## Pick the kit

Every kit comes from a page we already ship and that works: same tabs, same frame, same components, same feature sections.
Open that page next to the kit while you fill it.

| Device | Kit | Comes from | Rule that picks it |
|--------|-----|------------|--------------------|
| gaming mouse | `templates/mouse-gaming/` | `qml/CardView.qml` | gaming name (G Pro, Razer, SteelSeries...), DPI stages, onboard profiles |
| office mouse | `templates/mouse-productivity/` | `qml/MxMasterPage.qml` | office name or Bluetooth multi-host; SmartShift-style wheel, thumb wheel, Easy-Switch (HID++ 0x2110, 0x2150, 0x1814) |
| mechanical keyboard | `templates/keyboard-mechanical/` | `qml/Q3Page.qml` | the HID descriptor has the VIA/QMK usage page 0xFF60 (`autoreg.via_present`), else a QMK/VIA name |
| office keyboard | `templates/keyboard-productivity/` | `qml/MxKeysPage.qml` | no VIA/QMK |
| noise-cancelling headphones | `templates/headphones-anc/` | `qml/Xm4Page.qml` | listening modes and ambient level |
| plain headphones | `templates/headphones-plain/` | `qml/Atm50Page.qml` | no listening modes: Rigset Output chain, EQ, codec, low latency |
| microphone | `templates/microphone/` | `qml/YetiPage.qml` | kind mic |
| monitor | `templates/monitor/` | `qml/MonitorPage.qml` | DDC/CI |
| anything else (speaker, gamepad, dongle...) | `templates/generic/` | `qml/DevPage.qml` | no kit of its own |

`helpers/autoreg.py kit_for(dev)` makes the first guess from the detected kind and the name; confirm it with a read-only
probe and switch to the other kit of the family if the probe disagrees.

Each kit holds: `TemplatePage.qml` (the page), `template-ctl` (a fake helper), `all-tile.snippet.js` (tile and routing),
`i18n.en.json` / `i18n.es.json`, `test_template.py` (four tests, green on the stub), `requirements.template.json` (what the host needs, see below), and `TODO.md` (copy list, the feature blocks and every TODO).

**Feature blocks are optional.** The helper's `read` answer lists the features the device has (`features`). A block whose name is missing is hidden and
leaves no gap. Keep a block only if you can back it with a real read and a real write; otherwise take its name out of `FEATURES` and delete the block.

## Steps

1. **Work in your own worktree**: `git worktree add ~/.cache/rigset-wiring/wire-<slug> -b wire-<slug>`.
2. **Copy the kit** as `templates/<kind>/TODO.md` says: page to `qml/<Vendor><Model>Page.qml` (and `qml/qmldir`), stub to `helpers/<name>-ctl`,
   test to `tests/test_<name>_page.py`. Run the test now: it is green on the stub.
3. **Find the protocol, read only first.** Use what already exists (BlueZ, PipeWire, `ddcutil`, HID++, QMK/VIA, libratbag, openrazer).
   Never firmware, DFU, bootloader, factory reset or pairing. Never send a command whose effect you cannot name.
4. **Get a photo**: take your own photo, or use a CC0 / CC-BY one and record its source and licence in `NOTICE`. Never copy a vendor or retailer photo. Cut it out as a 1024x1024 PNG with alpha (device only, no baked shadow, centred with an 8 % margin, front-3/4 view; dev tool `scripts/dev/photo-prep`),
   saved in `assets/`, one line in `qml/DevArt.qml`, its box in `js/photobox.js`. Without a photo the frame shows the kind's line-art icon.
5. **Fill the TODO marks** (`grep -rn TODO` in your copy): `TODO(helper)` name, `TODO(read)` real reads, `TODO(write)` real writes with read-back,
   `TODO(keys)`, `TODO(photo)`, `TODO(caption)`. Drop a row you cannot back with a real read and write.
6. **Tile and routing**: follow `all-tile.snippet.js` (`qml/Devices.qml`, `qml/AllHome.qml`, `qml/RigsetPanel.qml`).
7. **Strings**: `Th.t("English")` in the page; add the keys to `i18n/en.json` and `i18n/es.json`.
8. **Write the device requirements** (`helpers/<id>.requirements.json`, from `requirements.template.json`; format in `docs/requirements.md`): every host need of the device (a uaccess udev rule, a package, a download) with `level` required or optional. The file is required even with no needs: `"requirements": []`. CI check 9 fails a new-device PR without a valid one.
9. **Name pattern**: add a regex for the device name to `builtin_names` in `helpers/devices.json`. Without it the All page offers the wired device as a new one on every reconnect (`tests/test_autoreg.py` fails).
10. **Register**: `python3 -I helpers/rigset-ctl registry add <id> <kind> "<name>" assets/<kind>-<slug>.png`.

## Rules the kit already keeps (keep them)

- **Presence**: the tile and the page appear only while the helper's `detect` / `read` answers. Off = not shown. The page's `present` is false until a read worked.
- **Never write on open**: opening only reads. A write goes through `put()` (the only place a `set` is sent), from a user action; `put()` ignores the first 500 ms and a device that is not there.
- **One frame**: `DeviceFrame` (photo column, "At a glance" on keyboards, tab row, kicker at `FrameMetrics.eyebrowY`, hero numeral, footer keys),
  `FrameMetrics` for every size, `Th` for every colour. No literals.
- **Helper shape**: one JSON line, `{"ok": true, ...}` or `{"ok": false, "error": "...", "code": "..."}` (`helpers/common.py`); `set` answers the value read back.

## Done check

```
python3 -m unittest tests/test_<name>_page.py        # load, no overlap, no scroll, no write on open, absent when off
sh tests/qml_load_check.sh
python3 -m unittest discover -s tests -p 'test_*.py'
python3 tests/render_pages.py OUT_DIR CASES.json     # your page and its sibling, then compare them
```

Compare with the page the kit comes from (table above): same frame, same y of kicker, rows and footer keys.
Proof of the kits: a fake Acme device wired from a kit, rendered next to its source page by `tests/render_template_vs_source.py <kit> OUT.png`
(for example `templates/mouse-gaming/` next to the gaming mouse page). The renders are not kept in the repo.
The fakes live in `tests/fixtures/` (same four tests), not in the routing.

## Shared parts

Every kit page is built only from `qml/Kit*.qml`: `KitRow` (base), `KitSegRow`, `KitToggleRow`, `KitSliderRow`, `KitRuler`, `KitStagePicker`, `KitEq`, plus `qml/InfoRows.qml` (the hairline "Device" list). No device name lives inside them.
A page only passes values and one write function `write(name, value, done)` (`pg.put`). Each control then shows the same six states: idle, applying, saved, failed + Retry, disabled (device off), absent (feature not there, nothing drawn). `tests/render_kit_states.py` renders them.
Headphones add `qml/BtCodecRow.qml` on their Connection tab (both headphone kits already hold it): codec chips from the card's profiles, LDAC quality, low-delay, and a codec another device holds shown as a dimmed chip plus a static "AAC: in use by <name>" line. It reads and writes through `helpers/bt-ctl` and uses the same `ApplyState` states; do not copy its rows.
`ApplyState` and `ApplyMark` (and the `applyState` / `retry` hooks of `Seg`, `ASlider`, `Tog`, `MxSlider`, `EqBox`) belong to the prox-lag work. The kit reuses them as they are; if that branch changes them, take its version.
Kits and fixtures are generated from one source: edit `scripts/gen_templates.py`, run it, commit the output (`tests/test_templates_in_sync.py` checks).
