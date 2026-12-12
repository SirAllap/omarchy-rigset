.pragma library

// ONE notification when a game gets or loses focus, for every device that changed (PRO X profile, BCORNE layout).
// Pure state machine: qml/GameNote.qml feeds it events and timers, tests/gamenote_check.js drives it directly.
//   s.prox / s.bc: true (entered Gaming), false (back to Normal), null (that device did not change)
// A change in the other direction replaces what waited (the latest focus wins). A device that is still busy holds the note back.

function create() { return { prox: null, bc: null, bcApplied: null, bcBusy: false, bcError: "" } }

function pending(s) { return s.prox !== null || s.bc !== null }

function onProx(s, on) {
  if (s.bc !== null && s.bc !== on) s.bc = null
  s.prox = on
}

// doc = bcorne-game.json (written by rigset-appwatch). The first doc only sets the baseline: a shell start is not a game change.
function onBc(s, doc) {
  const d = doc || {}
  const applied = d.applied === true
  s.bcBusy = d.busy === "on" || d.busy === "off"
  s.bcError = String(d.lastError || "")
  if (s.bcApplied === null) { s.bcApplied = applied; return }
  if (applied !== s.bcApplied) {
    s.bcApplied = applied
    if (s.prox !== null && s.prox !== applied) s.prox = null
    s.bc = applied
  }
}

// one note, or null while nothing is waiting. waitedOut: the busy device took too long, show what is known.
function ready(s, waitedOut) { return pending(s) && (!s.bcBusy || waitedOut === true) }

// t: the translator (Th.t). Returns { on, title, detail } and clears what waited.
function take(s, t) {
  const tr = t || function(x) { return x }
  const on = s.prox !== null ? s.prox : s.bc
  const parts = []
  if (s.prox !== null) parts.push(s.prox ? tr("PRO X Gaming profile") : tr("PRO X Desktop"))
  if (s.bc !== null) {
    if (s.bc) parts.push(/rainbow/i.test(s.bcError) ? tr("BCORNE gaming layout, rainbow failed") : tr("BCORNE gaming layout + rainbow"))
    else parts.push(tr("BCORNE Normal"))
  }
  s.prox = null; s.bc = null
  return { on: on === true, title: on ? tr("Gaming") : tr("Back to Desktop"), detail: parts.join(" · ") }
}
