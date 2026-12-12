import QtQuick
import Quickshell
import Quickshell.Io
import "../js/logivalid.js" as LV

// One logi-ctl run at a time for a page. Reads when asked (never polls); a write
// comes back from the helper already re-read, and its groups are merged into info.
Item {
  id: c
  property string kind: "master"
  readonly property string what: kind === "keys" ? "keyboard" : "mouse"   // the device kind the texts name
  property string helperPath: Th.helper("logi-ctl")
  property var info: ({})
  property bool loaded: false
  property string error: ""
  // the helper says nobody answers (online:false): nothing is written to it, and no write waits for it to come back
  property bool offline: false
  // the last read did not get an answer (no device, timeout, ...): the page shows the shared failed state, never the cached values as if live
  property bool failed: false
  readonly property bool busy: hq.busy
  // a write is running or waiting (the touched control shows applying, saved or failed through ApplyState)
  readonly property bool writing: hq.jobs.some(j => j.args[1] !== "read")
  HelperQueue { id: hq; helper: c.helperPath; prefix: [c.kind]; timeout: 20000 }
  // the last good read, shown at once while a fresh read runs (no grey placeholder on open)
  property bool stale: false
  FileView {
    id: cache
    path: Th.stateDir + "/logi-" + c.kind + "-last.json"
    printErrors: false
    onLoaded: { if (c.loaded) return; try { const r = LV.clean(null, JSON.parse(text())); if (r && r.ok) { c.info = r; c.loaded = true; c.stale = true } } catch (e) {} }
  }
  readonly property var meta: ["ok", "set", "sent", "error", "code", "device", "path", "backup_created", "dry_run", "would_send", "cid", "action"]
  // the page's ApplyState: a write given a key shows applying at the click, saved or failed at the answer
  property var ap: null
  // writes waiting or running: { key, patch, prev }. Their groups are shown as asked until each answer is in.
  property var pend: []
  function pending(g) { return pend.some(p => p.patch && g in p.patch) }

  function read() { if (!hq.jobs.some(j => j.args[1] === "read")) enqueue(["read"], "") }
  // the mouse is off: the clicked control says so itself (failed + Retry), no write goes out
  function refuse(key, again) { if (ap && key) { ap.begin(key, again); ap.fail(key, Th.err({ code: "offline" }, c.what)) } }
  // patch: the expected result, shown at once (a later read-back replaces it; a failed write puts the old groups back)
  // key: the control's ApplyState key
  function set(args, label, patch, key) {
    if (offline) { refuse(key, function() { c.set(args, label, patch, key) }); return }
    const w = { key: key || "", patch: patch || null, prev: {} }
    if (patch) { for (const g in patch) w.prev[g] = info[g]; info = Object.assign({}, info, patch) }
    pend = pend.concat([w])
    if (ap && w.key) ap.begin(w.key, function() { c.set(args, label, patch, key) })
    enqueue(["set"].concat(args), label, w)
  }
  // one button: action is mouse:NAME | key:MOD:USAGE | media:CODE | restore
  function remap(cid, action, label, key) {
    if (offline) { refuse(key, function() { c.remap(cid, action, label, key) }); return }
    const w = { key: key || "", patch: null, prev: {} }
    pend = pend.concat([w])
    if (ap && w.key) ap.begin(w.key, function() { c.remap(cid, action, label, key) })
    enqueue(["remap", cid, action], label, w)
  }
  function restore(key) {
    if (offline) return
    const w = { key: key || "", patch: null, prev: {} }
    pend = pend.concat([w])
    if (ap && w.key) ap.begin(w.key, function() { c.restore(key) })
    enqueue(["restore"], "restore", w)
  }
  function enqueue(args, label, w) {
    hq.run(args, function(r) { c.done(args, label, r, w) }, { write: args[0] !== "read" })
  }
  function done(args, label, r, w) {
    if (args[0] === "read") {
      if (r.ok) {
        const keep = {}
        for (const p of pend) if (p.patch) for (const g in p.patch) if (g in info) keep[g] = info[g]   // a read that began before a write must not undo it
        info = Object.assign(LV.clean(info, r), keep); loaded = true; error = ""; failed = false; stale = false; offline = false; cache.setText(JSON.stringify(info))
      } else { offline = r.online === false || r.code === "offline"; if (!loaded) error = Th.err(r, c.what); failed = true }
    } else {
      pend = pend.filter(p => p !== w)
      let d = Object.assign({}, info)
      for (const k in r) if (meta.indexOf(k) < 0 && !pending(k)) d[k] = r[k]
      // a failed write: the patch shown at click time is taken back (groups still owned by a later write stay)
      if (!r.ok && w && w.patch) {
        const pv = {}, pp = {}
        for (const g in w.prev) if (!pending(g)) { pp[g] = true; if (w.prev[g] !== undefined) pv[g] = w.prev[g] }
        d = LV.revert(d, pv, pp, r)
      }
      info = LV.clean(info, d)
      // nobody answered the write: same failed state as a failed read, not a page that looks fine
      if (!r.ok && ["no_device", "offline", "no_answer", "timeout", "io"].indexOf(r.code) >= 0) { error = Th.err(r, c.what); failed = true; offline = offline || r.code === "offline" }
      if (ap && w && w.key && !pend.some(p => p.key === w.key)) { if (r.ok) ap.ok(w.key); else ap.fail(w.key, Th.err(r, c.what)) }
      if (!r.ok) read()
    }
  }
}
