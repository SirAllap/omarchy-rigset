# Tests

Run everything from the repo root, offscreen:

    QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -p 'test_*.py'
    sh tests/qml_load_check.sh        # the QML gate: loads every qml/*.qml with Quickshell, fails on any Error
    sh tests/qml_qmldir_check.sh
    sh tests/qml_no_block_semicolon_check.sh
    sh tests/lint.sh                  # ruff + shellcheck + qmllint (syntax only), each only if installed

What the tests need:

- Python 3 and the standard library: helper tests (`test_*_ctl.py`, `test_monitor_ctl.py`, ...) use fakes only and never touch a real device.
- Quickshell with `/usr/share/omarchy/shell` (Omarchy 4.5+): every test that loads a page (`test_*_page.py`, `test_no_overflow.py`, ...) and
  `qml_load_check.sh`. These are slow (seconds each); a full run takes several minutes.
- `node`: the `*_check.js` scripts (key maps, tone maths) that a Python test calls.
- Pillow (`python3-pillow`): the `render_*.py` tools and `proportion_render.py`. They are manual tools, not tests: they take an output
  folder argument and write PNGs there. Use a temporary folder, never the repo.

`qmllint` cannot resolve the Omarchy shell imports, so `qml_load_check.sh` (a real load) is the QML gate, not qmllint.
`tests/fixtures/` holds a sample device kit and two small QML wrappers the picker tests load.
