# CI: the new-device gate

`.github/workflows/new-device.yml` runs on every pull request. A **new-device PR** adds `qml/*Page.qml` **and** `helpers/*-ctl`,
or changes `helpers/devices.json`. Any other PR: the `Check new device` job is skipped.

For a device PR it runs `tests/ci/check_new_device.py` and writes one table to the job summary:
`Check | Result | Why | How to fix`. Exit code 0 = all nine pass, 1 = a check failed, 2 = bad arguments or git error.
No comment is posted on the PR. The workflow has `contents: read` only, actions are pinned by SHA, a new push cancels the older run.
There is nothing to cache: the checker uses only the Python standard library.

## The nine checks

| # | Check | Fails when |
|---|-------|-----------|
| 1 | Only device-scoped files | a file outside: the page, helper, test, asset, its `helpers/<id>.requirements.json` and `helpers/udev/` fragment, one-line registrations (`qml/qmldir`, `qml/DevArt.qml`, `js/photobox.js`, `helpers/devices.json`, i18n), routing (`qml/Devices.qml`, `qml/AllHome.qml`, `qml/RigsetPanel.qml`). Registration files may only gain lines. |
| 2 | No personal data | an added line has a MAC/Bluetooth address (fake ones like `AA:BB:CC:..` are fine), a serial, `/home/<user>` or `/Users/<user>`, or a sink name with an address |
| 3 | qmldir and QML load | the page has no `<Page> 1.0 <Page>.qml` line, or `tests/qml_qmldir_check.sh` / `tests/qml_load_check.sh` exit non-zero, or quickshell is missing on the runner |
| 4 | Tests | the added `tests/test_*.py` fails, or the whole `unittest discover` suite fails (offscreen, empty `HOME`, stubs only) |
| 5 | No write on open, absent when off | `test_no_write_on_open` or `test_absent_when_off` did not run and pass (build the test on `templates/_lib/harness.py`) |
| 6 | Photo | no new asset, not a PNG, not 1024x1024, or no alpha channel |
| 7 | i18n | a `Th.t("...")` string added by the PR is missing from `i18n/en.json` or `i18n/es.json`, or a key was added to only one |
| 8 | Helper safety | an added helper line (not a comment) has `firmware`, `dfu`, `bootloader`, `reset`, `pair`, `unpair` |
| 9 | Device requirements | the PR has no `helpers/<id>.requirements.json`, or it fails the schema (`helpers/requirements_schema.py`), or a `TODO` is left in it, or a udev fragment it names is not in the PR. An empty list is valid: "no host needs" must be said. Format: `docs/requirements.md` |

## Run it locally

```
python3 tests/ci/check_new_device.py --help
python3 tests/ci/check_new_device.py --detect --base main --head my-branch   # true / false
python3 tests/ci/check_new_device.py --base main --head my-branch            # the table; exit 1 on a failure
python3 -m unittest -v tests/test_new_device_check.py                        # tests of the checker itself
```

`--base` is the branch the PR targets (CI uses `origin/<base>`), `--head` the PR branch or SHA. The tests of the PR run in a temporary
detached worktree, so your tree is not touched. Check 3 needs `quickshell` and `/usr/share/omarchy/shell`.

## Runner

Check 3 cannot pass on a plain GitHub runner. Set the repository variable `RIGSET_CI_RUNNER` (Settings > Variables) to the label
of a runner that has quickshell and the Omarchy shell. Until then the job runs on `ubuntu-latest` and check 3 reports why it failed.
