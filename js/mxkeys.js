.pragma library

// MX Keys Mini (Mac, Spanish ISO) key list for MxKeysPage: pure data and helpers.
// Where each key sits on the photo is in mxrects.js (same ids). A key with a "cid"
// is one the keyboard reports through logi-ctl (HID++ 0x1B04); the rest are plain keys.

// what each reported control does out of the box (English text is the i18n key)
const CTL = {
  "0x00D1": { n: "Easy-Switch 1", d: "Switches the keyboard to host 1" },
  "0x00D2": { n: "Easy-Switch 2", d: "Switches the keyboard to host 2" },
  "0x00D3": { n: "Easy-Switch 3", d: "Switches the keyboard to host 3" },
  "0x00E2": { n: "Backlight down", d: "Dims the key backlight" },
  "0x00E3": { n: "Backlight up", d: "Brightens the key backlight" },
  "0x0103": { n: "Dictation", d: "Starts voice dictation" },
  // sends: the combo the Mac model sends for the key (Ctrl 1, Shift 2, Alt 4, Super 8; HID usage). What it does here depends on the system's binds.
  "0x0108": { n: "Emoji", d: "Opens the emoji picker", sends: { mod: 9, usage: 0x2C } },
  "0x010A": { n: "Screen capture", d: "Takes a screenshot" },
  "0x011C": { n: "Unknown key (0x011C)", d: "Not documented by Logitech; probably Mute microphone" },
  "0x00E5": { n: "Play/Pause", d: "Plays or pauses the media" },
  "0x00E7": { n: "Mute", d: "Mutes the sound" },
  "0x00E8": { n: "Volume down", d: "Lowers the volume" },
  "0x00E9": { n: "Volume up", d: "Raises the volume" },
  "0x011D": { n: "Unknown key (0x011D)", d: "Not documented by Logitech; the top-right key (lock or similar)" },
  "0x00DE": { n: "F lock", d: "Fn + Esc swaps the top row between media keys and F1-F12" },
  "0x0034": { n: "Fn key", d: "Switches the top row to its other function while held" }
}

// keys, in reading order: [id, short label, name, cid, F-key printed on it]. cid: what the keyboard reports.
const TOP = [
  ["esc", "esc", "Esc", "0x00DE", ""], ["bt1", "BT1", "", "0x00D1", "F1"], ["bt2", "BT2", "", "0x00D2", "F2"], ["bt3", "BT3", "", "0x00D3", "F3"],
  ["lt-", "Lt-", "", "0x00E2", "F4"], ["lt+", "Lt+", "", "0x00E3", "F5"], ["dict", "Dict", "", "0x0103", "F6"], ["emo", "Emo", "", "0x0108", "F7"],
  ["snip", "Snip", "", "0x010A", "F8"], ["mic", "Mic", "", "0x011C", "F9"], ["play", "Play", "", "0x00E5", "F10"], ["mute", "Mute", "", "0x00E7", "F11"],
  ["vdn", "V-", "", "0x00E8", "F12"], ["vup", "V+", "", "0x00E9", ""], ["tr", "Moon", "", "0x011D", ""]
]
// Spanish ISO Mac: º ª \, ' ?, ¡ ¿, ` ^, + *, ñ, ´ ¨, ç }, < >
const REST = [
  ["k`", "º", "º ª \\"], ["k1", "1", "1 !"], ["k2", "2", "2 \""], ["k3", "3", "3 ·"], ["k4", "4", "4 $"], ["k5", "5", "5 %"], ["k6", "6", "6 &"],
  ["k7", "7", "7 /"], ["k8", "8", "8 ("], ["k9", "9", "9 )"], ["k0", "0", "0 ="], ["k'", "'", "' ?"], ["k¡", "¡", "¡ ¿"], ["delete", "⌫", "Delete"],
  ["tab", "tab", "Tab"], ["kq", "Q"], ["kw", "W"], ["ke", "E"], ["kr", "R"], ["kt", "T"], ["ky", "Y"], ["ku", "U"], ["ki", "I"], ["ko", "O"], ["kp", "P"],
  ["k[", "`", "` ^ ["], ["k]", "+", "+ * ]"], ["return", "return", "Return"],
  ["caps", "caps", "Caps lock"], ["ka", "A"], ["ks", "S"], ["kd", "D"], ["kf", "F"], ["kg", "G"], ["kh", "H"], ["kj", "J"], ["kk", "K"], ["kl", "L"],
  ["kñ", "Ñ"], ["k´", "´", "´ ¨ {"], ["kç", "Ç", "Ç }"],
  ["lshift", "shift", "Left shift"], ["k<", "<", "< >"], ["kz", "Z"], ["kx", "X"], ["kc", "C"], ["kv", "V"], ["kb", "B"], ["kn", "N"], ["km", "M"],
  ["k,", ",", ", ;"], ["k.", ".", ". :"], ["k/", "-", "- _"], ["rshift", "shift", "Right shift"],
  ["fn", "fn", "Fn key", "0x0034"], ["lctrl", "ctrl", "Control"], ["lopt", "opt", "Option"], ["lcmd", "cmd", "Command"], ["space", "space", "Space"],
  ["rcmd", "cmd", "Command"], ["ropt", "opt", "Option"], ["left", "←", "Arrow left"], ["up", "↑", "Arrow up"], ["down", "↓", "Arrow down"], ["right", "→", "Arrow right"]
]

function build() {
  const keys = []
  for (const t of TOP) keys.push({ id: t[0], t: t[1], n: t[2], d: "", cid: t[3], fkey: t[4] })
  for (const r of REST) keys.push({ id: r[0], t: r[1], n: r[2] || r[1], d: "", cid: r[3] || "", fkey: "" })
  for (const k of keys) {
    const c = CTL[k.cid]
    if (c) { if (k.id !== "esc") k.n = c.n; k.d = k.id === "esc" ? "Escape. With Fn it toggles F lock" : c.d; if (c.sends) k.sends = c.sends }
  }
  return keys
}
const KEYS = build()

// keys the keyboard reports, in reading order: what [ and ] step through
const SPECIAL = KEYS.filter(k => k.cid !== "").map(k => k.id)
// Windows legends for the keys the OS mode renames (the keyboard sends the same codes; only the caps differ): Option = Super (Start), Command = Alt
const WIN = { lctrl: "ctrl", lopt: "Super", lcmd: "alt", rcmd: "alt gr", ropt: "ctrl" }
// fnOn: the Fn inversion read from the keyboard (true = media keys first, false = F1-F12 first, null/undefined = not read).
// Top-row keys with an F-key print two lines: main legend first, the other function (Fn-held) as the second line.
function legendFor(id, os, fnOn) {
  const k = byId(id)
  if (!k) return ""
  if (k.fkey && (fnOn === true || fnOn === false)) return fnOn ? k.t + "\n" + k.fkey : k.fkey + "\n" + k.t
  return os === "windows" && WIN[id] !== undefined ? WIN[id] : k.t
}
function byId(id) { for (const k of KEYS) if (k.id === id) return k; return null }
function step(id, d) {
  if (!SPECIAL.length) return ""
  const i = SPECIAL.indexOf(id)
  return SPECIAL[i < 0 ? (d > 0 ? 0 : SPECIAL.length - 1) : (i + d + SPECIAL.length) % SPECIAL.length]
}
