.pragma library

// Hyprland binds (`hyprctl -j binds`) as picker actions: pure data and helpers, no process here.
// Hyprland modmask: Shift 1, Ctrl 4, Alt 8, Super 64. The remap path uses Ctrl 1, Shift 2, Alt 4, Super 8 and HID usages.

function modsOf(hm) { return ((hm & 4) ? 1 : 0) | ((hm & 1) ? 2 : 0) | ((hm & 8) ? 4 : 0) | ((hm & 64) ? 8 : 0) }

const NAMES = { SPACE: 0x2C, RETURN: 0x28, ENTER: 0x28, ESCAPE: 0x29, ESC: 0x29, TAB: 0x2B, BACKSPACE: 0x2A, DELETE: 0x4C, INSERT: 0x49,
  HOME: 0x4A, END: 0x4D, PRIOR: 0x4B, NEXT: 0x4E, RIGHT: 0x4F, LEFT: 0x50, DOWN: 0x51, UP: 0x52 }
// Hyprland key name -> HID usage, or 0 when a keyboard key cannot send it (mouse, media, unknown)
function usageOf(key) {
  const k = String(key || "").toUpperCase()
  if (NAMES[k]) return NAMES[k]
  if (k.length === 1 && k >= "A" && k <= "Z") return 0x04 + k.charCodeAt(0) - 65
  if (k.length === 1 && k >= "1" && k <= "9") return 0x1E + k.charCodeAt(0) - 49
  if (k === "0") return 0x27
  const f = /^F([0-9]{1,2})$/.exec(k)
  if (f && Number(f[1]) >= 1 && Number(f[1]) <= 12) return 0x3A + Number(f[1]) - 1
  return 0
}

function plain(t) { return String(t || "").replace(/\s+/g, " ").trim().slice(0, 60) }

// binds JSON -> [{ label, mod, usage }] by description, one per combo, root submap only
function items(list) {
  const out = [], seen = {}
  if (!Array.isArray(list)) return out
  for (const b of list) {
    if (!b || b.submap || b.mouse || b.catch_all) continue
    const u = usageOf(b.key)
    const label = plain(b.description)
    if (!u || !label) continue
    const m = modsOf(Number(b.modmask) || 0), id = m + ":" + u
    if (seen[id]) continue
    seen[id] = true
    out.push({ label: label, mod: m, usage: u })
  }
  out.sort(function(a, b) { return a.label < b.label ? -1 : (a.label > b.label ? 1 : 0) })
  return out
}

// what this system does with a combo: the bind description (else the dispatcher), or "" when nothing is bound
function hereOf(list, mod, usage) {
  if (!Array.isArray(list)) return ""
  for (const b of list) {
    if (!b || b.submap || b.mouse || b.catch_all) continue
    if (modsOf(Number(b.modmask) || 0) !== mod || usageOf(b.key) !== usage) continue
    const d = plain(b.description)
    return d !== "" ? d : plain(String(b.dispatcher || "") + " " + String(b.arg || ""))
  }
  return ""
}
