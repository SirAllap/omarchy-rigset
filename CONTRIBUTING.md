# Contributing

Thanks for helping. Small, tested changes are easiest to review.

## Add a device

`docs/wiring.md` is the guide: kits live in `templates/<kind>/`, `scripts/gen_templates.py` builds them.
Take your own photo (or use a CC0 / CC-BY one and record it in `NOTICE`). Never copy a vendor photo.

## Rules

- Tests and fakes only. No test may write to a real device.
- English in code and comments. Examples use fictional names (Acme, Orbit) and fake addresses (`AA:BB:CC:00:00:01`).
- No personal data: names, real Bluetooth addresses, serial numbers, home paths.
- UI text goes through `Th.t("...")`. Add the Spanish line to `i18n/es.json`, then run
  `python3 -I scripts/i18n-check.py`.
- Keep the diff to the change. No renames or reformatting of files you did not need.

## Run the tests

You need `python3`, `node` and `quickshell`.

```
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -p 'test_*.py'
sh tests/qml_load_check.sh
sh tests/qml_qmldir_check.sh
sh tests/qml_no_block_semicolon_check.sh
```

Some tests start Quickshell and are slow. Tests must render into a temporary directory, not into the repo.
The QML gate is `sh tests/qml_load_check.sh` (a real Quickshell load); `qmllint` cannot resolve the Omarchy shell imports. See `tests/README.md`.

## Pull requests

Fill in the pull request template: the commands you ran with their result, and a screenshot for UI changes.
By contributing you agree that your work is licensed under the MIT licence (see `LICENSE`).
Languages: English and Spanish. To add a language, copy `i18n/es.json` and open an issue first.

## Conduct

See `CODE_OF_CONDUCT.md`.
