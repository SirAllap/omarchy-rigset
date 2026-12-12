# Changelog

All notable changes to Rigset are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org/): a major version changes the plugin layout or the
helper command line, a minor version adds a device or a page, a patch fixes a bug.

## [Unreleased]

- Docs: say that "Set up" also installs the missing packages of a device with `pacman` (one `pkexec` prompt, uses the network) and that undo removes only the packages it installed. Packages are listed per device in `docs/dependencies.md`.

## [4.1.0] - 2026-12-11

First public version. Command center for your desk: Logitech G PRO X SUPERLIGHT, MX Master 3 and MX Keys Mini,
Keychron Q3, DH747 BCORNE, Sony WH-1000XM4, Audio-Technica ATH-M50xBT2, HUAWEI FreeBuds Pro, Blue Yeti Nano, MSI MPG 321UX,
system audio output and microphone voice profiles. Helpers read back every write. English and Spanish.

### Added
- Accessibility: every interactive control has an accessible role and a translated name (buttons, chips, tabs, switches, sliders,
  segmented controls, key caps, device tabs); Tab / Shift+Tab walk the controls in reading order with a visible focus ring, Enter
  or Space press, arrows move a focused slider, Esc hands the keys back to the panel. Section stepping moved to Ctrl+Tab.
  New shared click area `qml/Hit.qml`; `tests/test_a11y.py` fails when a shared control has no name.
- PRO X: the HID++ module of `gpro-control` (MIT, licence text and NOTICE line included) is bundled in `helpers/gpro_control/`; Set up only installs the udev rule.
- BCORNE gaming mode, per app like the PRO X mouse: while a game has focus, home row mods and layer-tap keys on layer 0
  send only their letter; the normal layout comes back when the game loses focus. Games tab: the same "Apps & Games" list as
  the PRO X (add a game from a running window, a switch per game, "When the game closes"); each game picks what it takes away
  (home row mods, layer-tap keys). Works through
  `dh747-bcorne-ctl profile-apply|profile-restore` (backup, flock, read-back) driven by `rigset-appwatch`.
  `rigset-ctl restart-appwatch` restarts the watcher after an update.
- New device card on All: "Request support" opens the device-request issue with the name and the USB ID filled in.
  A quiet "Detected, not supported yet" row lists input and audio devices that have no page.
- `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates, CI, `.gitattributes`, `.editorconfig`.

### Licence
- Code and the original assets are MIT (see `LICENSE`; the device pictures are covered in `NOTICE`).
