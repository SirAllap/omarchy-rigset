import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import "../js/coalesce.js" as Co

// State and every conversation with the mouse. One HID conversation at a time
// through the real helper (rigset-ctl): wanted work is kept as "wants" and a pump
// picks the most urgent one, so a drag never queues stale writes.
//
// Onboard model: profile N is onboard slot N. Applying a profile selects the
// slot and runs the mouse in onboard mode. A DPI drag previews in host mode and,
// on release, is persisted to the slot (debounced about 1 s). Every write is
// backed up first (first write ever), read back, CRC-fixed and rolled back on a
// mismatch by the helper.
Item {
  id: st
  visible: false

  property bool micMuted: false         // the Yeti is muted (set by MicMute): the All tile reads it

  // ---- device
  property bool hasData: false
  property int failures: 0
  // The mouse is on the air only while the watcher (rigset-ctl watch: HID++ ping + receiver 0x41 notices) says so. A hidraw
  // node or a receiver proves nothing: they stay when the mouse is switched off. A mouse that is off or silent is not
  // shown at all (no tab, no tile, no card), nothing is queued for it, and when it answers again everything is read
  // from the device before anything can be written: values are never pushed from this cache.
  property bool present: false
  // asleep = the receiver keeps the link but the mouse does not answer (it sleeps on the desk): it stays, values come from
  // the cache, writes wait until it wakes. Off (link lost) is `present` false: gone.
  property bool asleep: false
  property bool wakeFirst: false        // just woke: the read of everything goes before the writes that waited
  readonly property bool waiting: asleep && (wantApply !== null || wantSelect !== null || wantPersist !== null || wantButtons.length > 0 || wantRestore)
  property bool watchPerm: false        // the watcher found the receiver but may not open it (udev rule missing)
  property bool gotStatus: false
  property bool gotRead: false
  readonly property bool live: present && gotStatus && gotRead
  readonly property bool connected: live && hasData && failures < 3
  // what the rail, the tiles and the page show: the mouse answered and was read, or it is there but needs the one-time setup
  readonly property bool shown: present && (live || watchPerm || perm !== "ok")
  property string perm: "ok"            // ok | denied | none
  property string deviceName: ""
  property var spec: ({})
  property int battery: -1
  property bool charging: false
  property int dpi: 0
  property int rate: 1
  property bool onboard: false
  property var rates: []
  property int dpiMin: 100
  property int dpiMax: 25600
  property string wpid: ""
  property var slots: []                // onboard-read: [{rate, stage, shift, dpi[5], buttons[5]}]
  property int slotCount: 5
  readonly property bool lowBattery: battery >= 0 && battery < 20 && !charging

  // ---- profiles
  property var profiles: []
  property int cur: -1                  // 0..3, -1 when none (until load answers)
  property int stage: 1
  // a game with its own onboard slot (the fifth) runs from it while its window is focused; everything on the PRO X page then reads and writes that slot
  property int liveSlot: -1
  readonly property int shownSlot: liveSlot >= 0 ? liveSlot : cur
  readonly property var stages: (shownSlot >= 0 && slots[shownSlot]) ? slots[shownSlot].dpi : [400, 800, 1600, 3200, 6400]
  property bool dragging: false

  // ---- writes
  property bool writing: false
  property string writingText: ""
  property bool writeShown: false
  property bool saved: false
  property string lastError: ""
  property var wantSelect: null
  property var wantApply: null
  property var wantPersist: null
  property var wantButtons: []
  property bool wantRestore: false
  property bool wantRead: false
  property bool wantStatus: false
  property bool wantPerm: false
  property string running: ""
  readonly property bool busy: running !== "" && running !== "status" && running !== "read" && running !== "perm"
  property int seq: 0
  property bool popupOpen: false
  readonly property string home: Quickshell.env("HOME")
  // key: the control's ApplyState key; the button shows applying, then Saved (check) or Not saved
  property string copyKey: ""
  function copyText(t, key) {
    if (copyProc.running) return
    copyKey = key || ""
    if (copyKey !== "") ap.begin(copyKey, function() { st.copyText(t, key) })
    copyProc.command = ["wl-copy", String(t)]; copyProc.running = true
  }
  Process { id: copyProc
    onExited: function(code) { if (st.copyKey === "") return; if (code === 0) st.ap.ok(st.copyKey); else st.ap.fail(st.copyKey, Th.t("Not saved")); st.copyKey = "" } }

  // ---- auto-switch
  // empty state until `rigset-ctl load` answers; rigset-ctl DEFAULTS is the only copy of the defaults
  property bool settingsLoaded: false
  property bool auto: false
  property string autoProfile: ""
  property var apps: []
  property var after: ({})
  property bool autoLive: false
  property int liveApp: -1
  property var autoPrev: ({ dpi: 0, rate: 1, onboard: false, prof: -1 })
  property bool focusKnown: false
  property string focusText: ""
  property bool focusFs: false
  property bool liveFs: false
  property var windows: []

  signal toast(int prof, string tag)
  signal gameNote(bool on)     // a game got focus (true) or lost it (false) and this device changed: GameNote joins it with the BCORNE and shows one notice
  signal changed()
  signal tabRequest(int index)
  function requestTab(i) { tabRequest(i) }

  readonly property string helper: Th.helper("rigset-ctl")
  readonly property string ruleText: "# Rigset: let the logged-in user talk HID++ to the Logitech gaming mouse (PRO X family), wired or behind its receiver.\nACTION!=\"remove\", SUBSYSTEM==\"hidraw\", KERNELS==\"0003:046D:C094.*|0003:046D:C09B.*|0003:046D:C088.*|0003:046D:C085.*|0003:046D:C08C.*|0003:046D:C099.*|0003:046D:C098.*|0003:046D:C095.*|0003:046D:C087.*|0003:046D:C090.*|0003:046D:C086.*|0003:046D:C091.*\", TAG+=\"uaccess\"\n"   // = helpers/udev/61-sirallap-rigset-prox.rules, what the "Enable" button installs

  function parse(text) { try { return JSON.parse(String(text || "")) } catch (e) { return null } }
  function clampDpi(v) { return Math.max(dpiMin, Math.min(dpiMax, Math.round(v / 50) * 50)) }
  // human name for a window: the title for Steam/Proton games, else the class
  // without its vendor prefix and build suffix, spaced and capitalised
  // browser web apps: chrome-<domain>__<profile> / brave-<domain>__<profile>
  function webApp(cls) {
    const m = /^(?:chrome|brave|chromium|msedge)-([^_]+)__-?(.*)$/i.exec(cls)
    if (!m) return null
    const nm = m[2].replace(/[-_]+/g, " ").trim()
    return { name: nm ? nm.replace(/\b([a-z])/g, c => c.toUpperCase()) : m[1], domain: m[1] }
  }
  function prettyName(cls, title) {
    const w = webApp(cls)
    if (w) return w.name
    if (/^steam_(proton|app)/i.test(cls) && title) return title
    let s = cls.indexOf(".") > 0 ? cls.slice(cls.lastIndexOf(".") + 1) : cls
    s = s.replace(/-win(32|64)(-shipping)?$/i, "").replace(/[-_]+/g, " ").trim()
    return s.replace(/\b([a-z])/g, c => c.toUpperCase())
  }
  // last known DPI / Hz: the live value, else the saved profile in use; 0 = none known
  function lastDpi() { const p = cur >= 0 ? profiles[cur] : null; return dpi > 0 ? dpi : (p && p.dpi > 0 ? p.dpi : 0) }
  function lastHz() { const p = cur >= 0 ? profiles[cur] : null; const r = dpi > 0 ? rate : (p && p.rate > 0 ? p.rate : 0); return r > 0 ? Math.round(1000 / r) : 0 }
  function profileName(i) { return i >= 0 && profiles[i] ? profiles[i].name : "" }

  // ------------------------------------------------------------------ pump
  // nothing is ever queued for a mouse that does not answer, nor before it was read again
  function dropWrites() {
    wantRestore = false; wantSelect = null; wantApply = null; wantPersist = null; wantButtons = []
    applyNow = false; dragging = false
    applyGate.stop(); persistTimer.stop()
    verify = null; dpiSave = ""; writing = false; writeShown = false
  }
  function setPresent(on) {
    if (on === present) return
    present = on
    asleep = false; wakeFirst = false
    gotStatus = false; gotRead = false; failures = 0
    seq++
    if (!on) {
      dropWrites()
      wantStatus = false; wantRead = false; retryTimer.stop(); readRetry.stop()
      // the saved per-app state belongs to the mouse that went away: never replayed onto it
      restoreTimer.stop(); autoLive = false; liveApp = -1
      // nothing cached stays on the page beside live values later
      hasData = false; battery = -1; dpi = 0; slots = []
      return
    }
    wantStatus = true; wantRead = true
    pump()
  }
  function takeWatch(d) {
    if (!d || d.ok !== true) return
    watchPerm = !!d.perm
    const on = !!d.online, sl = on && !!d.asleep
    if (on && present && sl !== asleep) {
      // sleeps / wakes: the page stays; on waking everything is read again, then the writes that waited go
      asleep = sl
      if (!sl) { wantStatus = true; wantRead = true; wakeFirst = true; failures = 0; pump() }
      return
    }
    if (sl && !present) return      // asleep before it was ever read: nothing to show yet
    setPresent(on)
  }
  Process {
    id: watchProc
    command: [st.helper, "watch"]
    running: true
    stdout: SplitParser { onRead: function(line) { st.takeWatch(st.parse(line)) } }
    onExited: { st.setPresent(false); watchRestart.start() }
  }
  // the panel opens: one fast look before any tile is drawn, so a mouse that went away while nobody looked is gone at once
  function checkNow() { if (!pingProc.running) pingProc.running = true }
  Process {
    id: pingProc
    command: [st.helper, "ping"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: st.takeWatch(st.parse(text)) }
  }
  Timer { id: watchRestart; interval: 1000; onTriggered: watchProc.running = true }
  Timer { id: readRetry; interval: 1000; onTriggered: { if (st.present && !st.gotRead) { st.wantRead = true; st.pump() } } }

  function pump() {
    if (!live) dropWrites()
    if (!present) { wantStatus = false; wantRead = false }
    if (asleep || proc.running) return
    let argv = null
    let kind = ""
    // the mouse already holds it (a click = preview + commit): one live write, not two
    if (wantApply && wantApply.dpi === sentApply.dpi && wantApply.rate === sentApply.rate) wantApply = null
    if (wakeFirst && !wantRead && !wantStatus) wakeFirst = false
    if (wakeFirst && wantRead) { wantRead = false; kind = "read"; argv = [helper, "onboard-read"] }
    else if (wakeFirst && wantStatus) { wantStatus = false; kind = "status"; argv = [helper, "status"] }
    else if (wantRestore) { wantRestore = false; kind = "restore"; argv = [helper, "onboard-restore"] }
    else if (wantSelect) { const w = wantSelect; wantSelect = null; kind = "select"; argv = [helper, "onboard-apply", String(w.prof)].concat(w.dpi === undefined ? [] : [String(w.dpi), String(w.rate)]).concat(w.stage === undefined ? [] : ["--stage", String(w.stage)]) }
    else if (wantApply && applyHold() === 0) { const w = wantApply; wantApply = null; lastApply = Date.now(); sentApply = w; kind = "apply"; argv = [helper, "apply", "--dpi", String(w.dpi), "--rate", String(w.rate)] }
    else if (wantPersist && !persistTimer.running) { const w = wantPersist; wantPersist = null; kind = "persist"; persistFor = w; argv = [helper, "onboard-slot", JSON.stringify(w.req)] }
    else if (wantButtons.length > 0) { const w = wantButtons[0]; wantButtons = wantButtons.slice(1); kind = "button"; buttonFor = w; argv = [helper, "onboard-slot", JSON.stringify({ slot: w.slot, button: w.button })] }
    else if (wantRead) { wantRead = false; kind = "read"; argv = [helper, "onboard-read"] }
    else if (wantStatus) { wantStatus = false; kind = "status"; argv = [helper, "status"] }
    else if (wantPerm) { wantPerm = false; kind = "perm"; argv = [helper, "perm"] }
    if (!argv) { if (wantApply) applyGate.restart(); return }
    running = kind
    statusSeq = seq
    // Only "restore everything" locks the page. A stage, rate, profile or button write shows at once on its own control (ApplyState)
    if (kind === "persist") dpiSave = "saving"
    else if (kind === "button") { writing = true; dpiSavedTimer.stop() }
    else if (kind === "restore") { writing = true; writingText = "all" }
    proc.command = argv
    wd.restart()
    proc.running = true
  }
  // live DPI writes: at most one per 120 ms, latest wins; a release sends the final one at once
  property var sentApply: ({ dpi: -1, rate: -1 })   // last live write sent; cleared when one fails
  property double lastApply: 0
  property bool applyNow: false
  property string dpiSave: ""             // "" | saving | saved: internal write phase; the DPI controls show it through ApplyState
  function applyHold() { const h = Co.wait(Date.now(), lastApply, 120, applyNow); if (h === 0) applyNow = false; return h }
  Timer { id: applyGate; interval: 120; onTriggered: st.pump() }
  Timer { id: dpiSavedTimer; interval: 900; onTriggered: { if (st.dpiSave === "saved" || st.dpiSave === "failed") st.dpiSave = "" } }
  // a write failed: the optimistic value goes back to what the mouse holds (re-read), and the control says "Not saved · Retry"
  function writeFailed(msg, keys) {
    lastError = msg; dpiSave = "failed"; dpiSavedTimer.restart(); wantStatus = true; wantRead = true
    for (const k of (keys || Object.keys(ap.map).filter(k => ap.state(k) === "applying"))) ap.fail(k, Th.t("Not saved"))
  }
  // the applying state of each control: "stage", "rate", "profile", "button:N" (ApplyState / ApplyMark)
  ApplyState { id: applyState_ }
  readonly property alias ap: applyState_
  function persistKeys(w) {
    if (w.keys) return w.keys
    const req = w.req
    return (req.dpi !== undefined || req.stage !== undefined ? ["stage"] : []).concat(req.rate !== undefined ? ["rate"] : [])
  }
  // one pending slot write: a rate click right after a DPI click must not drop the DPI write
  // want: what the mouse must report afterwards ({dpi, rate}); only the clicked fields go in req, nothing else of the slot is touched
  // opts: { reselect: false } writes only (a game's slot edited while its window is not focused), { keys: [...] } the controls that show it
  function queuePersist(req, want, opts) {
    const same = wantPersist && wantPersist.req.slot === req.slot
    const o = opts || {}
    wantPersist = { req: same ? Object.assign({}, wantPersist.req, req) : req, want: Object.assign({}, same ? wantPersist.want : {}, want || {}), reselect: o.reselect !== false, keys: o.keys }
    persistTimer.restart()
  }
  // read-back check: the clicked controls stay "applying" until a fresh status shows what was asked (a few tries), else Not saved
  property var verify: null
  function expectOnMouse(keys, want) {
    const o = verify || { keys: [], want: {}, tries: 0 }
    verify = { keys: o.keys.concat(keys.filter(k => o.keys.indexOf(k) < 0)), want: Object.assign({}, o.want, want || {}), tries: 0 }
  }
  // true: settled (saved or failed), false: still waiting for the mouse
  function verifyStatus(s) {
    const v = verify, w = v.want
    if ((w.dpi === undefined || s.dpi === w.dpi) && (w.rate === undefined || s.rate === w.rate)) {
      verify = null
      if (dpiSave === "saving") { dpiSave = "saved"; dpiSavedTimer.restart() }
      for (const k of v.keys) ap.ok(k)
      return true
    }
    if (v.tries < 3) { v.tries++; verifyTimer.restart(); return false }
    verify = null
    writeFailed(Th.t("The mouse did not take it"), v.keys)
    return true
  }
  Timer { id: verifyTimer; interval: 350; onTriggered: { if (st.verify) { st.wantStatus = true; st.pump() } } }
  property int selectFrom: -1              // the profile shown before a click, back to it if the select fails
  property var persistFor: null
  property var buttonFor: null
  property int statusSeq: 0

  Timer { id: wd; interval: 12000; onTriggered: { proc.running = false; st.done("") } }
  Process {
    id: proc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { wd.stop(); st.done(text) } }
  }

  function done(text) {
    const kind = running
    const d = parse(text)
    running = ""
    // an answer that arrives after the mouse went away is dropped: it is not the device any more
    if (!present && (kind === "status" || kind === "read" || kind === "apply" || kind === "select")) { pump(); return }
    if (kind === "select" || kind === "restore") sentApply = ({ dpi: -1, rate: -1 })   // the mouse changed under us: next live write always goes
    if (kind === "button" || kind === "restore") { writing = false; writeShown = false }
    if (kind === "status" || kind === "apply" || kind === "select") {
      const fresh = !(kind === "status" && statusSeq !== seq)
      if (kind === "select") {
        if (d && d.ok === true) {
          // no slot re-read when the slots are known: the write already came back read; it only delayed the screen
          onboard = true; wantStatus = true; if (!slots.length) wantRead = true; failures = 0; selectFrom = -1
          ap.ok("profile")
          if (dpiSave === "saving" && !verify) { dpiSave = "saved"; dpiSavedTimer.restart() }   // with a read-back pending, only that may say Saved
        }
        else { failures++; liveSlot = -1; if (selectFrom >= 0) { cur = selectFrom; selectFrom = -1 } writeFailed(d && d.error ? String(d.error) : "select failed", ["profile"]) }
      } else if (kind === "apply" && !(d && d.ok === true)) { failures++; sentApply = ({ dpi: -1, rate: -1 }); writeFailed(d && d.error ? String(d.error) : "apply failed") }
      else takeStatus(d, fresh)
    } else if (kind === "persist") {
      if (d && d.ok === true) {
        if (d.parsed && persistFor) { const s = slots.slice(); s[persistFor.req.slot] = d.parsed; slots = s }
        // "Saved" only after the mouse itself says so: a status read-back must show the clicked value (takeStatus → verifyStatus)
        if (persistFor) expectOnMouse(persistKeys(persistFor), persistFor.want)
        wantStatus = true
        // never back to an older slot when the user picked another profile meanwhile
        if (persistFor && persistFor.reselect && persistFor.req.slot === shownSlot) { wantSelect = { prof: persistFor.req.slot, stage: d.parsed ? d.parsed.stage : persistFor.req.stage } }
      } else writeFailed(d && d.error ? String(d.error) : "write failed", persistFor ? persistKeys(persistFor) : null)
    } else if (kind === "button") {
      if (d && d.ok === true && d.parsed && buttonFor) { const s = slots.slice(); s[buttonFor.slot] = d.parsed; slots = s; savedFlash(); ap.ok("button:" + buttonFor.button.index) }
      else writeFailed(d && d.error ? String(d.error) : "write failed", buttonFor ? ["button:" + buttonFor.button.index] : null)
    } else if (kind === "restore") {
      if (d && d.ok === true) { wantRead = true; wantStatus = true; savedFlash(); ap.ok("restore") }
      else { lastError = d && d.error ? String(d.error) : "restore failed"; ap.fail("restore", Th.t("Not saved")) }
    } else if (kind === "read") {
      if (d && d.ok === true && Array.isArray(d.slots)) {
        slots = d.slots
        slotCount = d.info && d.info.count ? d.info.count : 5
        // the stage marker comes from the mouse: the DPI it runs. The slot's default-stage byte is only a fallback before any status read.
        if (shownSlot >= 0 && slots[shownSlot] && !dragging) { if (gotStatus && dpi > 0 && slots[shownSlot].dpi.indexOf(dpi) >= 0) syncStage(); else if (!gotStatus) stage = slots[shownSlot].stage }
        gotRead = true
        evaluateAuto()
      } else if (present) readRetry.start()
    } else if (kind === "perm") {
      if (d && d.ok === true) perm = String(d.perm)
    }
    pump()
  }

  function savedFlash() { saved = true; savedTimer.restart() }
  Timer { id: savedTimer; interval: 1400; onTriggered: st.saved = false }

  // ------------------------------------------------------------ read status
  function takeStatus(s, fresh) {
    if (!s || s.ok !== true) {
      failures++
      if (failures === 3) { wantPerm = true }
      if (failures < 3) retryTimer.restart()
      return false
    }
    failures = 0
    gotStatus = true
    perm = "ok"
    hasData = true
    deviceName = String(s.name || "").slice(0, 40)
    spec = (s.spec && typeof s.spec === "object") ? s.spec : ({})
    if (s.wpid) wpid = String(s.wpid)
    if (typeof s.battery === "number" && s.battery >= 0) battery = Math.min(100, s.battery)
    const sx = String(s.status || "").toLowerCase()
    charging = sx.indexOf("charg") >= 0 && sx.indexOf("discharg") < 0
    if (typeof s.min === "number") dpiMin = Math.max(1, s.min)
    if (typeof s.max === "number") dpiMax = s.max
    onboard = !!s.onboard
    rates = Array.isArray(s.rates) ? s.rates : []
    const waiting = verify && fresh && !verifyStatus(s)
    if (fresh && !dragging && !wantApply && !waiting) {
      if (typeof s.dpi === "number" && typeof s.rate === "number") sentApply = ({ dpi: s.dpi, rate: s.rate })   // what the mouse holds
      if (typeof s.dpi === "number" && s.dpi > 0) dpi = s.dpi
      if (typeof s.rate === "number" && s.rate > 0) rate = s.rate
      syncStage()
    }
    changed()
    return true
  }
  Timer { id: retryTimer; interval: 1200; onTriggered: st.refresh() }

  function syncStage() {
    if (shownSlot < 0 || !slots[shownSlot]) return
    const d = slots[shownSlot].dpi
    const i = d[stage] === dpi ? stage : d.indexOf(dpi)
    if (i >= 0) stage = i
  }

  function refresh() { if (!present) return; wantStatus = true; pump() }
  function refreshAll() { if (!present) return; wantStatus = true; wantRead = true; pump() }
  function checkPerm() { wantPerm = true; pump() }

  // -------------------------------------------------------------- user ops
  function previewDpi(v) {
    if (!live) return
    seq++
    dpi = clampDpi(v)
    onboard = false
    wantApply = { dpi: dpi, rate: rate }
    pump()
  }

  // release of a drag / key edit: persist the stage value to the slot
  function commitDpi(onlyStage) {
    if (!live) return
    if (shownSlot < 0) return
    dragging = false
    wantApply = { dpi: dpi, rate: rate }; applyNow = true; applyGate.stop(); pump()   // final live value, never held back
    dpiSave = "saving"; dpiSavedTimer.stop()
    const v = dpi, n = stage
    ap.begin("stage", function() { st.stage = n; st.dragTo(v); st.commitDpi() })
    // a stage click moves the default-stage byte only; a dpi edit writes that stage's value (and never another byte)
    // the slot in memory holds the new default at once: a profile switch right after the click must come back to it, not to the old byte
    const sl = slots.slice()
    if (sl[shownSlot]) { const o = Object.assign({}, sl[shownSlot]); o.stage = n; sl[shownSlot] = o; slots = sl }
    if (onlyStage) queuePersist({ slot: shownSlot, stage: n }, { dpi: v })
    else queuePersist({ slot: shownSlot, stageIndex: n, dpi: v, stage: n }, { dpi: v })
  }
  // short: only joins a burst of +/- or wheel steps into one slot write
  Timer { id: persistTimer; interval: 150; onTriggered: st.pump() }

  function setStage(i) {
    if (!live || shownSlot < 0) return
    const n = Math.max(0, Math.min(4, i))
    stage = n
    previewDpi(stages[n])
    commitDpi(true)
    toast(cur, "stage " + (n + 1))
  }
  function nudge(delta) {
    if (!live || shownSlot < 0) return
    const v = clampDpi((stages[stage] || dpi) + delta)
    const s = slots.slice()
    if (s[shownSlot]) { const o = Object.assign({}, s[shownSlot]); o.dpi = o.dpi.slice(); o.dpi[stage] = v; s[shownSlot] = o; slots = s }
    previewDpi(v)
    commitDpi()
  }
  function dragTo(v) {
    if (!live) return
    dragging = true
    const s = slots.slice()
    if (shownSlot >= 0 && s[shownSlot]) { const o = Object.assign({}, s[shownSlot]); o.dpi = o.dpi.slice(); o.dpi[stage] = clampDpi(v); s[shownSlot] = o; slots = s }
    previewDpi(v)
  }

  function setRate(r) {
    if (!live) return
    seq++
    rate = r
    onboard = false
    wantApply = { dpi: dpi, rate: r }
    if (shownSlot >= 0) { dpiSave = "saving"; dpiSavedTimer.stop(); ap.begin("rate", function() { st.setRate(r) }); queuePersist({ slot: shownSlot, rate: r }, { rate: r }) }
    pump()
  }

  // the mouse is the source of truth: profile cards mirror the onboard slots as they are
  function mirrorSlots() {
    let p = profiles.slice(), ch = false
    for (let i = 0; i < p.length && i < slots.length; i++) {
      const sl = slots[i]
      if (!sl || !sl.dpi) continue
      const d = sl.dpi[sl.stage], r = sl.rate
      if (d > 0 && r > 0 && (p[i].dpi !== d || p[i].rate !== r)) { p[i] = Object.assign({}, p[i], { dpi: d, rate: r }); ch = true }
    }
    if (ch) { profiles = p; persistSettings() }
  }
  onSlotsChanged: mirrorSlots()

  function selectProfile(i, quiet) {
    if (!live) return
    const p = profiles[i]
    if (!p) return
    seq++
    if (selectFrom < 0) selectFrom = cur
    ap.begin("profile", function() { st.selectProfile(i, true) })
    liveSlot = -1
    cur = i
    dpiSave = "saving"; dpiSavedTimer.stop()
    const sl = slots[i]
    const d = sl ? sl.dpi[sl.stage] : p.dpi
    dpi = (sl && !dragging) ? d : p.dpi
    rate = sl ? sl.rate : p.rate
    if (sl) stage = sl.stage
    wantApply = null
    // the slot's default stage is also the DPI index the mouse runs: without it the mouse keeps the index of the profile left behind
    wantSelect = { prof: i, dpi: dpi, rate: rate, stage: sl ? sl.stage : undefined }
    persistSettings()
    changed()
    if (!quiet) toast(i, "")
    pump()
  }

  function setMode(on) {
    if (!live) return
    seq++
    // select only: dpi/rate may hold a live per-app override, which must never reach the onboard slot
    if (on) wantSelect = { prof: Math.max(0, cur) }
    else { onboard = false; wantApply = { dpi: dpi, rate: rate } }
    pump()
  }

  function writeButton(slot, index, button) {
    if (!live) return
    ap.begin("button:" + index, function() { st.writeButton(slot, index, button) })
    if (slots[slot] && slots[slot].buttons && slots[slot].buttons[index]) {
      // shown at once; the read-back replaces it
      const s = slots.slice(), o = Object.assign({}, s[slot]); o.buttons = o.buttons.slice(); o.buttons[index] = Object.assign({}, o.buttons[index], button); s[slot] = o; slots = s
    }
    wantButtons = wantButtons.concat([{ slot: slot, button: Object.assign({ index: index }, button) }])
    pump()
  }
  function copyButtonsFrom(src, dst) {
    const sl = slots[src]
    if (!sl) return
    for (let i = 0; i < 5; i++) {
      const b = sl.buttons[i]
      if (b.kind === "mouse") writeButton(dst, i, { kind: "mouse", name: b.name })
      else if (b.kind === "key") writeButton(dst, i, { kind: "key", mod: b.mod, key: b.key })
      else if (b.kind === "media") writeButton(dst, i, { kind: "media", code: b.code })
    }
  }
  function restoreOriginal() { if (!live) return; ap.begin("restore", function() { st.restoreOriginal() }); wantRestore = true; pump() }

  // ---------------------------------------------------- permission (polkit)
  Process {
    id: enableProc
    // the per-device runner installs the PRO X fragment (polkit asks; pkexec is the runner's, never silent)
    command: ["python3", "-I", Th.helper("rigset-setup"), "apply", "prox", "udev-prox"]
    onExited: function(code) { st.checkPerm(); st.refresh() }
  }
  function enablePermission() { if (!enableProc.running) enableProc.running = true }

  // ------------------------------------------------------------- settings
  function takeSettings(s) {
    if (!s || !Array.isArray(s.profiles)) return
    profiles = s.profiles
    auto = !!s.auto
    if (typeof s.autoProfile === "string") autoProfile = s.autoProfile
    if (Array.isArray(s.apps)) apps = normApps(s.apps)
    if (s.after) after = s.after
    if (typeof s.cur === "number") { cur = s.cur }
    if (typeof s.lastDev === "string") lastDev = s.lastDev
    if (typeof s.lastTab === "number") lastTab = s.lastTab
    if (s.autoPrev && s.autoPrev.dpi > 0 && !autoLive && s.autoPrev.prof !== undefined) {
      autoPrev = { dpi: s.autoPrev.dpi, rate: s.autoPrev.rate || 1, onboard: !!s.autoPrev.onboard, prof: s.autoPrev.prof }
      autoLive = true
    }
    settingsLoaded = true
    mirrorSlots()
    changed()
    evaluateAuto()
  }

  property string lastDev: "all"
  property int lastTab: 0
  function setLast(dev, tab) { if (dev === lastDev && tab === lastTab) return; lastDev = dev; lastTab = tab; persistSettings() }
  function persistSettings() { saveTimer.restart() }
  Timer { id: saveTimer; interval: 400; onTriggered: st.doSave() }
  property bool saveDirty: false
  function doSave() {
    if (!settingsLoaded) return   // never write the empty state over the saved file
    if (saveProc.running) { saveDirty = true; return }
    saveDirty = false
    saveProc.command = [helper, "save", JSON.stringify({
      profiles: profiles, auto: auto, apps: apps, after: after, cur: cur,
      lastDev: lastDev, lastTab: lastTab,
      autoProfile: autoProfile, autoMatch: apps.length ? apps[0].match : "",
      autoPrev: autoLive ? autoPrev : null
    })]
    saveProc.running = true
  }
  Process { id: saveProc; onRunningChanged: if (!running && st.saveDirty) st.doSave() }
  Process { id: loadProc; command: [st.helper, "load"]; stdout: StdioCollector { waitForEnd: true; onStreamFinished: st.takeSettings(st.parse(text)) } }

  // ------------------------------------------------------------ auto-switch
  function matchApp(data) {
    const t = String(data).toLowerCase()
    for (let i = 0; i < apps.length; i++) {
      const a = apps[i]
      if (a.enabled && a.match && t.indexOf(String(a.match).toLowerCase()) >= 0) return i
    }
    return -1
  }

  function noteWindow(data) {
    focusText = String(data)
    focusKnown = true
    const idx = matchApp(data)
    if (idx >= 0 && auto) fsProbe.running = true
    evaluateAuto()
  }

  Process {
    id: fsProbe
    command: ["hyprctl", "-j", "activewindow"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: { const w = st.parse(text); st.focusFs = !!(w && Number(w.fullscreen) > 0); if (st.autoLive) st.liveFs = st.liveFs || st.focusFs }
    }
  }

  function evaluateAuto() {
    if (!live || !focusKnown || !hasData || profiles.length === 0) return
    const idx = auto ? matchApp(focusText) : -1
    if (idx >= 0) {
      restoreTimer.stop()
      if (!autoLive) {
        autoPrev = { dpi: dpi, rate: rate, onboard: onboard || wantSelect !== null || running === "select" || wantPersist !== null, prof: cur }
        autoLive = true
        liveApp = idx
        liveFs = focusFs
        goLive(idx)
        ensureIcon(idx)
        gameNote(true)
        persistSettings()
      } else if (idx !== liveApp) {
        liveApp = idx
        goLive(idx)
        ensureIcon(idx)
        gameNote(true)
      }
    } else if (autoLive && !restoreTimer.running) {
      restoreTimer.interval = Math.max(1, (after.wait || 0) * 1000)
      restoreTimer.start()
    }
  }

  Timer {
    id: restoreTimer
    onTriggered: {
      if (!st.autoLive) return
      st.autoLive = false
      st.liveApp = -1
      st.liveSlot = -1   // the base profile comes back below (select), or the host-mode values
      const mode = st.after.mode
      const stay = mode === "stay" || (st.after.fsOnly && !st.liveFs)
      if (stay) {
        // keep the profile, drop the host-mode override so it is not the next baseline
        if (st.cur >= 0) st.selectProfile(st.cur, true)
      } else {
        st.gameNote(false)
        if (mode === "desktop") st.selectProfile(0, true)
        else if (!st.autoPrev.onboard && st.autoPrev.dpi > 0) {
          // previous state was host mode: put back exactly its dpi/rate, no profile select, nothing stored in the mouse
          if (st.autoPrev.prof >= 0) st.cur = st.autoPrev.prof
          st.seq++
          st.dpi = st.autoPrev.dpi
          st.rate = st.autoPrev.rate
          st.onboard = false
          st.wantApply = { dpi: st.dpi, rate: st.rate }
          st.pump()
        }
        else if (st.autoPrev.prof >= 0) st.selectProfile(st.autoPrev.prof, true)
        else if (st.autoPrev.dpi > 0 && st.autoPrev.onboard) st.setMode(true)
      }
      st.persistSettings()
    }
  }

  function setAuto(on) { auto = on; evaluateAuto(); persistSettings() }
  function setAfter(key, value) { const a = Object.assign({}, after); a[key] = value; after = a; persistSettings() }
  function setApp(i, key, value) {
    const a = apps.slice(); a[i] = Object.assign({}, a[i]); a[i][key] = value; apps = a; persistSettings(); evaluateAuto()
  }
  // a rule brings its whole profile: old saved DPI/rate overrides are dropped (they forced host mode and lost the binds)
  // An app profile inherits nothing: an old rule that named a profile is copied once into its own full values (profile key dropped).
  function normApps(list) { return list.map(function(a) { const n = Object.assign({}, a, { dpi: 0, rate: 0, slot: gameSlot }); if (n.profile !== undefined) { n.cfg = legacyCopy(a); delete n.profile } else n.cfg = fullCfg(a.cfg); return n }) }
  readonly property var factoryButtons: ({ "0": { kind: "mouse", name: "left" }, "1": { kind: "mouse", name: "right" }, "2": { kind: "mouse", name: "middle" }, "3": { kind: "mouse", name: "back" }, "4": { kind: "mouse", name: "forward" } })
  function fullCfg(c) {
    c = c || ({})
    const b = {}
    for (let k = 0; k < 5; k++) b[String(k)] = c.buttons && c.buttons[String(k)] ? c.buttons[String(k)] : factoryButtons[String(k)]
    return { dpi: c.dpi && c.dpi.length === 5 ? c.dpi.slice() : [800, 800, 800, 800, 800], stage: c.stage >= 0 ? c.stage : 0, rate: c.rate > 0 ? c.rate : 1, buttons: b }
  }
  // the old rule's profile numbers, written once as the app's own (the one place a named profile is read)
  function legacyCopy(a) {
    const c = a.cfg || ({}), sl = slots[a.profile], pr = profiles[a.profile], d = pr ? pr.dpi : 800
    const own = { dpi: c.dpi && c.dpi.length === 5 ? c.dpi : (sl ? sl.dpi.slice() : [d, d, d, d, d]), stage: c.stage >= 0 ? c.stage : (sl ? sl.stage : 0),
                  rate: c.rate > 0 ? c.rate : (sl ? sl.rate : (pr ? pr.rate : 1)), buttons: {} }
    for (let k = 0; k < 5; k++) {
      const o = c.buttons && c.buttons[String(k)], x = sl && sl.buttons ? sl.buttons[k] : null
      own.buttons[String(k)] = o || (x && (x.kind === "mouse" || x.kind === "key" || x.kind === "media") ? x : factoryButtons[String(k)])
    }
    return fullCfg(own)
  }
  // a rule goes live from its own onboard slot (the fifth), rewritten only when it differs from what the rule says.
  // Never host-mode values on top (they would drop the binds).
  function goLive(idx) {
    if (live && slots.length > gameSlot) selectGameSlot(idx)
  }

  // ---- a game's own profile: DPI stages, default stage, report rate and five buttons, stored in the mouse's fifth slot
  readonly property int gameSlot: 4
  property var ruleNote: ({ idx: -1, text: "" })      // why the last edit was refused
  function ruleCfg(i) { const a = apps[i]; return a && a.cfg ? a.cfg : fullCfg(null) }
  function sameAct(x, y) {
    if (!x || !y || x.kind !== y.kind) return false
    return x.kind === "mouse" ? x.name === y.name : (x.kind === "media" ? x.code === y.code : (x.mod === y.mod && x.key === y.key))
  }
  // the one source for a rule: what the row shows collapsed, what the editor shows, what goes into the slot
  function ruleView(i) {
    const a = apps[i]
    if (!a) return null
    const c = ruleCfg(i), dpis = c.dpi.slice(), btn = []
    for (let k = 0; k < 5; k++) btn.push(c.buttons[String(k)])
    return { dpis: dpis, stage: c.stage, dpi: dpis[c.stage], rate: c.rate, hz: Math.round(1000 / c.rate), buttons: btn }
  }
  // the slot as it should be. null when the mouse already holds exactly that
  function ruleReq(i) {
    const v = ruleView(i), sl = slots[gameSlot]
    const req = { slot: gameSlot, stage: v.stage, dpis: v.dpis, rate: v.rate, buttons: [] }
    for (let k = 0; k < 5; k++) req.buttons.push(Object.assign({ index: k }, v.buttons[k]))
    if (sl && sl.crc !== false && sl.rate === v.rate && sl.stage === v.stage && sl.dpi.join() === v.dpis.join()) {
      let same = true
      for (let k = 0; k < 5 && same; k++) if (!sameAct(v.buttons[k], sl.buttons[k])) same = false
      if (same) return null
    }
    return req
  }
  // edit one thing in the game's profile. patch: { dpi: [5], stage: n, rate: n, button: { index, act } }
  // true = kept. false = refused, ruleNote says why in plain words.
  function ruleEdit(i, patch) {
    const a = apps[i]
    if (!a) return false
    if (live && slots.length <= gameSlot) { ruleNote = { idx: i, text: Th.t("The mouse has no free slot: it shows only %1 profile slots.").arg(slots.length) }; return false }
    const c = fullCfg(ruleCfg(i))
    if (patch.dpi !== undefined) c.dpi = patch.dpi.map(clampDpi)
    if (patch.stage !== undefined && patch.stage >= 0 && patch.stage < 5) c.stage = patch.stage
    if (patch.rate !== undefined && patch.rate > 0) c.rate = patch.rate
    if (patch.button && patch.button.act) c.buttons[String(patch.button.index)] = patch.button.act
    ruleNote = { idx: -1, text: "" }
    const list = apps.slice()
    list[i] = Object.assign({}, a, { cfg: c, slot: gameSlot })
    apps = list; persistSettings()
    // the mouse holds it from now on (one slot write); a focused game switches to it at once
    if (live && slots.length > gameSlot && !(autoLive && liveApp === i)) {
      const req = ruleReq(i)
      if (req) queuePersist(req, undefined, { reselect: false, keys: [] })
      pump()
    }
    if (autoLive && liveApp === i && !restoreTimer.running) goLive(i)
    return true
  }
  function selectGameSlot(idx) {
    const a = apps[idx], v = ruleView(idx)
    seq++
    ap.begin("profile", function() { st.selectGameSlot(idx) })
    liveSlot = gameSlot
    cur = -1   // a game profile is no named profile: no profile chip is active
    dpiSave = "saving"; dpiSavedTimer.stop()
    dpi = v.dpi; rate = v.rate; stage = v.stage
    wantApply = null
    const req = ruleReq(idx)
    if (req) queuePersist(req, { dpi: v.dpi, rate: v.rate }, { keys: ["profile"] })
    else wantSelect = { prof: gameSlot, stage: v.stage }
    persistSettings(); changed(); pump()
  }
  function addApp(cls, name, pid, title) {
    // every Proton game shares the class steam_proton: match those by window title, or one rule would catch them all
    const m = (/^steam_(proton|app)/i.test(String(cls)) && name ? String(name) : String(cls)).toLowerCase().trim()
    if (!m) return
    for (let i = 0; i < apps.length; i++) if (String(apps[i].match).toLowerCase() === m) return
    const byTitle = /^steam_(proton|app)/i.test(String(cls)) && !!name
    const known = winIcons[cls] || ""
    apps = apps.concat([{ name: name, match: m, cls: m, by: byTitle ? "title" : "class", icon: known, enabled: true, dpi: 0, rate: 0, slot: gameSlot, cfg: fullCfg(null) }])
    persistSettings(); evaluateAuto()
    if (!known) fetchIcon({ kind: "rule", key: m, cls: String(cls), pid: Number(pid) || 0, title: String(title || name || "") })
  }

  // ---- app icons: rigset-ctl icon <class> <pid> <title> (no HID), one helper run at a time
  property var winIcons: ({})
  property var iconQ: []
  property var iconJob: null
  property var iconTried: ({})
  function fetchIcon(job) { iconQ = iconQ.concat([job]); nextIcon() }
  function nextIcon() {
    if (iconProc.running || iconQ.length === 0) return
    iconJob = iconQ[0]; iconQ = iconQ.slice(1)
    iconProc.command = [helper, "icon", iconJob.cls, String(iconJob.pid), iconJob.title]
    iconProc.running = true
  }
  function iconDone(text) {
    const r = parse(text), j = iconJob
    iconJob = null
    if (r && r.ok && r.path && j) {
      if (j.kind === "win") { const w = Object.assign({}, winIcons); w[j.key] = r.path; winIcons = w }
      else {
        for (let i = 0; i < apps.length; i++) if (String(apps[i].match) === j.key) {
          const a = apps.slice(); a[i] = Object.assign({}, a[i], { icon: r.path }); apps = a; persistSettings(); break
        }
      }
    }
    nextIcon()
  }
  Process {
    id: iconProc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: st.iconDone(text) }
  }
  // ---- accent of an app profile: the dominant colour of its icon, computed once per icon and kept (no colour per game is written anywhere)
  property var accents: ({})
  property var accQueue: []
  property string accNow: ""
  function accentOf(i) {
    const a = i >= 0 ? apps[i] : null
    if (!a || !a.icon) return null
    const c = accents[a.icon]
    if (c) return c === "none" ? null : c
    if (accQueue.indexOf(a.icon) < 0 && accNow !== a.icon) Qt.callLater(function() { st.accQueue = st.accQueue.concat([a.icon]); st.accNext() })
    return null
  }
  function accNext() {
    if (accNow !== "" || accQueue.length === 0) return
    accNow = accQueue[0]; accQueue = accQueue.slice(1)
    accCv.loadImage("file://" + accNow); accCv.requestPaint()
  }
  function accDone(color) {
    const m = Object.assign({}, accents); m[accNow] = color || "none"; accents = m
    accNow = ""; accNext()
  }
  Canvas {
    id: accCv
    x: -64; width: 32; height: 32; renderStrategy: Canvas.Immediate
    onImageLoaded: requestPaint()
    onPaint: {
      if (st.accNow === "") return
      const src = "file://" + st.accNow
      if (!isImageLoaded(src)) return
      const ctx = getContext("2d")
      ctx.clearRect(0, 0, 32, 32); ctx.drawImage(src, 0, 0, 32, 32)
      const d = ctx.getImageData(0, 0, 32, 32).data
      // hue bins weighted by saturation x value x alpha: the loudest hue wins, greys and near-black/white count for nothing
      const w = new Array(12).fill(0), sr = new Array(12).fill(0), sg = new Array(12).fill(0), sb = new Array(12).fill(0)
      for (let k = 0; k < d.length; k += 4) {
        const al = d[k + 3] / 255; if (al < 0.4) continue
        const r = d[k] / 255, g = d[k + 1] / 255, b = d[k + 2] / 255
        const mx = Math.max(r, g, b), mn = Math.min(r, g, b), c = mx - mn
        if (mx < 0.25 || c < 0.15) continue
        let h = c === 0 ? 0 : (mx === r ? ((g - b) / c + 6) % 6 : (mx === g ? (b - r) / c + 2 : (r - g) / c + 4))
        const bin = Math.min(11, Math.floor(h * 2)), wt = (c / mx) * mx * al
        w[bin] += wt; sr[bin] += r * wt; sg[bin] += g * wt; sb[bin] += b * wt
      }
      let best = 0
      for (let j = 1; j < 12; j++) if (w[j] > w[best]) best = j
      if (w[best] <= 0) { st.accDone(""); return }
      const col = Qt.rgba(sr[best] / w[best], sg[best] / w[best], sb[best] / w[best], 1)
      st.accDone(Qt.hsva(col.hsvHue, Math.max(0.55, col.hsvSaturation), Math.max(0.8, col.hsvValue), 1).toString())
    }
  }
  // a rule went live without an icon: find its window (class and pid) once, then ask the helper
  function ensureIcon(idx) {
    const a = apps[idx]
    if (!a || a.icon || iconTried[a.match]) return
    const t = Object.assign({}, iconTried); t[a.match] = true; iconTried = t
    iconLook.want = String(a.match).toLowerCase()
    iconLook.running = true
  }
  Process {
    id: iconLook
    property string want: ""
    command: ["hyprctl", "-j", "clients"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        const list = st.parse(text)
        if (!Array.isArray(list)) return
        for (let i = 0; i < list.length; i++) {
          const c = list[i]
          if ((String(c["class"]) + "," + String(c.title)).toLowerCase().indexOf(iconLook.want) >= 0) {
            st.fetchIcon({ kind: "rule", key: iconLook.want, cls: String(c["class"]).slice(0, 80), pid: Number(c.pid) || 0, title: String(c.title || "").slice(0, 80) })
            return
          }
        }
      }
    }
  }
  function removeApp(i) {
    const a = apps.slice(); a.splice(i, 1); apps = a
    if (autoLive) { if (i < liveApp) liveApp--; else if (i === liveApp) { liveApp = -1; evaluateAuto() } }
    persistSettings()
  }

  readonly property var notTriggers: ["foot", "kitty", "alacritty", "ghostty", "wezterm", "org.wezfurlong.wezterm", "xterm", "konsole", "org.kde.konsole", "gnome-terminal", "org.gnome.terminal", "terminator", "tilix", "quickshell", "omarchy-shell", "omarchy", "omarchy-panel", "omarchy-menu"]

  // running windows, for the picker
  function loadWindows() { clientsProc.running = true }
  Process {
    id: clientsProc
    command: ["hyprctl", "-j", "clients"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        const list = st.parse(text)
        if (!Array.isArray(list)) return
        const seen = {}
        const out = []
        for (let i = 0; i < list.length && out.length < 12; i++) {
          const c = list[i]
          const cls = String(c["class"] || "").slice(0, 80)
          if (!cls || seen[cls] || !c.mapped) continue
          // terminals and the shell itself are not offered as triggers: focusing them would switch the mouse
          if (st.notTriggers.indexOf(cls.toLowerCase()) >= 0 || cls.toLowerCase().indexOf("omarchy") === 0) continue
          seen[cls] = true
          const t = String(c.title || "").slice(0, 40)
          out.push({ pid: Number(c.pid) || 0, cls: cls, name: st.prettyName(cls, t), sub: st.webApp(cls) ? st.webApp(cls).domain : cls, title: t, ws: c.workspace ? (Number(c.workspace.id) || 0) : 0 })
        }
        st.windows = out
        for (let k = 0; k < out.length; k++) if (!st.winIcons[out[k].cls]) st.fetchIcon({ kind: "win", key: out[k].cls, cls: out[k].cls, pid: out[k].pid, title: out[k].title })
      }
    }
  }

  Process {
    id: activeProc
    command: ["hyprctl", "-j", "activewindow"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { const w = st.parse(text); if (w) st.noteWindow(String(w["class"] || "") + "," + String(w.title || "")) } }
  }
  Connections {
    target: Hyprland
    function onRawEvent(event) { if (event && String(event.name) === "activewindow") st.noteWindow(String(event.data || "")) }
  }

  Timer {
    // asleep with the page open: poll about once a second so a wake brings the page back within ~1 s
    interval: st.failures >= 3 ? (st.popupOpen ? 1000 : 20000) : (st.popupOpen ? 15000 : 120000)
    running: true
    repeat: true
    onTriggered: st.refresh()
  }

  Component.onCompleted: { loadProc.running = true; activeProc.running = true; refreshAll() }
}
