import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/modetone.js" as MT
import "../js/q3keys.js" as QK
import "../js/devpage.js" as DP

// Startup read of every device's CURRENT mode, so a tile has its colour on the first paint without anyone opening
// the page. Same read-only helper commands the pages use (logi-ctl read, q3-ctl read, xm4-ctl status, audio-ctl status,
// yeti-ctl voice status + wpctl default source), one request per device, through the shared lanes. The answer goes to
// FxState (the store the pages publish to); js/modetone.js turns it into the index the page also uses.
Item {
  id: pr
  property var devices: []
  property var asked: ({})
  visible: false

  // a read that failed is asked again on the next device change, but not before 30 s: a helper that keeps failing is not spawned in a loop
  function retryLater(e) { pr.asked[e.id] = Date.now() + 30000 }
  function put(e, patch) { FxState.merge(e.id, patch) }

  function probe() {
    for (const e of pr.devices || []) {
      if (!e || !e.id || pr.asked[e.id] === true || Date.now() < (pr.asked[e.id] || 0)) continue
      const k = MT.kindOf(e)
      if (k === "basic") continue
      pr.asked[e.id] = true
      if (k === "mxm" || k === "mxk") logi.run([k === "mxm" ? "master" : "keys", "read"], function(r) {
        if (r && r.ok) pr.put(e, { mode: MT.probeIdx(k, r) }); else pr.retryLater(e) })
      else if (k === "q3") q3.run(["read"], function(r) {
        const l = r && r.ok ? r.lighting : null
        if (l && l.effect >= 0) pr.put(e, { kind: QK.effectName(l.brightness === 0 ? 0 : l.effect), level: l.brightness < 0 ? 0.7 : l.brightness / 255, speed: l.speed < 0 ? 0.5 : l.speed / 255, hue: l.hue, sat: l.sat })
        else pr.retryLater(e) })
      else if (k === "bc") bc.run(["light"], function(r) {
        if (r && r.ok) bc.run(["games"], function(g) { if (!(g && g.ok && g.state.applied)) Dh747Theme.noteBoard(r.effect_id, r.hue, r.sat); pr.put(e, { mode: g && g.ok && g.state.applied ? 1 : 0, kind: MT.bcFx(r.effect_id), level: r.brightness / 100, speed: r.speed / 255 }) })
        else pr.retryLater(e) })
      else if (k === "xm4") xm4.run(["status"].concat(e.address ? ["--addr", e.address] : []), function(r) {
        if (r && r.ok && r.mode !== undefined) pr.put(e, { mode: MT.probeIdx(k, r) }); else pr.retryLater(e) })
      else if (k === "fbp") fbp.run(["read"], function(r) {
        if (r && r.ok && r.mode !== undefined) pr.put(e, { mode: MT.probeIdx(k, r) }); else pr.retryLater(e) })
      else if (k === "atm") audio.run(["status"], function(r) {
        if (r && r.ok && r.sinks) pr.put(e, { mode: MT.probeIdx(k, r, e.address) }); else pr.retryLater(e) })
      else if (k === "sys") audio.run(["status"], function(r) {
        if (r && r.ok) pr.put(e, { mode: MT.probeIdx(k, r) }); else pr.retryLater(e) })
      else if (k === "yeti") { pr.yeti = e; pr.defName = ""; if (!defProc.running) defProc.running = true }
    }
  }
  onDevicesChanged: probe()
  Component.onCompleted: probe()

  HelperQueue { id: logi; helper: Th.helper("logi-ctl"); timeout: 20000 }
  HelperQueue { id: q3; helper: Th.helper("q3-ctl"); timeout: 20000 }
  HelperQueue { id: bc; helper: Th.helper("dh747-bcorne-ctl"); timeout: 20000 }
  HelperQueue { id: xm4; helper: Th.helper("xm4-ctl"); timeout: 20000 }
  HelperQueue { id: fbp; helper: Th.helper("huawei-freebuds-pro-ctl"); timeout: 20000 }
  HelperQueue { id: audio; helper: Th.helper("audio-ctl"); timeout: 20000 }
  HelperQueue { id: yetiQ; helper: Th.helper("yeti-ctl"); timeout: 20000 }

  // Yeti: the profile is the default input; rigset_voice means "one of the four presets of the voice chain"
  property var yeti: null
  property string defName: ""
  readonly property var presetKey: ({ Voice: "voz", Gaming: "juego", Streaming: "stream", Natural: "natural" })
  Process {
    id: defProc
    command: ["wpctl", "inspect", "@DEFAULT_AUDIO_SOURCE@"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      pr.defName = DP.parseNodeName(text)
      if (pr.defName === "rigset_voice") yetiQ.run(["voice", "status"], function(r) { pr.finishYeti(r && r.ok ? (pr.presetKey[r.preset] || "custom") : "") })
      else pr.finishYeti(DP.keyFor(pr.defName))
    } }
  }
  function finishYeti(key) {
    if (!pr.yeti) return
    if (key !== "") pr.put(pr.yeti, { mode: MT.yetiIdx(key) }); else pr.retryLater(pr.yeti)
  }
}
