.pragma library

// Qt key -> USB HID keyboard usage (HID Usage Tables, page 0x07), and the
// modifier bit mask used in the same table (Ctrl 1, Shift 2, Alt 4, Super 8).
const NAMED = {
  0x01000000: [0x29, "Esc"], 0x01000001: [0x2B, "Tab"], 0x01000003: [0x2A, "Backspace"], 0x01000004: [0x28, "Enter"], 0x01000005: [0x28, "Enter"],
  0x01000006: [0x49, "Insert"], 0x01000007: [0x4C, "Delete"], 0x01000010: [0x4A, "Home"], 0x01000011: [0x4D, "End"],
  0x01000016: [0x4B, "Page Up"], 0x01000017: [0x4E, "Page Down"],
  0x01000012: [0x50, "Left"], 0x01000013: [0x52, "Up"], 0x01000014: [0x4F, "Right"], 0x01000015: [0x51, "Down"],
  0x20: [0x2C, "Space"]
}

function fromQt(key) {
  if (NAMED[key]) return { usage: NAMED[key][0], label: NAMED[key][1] }
  if (key >= 0x41 && key <= 0x5A) return { usage: 0x04 + key - 0x41, label: String.fromCharCode(key) }
  if (key >= 0x31 && key <= 0x39) return { usage: 0x1E + key - 0x31, label: String.fromCharCode(key) }
  if (key === 0x30) return { usage: 0x27, label: "0" }
  if (key >= 0x01000030 && key <= 0x0100003B) return { usage: 0x3A + key - 0x01000030, label: "F" + (key - 0x01000030 + 1) }
  return null
}

function modMask(ctrl, shift, alt, meta) { return (ctrl ? 1 : 0) | (shift ? 2 : 0) | (alt ? 4 : 0) | (meta ? 8 : 0) }

function labelFor(mod, usage) {
  const parts = []
  if (mod & 1) parts.push("Ctrl")
  if (mod & 2) parts.push("Shift")
  if (mod & 4) parts.push("Alt")
  if (mod & 8) parts.push("Super")
  let name = ""
  if (usage >= 0x04 && usage <= 0x1D) name = String.fromCharCode(65 + usage - 0x04)
  else if (usage >= 0x1E && usage <= 0x26) name = String(usage - 0x1E + 1)
  else if (usage === 0x27) name = "0"
  else if (usage >= 0x3A && usage <= 0x45) name = "F" + (usage - 0x3A + 1)
  else {
    for (const k in NAMED) if (NAMED[k][0] === usage) { name = NAMED[k][1]; break }
  }
  if (name) parts.push(name)
  return parts.join("+")
}

const MEDIA = [
  { label: "Play / Pause", code: 0xCD }, { label: "Next track", code: 0xB5 }, { label: "Previous track", code: 0xB6 },
  { label: "Stop", code: 0xB7 }, { label: "Mute", code: 0xE2 }, { label: "Volume up", code: 0xE9 }, { label: "Volume down", code: 0xEA }
]
function mediaLabel(code) { for (let i = 0; i < MEDIA.length; i++) if (MEDIA[i].code === code) return MEDIA[i].label; return "Media" }
