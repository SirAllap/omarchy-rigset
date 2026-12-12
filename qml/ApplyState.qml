import QtQuick

// ONE "applying" state for a page, per control key (e.g. "dpi", "rate", "stage:3", "mute").
//   begin(key, retryFn) at the click: state "applying", the control shows it in the same frame
//   ok(key)             after the read-back: "saved", fades by itself after savedMs
//   fail(key, msg)      the write failed: "failed" stays (red + Retry) until retry, a new click, or failMs
// Controls bind to ap.state("key") and show it with ApplyMark. t[key] holds Date.now() stamps for the tests.
QtObject {
  id: ap
  property var map: ({})
  property var msgs: ({})
  property var t: ({})
  property int savedMs: 1500
  property int failMs: 9000
  property var _until: ({})
  property var _retry: ({})

  function state(k) { return map[k] || "" }
  function msg(k) { return msgs[k] || "" }
  function any() { for (const k in map) if (map[k] === "applying") return true; return false }
  function _set(k, s, m, ms) {
    const a = Object.assign({}, map), b = Object.assign({}, msgs), u = Object.assign({}, _until)
    if (s === "") { delete a[k]; delete b[k]; delete u[k] } else { a[k] = s; b[k] = m || ""; if (ms > 0) u[k] = Date.now() + ms; else delete u[k] }
    map = a; msgs = b; _until = u
    sweep.running = Object.keys(u).length > 0
  }
  function begin(k, retryFn) {
    const s = t[k] = { begin: Date.now(), applying: 0, saved: 0, failed: 0 }
    if (retryFn) _retry[k] = retryFn
    _set(k, "applying", "", 0)
    s.applying = Date.now()
  }
  function ok(k) { if (!map[k]) return; t[k].saved = Date.now(); _set(k, "saved", "", savedMs) }
  function fail(k, m) { if (t[k]) t[k].failed = Date.now(); _set(k, "failed", m || "", failMs) }
  function clear(k) { _set(k, "", "", 0) }
  function retry(k) { const f = _retry[k]; _set(k, "", "", 0); if (f) f() }
  property Timer sweep: Timer {
    interval: 120; repeat: true
    onTriggered: { const n = Date.now(); for (const k in ap._until) if (ap._until[k] <= n) ap.clear(k) }
  }
}
