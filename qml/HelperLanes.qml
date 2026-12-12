pragma Singleton
import QtQuick
import Quickshell.Io

// One lane per helper file: every HelperQueue on the same helper shares it, so two pages
// (or two tabs) never run that helper twice at once. One request in flight, FIFO, a watchdog.
// Answer = the last JSON line of stdout (else the whole text); anything else is a coded failure.
// Helpers that know `serve` (logi-ctl, q3-ctl, monitor-ctl) keep ONE process per lane: a request is a JSON line on stdin
// ({id, args}), the answer one JSON line on stdout with the same id. A helper that does not answer that way
// (older copy, no serve) flips the lane to one process per request, the old way.
QtObject {
  id: hub
  property var lanes: ({})

  property Component laneC: Component {
    QtObject {
      id: ln
      property string key
      property var q: []
      property var cur: null
      property bool gotOut: false
      property bool gotExit: false
      property string text: ""
      property string serve: "unknown"   // unknown | on | off
      property int seq: 0
      property string pendingLine: ""    // the first request of a fresh serve process: written when it has started (a write before that is dropped)
      property bool spStopping: false    // serve process told to stop, exit not seen yet: never write to it
      property Process sp: Process {
        stdinEnabled: true
        stdout: SplitParser { onRead: function(line) { hub.serveLine(ln, line) } }
        onStarted: { if (ln.pendingLine !== "") { const l = ln.pendingLine; ln.pendingLine = ""; ln.sp.write(l) } }
        onExited: hub.serveExited(ln)
      }
      property Process proc: Process {
        stdout: StdioCollector { waitForEnd: true; onStreamFinished: { ln.text = text; ln.gotOut = true; if (ln.gotExit) hub.finish(ln) } }
        onExited: { ln.gotExit = true; if (ln.gotOut) hub.finish(ln) }
      }
      property Timer wd: Timer { onTriggered: hub.timedOut(ln) }
      // after the kill: if the process still has not reported, free the lane anyway
      property Timer force: Timer { interval: 3000; onTriggered: hub.forceFree(ln) }
      // a serve process nobody has asked anything for stops (a Python process is ~15 MB); the next request starts it again
      property Timer idle: Timer { interval: 20000; onTriggered: hub.idleStop(ln) }
    }
  }

  function lane(key) {
    if (!lanes[key]) { const l = lanes; l[key] = laneC.createObject(hub, { key: key }); lanes = l }
    return lanes[key]
  }

  // helpers with a persistent serve mode
  function canServe(helper) { return /\/(logi-ctl|q3-ctl|monitor-ctl)$/.test(helper) }

  function parse(text) {
    const s = String(text).trim()
    if (!s) return null
    try { const l = s.split("\n"); return JSON.parse(l[l.length - 1]) } catch (e) {}
    try { return JSON.parse(s) } catch (e2) {}
    return null
  }

  // job: { args, done, tag, timeout, write }. write: a device write gets no watchdog, so it is never killed before its own restore path. unique: skip when a job with the same tag waits or runs on this helper.
  function run(helper, args, done, opts) {
    const ln = lane(helper), o = opts || {}
    if (o.unique && o.tag && ((ln.cur && ln.cur.tag === o.tag) || ln.q.some(j => j.tag === o.tag))) return false
    ln.q.push({ args: args.map(String), done: done, tag: o.tag || "", timeout: o.timeout || 60000, write: !!o.write })
    pump(ln, helper)
    return true
  }
  function pump(ln, helper) {
    if (ln.cur || !ln.q.length) return
    ln.cur = ln.q.shift()
    ln.force.stop()
    ln.idle.stop()
    if (ln.cur.write) ln.wd.stop()
    else { ln.wd.interval = ln.cur.timeout; ln.wd.restart() }
    if (ln.serve !== "off" && !ln.spStopping && canServe(helper)) sendServe(ln, helper)
    else runOne(ln, helper)
  }
  function runOne(ln, helper) {
    ln.gotOut = false; ln.gotExit = false; ln.text = ""
    ln.cur.oneShot = true
    ln.proc.command = [helper].concat(ln.cur.args)
    ln.proc.running = true
  }
  function sendServe(ln, helper) {
    ln.cur.id = ++ln.seq
    const line = JSON.stringify({ id: ln.cur.id, args: ln.cur.args }) + "\n"
    ln.cur.sent = true
    if (!ln.sp.running) { ln.sp.command = [helper, "serve"]; ln.pendingLine = line; ln.sp.running = true; return }
    ln.sp.write(line)
  }
  function serveLine(ln, line) {
    const r = parse(line)
    const c = ln.cur
    if (!c || c.dead) return
    if (!r || r.id !== c.id) {
      // not a serve answer: this helper has no serve mode; redo the request one-shot
      if (ln.serve === "unknown") { ln.serve = "off"; ln.spStopping = true; ln.sp.running = false }
      return
    }
    ln.serve = "on"
    delete r.id
    ln.text = JSON.stringify(r)
    finish(ln)
  }
  function serveExited(ln) {
    const c = ln.cur
    ln.pendingLine = ""
    ln.spStopping = false
    if (c && c.dead) { forceFree(ln); return }
    if (!c || c.oneShot) return   // late exit of a process we already stopped: this request runs elsewhere
    if (ln.serve !== "on") { ln.serve = "off"; runOne(ln, ln.key); return }
    // serve died with a request pending. A write may or may not have reached the device: never repeat it.
    if (c.write) { ln.text = JSON.stringify({ ok: false, error: "helper died during a write; result unknown", code: "unknown_result" }); finish(ln); return }
    runOne(ln, ln.key)   // a read is safe to repeat, once, one-shot; the next request starts a fresh serve
  }
  function finish(ln) {
    ln.wd.stop()
    ln.force.stop()
    const c = ln.cur
    ln.cur = null
    try {
      if (c && !c.dead && c.done) {
        const r = parse(ln.text) || { ok: false, error: "no answer", code: "no_answer" }
        c.done(r)
      }
    } catch (e) {
      console.warn("HelperLanes: callback threw:", e)
    } finally {
      pump(ln, ln.key)
      if (!ln.cur && ln.sp.running) ln.idle.restart()
    }
  }
  function idleStop(ln) {
    if (ln.cur || ln.q.length || !ln.sp.running) return
    ln.spStopping = true
    ln.sp.running = false
  }
  // the killed (or never started) process did not report in time: free the lane so queued jobs run
  function forceFree(ln) {
    if (!ln.cur || !ln.cur.dead) return
    ln.cur = null
    pump(ln, ln.key)
  }
  // the watchdog: answer the caller now, keep the lane closed until the old process is really gone
  function timedOut(ln) {
    const c = ln.cur
    if (!c || c.dead) return
    ln.cur = { dead: true }
    ln.proc.running = false
    if (ln.sp.running) { ln.spStopping = true; ln.sp.running = false }
    ln.force.restart()
    try { if (c.done) c.done({ ok: false, error: "timed out", code: "timeout" }) }
    catch (e) { console.warn("HelperLanes: callback threw:", e) }
  }
}
