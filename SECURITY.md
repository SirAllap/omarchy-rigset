# Security policy

## Supported versions

Only the latest release gets security fixes.

## Report a problem

Use GitHub: **Security > Report a vulnerability** on this repository. This keeps the report private.
Do not open a public issue for a security problem. We aim to answer within 7 days.

## What is in scope

- The udev rules that `pkexec` installs in `/etc/udev/rules.d/` (file access to HID devices).
- The packages that "Set up" installs and removes with `pacman` under `pkexec` (listed per device in `docs/dependencies.md`).
- The helpers in `helpers/` that talk to HID, Bluetooth, DDC/CI and PipeWire.
- Anything that writes outside the plugin state directory `~/.local/state/io.github.sirallap.rigset/`.

## What to know

- No telemetry, no account, no background network traffic. Network access happens only after your click on "Set up": `pacman` downloads the missing packages of that device, and on the Yeti page the optional RNNoise download
  (`helpers/rigset-setup`) starts only when you click "Set up" on the Yeti page, uses HTTPS, checks the file against a pinned
  SHA-256, and writes only to `~/.local/lib/ladspa/`. Device talk uses local USB, Bluetooth and PipeWire. "Request support" only opens
  a link in your browser.
- Rigset writes settings to a device's onboard memory and never writes its firmware. Read the backup and read-back notes in the README.
- The plugin runs as your user. Only the "Set up" and "Undo setup" buttons use `pkexec`. One prompt installs the udev rules and runs `pacman -S --needed --noconfirm` for the missing packages of that device. Undo runs `pacman -Rns --noconfirm` only for packages that Set up itself installed. A package that another detected device still needs stays.
