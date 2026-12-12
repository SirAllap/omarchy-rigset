# Supported devices, IDs and limits

Back to the [README](../README.md#supported-devices).

## What each device page does

| Device | What the panel does |
|---|---|
| Logitech G PRO X SUPERLIGHT (gen 1) | 4 onboard profiles, DPI stages, report rate, button map, auto-switch by focused window |
| Logitech MX Master 3 | DPI, SmartShift (ratchet / free-spin, threshold), wheel and thumb wheel direction, per-app settings, battery level |
| Logitech MX Keys Mini | Fn inversion, backlight (auto / manual, level), Easy-Switch hosts (read only), per-app settings, battery |
| Keychron Q3 (QMK + VIA) | Key map on 4 layers, lighting (effect, colour, brightness, speed), 16 macros |
| Sony WH-1000XM4 | Listening mode (noise cancelling / ambient), ambient level, voice pass-through, equalizer, DSEE, speak-to-chat, wear detection, auto power-off, touch panel, voice guide (Bluetooth, RFCOMM) |
| System audio | Output chain (equalizer / limiter on your sound card), default output, headphone jack |
| Blue Yeti Nano | Hardware gain with an auto mode, headphone level, voice profiles and Rigset Voice (one PipeWire source with your own filter chain) |
| Audio-Technica ATH-M50xBT2 | Output chain in front of the headphones (presets, 5-band equalizer, preamp, bass), Bluetooth codec and LDAC quality; no vendor command is sent |
| HUAWEI FreeBuds Pro (gen 1) | Settings over the Bluetooth SPP channel (read first, one setting written at a time) |
| MSI MPG 321UX | Brightness, contrast, colour preset, white point and channel gains over DDC/CI (`ddcutil`); one monitor model |
| DH747 BCORNE (Vial) | Layers, key map, knob, lighting and macros over raw HID |

## USB and Bluetooth IDs

Supported USB and Bluetooth IDs: exact ids only, nothing is matched by vendor or by wildcard. A model that is not in this table is not supported, even from the same brand.
The ids are the ones in `helpers/devices.json`, `helpers/udev/*.rules` and the `*-ctl` helpers; the table below lists every model.

| Model | Link | IDs (VID:PID) | Where it is set |
|---|---|---|---|
| Logitech G PRO X SUPERLIGHT (gen 1) | LIGHTSPEED receiver or USB | `046D:C094`, wireless product id `4093` (also `046D:C09B C088 C085 C08C C099 C098 C095 C087 C090 C086 C091`, the G-series mice `rigset-ctl` has a model table for); behind a receiver: `046D:C52B C534 C539 C53A C53D C53F C541 C545 C547 C548 C54D` | `helpers/udev/61-sirallap-rigset-prox.rules`, `-mx-master.rules`, `rigset-ctl` |
| Logitech MX Master 3 | Bluetooth LE (or Bolt/Unifying receiver above) | `046D:B023` | `helpers/devices.json`, `61-sirallap-rigset-mx-master.rules` |
| Logitech MX Keys Mini | Bluetooth LE | `046D:B36A` | `helpers/devices.json`, `61-sirallap-rigset-mx-master.rules` |
| Keychron Q3 (QMK + VIA) | USB | `3434:0123` (raw HID); `3434:0121` is also covered by the rule | `helpers/q3-ctl`, `61-sirallap-rigset-keychron-q3.rules` |
| DH747 BCORNE (Vial) | USB | `6401:45D4` (raw HID) | `helpers/dh747-bcorne-ctl`, `61-sirallap-rigset-dh747-bcorne.rules` |
| Blue Yeti Nano | USB | `046D:0AB1` (and the input node "Blue Microphones Yeti Nano Consumer Control") | `helpers/devices.json`, `61-sirallap-rigset-yeti.rules` |
| Sony WH-1000XM4 | Bluetooth (the page is built and tested on the XM4; the device list also accepts the names XM3 and XM5, untested) | no USB id; by Bluetooth name | `helpers/xm4-ctl`, `helpers/devices.json` |
| Audio-Technica ATH-M50xBT2 | Bluetooth | no USB id; by Bluetooth name `ATH-M50x` | `helpers/devices.json` (`ath`) |
| HUAWEI FreeBuds Pro (gen 1) | Bluetooth | no USB id; exact Bluetooth name `HUAWEI FreeBuds Pro` | `helpers/huawei-freebuds-pro-ctl` |
| MSI MPG 321UX | DDC/CI over the display cable | no USB id; model string `MPG 321UX` (`MPG321UX`); its Mystic Light USB controller `1462:7C91` is only a presence hint | `helpers/monitor-ctl` |

A device Rigset sees but has no page for shows as "Detected, not supported yet: <name> VID:PID" at the foot of the All page, with a link to the device-request template.

## Other devices

Rigset covers the models above. For anything else, these projects have wider device lists:

- [Solaar](https://github.com/pwr-Solaar/Solaar): Logitech receivers (Unifying, Bolt, Lightspeed), pairing and per-device settings.
- [Piper](https://github.com/libratbag/piper) with [libratbag](https://github.com/libratbag/libratbag): DPI, buttons and LEDs of many gaming mice.
- [Vial](https://get.vial.today/): keymap and lighting for any Vial or VIA keyboard.
- [OpenRGB](https://openrgb.org/): RGB lighting for keyboards, mice, RAM, motherboards and more.
- [HeadsetControl](https://github.com/Sapd/HeadsetControl): sidetone, battery and LEDs of many USB gaming headsets.
- [ddcui](https://github.com/rockowitz/ddcui) (on top of `ddcutil`): any monitor that speaks DDC/CI.

Want a device added here? Open a [device request](../.github/ISSUE_TEMPLATE/device_request.yml) (vendor and model, USB ID from `lsusb` or the Bluetooth name, protocol docs); you can test on the real device, say so.

## Known limits

- MX Master 3 and MX Keys Mini: hosts are shown, never switched from the PC (the device would leave this PC).
- MX Master 3: the button list is read only; remapping needs a running daemon and is not part of this plugin.
- Keychron Q3: the knob turn is fixed in the firmware (VIA cannot remap it); pressing it is a normal key.
- Yeti Nano: the polar pattern is read live and set from the panel; mute light and sidetone are set on the mic itself and the PC cannot read or change them.
- MX Keys Mini key hit-boxes match the Spanish ISO Mac layout.
- PRO X: keyboard and media button codes are untested on hardware; DPI-action codes are not written.
- The device pictures in `assets/art` and `assets/sil` are stipple/outline drawings traced from reference photos of each product, mostly the makers' product photos (no photo and no brand marks are in the repository). They show which device a page belongs to. They are not claimed as MIT: see `NOTICE`. Device names belong to their owners and this plugin is unaffiliated with them. Without a picture the panel draws a silhouette.
- Monitor: one model (MSI MPG 321UX) over DDC/CI. Audio: the headphone jack logic assumes the usual HDA port names.
- English README only; the panel itself ships English and Spanish.
