# Dependencies and set-up detail

Back to the [README](../README.md#requirements).

- Omarchy 4.6 or newer (tested on 4.6.1) (Quickshell, Qt 6, Hyprland), `python` 3, `hyprctl`, `wpctl` / `pactl` (PipeWire), `amixer`.
  Per device: `ddcutil` (monitor), `bluez` / `bluetoothctl` (Bluetooth devices), `jq`, `upower`, `wl-clipboard` (optional, copy buttons), `systemd` user units.
  Each device lists exactly what it needs in `helpers/<id>.requirements.json` (see [requirements.md](requirements.md)); the panel shows what is missing.
- Fonts are not shipped: the panel uses "JetBrainsMono Nerd Font Propo" (`qml/Th.qml`); install it, or Qt picks a fallback font.
- PRO X: nothing to install by hand. The HID++ transport (`hidpp.py` of the `gpro-control` project, MIT licence, github.com/swylem/gpro-control, version 0.8.1)
  is bundled unchanged in `helpers/gpro_control/` with its licence text (see `NOTICE`); `rigset-ctl` imports it from there, never from `/usr/lib`. The only Set up step
  for the PRO X is the udev rule (the same one-time `pkexec` prompt as the other devices). If you also have the `gpro-control` package, Rigset ignores it.
- Voice chain: PipeWire filter-chain. Noise reduction needs the RNNoise LADSPA plugin at
  `~/.local/lib/ladspa/librnnoise_ladspa.so` (RNNoise, github.com/werman/noise-suppression-for-voice or a self-built `librnnoise_ladspa.so`;
  a separate download, not shipped here); without it that step is skipped silently.
- HID access: each device page offers a one-time "Set up". One `pkexec` prompt installs that device's udev rule and the packages of that device that are missing (table below)
  (fixed rule text, exact argv, no wildcard sudo). The panel lists what it will do before you click. The rules are the files in `helpers/udev/` (`61-sirallap-rigset-<device>.rules`); each names only that device's listed product IDs.
  They grant the logged-in user access (`uaccess`); they do not remove or replace any package rule. After updating the plugin press "Set up" again to refresh an installed rule.
- Shaders ship compiled (`*.frag.qsb`). After editing a `.frag`:
  `cd shaders && /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o NAME.frag.qsb NAME.frag`.

## Packages that "Set up" installs

"Set up" installs the missing ones with `pacman -S --needed --noconfirm`, in the same `pkexec` prompt as the udev rules. Packages you already have are not touched. "Undo setup" removes with `pacman -Rns --noconfirm` only what Set up installed. Source: `helpers/<device>.requirements.json`.

| Device | Required | Optional |
|---|---|---|
| Sony WH-1000XM4, Audio-Technica ATH-M50xBT2, HUAWEI FreeBuds Pro | `bluez-utils` | `libpulse`, `pipewire` |
| MSI MPG 321UX | `ddcutil` | `usbutils` |
| System audio | `alsa-utils`, `pipewire`, `wireplumber`, `libpulse` | `lsp-plugins-lv2` |
| Blue Yeti Nano | `alsa-utils` | `lsp-plugins-lv2` |
| PRO X, MX Master 3, Keychron Q3, DH747 BCORNE | none (udev rule only) | none |

The MSI monitor also needs the `i2c-dev` kernel module. Set up does not load it: the panel shows `sudo modprobe i2c-dev` for you to run.

## Privacy

No account, no telemetry. Network access happens only after your click on "Set up": `pacman` downloads the missing packages, and the Yeti page also has the optional RNNoise download (HTTPS, checked against a pinned SHA-256). Settings and backups live in `~/.local/state/io.github.sirallap.rigset/`.
