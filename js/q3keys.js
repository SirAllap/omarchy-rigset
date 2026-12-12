.pragma library

// Keychron Q3 (ISO, knob) helpers for the Q3 page: the key layout, QMK keycode
// names (protocol 9 numbering), the action picker catalogue and a few colour
// helpers. Pure functions only, so they can be tested without the shell.

// ---- layout: original data, written for Rigset (MIT) ----
// Geometry: the standard ISO 75% layout on a 1u grid (Tab 1.5, Caps 1.75, LShift 1.25, ISO Enter 1.25/1.5 L-shape,
// Backspace 2, RShift 2.75, Space 6.25, bottom row 1.25u mods), 0.25u gaps between groups. Written by hand.
// Matrix: nothing here is copied from a keyboard definition. PROBE is the base layer (Windows, layer 2) that our own Q3
// reported over HID (q3-ctl read: keymap[2], 6 rows x 16 cols). Every key below is named by the keycode it carries
// there, and its (row, col) is looked up in PROBE.
const PROBE = [
  [41, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 168, 70, 24458],
  [53, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 45, 46, 42, 73, 74],
  [43, 20, 26, 8, 21, 23, 28, 24, 12, 18, 19, 47, 48, 40, 76, 77],
  [57, 4, 22, 7, 9, 10, 11, 13, 14, 15, 51, 52, 78, 50, 23747, 75],
  [225, 100, 29, 27, 6, 25, 5, 17, 16, 54, 55, 56, 0, 229, 79, 82],
  [224, 227, 226, 0, 0, 0, 44, 170, 169, 0, 230, 231, 20739, 228, 80, 81]]

// One entry per key: [keycode on the base layer, width (default 1), gap before it (default 0), extra (ISO enter)].
// Rows are 1u apart; the function row has a 0.25u gap below it.
const ISO_ENTER = { w: 1.25, h: 2, w2: 1.5, h2: 1, x2: -0.25 }
const ROWS = [
  [[41], [58, 1, 0.25], [59], [60], [61], [62, 1, 0.25], [63], [64], [65], [66, 1, 0.25], [67], [68], [69],
   [168, 1, 0.25], [70, 1, 0.25], [24458], [23747]],
  [[53], [30], [31], [32], [33], [34], [35], [36], [37], [38], [39], [45], [46], [42, 2], [73, 1, 0.25], [74], [75]],
  [[43, 1.5], [20], [26], [8], [21], [23], [28], [24], [12], [18], [19], [47], [48], [40, 1.25, 0.25, ISO_ENTER],
   [76, 1, 0.25], [77], [78]],
  [[57, 1.75], [4], [22], [7], [9], [10], [11], [13], [14], [15], [51], [52], [50]],
  [[225, 1.25], [100], [29], [27], [6], [25], [5], [17], [16], [54], [55], [56], [229, 2.75], [82, 1, 1.25]],
  [[224, 1.25], [227, 1.25], [226, 1.25], [44, 6.25], [230, 1.25], [231, 1.25], [20739, 1.25], [228, 1.25],
   [80, 1, 0.25], [81], [79]]]

const KNOB = { r: 0, c: 13 }

function matrixOf(code) {
  for (let r = 0; r < PROBE.length; r++) {
    const c = PROBE[r].indexOf(code)
    if (c >= 0) return { r: r, c: c }
  }
  return null
}

// ROWS -> [{ r, c, x, y, w, h, w2, h2, x2 }] in key units (w2 > 0 only for the ISO enter)
function buildKeys(rows) {
  const keys = []
  let y = 0
  for (let i = 0; i < rows.length; i++) {
    let x = 0
    if (i === 1) y += 0.25
    for (const e of rows[i]) {
      const m = matrixOf(e[0])
      const w = e[1] || 1
      x += e[2] || 0
      const x2 = e[3] || {}
      keys.push({ r: m.r, c: m.c, x: x, y: y, w: w, h: x2.h || 1, w2: x2.w2 || 0, h2: x2.h2 || 0, x2: x2.x2 || 0 })
      x += w
    }
    y += 1
  }
  return keys
}
const KEYS = buildKeys(ROWS)
function bounds() {
  let w = 0
  let h = 0
  for (const k of KEYS) { w = Math.max(w, k.x + k.w); h = Math.max(h, k.y + k.h) }
  return { w: w, h: h }
}

// ---- keycode names ----
const BASIC = {}
function def(code, short, long) { BASIC[code] = [short, long || short] }
for (let i = 0; i < 26; i++) def(0x04 + i, String.fromCharCode(65 + i))
"1234567890".split("").forEach(function(ch, i) { def(0x1E + i, ch) })
def(0x28, "Ent", "Enter"); def(0x29, "Esc"); def(0x2A, "Bksp", "Backspace"); def(0x2B, "Tab"); def(0x2C, "Spc", "Space")
def(0x2D, "-", "Minus"); def(0x2E, "=", "Equal"); def(0x2F, "[", "Left bracket"); def(0x30, "]", "Right bracket"); def(0x31, "\\", "Backslash")
def(0x32, "#", "ISO hash"); def(0x33, ";", "Semicolon"); def(0x34, "'", "Quote"); def(0x35, "`", "Grave"); def(0x36, ",", "Comma")
def(0x37, ".", "Period"); def(0x38, "/", "Slash"); def(0x39, "Caps", "Caps Lock")
for (let i = 0; i < 12; i++) def(0x3A + i, "F" + (i + 1))
def(0x46, "PrtSc", "Print Screen"); def(0x47, "ScrLk", "Scroll Lock"); def(0x48, "Pause"); def(0x49, "Ins", "Insert"); def(0x4A, "Home")
def(0x4B, "PgUp", "Page Up"); def(0x4C, "Del", "Delete"); def(0x4D, "End"); def(0x4E, "PgDn", "Page Down")
def(0x4F, "→", "Right"); def(0x50, "←", "Left"); def(0x51, "↓", "Down"); def(0x52, "↑", "Up")
def(0x53, "Num", "Num Lock"); def(0x54, "K/", "Keypad /"); def(0x55, "K*", "Keypad *"); def(0x56, "K-", "Keypad -"); def(0x57, "K+", "Keypad +")
def(0x58, "KEnt", "Keypad Enter")
for (let i = 0; i < 9; i++) def(0x59 + i, "K" + (i + 1), "Keypad " + (i + 1))
def(0x62, "K0", "Keypad 0"); def(0x63, "K.", "Keypad .")
def(0x64, "\\|", "ISO backslash (US)"); def(0x65, "Menu", "Application")
for (let i = 0; i < 12; i++) def(0x68 + i, "F" + (i + 13))
def(0xE0, "LCtl", "Left Ctrl"); def(0xE1, "LSft", "Left Shift"); def(0xE2, "LAlt", "Left Alt"); def(0xE3, "Sup", "Super")
def(0xE4, "RCtl", "Right Ctrl"); def(0xE5, "RSft", "Right Shift"); def(0xE6, "RAlt", "Right Alt / AltGr"); def(0xE7, "RSup", "Right Super")
// consumer (QMK 0.13-0.15 numbering)
def(0xA5, "Pwr", "System power"); def(0xA6, "Slp", "System sleep"); def(0xA7, "Wake", "System wake")
def(0xA8, "Mute"); def(0xA9, "Vol+", "Volume up"); def(0xAA, "Vol-", "Volume down"); def(0xAB, "Next", "Next track")
def(0xAC, "Prev", "Previous track"); def(0xAD, "Stop", "Stop"); def(0xAE, "Play", "Play / Pause"); def(0xAF, "Sel", "Media select")
def(0xB0, "Ejct", "Eject"); def(0xB1, "Mail"); def(0xB2, "Calc", "Calculator"); def(0xB3, "PC", "My computer"); def(0xB4, "Srch", "Web search")
def(0xB5, "Home", "Web home"); def(0xB6, "Back", "Web back"); def(0xB7, "Fwd", "Web forward"); def(0xB8, "WStp", "Web stop")
def(0xB9, "Rfsh", "Web refresh"); def(0xBA, "Fav", "Web favourites"); def(0xBB, "FF", "Fast forward"); def(0xBC, "Rew", "Rewind")
def(0xBD, "Bri+", "Brightness up"); def(0xBE, "Bri-", "Brightness down")
// mouse keys
def(0xCD, "M↑", "Mouse up"); def(0xCE, "M↓", "Mouse down"); def(0xCF, "M←", "Mouse left"); def(0xD0, "M→", "Mouse right")
def(0xD1, "Btn1", "Mouse button 1"); def(0xD2, "Btn2", "Mouse button 2"); def(0xD3, "Btn3", "Mouse button 3")
def(0xD4, "Btn4", "Mouse button 4"); def(0xD5, "Btn5", "Mouse button 5")
def(0xD9, "Wh↑", "Wheel up"); def(0xDA, "Wh↓", "Wheel down"); def(0xDB, "Wh←", "Wheel left"); def(0xDC, "Wh→", "Wheel right")
def(0xDD, "Acc0", "Mouse accel 0"); def(0xDE, "Acc1", "Mouse accel 1"); def(0xDF, "Acc2", "Mouse accel 2")
// Keychron custom keycodes of this firmware (VIA definition customKeycodes), then RGB and NKRO
const CUSTOM = ["MCtrl:Mission Control", "LPad:Launch Pad", "LOpt:Left Option", "ROpt:Right Option", "LCmd:Left Cmd", "RCmd:Right Cmd",
  "Siri:Siri", "Task:Task View", "File:File Explorer", "SShot:Screen Shot", "Cortana:Cortana"]
CUSTOM.forEach(function(s, i) { const p = s.split(":"); def(0x5F80 + i, p[0], p[1]) })
const RGBK = ["RGB:RGB toggle", "Mode+:RGB next effect", "Mode-:RGB previous effect", "Hue+:RGB hue up", "Hue-:RGB hue down",
  "Sat+:RGB saturation up", "Sat-:RGB saturation down", "Val+:RGB brightness up", "Val-:RGB brightness down", "Spd+:RGB speed up", "Spd-:RGB speed down"]
RGBK.forEach(function(s, i) { const p = s.split(":"); def(0x5CC2 + i, p[0], p[1]) })
def(0x5C14, "NKRO", "NKRO toggle")
// macros: protocol 9 numbering MACRO0..MACRO15 = 0x5F12..0x5F21 (the-via/app key-to-byte/default.ts, _QK_MACRO)
const MACRO_KEY0 = 0x5F12
const MACRO_COUNT = 16
for (let i = 0; i < MACRO_COUNT; i++) def(MACRO_KEY0 + i, "M" + i, "Macro " + i)
function isMacroKey(code) { return code >= MACRO_KEY0 && code < MACRO_KEY0 + MACRO_COUNT }
def(0x0000, "", "No key"); def(0x0001, "▽", "Transparent")

const MODNAMES = [[1, "Ctrl"], [2, "Shift"], [4, "Alt"], [8, "Super"]]
function modsName(m) {
  if ((m & 0xF) === 0xF) return "Hyper"
  if ((m & 0xF) === 0x7) return "Meh"
  const p = []
  for (const x of MODNAMES) if (m & x[0]) p.push(x[1])
  return p.join("+")
}
function modsShort(m) {
  if ((m & 0xF) === 0xF) return "Hyp"
  if ((m & 0xF) === 0x7) return "Meh"
  const p = []
  const s = { 1: "C", 2: "S", 4: "A", 8: "⌘" }
  for (const x of MODNAMES) if (m & x[0]) p.push(s[x[0]])
  return p.join("")
}
function hex4(code) { return "0x" + ("0000" + code.toString(16).toUpperCase()).slice(-4) }

// code -> { s: keycap text, l: long name, k: kind }, kind: key | mod | layer | combo | trans | none | other
function describe(code) {
  if (BASIC[code]) {
    const b = BASIC[code]
    const k = code === 0 ? "none" : (code === 1 ? "trans" : (code >= 0xE0 && code <= 0xE7 ? "mod" : "key"))
    return { s: b[0], l: b[1], k: k }
  }
  const lay = code & 0xFF
  if (code >= 0x0100 && code <= 0x1FFF) {
    const m = (code >> 8) & 0xF
    const base = BASIC[code & 0xFF]
    if (!(code & 0xFF)) return { s: modsShort(m), l: modsName(m) + " (modifiers only)", k: "combo" }
    return { s: modsShort(m) + (base ? base[0] : hex4(code & 0xFF)), l: modsName(m) + "+" + (base ? base[1] : hex4(code & 0xFF)), k: "combo" }
  }
  if (code >= 0x5010 && code <= 0x501F) return { s: "TO" + (code & 0xF), l: "Go to layer " + (code & 0xF), k: "layer" }
  if (code >= 0x5100 && code <= 0x51FF) return { s: "MO" + lay, l: "Hold for layer " + lay, k: "layer" }
  if (code >= 0x5200 && code <= 0x52FF) return { s: "DF" + lay, l: "Set default layer " + lay, k: "layer" }
  if (code >= 0x5300 && code <= 0x53FF) return { s: "TG" + lay, l: "Toggle layer " + lay, k: "layer" }
  if (code >= 0x5400 && code <= 0x54FF) return { s: "OS" + lay, l: "One-shot layer " + lay, k: "layer" }
  if (code >= 0x5800 && code <= 0x58FF) return { s: "TT" + lay, l: "Tap-toggle layer " + lay, k: "layer" }
  if (code >= 0x4000 && code <= 0x4FFF) {
    const b = BASIC[code & 0xFF]
    return { s: "L" + ((code >> 8) & 0xF) + (b ? b[0] : ""), l: "Layer " + ((code >> 8) & 0xF) + " on hold, " + (b ? b[1] : hex4(code & 0xFF)) + " on tap", k: "layer" }
  }
  if (code >= 0x6000 && code <= 0x7FFF) {
    const b = BASIC[code & 0xFF]
    const m = (code >> 8) & 0xF
    return { s: modsShort(m) + "•" + (b ? b[0] : ""), l: modsName(m) + " on hold, " + (b ? b[1] : hex4(code & 0xFF)) + " on tap", k: "combo" }
  }
  return { s: hex4(code), l: "Keycode " + hex4(code), k: "other" }
}

// ---- action picker catalogue ----
function mk(c) { const d = describe(c); return { label: d.l, code: c, short: d.s } }
function items(codes) { return codes.map(mk) }
function range(a, b) { const o = []; for (let i = a; i <= b; i++) o.push(i); return o }
const GROUPS_BASIC = [
  range(0x04, 0x1D), range(0x1E, 0x27),
  [0x29, 0x2B, 0x2C, 0x28, 0x2A, 0x4C, 0x49, 0x39],
  [0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x64],
  [0x52, 0x51, 0x50, 0x4F, 0x4A, 0x4D, 0x4B, 0x4E],
  range(0x3A, 0x45).concat([0x46, 0x47, 0x48, 0x65]),
  [0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7],
  [0x53, 0x54, 0x55, 0x56, 0x57, 0x58].concat(range(0x59, 0x63))
]
const BASIC_ITEMS = [].concat.apply([], GROUPS_BASIC.map(items))
const MEDIA_ITEMS = items([0xAE, 0xAB, 0xAC, 0xAD, 0xA8, 0xA9, 0xAA, 0xBB, 0xBC, 0xBD, 0xBE, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB9, 0xB0])
const MOUSE_ITEMS = items([0xCD, 0xCE, 0xCF, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD9, 0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF])
const LIGHT_ITEMS = items(range(0x5CC2, 0x5CCC))
const MACRO_ITEMS = items(range(MACRO_KEY0, MACRO_KEY0 + MACRO_COUNT - 1))
const SPECIAL_ITEMS = items([0x0001, 0x0000, 0x5C14].concat(range(0x5F80, 0x5F8A)))
const LAYER_ITEMS = (function() {
  const o = []
  for (const base of [0x5100, 0x5300, 0x5010, 0x5800, 0x5400]) for (let l = 0; l < 4; l++) o.push(mk(base + l))
  return o
})()
// keys that get a modifier set in the combo composer
const COMBO_KEYS = [0x28, 0x2C, 0x2B, 0x29, 0x2A, 0x52, 0x51, 0x50, 0x4F].concat(range(0x04, 0x1D), range(0x1E, 0x27), range(0x3A, 0x45), [0x35, 0x2D, 0x2E, 0x36, 0x37, 0x38, 0x46])
// presets for the modifier chips: ctrl 1, shift 2, alt 4, super 8
const COMBO_PRESETS = [{ n: "Super", m: 8 }, { n: "Super+Shift", m: 10 }, { n: "Super+Ctrl", m: 9 }, { n: "Super+Alt", m: 12 }, { n: "Hyper", m: 15 }, { n: "Meh", m: 7 }]
const COMBO_SINGLES = items([0xE3, 0x0F00, 0x0700])

const CATEGORIES = [
  { id: "basic", label: "Basic keys", icon: "kbd" },
  { id: "media", label: "Media", icon: "play" },
  { id: "layer", label: "Layer switch", icon: "layers" },
  { id: "combo", label: "Hyprland & system", icon: "shield" },
  { id: "mouse", label: "Mouse keys", icon: "mouse" },
  { id: "light", label: "Lighting", icon: "bolt" },
  { id: "macro", label: "Macros", icon: "play" },
  { id: "special", label: "Special", icon: "chip" }
]
// mods: modifier bit mask (Ctrl 1, Shift 2, Alt 4, Super 8) for the combo composer
function itemsOf(cat, mods) {
  switch (cat) {
    case "basic": return BASIC_ITEMS
    case "media": return MEDIA_ITEMS
    case "layer": return LAYER_ITEMS
    case "mouse": return MOUSE_ITEMS
    case "light": return LIGHT_ITEMS
    case "special": return SPECIAL_ITEMS
    case "macro": return MACRO_ITEMS
    case "combo": {
      const m = mods & 0xF
      return COMBO_SINGLES.concat(m ? COMBO_KEYS.map(function(k) { return mk((m << 8) | k) }) : [])
    }
  }
  return []
}
function search(q) {
  q = String(q).toLowerCase().trim()
  const all = BASIC_ITEMS.concat(MEDIA_ITEMS, LAYER_ITEMS, MOUSE_ITEMS, LIGHT_ITEMS, MACRO_ITEMS, SPECIAL_ITEMS, COMBO_SINGLES)
  return all.filter(function(it) { return it.label.toLowerCase().indexOf(q) >= 0 || it.short.toLowerCase().indexOf(q) >= 0 })
}

// ---- macros: helpers for the Macros tab (the buffer itself is encoded by q3-ctl) ----
// keys a macro can tap: plain HID keycodes only (one byte in the buffer)
function macroKeyItems(q) {
  q = String(q || "").toLowerCase().trim()
  if (!q) return BASIC_ITEMS
  return BASIC_ITEMS.filter(function(it) { return it.label.toLowerCase().indexOf(q) >= 0 || it.short.toLowerCase().indexOf(q) >= 0 })
}
function keyName(hid) { return describe(hid).s || hex4(hid) }
// actions -> [{ k: text|tap|down|up|delay, s }] for the preview chips
function macroSegs(actions) {
  const o = []
  for (const a of (actions || [])) {
    if (a.t === "text") o.push({ k: "text", s: a.v })
    else if (a.t === "delay") o.push({ k: "delay", s: a.ms + " ms" })
    else o.push({ k: a.t, s: keyName(a.k) })
  }
  return o
}
function macroText(actions) {
  return macroSegs(actions).map(function(g) { return g.k === "text" ? g.s : (g.k === "delay" ? "⏱" + g.s : (g.k === "tap" ? "[" + g.s + "]" : (g.k === "down" ? "[" + g.s + "↓]" : "[" + g.s + "↑]"))) }).join(" ")
}
// bytes one macro takes in the buffer (without its terminator)
function macroBytes(actions) {
  let n = 0
  for (const a of (actions || [])) n += a.t === "text" ? a.v.length : (a.t === "delay" ? 3 + String(a.ms).length : 3)
  return n
}
// ISO printable ASCII a macro can type (q3-ctl refuses anything else)
function typeable(s) {
  for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); if (!((c >= 0x20 && c < 0x7F) || c === 9 || c === 10)) return false }
  return true
}
// Qt.Key -> HID keycode for non-text keys the record mode taps; 0 when unknown
function qtToHid(k) {
  if (k >= 0x41 && k <= 0x5A) return 0x04 + k - 0x41
  if (k >= 0x30 && k <= 0x39) return k === 0x30 ? 0x27 : 0x1E + k - 0x31
  if (k >= 0x01000030 && k <= 0x0100003B) return 0x3A + k - 0x01000030
  const m = { 0x20: 0x2C, 0x01000000: 0x29, 0x01000001: 0x2B, 0x01000003: 0x2A, 0x01000004: 0x28, 0x01000005: 0x28, 0x01000006: 0x49,
    0x01000007: 0x4C, 0x01000010: 0x4A, 0x01000011: 0x4D, 0x01000012: 0x50, 0x01000013: 0x52, 0x01000014: 0x4F, 0x01000015: 0x51,
    0x01000016: 0x4B, 0x01000017: 0x4E, 0x01000024: 0x39 }
  return m[k] || 0
}

// ---- lighting ----
// Only ids 0 and 1 are fixed in QMK; the rest of the order depends on the firmware build.
const EFFECT_MAX = 22
// RGB matrix modes in the order this firmware enables them (VIA definition
// "underglowEffects" for the Keychron Q3 ISO knob: index = mode id sent with 0x81)
var EFFECTS = ["Off", "Solid", "Breathing", "Spiral", "Cycle", "Wave", "Cycle up", "Chevron",
  "Out-in", "Out-in dual", "Pinwheel", "Spiral cycle", "Beacon", "Rainbow beacon", "Raindrops",
  "Pixel rain", "Heatmap", "Digital rain", "Reactive", "Multiwide", "Nexus", "Splash", "Solid splash"]
function effectName(id) { return id >= 0 && id < EFFECTS.length ? EFFECTS[id] : "Effect " + id }
function hsvHex(h, s, v) {
  h = (h / 255) * 6; s = s / 255; v = v === undefined ? 1 : v
  const i = Math.floor(h) % 6
  const f = h - Math.floor(h)
  const p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s)
  const c = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i]
  return "#" + c.map(function(x) { return ("0" + Math.round(x * 255).toString(16)).slice(-2) }).join("")
}
// r, g, b in 0..1 -> [hue 0..255, sat 0..255]
function rgbToHs(r, g, b) {
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn
  let h = 0
  if (d > 0) {
    if (mx === r) h = ((g - b) / d + 6) % 6
    else if (mx === g) h = (b - r) / d + 2
    else h = (r - g) / d + 4
  }
  return [Math.round(h / 6 * 255) % 256, mx === 0 ? 0 : Math.round(d / mx * 255)]
}
const SWATCHES = [{ h: 25, s: 200 }, { h: 240, s: 150 }, { h: 160, s: 170 }, { h: 70, s: 170 }, { h: 190, s: 170 }, { h: 0, s: 0 }]

// the factory layers of the Q3: Mac base, Mac Fn, Windows base, Windows Fn
// layers 2-3 are the Win side of the back switch; on this desk they are the Linux layers (super, alt)
const LAYER_NAMES = ["Mac base", "Mac Fn", "Linux base", "Linux Fn"]
const LAYER_NOTES = ["default on macOS", "hold Fn", "default on Windows", "hold Fn"]

// keys of a layer that are neither "no key" nor transparent, over the physical layout
function ownKeys(km, l) {
  let n = 0
  for (const k of KEYS) { const c = km[l][k.r][k.c]; if (c !== 0 && c !== 1) n++ }
  return n
}
function diffKeys(a, b, l) {
  let n = 0
  for (const k of KEYS) if (a[l][k.r][k.c] !== b[l][k.r][k.c]) n++
  return n
}
// keys of layer l that differ from layer m
function diffLayer(km, l, m) {
  let n = 0
  for (const k of KEYS) if (km[l][k.r][k.c] !== km[m][k.r][k.c]) n++
  return n
}
function changedList(km, bk) {
  const o = []
  if (!km || !bk) return o
  for (let l = 0; l < km.length; l++) for (const k of KEYS) {
    const now = km[l][k.r][k.c], was = bk[l][k.r][k.c]
    if (now !== was) o.push({ l: l, r: k.r, c: k.c, now: now, was: was })
  }
  return o
}

// ---- layer legend: what a key does on a layer, short, for the keyboard picture
// code -> { t: short text, k: "trans" | "none" | "key", full: tooltip text with the keycode }
function legend(code) {
  if (code === 1) return { t: "▽", k: "trans", full: "Transparent · same as base layer" }
  if (code === 0 || code === undefined || code === null || code < 0) return { t: "—", k: "none", full: "No key (KC_NO)" }
  const d = describe(code)
  return { t: d.s, k: "key", full: d.l + " · " + hex4(code) }
}
// keys of layer l whose code differs from layer m, as "r,c" ids
function diffIds(km, l, m) {
  const o = []
  for (const k of KEYS) if (km[l][k.r][k.c] !== km[m][k.r][k.c]) o.push(k.r + "," + k.c)
  return o
}
