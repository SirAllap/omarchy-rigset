<p align="center"><img src="assets/rigset-logo.svg" alt="Rigset" width="96"></p>
<h1 align="center">Rigset</h1>
<p align="center"><b>One panel for your whole desk.</b></p>
<p align="center">Your mouse changes by itself when a game or app comes to the front. Mic, keyboards, headphones and monitor are in the same Omarchy panel.</p>
<p align="center">
  <img alt="Omarchy 4.6+" src="https://img.shields.io/badge/Omarchy-4.6%2B-4a90ff">
  <img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-3ddc97">
</p>
<p align="center"><a href="#install">Install</a> · <a href="#what-it-does">What it does</a> · <a href="#supported-devices">Devices</a> · <a href="#safety">Safety</a></p>

<img src="preview.png" alt="Rigset: open a game and the PRO X mouse is ready; new devices are spotted" width="100%">

## Ten devices. Ten apps. I wanted one.

Every desk device ships its own app, with its own window and its own update. Rigset puts them in one panel on your bar, reads back every write it makes, and switches settings when the window in front changes.

## Install

    omarchy plugin add https://github.com/SirAllap/omarchy-rigset.git --enable
    omarchy bar put io.github.sirallap.rigset --section right

Then open the panel and press **Set up** once on a device page that asks for it (one `pkexec` prompt). It installs that device's udev rule files and the packages of that device that are missing (`pacman -S --needed --noconfirm`, listed in [docs/dependencies.md](docs/dependencies.md)). The panel shows what it will do before you click. pacman uses the network. The undo button removes only the packages Set up installed.

**Update:** `omarchy plugin update io.github.sirallap.rigset`, then press **Set up** again to refresh an installed rule.
**Remove:** `omarchy plugin remove io.github.sirallap.rigset`. Before you do, stop the helpers and clean up the user units and udev rules Rigset may have left: see [Removal](docs/removal.md).

## What it does

### Open a game. The mouse is ready.
<img src="docs/media/loop-game.webp" alt="A game gets focus and the mouse changes profile" width="100%">

When a game gets focus, Rigset switches the PRO X mouse (and the BCORNE board, in gaming mode) to your game settings. When you leave, it puts the old ones back.

### Each app gets its own mouse.
<img src="docs/media/loop-apps.webp" alt="Different programs get different mouse settings" width="100%">

Pick DPI, scroll behaviour and more per program. It follows the focused window from Hyprland events, with no background service for it.

### Get loud. The mic turns you down.
<img src="docs/media/loop-mic.webp" alt="The Yeti gain drops when the voice is loud" width="100%">

The Blue Yeti Nano's auto gain lowers the hardware gain when you clip and raises it again when you speak quietly. Voice profiles and Rigset Voice (one PipeWire source with your own filter chain) sit beside it.

### Every band. Every codec.
<img src="docs/media/loop-sound.webp" alt="Equalizer bands and Bluetooth codecs" width="100%">

A 5-band equalizer, preamp and bass for system audio and the ATH-M50xBT2, an equalizer for the Sony XM4, and the Bluetooth codec and LDAC quality.

### New theme? The keys wear it.
<img src="docs/media/loop-theme.webp" alt="The keyboard lighting follows the Omarchy theme" width="100%">

Turn on **Follow theme** on the Keychron Q3 or the BCORNE and its lighting follows the Omarchy accent colour after every theme change.

### Plug in something new. Rigset spots it.
<p align="center"><img src="docs/media/new-device.png" alt="The New device card: Orbit Pad, keyboard, USB, with a Request support button" width="340"></p>

A device Rigset does not know gets a "New device" card by itself, and **Request support** opens a prefilled issue with its name and USB ID. To wire it in yourself there are nine starter kits (mouse, keyboard, headphones, mic, monitor and more) and a step-by-step guide: [docs/wiring.md](docs/wiring.md).

[Watch the full film (59 s, sound)](https://github.com/SirAllap/omarchy-rigset/releases/latest/download/rigset-promo.mp4)

<sub>The pictures show the real panel with simulated devices; the game, editor, browser and the Orbit Pad are invented.</sub>

## Supported devices

| Device | What the panel does |
|---|---|
| Logitech G PRO X SUPERLIGHT (gen 1) | Onboard profiles, DPI, report rate, buttons, auto-switch per app |
| Logitech MX Master 3 | DPI, SmartShift, wheels, per-app settings, battery |
| Logitech MX Keys Mini | Fn, backlight, per-app settings, battery |
| Keychron Q3 | Key map on 4 layers, lighting, 16 macros |
| DH747 BCORNE (Vial) | Layers, keys, knob, lighting, macros, gaming mode |
| Blue Yeti Nano | Hardware gain with auto mode, voice profiles |
| Sony WH-1000XM4 | Listening mode, equalizer, ambient level and more |
| Audio-Technica ATH-M50xBT2 | Equalizer chain, Bluetooth codec |
| HUAWEI FreeBuds Pro (gen 1) | Settings over Bluetooth |
| MSI MPG 321UX | Brightness, contrast, colour over DDC/CI |
| System audio | Output chain, default output, headphone jack |

Exact USB and Bluetooth IDs, per-device detail and known limits: [docs/devices.md](docs/devices.md). Only exact models are supported, none by brand.

**Yours is not here?** Read [how to wire in a device](docs/wiring.md) or open a [device request](https://github.com/SirAllap/omarchy-rigset/issues/new?template=device_request.yml).

## Safety

Rigset never writes firmware, never enters DFU or bootloader mode, never factory-resets and never pairs a device. Before the first write to a device its settings are saved to `~/.local/state/io.github.sirallap.rigset/`, and **Restore original** writes them back. Every write is read back. A vendor protocol can still behave differently on your unit: use it at your own risk, with no warranty (see [LICENSE](LICENSE)).

<sub>Rigset is an independent project, not affiliated with, endorsed by or sponsored by Logitech, Keychron, Sony, Blue Microphones, MSI, Audio-Technica, HUAWEI, Epic Games or Omarchy. All product names and trademarks belong to their owners and are used only to name compatible devices. See also [NOTICE](NOTICE).</sub>

## Keys and commands

| Key | Does |
|---|---|
| `1`-`4` | pick a profile, layer or host |
| `←` `→` / `↑` `↓` | step the stage / DPI by 50 (Performance) |
| `Ctrl+Tab` | next section |
| `Tab` / `Shift+Tab` | walk every control (`Enter` or `Space` presses) |
| `?` | all shortcuts |
| `Esc` | close |

Commands: `omarchy-shell io.github.sirallap.rigset toggle` (also `open`, `close`, `device ID`, `tab N`, `profile N`).

## Requirements

Omarchy 4.6 or newer (tested on 4.6.1), Python 3, `hyprctl`, `wpctl` / `pactl` (PipeWire) and `amixer`. Each device lists what else it needs (`ddcutil`, `bluez`, `jq`, `upower` ...) in `helpers/<id>.requirements.json`; the panel shows what is missing, and "Set up" can install the missing packages. The panel uses the "JetBrainsMono Nerd Font Propo" font, which is not shipped. The PRO X needs nothing installed by hand: the MIT-licensed HID++ module of `gpro-control` is bundled in `helpers/gpro_control/` (see [NOTICE](NOTICE)). No account, no telemetry. Network only for the pacman packages and the optional RNNoise download, both started by your click on "Set up". Detail: [docs/dependencies.md](docs/dependencies.md).

## More

[docs/](docs/) ([layout and performance](docs/layout.md), [adding a device](docs/wiring.md), [CI](docs/ci.md)) · [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) · [CHANGELOG](CHANGELOG.md) · [LICENSE](LICENSE) (MIT; the device drawings are not claimed as MIT, see [NOTICE](NOTICE)).

Run the tests (needs `python3`, `node` and `quickshell`; no test writes to a real device):

    QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -p 'test_*.py'
