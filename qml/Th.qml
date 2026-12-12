pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons

// Design tokens of the G PRO panel. Everything derives from Commons.Color, so a
// theme switch re-tints the panel live. Profile accents keep their identity
// (blue, violet, cyan, electric) and are darkened on light themes.
QtObject {
  id: thm

  property int prof: 1

  readonly property int confirmMs: 3500  // how long a two-click confirm stays armed
  // where the helpers keep state (they honour XDG_STATE_HOME too)
  readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state")) + "/io.github.sirallap.rigset"

  // The ONE place that knows the plugin layout (qml/ helpers/ shaders/ js/ assets/). Use these, never Qt.resolvedUrl("x").
  function helper(name) { return decodeURIComponent(Qt.resolvedUrl("../helpers/" + name).toString().replace(/^file:\/\//, "")) }  // file path, for commands
  function component(name) { return Qt.resolvedUrl(name) }  // a .qml file in qml/
  function asset(path) { return Qt.resolvedUrl("../assets/" + path) }
  // A decode size that steps in 128 px buckets (2x the displayed size): a box that animates its width must not make an Image decode its file again on every frame
  function decodePx(v) { return Math.max(128, Math.ceil(v * 2 / 128) * 128) }
  function shader(name) { return Qt.resolvedUrl("../shaders/" + name) }
  function local(path) { return Qt.resolvedUrl("../assets-local/" + path) }  // git-ignored, user-supplied art
  // A fresh clone has no assets-local/: probe once so Image items stay on "" (no missing-file warning) and the drawn fallback shows
  property FileView localProbe: FileView { path: decodeURIComponent(Qt.resolvedUrl("../assets-local/hero.png").toString().replace(/^file:\/\//, "")); blockLoading: true; printErrors: false }
  readonly property bool hasLocalArt: localProbe.loaded
  function localArt(path) { return hasLocalArt ? local(path) : "" }
  // Helper errors: the helper sends a stable code, the UI shows translated text. The English detail goes to the log only.
  readonly property var errText: ({
    busy: "Another program is using the device",
    codec_busy: "Another device is using this codec",
    no_permission: "No permission to use the device",
    blocked: "Rigset does not send this to the device",
    crc_invalid: "The data on the device looks damaged, nothing was written",
    readback_mismatch: "The device did not keep the value",
    timeout: "The device took too long to answer",
    no_answer: "The helper gave no answer",
    no_backup: "There is no backup to restore",
    no_device: "Device not found",
    offline: "Switch the device on",
    no_recording: "Record a test first",
    not_running: "The background service is not running",
    unsupported: "The device does not support this",
    bad_args: "The request was not valid",
    io: "Could not read or write the device",
    locked: "Sound is set on the headphones. Turn on Shape the sound here as well.",
    failed: "Something went wrong"
  })
  // what: the device kind of the page ("mouse", "keyboard", ...): names it in the "switch on" text
  readonly property var offlineText: ({ mouse: "Switch the mouse on", keyboard: "Switch the keyboard on" })
  function err(r, what) {
    if (!r) return t(errText.failed)
    if (r.error) console.warn("rigset helper:", r.code || "", r.error)
    if (r.code === "offline" && what && offlineText[what]) return t(offlineText[what])
    if (r.code && errText[r.code]) return t(errText[r.code])
    return r.error ? String(r.error) : t(errText.failed)   // no code: a text the UI wrote itself
  }
  property QtObject tr: Commons.Translations { directory: Qt.resolvedUrl("../i18n") }
  // Strings: the English text is the key; a catalog entry translates it.
  // Settings > Language: "" follows the system; "en" / "es" read that catalog here (the English text is the key, so "en" is the key itself)
  property string lang: ""
  property var langStrings: ({})
  property int langRev: 0           // t() reads it: every binding that calls Th.t() re-evaluates the moment the language or its catalog changes
  // read with FileView: Qt 6 refuses XMLHttpRequest on file:// unless QML_XHR_ALLOW_FILE_READ is set, so Español never loaded
  property FileView esFile: FileView {
    path: thm.lang === "es" ? String(Qt.resolvedUrl("../i18n/es.json")).replace(/^file:\/\//, "") : ""
    blockLoading: true
    onLoaded: { try { thm.langStrings = JSON.parse(text()) } catch (e) { thm.langStrings = ({}) }; thm.langRev++ }
  }
  onLangChanged: { if (lang !== "es") langStrings = ({}); langRev++ }
  // a control that held the keyboard gives it back to the panel's key catcher (the item that owns `closeRequested`), so 1-4, arrows and Esc work again
  function releaseFocus(item) {
    let p = item ? item.parent : null
    while (p && p.closeRequested === undefined) p = p.parent
    if (p) p.forceActiveFocus(); else if (item) item.focus = false
  }
  function t(key) {
    const rev = langRev   // dependency only
    if (lang !== "") { const o = langStrings[key]; return (typeof o === "string" && o !== "") ? o : key }
    const v = tr.t(key); return (v === undefined || v === null || v === "") ? key : v
  }
  // plural: the catalog holds one key per form; the count picks it (en/es: 1 is singular, else plural)
  function tn(n, one, other) { return t(n === 1 ? one : other).arg(n) }
  readonly property string sans: "Inter Variable"
  readonly property string mono: "JetBrainsMono Nerd Font Propo"

  readonly property color base: Commons.Color.popups.background
  readonly property color fg: Commons.Color.popups.text
  readonly property bool light: base.hslLightness > 0.62

  // shared selected-row fill: neutral, so a yellow or violet accent never turns olive/brown
  function selFill() { return light ? Qt.rgba(0, 0, 0, 0.06) : Qt.rgba(1, 1, 1, 0.07) }
  function mix(a, b, k) { a = Qt.color(a); b = Qt.color(b); return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, 1) }
  function lin(v) { return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }
  function lum(c) { return 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b) }
  function contrast(a, b) { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) }
  // c moved toward the foreground until it reads at least `min`:1 on bg
  function readable(c, bg, min) {
    let k = 0
    let r = c
    while (k < 1 && contrast(r, bg) < min) { k += 0.05; r = mix(c, fg, k) }
    return r
  }

  readonly property color bg1: light ? base : Qt.darker(base, 1.28)
  readonly property color bg2: light ? Qt.darker(base, 1.04) : Qt.darker(base, 1.55)
  readonly property color fg2: mix(fg, bg1, light ? 0.18 : 0.2)
  readonly property color mu: readable(mix(fg, bg1, light ? 0.34 : 0.38), bg1, 4.5)
  readonly property color dim: readable(mix(fg, bg1, light ? 0.42 : 0.5), bg1, 4.5)
  readonly property color on: light ? "#ffffff" : bg1
  readonly property color urgent: Commons.Color.urgent
  readonly property color warn: Commons.Color.warning
  readonly property color good: light ? "#2e8b3d" : "#9ece6a"
  readonly property color engr: mix(fg, bg1, light ? 0.45 : 0.4)
  // white knobs need an edge on light cards (>=3:1 vs bg1); none in dark themes
  readonly property color knobEdge: readable(mix(fg, bg1, 0.5), bg1, 3)
  readonly property real knobBw: light ? 1.5 : 0
  function fa(k) { return Qt.alpha(fg, k) }   // foreground at alpha k

  readonly property var names: ["Desktop", "Gaming", "Precision", "Speed"]
  readonly property var icons: ["monitor", "swords", "target", "bolt"]
  // ONE fixed colour per mode index, never the Omarchy theme: Desktop blue, Gaming purple, Precision cyan, Speed amber, 4 green, 5 red.
  // The theme accent (Th.c) is for app chrome only (tabs, buttons, rail), never for a mode.
  readonly property var accents: [
    light ? "#2a62d4" : "#4d8dff",
    light ? "#7c3aed" : "#a970ff",
    light ? "#0a85b8" : "#3ee0ff",
    light ? "#a8690c" : "#ffd84a",
    light ? "#2e8b3d" : "#7ee787",
    light ? "#c43d52" : "#ff7a8c"
  ]
  // ONE palette for every mode switcher (profiles, layers, listening modes, presets, hosts): the same mode index is the
  // same colour on every page and never repeats inside one (6 distinct hues; 0-3 are the PRO X profile accents)
  function acc(i) { return accents[Math.max(0, Math.min(accents.length - 1, i))] }
  function mode(i) { return acc(i) }
  // ONE source for every device tint (tiles, pages): hues are derived from the theme accent, never brand colours.
  // kind hue offsets turn around the accent; a live backlight (hue/sat 0..255 from q3-ctl) replaces the hue, and
  // white / off / unread falls back to the accent. Same saturation and lightness band for all, so tints sit together.
  function hsv255(h, s) {
    h = (h / 255) * 6; s = s / 255
    const i = Math.floor(h) % 6, f = h - Math.floor(h)
    const p = 1 - s, q = 1 - f * s, t = 1 - (1 - f) * s
    const c = [[1, t, p], [q, 1, p], [p, 1, t], [p, q, 1], [t, p, 1], [1, p, q]][i]
    return Qt.rgba(c[0], c[1], c[2], 1)
  }
  function tuned(hue, sat) {
    return Qt.hsla(hue, Math.max(0.5, Math.min(0.85, sat)), light ? 0.36 : 0.68, 1)
  }
  function backlightTone(effect, brightness, hue, sat) {
    if (effect === undefined || effect < 1 || brightness === 0 || sat < 40 || hue < 0) return accents[0]
    const h = hsv255(hue, 255)
    return mix(tuned(h.hslHue, 0.7), accents[0], 0.15)
  }
  // Colour of a mode index (Th.mode), or the neutral tint while the mode is not known yet. Pages and tiles both use it.
  readonly property color neutral: mix(bg2, fg2, 0.5)
  function modeTone(i) { return i === undefined || i < 0 ? neutral : acc(i) }
  // DH747 BCORNE. Normal = the colour the board's LEDs have: the Omarchy accent while "follow theme" is on (live), else the Lighting colour last seen
  // on the board (Dh747Theme.hue/sat, kept in a file); no colour known yet = the Desktop blue. Gaming = rainbow: art, body and tile paint a hue
  // gradient (RainbowFill), everything that takes ONE colour (chip, dots, selection, glow) takes rainbowNow, a slow hue sweep.
  property real rainbowHue: 0.75
  readonly property bool rainbowMotion: Style.duration(100) > 0
  property bool rainbowPeek: false      // the BCORNE page shows Gaming without the board being in it
  NumberAnimation on rainbowHue { from: 0; to: 1; duration: 24000; loops: Animation.Infinite; running: rainbowMotion && (FxState.bcGame || rainbowPeek) }
  readonly property color rainbowNow: Qt.hsla(rainbowHue, 0.85, light ? 0.45 : 0.66, 1)
  readonly property color bcNormal: Dh747Theme.follow ? c : (Dh747Theme.hue >= 0 ? backlightTone(1, 1, Dh747Theme.hue, Dh747Theme.nSat) : acc(0))
  function bcTone(game) { return game ? rainbowNow : bcNormal }
  // Colour of a device drawing: its mode tone; a device with no mode (neutral) takes the theme accent.
  function artTone(t) { return Qt.colorEqual(t, neutral) ? c : t }
  // Tint of a device tile: its CURRENT mode (s.mode, published by the page or read at startup by ModeProbe); Q3 follows
  // the live backlight. Unknown -> neutral, never a per-device default.
  // the ATH-M50xBT2 has one mode (the Rigset Output preset); with Output off it keeps its own quiet base tone, never none
  // a fixed calm sea green ("studio monitor"): not the XM4 blue, the monitor cyan, the mic purple or the mouse blue, and clear on a dark tile
  readonly property color athBase: light ? "#2a8f74" : "#5ec8a8"
  // preset index -> colour: Flat is the base green, the others keep their own tone
  function athMode(i) { return i === 0 ? athBase : acc(i) }
  // System audio has ONE accent of its own: no preset, no PRO X profile colour ever drives it (page, tile)
  readonly property color sysBase: light ? "#3a6fb4" : "#7ea6e6"
  function deviceTone(e, s) {
    if (e && e.id === "sysaudio") return sysBase
    if (/ATH-M50x/i.test((e && e.name) || "")) return s && s.mode !== undefined && s.mode >= 0 ? athMode(s.mode) : athBase
    if (/DH747 BCORNE/i.test((e && e.name) || "")) return bcTone(FxState.bcGame)
    if (/Q3/i.test((e && e.name) || "")) return s && s.kind !== undefined ? backlightTone(s.kind === "" ? -1 : (s.kind === "Off" ? 0 : 1), 1, s.hue === undefined ? -1 : s.hue, s.sat === undefined ? 0 : s.sat) : neutral
    // Yeti: Custom / unknown keeps the page accent (YetiPage.tone), never neutral
    if (/Yeti/i.test((e && e.name) || "")) return s && s.mode !== undefined && s.mode >= 0 ? modeTone(s.mode) : acc(0)
    return modeTone(s && s.mode !== undefined ? s.mode : -1)
  }
  // c = the Omarchy theme accent, the ONE accent of the app chrome of the whole panel (rail, Auto toggle, new-device card, every other card).
  // pc = the PRO X profile tone (follows the mouse profile): ONLY the PRO X desk card and the PRO X page use it.
  readonly property color c: light ? Qt.darker(Commons.Color.accent, 1.3) : Commons.Color.accent
  property color pc: acc(prof)
  Behavior on pc { ColorAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }
  readonly property color border: mix(Commons.Color.popups.border, c, 0.52)
  readonly property real boost: light ? 0.6 : 1.0
  readonly property bool additive: !light
  // Device photo blend (DevicePhoto.qml): how far a cut-out photo is pulled into the scene. Dark pages: a
  // little darker, a touch more colour, tinted toward the panel, faint accent rim. Light pages: left as shot.
  readonly property real photoGain: light ? 1.0 : 0.86
  readonly property real photoSat: light ? 1.0 : 1.08
  readonly property real photoMult: light ? 0.0 : 0.22
  readonly property real photoRim: light ? 0.0 : 0.10
  readonly property real photoFeather: 1.0     // px: edge erode + soften + defringe radius
}
