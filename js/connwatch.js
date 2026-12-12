.pragma library
// Connect / disconnect events from successive device snapshots, for the on-screen bubble.
// Pure functions, no timers: the caller feeds snapshots and asks `settle` when it wakes up.
//   st = create()                          fresh tracker; the first snapshot is the baseline (no event at startup)
//   observe(st, now, snap)                 snap = [{id, name, kind, on, pct, hold}]; `hold` = state unknowable (asleep): keep the last one
//   settle(st, now) -> [event]             changes that held for DEBOUNCE ms; a burst (> BURST) merges into one event
// A change that flips back inside DEBOUNCE ms (flapping, a receiver re-enumerating) never shows.
var DEBOUNCE = 3000
var BURST = 3

function create() { return { started: false, stable: {}, meta: {}, pending: {} } }

function observe(st, now, snap) {
  var seen = {}
  for (var i = 0; i < snap.length; i++) {
    var d = snap[i]
    seen[d.id] = true
    var known = st.stable.hasOwnProperty(d.id)
    st.meta[d.id] = { id: d.id, name: d.name, kind: d.kind, pct: d.pct }
    if (!st.started || !known && !d.on) { if (!known) st.stable[d.id] = !!d.on; continue }
    if (d.hold) { delete st.pending[d.id]; continue }
    note(st, now, d.id, !!d.on)
  }
  // a device the list no longer shows is gone (unless it was never connected)
  for (var id in st.stable) {
    if (seen[id] || !st.started) continue
    note(st, now, id, false)
  }
  if (!st.started) st.started = true
}

function note(st, now, id, on) {
  if (on === st.stable[id]) { delete st.pending[id]; return }
  var p = st.pending[id]
  if (!p || p.want !== on) st.pending[id] = { want: on, since: now }
}

function settle(st, now) {
  var out = []
  for (var id in st.pending) {
    var p = st.pending[id]
    if (now - p.since < DEBOUNCE) continue
    delete st.pending[id]
    st.stable[id] = p.want
    var m = st.meta[id] || { id: id, name: id, kind: "" }
    out.push({ id: id, name: m.name, kind: m.kind, on: p.want, pct: p.want ? m.pct : -1 })
  }
  if (out.length > BURST) {
    var up = out.filter(function (e) { return e.on }).length
    return [{ id: "*", name: "", kind: "", merged: out.length, on: up === out.length ? true : (up === 0 ? false : null), pct: -1 }]
  }
  return out
}

// ms until the oldest pending change is due, or -1 when none is waiting
function nextDue(st, now) {
  var best = -1
  for (var id in st.pending) {
    var w = Math.max(0, DEBOUNCE - (now - st.pending[id].since))
    if (best < 0 || w < best) best = w
  }
  return best
}

// ---- battery in the connect bubble ----
// Every device whose battery Rigset can read shows its % on connect. The kernel gives some devices a level only
// (MX Master 3: pct -1) and a device that just woke has no number yet, so the caller reads it for real
// (WAIT ms at most, a try every POLL ms) and shows the bubble with that number, or without it when the wait ends.
var WAIT = 4000
var POLL = 800

// a connect event that should carry a battery % and does not have one yet
function wantsBattery(ev) {
  if (!ev || !ev.on || ev.merged || ev.pct >= 0) return false
  return ev.kind === "headphones" || ev.id === "prox" || /^mx-/.test(ev.id)
}

// which reader answers for this device: logi master|keys, rigset (PRO X), bluez (headphones), or "" (none)
function readerFor(ev) {
  if (ev.kind === "headphones") return "bluez"
  if (ev.id === "prox") return "rigset"
  if (/^mx-master/.test(ev.id)) return "master"
  if (/^mx-keys/.test(ev.id)) return "keys"
  return ""
}

// the event with the fresh number; a bad reading (not a 0..100 integer) changes nothing
function withBattery(ev, pct) {
  var n = typeof pct === "number" ? pct : -1
  if (!(n >= 0 && n <= 100) || n !== Math.floor(n)) return ev
  var o = {}
  for (var k in ev) o[k] = ev[k]
  o.pct = n
  return o
}

// true while a try is still allowed: started at `since`, now `now`
function canWait(since, now) { return now - since < WAIT }
