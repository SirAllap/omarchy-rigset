.pragma library
// Cap legend rules shared by every keyboard drawing (KeyOverlay): full name vs short form, one text size, the ISO Enter.

// short form from a keymap -> the name a cap prints when it fits
const FULL = { Ent: "Enter", Bksp: "Backspace", Spc: "Space", Del: "Delete", Ins: "Insert", PgUp: "Page Up", PgDn: "Page Down",
  PrtSc: "Print Screen", ScrLk: "Scroll Lock", NumLk: "Num Lock", Caps: "Caps Lock", LCtl: "Ctrl", RCtl: "Ctrl", LSft: "Shift", RSft: "Shift",
  LAlt: "Alt", RAlt: "Alt Gr", Sup: "Super", RSup: "Super", LGui: "Super", RGui: "Super" }
function full(s) { return Object.prototype.hasOwnProperty.call(FULL, s) ? FULL[s] : s }

// the 1u cap face of a drawing: median of every cap's smaller side
function unit(keys) {
  const a = keys.map(k => Math.min(k.fw, k.fh)).sort((x, y) => x - y)
  return a.length ? a[a.length >> 1] : 1
}
// ISO Enter: upright, wider and much taller than a 1u cap. Its box is the bounds of the L, so only the top row is full width.
function isoEnter(k, u) { return !k.a && k.fh > u * 1.6 && k.fw > u * 1.1 }
