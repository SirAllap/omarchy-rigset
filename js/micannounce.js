.pragma library

// MicMute's "what did the bubble last say" state, in one place. A bubble is raised once per mute EVENT
// (live -> muted, muted -> live), never because a second writer of yeti-level.json (the page analyser, the guard
// handing probe -> monitor) re-reads the same state. st = { muted, announced, unknown }; step() returns the new
// state and what to do: bubble = null (nothing) | true (say "muted") | false (say "live").
function init() { return { muted: false, announced: false, unknown: false } }

// A fresh analyser (mode "monitor", < 0.2 s of audio) cannot tell knob silence from "not measured yet": its first
// sample reads "idle". That is a restart of the writer, not an unmute.
function warmup(o) { return !!o && o.mode !== "probe" && typeof o.up === "number" && o.up <= 0.2 }

function step(st, o) {
  if (warmup(o)) return { st: st, bubble: null, ignore: true }
  const pc = !!o.alsa && o.alsa.on === false
  const knob = o.verdict === "silent"
  const m = pc || knob
  let announced = st.announced
  if (st.unknown && !m) announced = false          // came back live after the stream went stale: nothing owed
  const changed = m !== st.muted
  const bubble = (changed || st.unknown) && m !== announced ? m : null
  return { st: { muted: m, announced: bubble === null ? announced : m, unknown: false }, bubble: bubble, ignore: false, why: pc ? "pc" : (knob ? "knob" : "") }
}

// no sample for 4 s while muted: the state drops quietly, and the next mute after it is not a new event
function stale(st) { return { muted: false, announced: st.announced, unknown: true } }
