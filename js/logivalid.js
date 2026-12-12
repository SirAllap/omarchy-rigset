.pragma library

// A bad or partial HID++ read must never reach the UI. Easy-Switch: count 1-3, current 0..count-1.
// Battery: pct 0-100 (whole number), and the word must fit the number.
// clean(prev, r): r with every invalid group dropped. Only what the device reports is shown: never a default and never an older value passed off as the answer.
// Pure: the shell and tests/logivalid_check.js both load it.

function okHosts(h) {
  return !!h && Number.isInteger(h.count) && h.count >= 1 && h.count <= 3 && Number.isInteger(h.current) && h.current >= 0 && h.current < h.count
}

// the MX Master word (helper level_word) must match its pct; the Keys words are their own set
const MASTER_WORDS = ["Full", "High", "Normal", "Low", "Critical"]
function masterWord(p) { return p >= 90 ? "Full" : p >= 60 ? "High" : p >= 30 ? "Normal" : p >= 10 ? "Low" : "Critical" }
const KEYS_WORDS = ["Full", "Good", "Low", "Critical"]

function okBattery(b) {
  if (!b || !Number.isInteger(b.pct) || b.pct < 0 || b.pct > 100) return false
  if (b.level === undefined) return true
  if (MASTER_WORDS.indexOf(b.level) < 0 && KEYS_WORDS.indexOf(b.level) < 0) return false
  // a Master read carries "next" (HID++ 0x1000); its word is derived from the number
  if ("next" in b && b.level !== masterWord(b.pct)) return false
  return true
}

function clean(prev, r) {
  if (!r || typeof r !== "object") return r
  const out = Object.assign({}, r)
  if ("hosts" in out && !okHosts(out.hosts)) delete out.hosts
  if ("battery" in out && !okBattery(out.battery)) delete out.battery
  return out
}

// A failed write must not leave its optimistic patch on screen: every patched group the helper did not
// answer for goes back to what it was before the click (or away, when it was not there).
function revert(cur, prev, patch, answered) {
  const out = Object.assign({}, cur)
  for (const k in (patch || {})) {
    if (answered && k in answered) continue
    if (prev && k in prev) out[k] = prev[k]; else delete out[k]
  }
  return out
}
