# Device requirements

Every device declares what it needs on the host (the computer) in `helpers/<id>.requirements.json`. The file is **required**: a device with no
host needs ships it with `"requirements": []`, so "none" is written down, not forgotten. CI check 9 (`docs/ci.md`) fails a new-device PR without a valid one.

Rigset reads the files with `helpers/rigset-setup check`. A device page whose requirements are not met shows one strip: what is missing, what
one click will do, and **one** button ("Set up"). That button runs every missing automatic requirement of the device under **one** polkit prompt
(one password), shows its progress on the button, re-checks, and the strip goes away by itself. On failure the strip says one plain sentence and the same button reads "Retry".

## Format

```json
{
 "device": "acme-mouse",
 "name": "Acme Mouse",
 "requirements": [
  {
   "id": "udev-acme-mouse",
   "what": {"en": "Permission to talk to the mouse", "es": "Permiso para hablar con el ratón"},
   "check": ["@hidraw-writable", "1234:5678"],
   "apply": {"kind": "file", "files": [{"dest": "/etc/udev/rules.d/61-sirallap-rigset-acme-mouse.rules", "source": "udev/61-sirallap-rigset-acme-mouse.rules"}], "trigger": ["hidraw"]},
   "undo": "log",
   "level": "required"
  },
  {
   "id": "pkg-lsp-lv2",
   "what": {"en": "Voice effects package (lsp-plugins-lv2)", "es": "Paquete de efectos de voz (lsp-plugins-lv2)"},
   "check": ["@pkg", "lsp-plugins-lv2"],
   "apply": {"kind": "pkg", "pkgs": ["lsp-plugins-lv2"]},
   "undo": "log",
   "level": "optional",
   "degrades": {"en": "voice effects are off", "es": "los efectos de voz quedan desactivados"},
   "shared_key": "pkg:lsp-plugins-lv2"
  }
 ]
}
```

| Field | Meaning |
|-------|---------|
| `device` | the id; must equal the file name (`<id>.requirements.json`) |
| `name` | plain device name (used in "give Rigset access to the <name>") |
| `requirements` | the list; `[]` = the device needs nothing on the host |
| `id` | unique in the file, lower case with dashes |
| `what` | what is missing, plain words, **en and es** (shown as "Needs setup: <what>") |
| `check` | read-only argv list, exit 0 = ok; or a list of argv lists (all must pass). A first word `@probe` runs a built-in probe: `@hidraw-writable VID:PID[,..]`, `@hidraw-ble-writable NAME_RE`, `@input-readable NAME`, `@writable /dev/x`, `@which CMD`, `@file PATH`, `@pkg NAME`, `@in-group GROUP` |
| `apply` | `kind`: `file` (udev fragment), `pkg` (pacman), `user` (checked download, no password), `group`, `manual` (a command the user runs; never automatic) |
| `undo` | `"log"` (reverse exactly what `~/.local/state/io.github.sirallap.rigset/setup-log.jsonl` says this requirement did) for every automatic kind; `"none"` for `manual` |
| `level` | `required`: the device does not work without it. `optional`: a feature gets worse |
| `degrades` | required for `optional`: which feature gets worse, en and es |
| `shared_key` | `pkg:<name>`, `udev:<name>`: the same need of several devices. The first device runs it, the others see their `check` pass and never ask again. Undo of a shared requirement waits while another detected device lists it |

## Rules

- **Prefer a uaccess udev rule over a group.** A group change needs a new login; a rule applies at once. `kind: group` exists but no shipped device uses it.
- **No package? Make it automatic.** `kind: user` downloads one file over https, checks its `sha256` (pinned in the file), and writes it under `~/`. No password. If it cannot be automatic, use `manual` and say plainly what is skipped (`degrades`).
- **One fragment per device**: `helpers/udev/61-sirallap-rigset-<id>.rules` (a shared one, like `60-sirallap-uinput.rules`, only with a `shared_key`). Names must match `6[01]-sirallap-<name>.rules`: the root side refuses any other path.
- **Nothing runs without the click.** `apply` always goes through `pkexec` (polkit asks, never silent) and is idempotent: a requirement whose check passes is a no-op and writes nothing. Files it replaces are backed up and the backup path is logged.
- **No write to a device, ever, from a requirement.** It changes the host (rules, packages, files), never the device.
- Every string a person reads has `en` and `es`. No TODO may stay in the file (CI refuses it).

## Runner

```
python3 helpers/rigset-setup check [DEVICE...]      # read only
python3 helpers/rigset-setup apply DEVICE           # on the user's click only: one pkexec for the whole device
python3 helpers/rigset-setup undo DEVICE [STEP] [--detected a,b]
```

In its answers a requirement is called a `step`. Schema: `helpers/requirements_schema.py` (`validate(doc, device)`); tests: `tests/test_requirements_schema.py`, `tests/test_rigset_setup.py`, `tests/test_setup_manifests.py`.
A kit starts from `templates/<kit>/requirements.template.json`.
