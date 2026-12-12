.pragma library

// QMK keycode catalogue in the NEW numbering (QMK >= 0.19, Vial protocol 6+):
// describe() names a 16-bit code, cats feeds the picker, builders make codes.
// Pure functions, no imports, so it can be tested with plain node.

// ---- modifier bits (5-bit field inside mod-tap / modded / layer-mod / OSM) ----
const MODS = { CTRL: 0x01, SHIFT: 0x02, ALT: 0x04, GUI: 0x08, RIGHT: 0x10 }

const hex4 = function (c) { let h = c.toString(16).toUpperCase(); while (h.length < 4) h = "0" + h; return "0x" + h }
const lastLine = function (s) { const i = s.lastIndexOf("\n"); return i < 0 ? s : s.slice(i + 1) }

// ---- basic HID keys: code -> [short, long] ----
const BASIC = {}
const def = function (code, s, l) { BASIC[code] = [s, l] }
for (let i = 0; i < 26; i++) { const ch = String.fromCharCode(65 + i); def(0x04 + i, ch, "Key " + ch) }
const DIG = [["!", "1"], ["@", "2"], ["#", "3"], ["$", "4"], ["%", "5"], ["^", "6"], ["&", "7"], ["*", "8"], ["(", "9"], [")", "0"]]
for (let i = 0; i < 10; i++) def(0x1E + i, DIG[i][0] + "\n" + DIG[i][1], "Key " + DIG[i][1])
const SYM = { 0x2D: ["_", "-", "Minus"], 0x2E: ["+", "=", "Equals"], 0x2F: ["{", "[", "Left bracket"], 0x30: ["}", "]", "Right bracket"],
  0x31: ["|", "\\", "Backslash"], 0x32: ["~", "#", "Non-US hash"], 0x33: [":", ";", "Semicolon"], 0x34: ["\"", "'", "Quote"],
  0x35: ["~", "\`", "Grave"], 0x36: ["<", ",", "Comma"], 0x37: [">", ".", "Period"], 0x38: ["?", "/", "Slash"] }
for (const k in SYM) def(+k, SYM[k][0] + "\n" + SYM[k][1], SYM[k][2])
def(0x28, "Enter", "Enter"); def(0x29, "Esc", "Escape"); def(0x2A, "Bksp", "Backspace"); def(0x2B, "Tab", "Tab"); def(0x2C, "Space", "Space")
def(0x39, "Caps", "Caps Lock")
for (let i = 1; i <= 12; i++) def(0x39 + i, "F" + i, "F" + i)
def(0x46, "PrtSc", "Print Screen"); def(0x47, "ScrLk", "Scroll Lock"); def(0x48, "Pause", "Pause")
def(0x49, "Ins", "Insert"); def(0x4A, "Home", "Home"); def(0x4B, "PgUp", "Page Up"); def(0x4C, "Del", "Delete"); def(0x4D, "End", "End"); def(0x4E, "PgDn", "Page Down")
def(0x4F, "Right", "Arrow Right"); def(0x50, "Left", "Arrow Left"); def(0x51, "Down", "Arrow Down"); def(0x52, "Up", "Arrow Up")
def(0x53, "NumLk", "Num Lock"); def(0x54, "KP /", "Keypad /"); def(0x55, "KP *", "Keypad *"); def(0x56, "KP -", "Keypad -"); def(0x57, "KP +", "Keypad +")
def(0x58, "KP Ent", "Keypad Enter")
for (let i = 1; i <= 9; i++) def(0x58 + i, "KP " + i, "Keypad " + i)
def(0x62, "KP 0", "Keypad 0"); def(0x63, "KP .", "Keypad ."); def(0x64, "|\n\\", "Non-US backslash (ISO)")
def(0x65, "Menu", "Application (context menu)"); def(0x66, "Power", "Keyboard Power"); def(0x67, "KP =", "Keypad =")
for (let i = 13; i <= 24; i++) def(0x68 + i - 13, "F" + i, "F" + i)
def(0x74, "Exec", "Execute"); def(0x75, "Help", "Help"); def(0x76, "Menu", "Menu"); def(0x77, "Select", "Select"); def(0x78, "Stop", "Stop"); def(0x79, "Again", "Again")
def(0x7A, "Undo", "Undo"); def(0x7B, "Cut", "Cut"); def(0x7C, "Copy", "Copy"); def(0x7D, "Paste", "Paste"); def(0x7E, "Find", "Find")
def(0x7F, "Mute", "Mute (HID)"); def(0x80, "Vol +", "Volume Up (HID)"); def(0x81, "Vol -", "Volume Down (HID)")
def(0x82, "LCaps", "Locking Caps Lock"); def(0x83, "LNum", "Locking Num Lock"); def(0x84, "LScrl", "Locking Scroll Lock")
def(0x85, "KP ,", "Keypad comma"); def(0x86, "KP =", "Keypad equals (AS/400)")
const INTL = ["Ro", "Kana", "Yen", "Henkan", "Muhen", "Intl6", "Intl7", "Intl8", "Intl9"]
const INTL_L = ["International 1 (Ro)", "International 2 (Kana)", "International 3 (Yen)", "International 4 (Henkan)", "International 5 (Muhenkan)", "International 6", "International 7", "International 8", "International 9"]
for (let i = 0; i < 9; i++) def(0x87 + i, INTL[i], INTL_L[i])
const LANG = ["Hangul", "Hanja", "Katakn", "Hiragn", "Zenkak", "Lang6", "Lang7", "Lang8", "Lang9"]
const LANG_L = ["Language 1 (Hangul)", "Language 2 (Hanja)", "Language 3 (Katakana)", "Language 4 (Hiragana)", "Language 5 (Zenkaku)", "Language 6", "Language 7", "Language 8", "Language 9"]
for (let i = 0; i < 9; i++) def(0x90 + i, LANG[i], LANG_L[i])
def(0x99, "AltEra", "Alternate Erase"); def(0x9A, "SysRq", "SysReq"); def(0x9B, "Cancel", "Cancel"); def(0x9C, "Clear", "Clear"); def(0x9D, "Prior", "Prior")
def(0x9E, "Return", "Return"); def(0x9F, "Separ", "Separator"); def(0xA0, "Out", "Out"); def(0xA1, "Oper", "Oper"); def(0xA2, "Clr/Ag", "Clear / Again")
def(0xA3, "CrSel", "CrSel"); def(0xA4, "ExSel", "ExSel")
// system / consumer
def(0xA5, "Power", "System Power"); def(0xA6, "Sleep", "System Sleep"); def(0xA7, "Wake", "System Wake")
def(0xA8, "Mute", "Mute"); def(0xA9, "Vol +", "Volume Up"); def(0xAA, "Vol -", "Volume Down")
def(0xAB, "Next", "Next Track"); def(0xAC, "Prev", "Previous Track"); def(0xAD, "Stop", "Media Stop"); def(0xAE, "Play", "Play / Pause")
def(0xAF, "Media", "Media Select"); def(0xB0, "Eject", "Eject"); def(0xB1, "Mail", "Mail"); def(0xB2, "Calc", "Calculator"); def(0xB3, "MyComp", "My Computer")
def(0xB4, "WWW\nSrch", "Browser Search"); def(0xB5, "WWW\nHome", "Browser Home"); def(0xB6, "WWW\nBack", "Browser Back"); def(0xB7, "WWW\nFwd", "Browser Forward")
def(0xB8, "WWW\nStop", "Browser Stop"); def(0xB9, "WWW\nRfsh", "Browser Refresh"); def(0xBA, "WWW\nFav", "Browser Favorites")
def(0xBB, "FFwd", "Fast Forward"); def(0xBC, "Rewind", "Rewind"); def(0xBD, "Bri +", "Brightness Up"); def(0xBE, "Bri -", "Brightness Down")
def(0xBF, "Ctl\nPanel", "Control Panel"); def(0xC0, "Assist", "Assistant"); def(0xC1, "Mssn\nCtl", "Mission Control"); def(0xC2, "Lnch\nPad", "Launchpad")
// mouse keys
def(0xCD, "Ms Up", "Mouse Up"); def(0xCE, "Ms Dn", "Mouse Down"); def(0xCF, "Ms Lt", "Mouse Left"); def(0xD0, "Ms Rt", "Mouse Right")
for (let i = 1; i <= 8; i++) def(0xD0 + i, "Ms B" + i, "Mouse Button " + i)
def(0xD9, "Wh Up", "Mouse Wheel Up"); def(0xDA, "Wh Dn", "Mouse Wheel Down"); def(0xDB, "Wh Lt", "Mouse Wheel Left"); def(0xDC, "Wh Rt", "Mouse Wheel Right")
def(0xDD, "Acl 0", "Mouse Acceleration 0"); def(0xDE, "Acl 1", "Mouse Acceleration 1"); def(0xDF, "Acl 2", "Mouse Acceleration 2")
// modifiers
def(0xE0, "LCtl", "Left Ctrl"); def(0xE1, "LSft", "Left Shift"); def(0xE2, "LAlt", "Left Alt"); def(0xE3, "LGui", "Left GUI")
def(0xE4, "RCtl", "Right Ctrl"); def(0xE5, "RSft", "Right Shift"); def(0xE6, "RAlt", "Right Alt"); def(0xE7, "RGui", "Right GUI")

// ---- ranges above the basic keys ----
const QK = { MODS: 0x0100, MOD_TAP: 0x2000, LAYER_TAP: 0x4000, LAYER_MOD: 0x5000, TO: 0x5200, MO: 0x5220, DF: 0x5240, TG: 0x5260,
  OSL: 0x5280, OSM: 0x52A0, TT: 0x52C0, PDF: 0x52E0, SWAP_HANDS: 0x5600, TAP_DANCE: 0x5700, MAGIC: 0x7000, MIDI: 0x7100, SEQUENCER: 0x7200,
  JOYSTICK: 0x7400, PROGRAMMABLE: 0x7440, AUDIO: 0x7480, STENO: 0x74F0, MACRO: 0x7700, BACKLIGHT: 0x7800, LED_MATRIX: 0x7810, UNDERGLOW: 0x7820,
  RGB_MATRIX: 0x7840, QUANTUM: 0x7C00, KB: 0x7E00, USER: 0x7E40, UNICODE: 0x8000 }

// named codes in the high ranges: code -> [short, long]
const NAMED = {}
const nm = function (code, s, l) { NAMED[code] = [s, l] }
nm(0x7C00, "Boot", "Bootloader (BLOCKED)"); nm(0x7C01, "Reboot", "Reboot (BLOCKED)"); nm(0x7C02, "Debug", "Debug toggle (BLOCKED)")
nm(0x7C03, "Clear\nEEPROM", "Clear EEPROM (BLOCKED)"); nm(0x7C04, "Make", "Make firmware (BLOCKED)")
nm(0x7C16, "Grv\nEsc", "Grave Escape"); nm(0x7C73, "Caps\nWord", "Caps Word"); nm(0x7C79, "Repeat", "Repeat Key"); nm(0x7C7A, "Alt\nRept", "Alternate Repeat Key"); nm(0x7C7B, "Layer\nLock", "Layer Lock")
nm(0x7C74, "Auto\nCorr+", "Autocorrect On"); nm(0x7C75, "Auto\nCorr-", "Autocorrect Off"); nm(0x7C76, "Auto\nCorr", "Autocorrect Toggle")
nm(0x7C10, "AS\nDown", "Auto Shift Down"); nm(0x7C11, "AS\nUp", "Auto Shift Up"); nm(0x7C12, "AS\nRept", "Auto Shift Report"); nm(0x7C13, "AS\nToggl", "Auto Shift Toggle")
nm(0x7C14, "AS\nOn", "Auto Shift On"); nm(0x7C15, "AS\nOff", "Auto Shift Off")
nm(0x7C20, "Out\nAuto", "Output Auto"); nm(0x7C21, "Out\nUSB", "Output USB"); nm(0x7C22, "Out\nBT", "Output Bluetooth")
nm(0x7C50, "Combo\nOn", "Combo On"); nm(0x7C51, "Combo\nOff", "Combo Off"); nm(0x7C52, "Combo\nToggl", "Combo Toggle")
nm(0x7C58, "Leader", "Leader Key"); nm(0x7C59, "Lock", "Key Lock")
nm(0x7C5A, "OSK\nOn", "One Shot Keys On"); nm(0x7C5B, "OSK\nOff", "One Shot Keys Off"); nm(0x7C5C, "OSK\nToggl", "One Shot Keys Toggle")
// magic
nm(0x7000, "Swap\nCtl/Cp", "Swap Ctrl and Caps Lock"); nm(0x7001, "Norm\nCtl/Cp", "Unswap Ctrl and Caps Lock"); nm(0x7002, "Togg\nCtl/Cp", "Toggle Ctrl and Caps Lock swap"); nm(0x7003, "Caps\n>Ctrl", "Caps Lock as Ctrl")
nm(0x7004, "Swap\nLAlt/G", "Swap Left Alt and GUI"); nm(0x7005, "Norm\nLAlt/G", "Unswap Left Alt and GUI"); nm(0x7006, "Swap\nRAlt/G", "Swap Right Alt and GUI"); nm(0x7007, "Norm\nRAlt/G", "Unswap Right Alt and GUI")
nm(0x7008, "GUI\nOn", "GUI key On"); nm(0x7009, "GUI\nOff", "GUI key Off"); nm(0x700A, "Swap\nGrv/Esc", "Swap Grave and Escape"); nm(0x700B, "Swap\n\\/Bksp", "Swap Backslash and Backspace")
nm(0x700C, "NKRO\nOn", "N-Key Rollover On"); nm(0x700D, "NKRO\nOff", "N-Key Rollover Off"); nm(0x700E, "NKRO\nToggl", "N-Key Rollover Toggle")
nm(0x700F, "Swap\nAlt/G", "Swap Alt and GUI"); nm(0x7010, "Norm\nAlt/G", "Unswap Alt and GUI"); nm(0x7011, "Togg\nAlt/G", "Toggle Alt and GUI swap")
nm(0x7012, "Swap\nLCtl/G", "Swap Left Ctrl and GUI"); nm(0x7013, "Norm\nLCtl/G", "Unswap Left Ctrl and GUI"); nm(0x7014, "Swap\nRCtl/G", "Swap Right Ctrl and GUI"); nm(0x7015, "Norm\nRCtl/G", "Unswap Right Ctrl and GUI")
nm(0x7016, "Swap\nCtl/G", "Swap Ctrl and GUI"); nm(0x7017, "Norm\nCtl/G", "Unswap Ctrl and GUI"); nm(0x7018, "Togg\nCtl/G", "Toggle Ctrl and GUI swap")
nm(0x701B, "Swap\nEsc/Cp", "Swap Escape and Caps Lock"); nm(0x701C, "Norm\nEsc/Cp", "Unswap Escape and Caps Lock"); nm(0x701D, "Togg\nEsc/Cp", "Toggle Escape and Caps Lock swap")
// swap hands
nm(0x56F0, "SH\nToggl", "Swap Hands Toggle"); nm(0x56F1, "SH\nTT", "Swap Hands Tap-Toggle"); nm(0x56F2, "SH\nHold", "Swap Hands Momentary On")
nm(0x56F3, "SH\nHoldOff", "Swap Hands Momentary Off"); nm(0x56F4, "SH\nOff", "Swap Hands Off"); nm(0x56F5, "SH\nOn", "Swap Hands On"); nm(0x56F6, "SH\nOS", "Swap Hands One-Shot")
// backlight / led matrix / underglow / rgb matrix
nm(0x7800, "BL\nOn", "Backlight On"); nm(0x7801, "BL\nOff", "Backlight Off"); nm(0x7802, "BL\nDown", "Backlight Down"); nm(0x7803, "BL\nUp", "Backlight Up")
nm(0x7804, "BL\nToggle", "Backlight Toggle"); nm(0x7805, "BL\nStep", "Backlight Step"); nm(0x7806, "BL\nBreath", "Backlight Breathing Toggle")
const LM = ["On", "Off", "Toggle", "Next", "Prev", "Bri +", "Bri -", "Spd +", "Spd -"]
for (let i = 0; i < LM.length; i++) nm(0x7810 + i, "LED\n" + LM[i], "LED Matrix " + LM[i])
const UG = [["Toggle", "Underglow Toggle"], ["Mode +", "Underglow Next Effect"], ["Mode -", "Underglow Previous Effect"], ["Hue +", "Underglow Hue Up"], ["Hue -", "Underglow Hue Down"],
  ["Sat +", "Underglow Saturation Up"], ["Sat -", "Underglow Saturation Down"], ["Val +", "Underglow Brightness Up"], ["Val -", "Underglow Brightness Down"], ["Spd +", "Underglow Speed Up"], ["Spd -", "Underglow Speed Down"]]
for (let i = 0; i < UG.length; i++) nm(0x7820 + i, "RGB\n" + UG[i][0], UG[i][1])
const RM = [["On", "RGB Matrix On"], ["Off", "RGB Matrix Off"], ["Toggle", "RGB Matrix Toggle"], ["Next", "RGB Matrix Next Effect"], ["Prev", "RGB Matrix Previous Effect"],
  ["Hue +", "RGB Matrix Hue Up"], ["Hue -", "RGB Matrix Hue Down"], ["Sat +", "RGB Matrix Saturation Up"], ["Sat -", "RGB Matrix Saturation Down"],
  ["Val +", "RGB Matrix Brightness Up"], ["Val -", "RGB Matrix Brightness Down"], ["Spd +", "RGB Matrix Speed Up"], ["Spd -", "RGB Matrix Speed Down"]]
for (let i = 0; i < RM.length; i++) nm(0x7840 + i, "RM\n" + RM[i][0], RM[i][1])
// audio
nm(0x7480, "Aud\nOn", "Audio On"); nm(0x7481, "Aud\nOff", "Audio Off"); nm(0x7482, "Aud\nToggl", "Audio Toggle")
nm(0x748A, "Click\nToggl", "Audio Clicky Toggle"); nm(0x748B, "Click\nOn", "Audio Clicky On"); nm(0x748C, "Click\nOff", "Audio Clicky Off")
nm(0x748D, "Click\nUp", "Audio Clicky Up"); nm(0x748E, "Click\nDown", "Audio Clicky Down"); nm(0x748F, "Click\nReset", "Audio Clicky Reset")
nm(0x7490, "Music\nOn", "Music On"); nm(0x7491, "Music\nOff", "Music Off"); nm(0x7492, "Music\nToggl", "Music Toggle"); nm(0x7493, "Music\nMode", "Music Mode")

// ---- blocked: reboot / flash / wipe ----
const BLOCKED = { 0x7C00: 1, 0x7C01: 1, 0x7C02: 1, 0x7C03: 1, 0x7C04: 1 }
function isBlocked(code) { return BLOCKED[code] === 1 }

// ---- mod helpers ----
const MODN = [[1, "Ctl", "Ctrl", "C"], [2, "Sft", "Shift", "S"], [4, "Alt", "Alt", "A"], [8, "Gui", "GUI", "G"]]
function modShort(m, tapSuffix) {  // "LGui" / "LCS" / "Meh" / "Hyper"
  const right = (m & 0x10) !== 0, b = m & 0xF, side = right ? "R" : "L"
  if (b === 0x7) return "Meh"
  if (b === 0xF) return "Hyper"
  let one = "", letters = "", n = 0
  for (let i = 0; i < MODN.length; i++) if (b & MODN[i][0]) { one = MODN[i][1]; letters += MODN[i][3]; n++ }
  return n === 1 ? side + one : (n === 0 ? "" : side + letters)
}
function modLong(m) {
  const right = (m & 0x10) !== 0, parts = []
  for (let i = 0; i < MODN.length; i++) if (m & MODN[i][0]) parts.push((right ? "R" : "") + MODN[i][2])
  return parts.join("+")
}
function modLetters(m) {  // "C", "CS", "RC"
  let s = ""
  for (let i = 0; i < MODN.length; i++) if (m & MODN[i][0]) s += MODN[i][3]
  return ((m & 0x10) ? "R" : "") + s
}

function mk(s, l, cat) { return { s: s, l: l, cat: cat } }

function describeBasic(kc) {
  const e = BASIC[kc]
  if (e) {
    let cat = "basic"
    if ((kc >= 0xA5 && kc <= 0xC2) || (kc >= 0xCD && kc <= 0xDF)) cat = "media"
    else if (kc === 0x64 || kc === 0x32 || (kc >= 0x87 && kc <= 0x98)) cat = "iso"
    return mk(e[0], e[1], cat)
  }
  return null
}

function describe(code) {
  code = code | 0
  if (code < 0 || code > 0xFFFF) return mk(hex4(code & 0xFFFF), "Unknown " + hex4(code & 0xFFFF), "other")
  if (code === 0x0000) return mk("", "None", "basic")
  if (code === 0x0001) return mk("▽", "Transparent", "basic")
  if (code < 0x0100) {
    const b = describeBasic(code)
    return b || mk(hex4(code), "Unknown " + hex4(code), "other")
  }
  if (code < 0x2000) {  // modded key
    const m = (code >> 8) & 0x1F, kc = code & 0xFF, inner = describeBasic(kc)
    if (!inner) return mk(hex4(code), "Unknown " + hex4(code), "other")
    const ln = modLong(m) + "+" + inner.l.replace(/^Key /, "")
    // plain Shift on a digit/symbol: show what it types ("!")
    if (m === 0x02 && inner.s.indexOf("\n") > 0) return mk(inner.s.split("\n")[0], ln, "basic")
    return mk(modLetters(m) + "(" + lastLine(inner.s) + ")", ln, "basic")
  }
  if (code < 0x4000) {  // mod-tap
    const m = (code >> 8) & 0x1F, kc = code & 0xFF, inner = describeBasic(kc) || mk(hex4(kc), "Key " + hex4(kc), "other")
    return mk(modShort(m) + "_T\n" + lastLine(inner.s), "Hold " + modLong(m) + ", tap " + inner.l.replace(/^Key /, ""), "quantum")
  }
  if (code < 0x5000) {  // layer-tap
    const ly = (code >> 8) & 0xF, kc = code & 0xFF, inner = describeBasic(kc)
    const t = kc === 0 ? "" : (inner ? lastLine(inner.s) : hex4(kc))
    return mk("LT " + ly + (t ? "\n" + t : ""), "Hold for layer " + ly + (kc === 0 ? "" : ", tap " + (inner ? inner.l.replace(/^Key /, "") : hex4(kc))), "layers")
  }
  if (code < 0x5200) {  // layer-mod
    const ly = (code >> 5) & 0xF, m = code & 0x1F
    return mk("LM " + ly + "\n" + modLetters(m), "Layer " + ly + " with " + modLong(m), "layers")
  }
  if (code < 0x5300) {
    const kinds = [[QK.TO, "TO", "Switch to layer ", 0x20], [QK.MO, "MO", "Hold layer ", 0x20], [QK.DF, "DF", "Set default layer ", 0x20], [QK.TG, "TG", "Toggle layer ", 0x20],
      [QK.OSL, "OSL", "One-shot layer ", 0x20], [QK.TT, "TT", "Tap-toggle layer ", 0x20], [QK.PDF, "PDF", "Persistent default layer ", 0x20]]
    for (let i = 0; i < kinds.length; i++) {
      const k = kinds[i]
      if (code >= k[0] && code < k[0] + 0x20) { const n = code - k[0]; return mk(k[1] + "(" + n + ")", k[2] + n, "layers") }
    }
    if (code >= QK.OSM && code < QK.OSM + 0x20) { const m = code - QK.OSM; return mk("OSM\n" + (modShort(m) || "?"), "One-shot " + modLong(m), "quantum") }
    return mk(hex4(code), "Unknown " + hex4(code), "other")
  }
  if (code >= 0x5600 && code < 0x5700) {
    if (NAMED[code]) return mk(NAMED[code][0], NAMED[code][1], "quantum")
    const kc = code & 0xFF, inner = describeBasic(kc)
    return mk("SH\n" + (inner ? lastLine(inner.s) : hex4(kc)), "Swap-hands tap " + (inner ? inner.l : hex4(kc)), "quantum")
  }
  if (code >= 0x5700 && code < 0x5800) return mk("TD(" + (code & 0xFF) + ")", "Tap Dance " + (code & 0xFF), "tapdance")
  if (code >= 0x7000 && code < 0x7100) return NAMED[code] ? mk(NAMED[code][0], NAMED[code][1], "quantum") : mk(hex4(code), "Unknown " + hex4(code), "other")
  if (code >= 0x7100 && code < 0x7200) return mk("MIDI\n" + (code & 0xFF), "MIDI " + hex4(code), "other")
  if (code >= 0x7200 && code < 0x7300) return mk("SEQ\n" + (code & 0xFF), "Sequencer " + hex4(code), "other")
  if (code >= 0x7400 && code < 0x7440) return mk("JS " + (code & 0x3F), "Joystick button " + (code & 0x3F), "other")
  if (code >= 0x7440 && code < 0x7480) return mk("PB " + (code & 0x3F), "Programmable button " + (code & 0x3F), "other")
  if (code >= 0x74F0 && code < 0x7500) return mk("Steno", "Stenography " + hex4(code), "other")
  if (code >= 0x7700 && code < 0x7780) return mk("M" + (code & 0x7F), "Macro " + (code & 0x7F), "macro")
  if (code >= 0x7800 && code < 0x7900) return NAMED[code] ? mk(NAMED[code][0], NAMED[code][1], "lighting") : mk(hex4(code), "Unknown " + hex4(code), "other")
  if (code >= 0x7C00 && code < 0x7D00) return NAMED[code] ? mk(NAMED[code][0], NAMED[code][1], "quantum") : mk(hex4(code), "Quantum " + hex4(code), "other")
  if (code >= 0x7E00 && code < 0x7E40) return mk("KB" + (code - 0x7E00), "Keyboard-specific " + (code - 0x7E00), "other")
  if (code >= 0x7E40 && code < 0x7F00) { const n = code - 0x7E40; return mk("USER" + (n < 10 ? "0" : "") + n, "User " + n, "user") }
  if (code >= 0x8000) { let h = (code & 0x7FFF).toString(16).toUpperCase(); return mk("U+" + h, "Unicode U+" + h, "other") }
  return mk(hex4(code), "Unknown " + hex4(code), "other")
}

// ---- builders ----
function modded(mods, kc) { return ((mods & 0x1F) << 8) | (kc & 0xFF) }
function modTap(mods, kc) { return QK.MOD_TAP | ((mods & 0x1F) << 8) | (kc & 0xFF) }
function layerTap(layer, kc) { return QK.LAYER_TAP | ((layer & 0xF) << 8) | (kc & 0xFF) }

// ---- picker categories ----
function range(a, b) { const r = []; for (let i = a; i <= b; i++) r.push(i); return r }
function layerCodes() {
  const r = []
  const bases = [QK.MO, QK.TG, QK.TO, QK.TT, QK.OSL, QK.DF]
  for (let b = 0; b < bases.length; b++) for (let n = 0; n < 6; n++) r.push(bases[b] + n)
  for (let n = 0; n < 6; n++) r.push(layerTap(n, 0))
  return r
}
const cats = [
  { id: "basic", name: "Basic", codes: [0x0000, 0x0001].concat(range(0x04, 0x31), range(0x33, 0x63), [0x65, 0x67], range(0x68, 0x73), range(0xE0, 0xE7)) },
  { id: "iso", name: "ISO / JIS", codes: [0x32, 0x64].concat(range(0x87, 0x98)) },
  { id: "layers", name: "Layers", codes: layerCodes() },
  { id: "quantum", name: "Quantum", codes: [].concat(
      [QK.OSM + 0x01, QK.OSM + 0x02, QK.OSM + 0x04, QK.OSM + 0x08, QK.OSM + 0x11, QK.OSM + 0x12, QK.OSM + 0x14, QK.OSM + 0x18],
      range(0x56F0, 0x56F6), [0x7C73, 0x7C79, 0x7C7A, 0x7C7B, 0x7C16],
      [0x7000, 0x7001, 0x7004, 0x7005, 0x7006, 0x7007, 0x7008, 0x7009, 0x700C, 0x700D, 0x700E, 0x701B, 0x701C, 0x701D]) },
  { id: "media", name: "Media & Mouse", codes: [].concat(range(0xA5, 0xC2), range(0xCD, 0xDF)) },
  { id: "lighting", name: "Lighting", codes: [].concat(range(0x7800, 0x7806), range(0x7820, 0x782A), range(0x7840, 0x784C)) },
  { id: "tapdance", name: "Tap Dance", codes: range(0x5700, 0x570F) },
  { id: "macro", name: "Macros", codes: range(0x7700, 0x770F) },
  { id: "user", name: "User", codes: range(0x7E40, 0x7E4F) }
]

// codes whose short or long name contains q (case-insensitive), no blocked ones
function search(q) {
  q = String(q || "").toLowerCase().replace(/\s+/g, " ").trim()
  if (!q) return []
  const seen = {}, out = []
  for (let i = 0; i < cats.length; i++) for (let j = 0; j < cats[i].codes.length; j++) {
    const c = cats[i].codes[j]
    if (seen[c] || isBlocked(c)) continue
    seen[c] = true
    const d = describe(c)
    if (d.s.replace(/\n/g, " ").toLowerCase().indexOf(q) >= 0 || d.l.toLowerCase().indexOf(q) >= 0) out.push(c)
  }
  return out
}
