import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import "../js/modetone.js" as MT

// Sony WH-1000XM4 page, same 1128 x 748 card as the Yeti: photo stage on the left with the
// listening-mode switcher (keys 1-3), tabs and a big battery numeral on the right.
// Tabs: Sound (mode, ambient level, voice focus, equalizer, DSEE), Controls (speak-to-chat, wearing
// detection, auto power off, touch panel, custom button, voice guidance), Connection (BtCodecRow: codec, LDAC quality, low delay), Device.
// xm4-ctl watch keeps the Sony channel open only while this page is visible; the headset channel is not polled (BtCodecRow reads the BlueZ card every 6 s).
// Only what read-back proved on the unit is drawn: ambient mode, level and voice are the baseline (seen
// answered by an XM4), every other row waits for "Verify" on the Device tab (xm4-ctl verify).
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  readonly property int modeIdx: MT.xm4Live(st, want.mode !== undefined ? want.mode : "", lastMode)
  readonly property color tone: Th.modeTone(modeIdx)   // one colour per listening mode
  readonly property var tabs: [ { ic: "note", n: "Sound" }, { ic: "gear", n: "Controls" }, { ic: "bt", n: "Connection" }, { ic: "chip", n: "Device" } ]
  readonly property int infoTab: 3
  readonly property int connTab: 2
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  readonly property bool blockKeys: false
  readonly property var modes: [ { k: "anc", n: "Noise cancelling", ic: "headphones" }, { k: "ambient", n: "Ambient", ic: "waves" }, { k: "off", n: "Off", ic: "hp-off" } ]
  // 1-3 pick the mode, [ ] move the ambient level, F toggles focus on voice
  function key(k) {
    if (k >= "1" && k <= "3") setMode(modes[parseInt(k) - 1].k)
    else if (k === "[") setLevel(level - 1)
    else if (k === "]") setLevel(level + 1)
    else if (k === "f" || k === "F") setVoice(!voice)
  }

  // ---- state: the last line xm4-ctl printed; "want" holds what was just asked until the headset confirms it
  readonly property string helper: Th.helper("xm4-ctl")
  property var st: null
  property var want: ({})
  property bool verifying: false
  property bool writing: false
  property int lastAck: -1
  property string lastMode: ""   // the mode last seen, so the pills keep their name while the channel is busy
  function has(k) { return !!st && !!st.verified && st.verified.indexOf(k) >= 0 }
  // a feature is either proved/answered (has), still being read for the first time (checking) or did not answer (absent)
  function checking(k) { return !!st && !!st.checking && st.checking.indexOf(k) >= 0 }
  function absent(k) { return !!st && !!st.absent && st.absent.indexOf(k) >= 0 }
  function note(k) { return checking(k) ? Th.t("Checking this headset…") : (absent(k) ? Th.t("This headset did not answer") : "") }
  readonly property bool busy: !!st && !!st.busy
  // st can be the cached last status (stale): it is painted at once, but nothing is written until the channel is live
  readonly property bool shown: !!st && st.ok === true && st.mode !== undefined
  readonly property bool linked: shown && !st.stale && !st.busy
  readonly property string holder: st && st.holder ? st.holder : ""
  readonly property string waitText: busy ? (holder === "xm4" ? Th.t("Testing your headphones…") : Th.t("Another app is using the headphone controls")) : Th.t("Connecting to the headphones…")
  readonly property string modeNow: want.mode !== undefined ? want.mode : (st && st.mode ? (st.mode === "wind" ? "anc" : st.mode) : "")
  readonly property int level: want.level !== undefined ? want.level : (st && st.ambient_level ? st.ambient_level : 10)
  readonly property bool voice: want.voice !== undefined ? want.voice : (!!st && !!st.voice)
  readonly property int battery: st && st.battery !== undefined ? st.battery : -1
  // the live codec comes from bt-ctl (BtCodecRow keeps it fresh on every tab); the headset channel's own reading is the fallback
  property var bt: null
  readonly property string codec: bt && bt.active_label ? bt.active_label : (st && st.codec ? st.codec : "")
  readonly property var eq: st && st.eq ? st.eq : null
  readonly property string modeInfo: modeNow === "ambient" ? Th.t("Lets outside sound in") + (voice ? " · " + Th.t("Focus on voice") : "")
      : (modeNow === "anc" ? Th.t("Blocks outside noise") : Th.t("Plain headphones"))
  readonly property string modeName: { const m = modes.find(x => x.k === modeNow); return m ? Th.t(m.n) : "–" }
  readonly property var presets: [ ["off", "Off"], ["bright", "Bright"], ["excited", "Excited"], ["mellow", "Mellow"], ["relaxed", "Relaxed"], ["vocal", "Vocal"],
                                   ["treble", "Treble boost"], ["bass", "Bass boost"], ["speech", "Speech"], ["custom1", "Custom 1"], ["custom2", "Custom 2"] ]
  readonly property var apoKeys: ["off", "taken-off"]
  readonly property var sensKeys: ["auto", "high", "low"]
  readonly property var tmoKeys: ["off", "short", "standard", "long"]
  readonly property var btnKeys: ["ambient", "google", "alexa"]

  readonly property var addr: e.address ? ["--addr", e.address] : []
  function onLine(line) {
    let r
    try { r = JSON.parse(line) } catch (x) { return }
    if (r.ack) { pg.lastAck = r.ms; pg.acked(r.ack); return }
    if (r.ok === false) {
      // a dropped channel is the headphones going away: the device list removes the page, nothing to show for it
      // a value the headset refused: the state line that follows puts the screen back
      if (r.rejected) { pg.want = ({}); pg.release(); pg.rejectApply(r.error ? r.error.charAt(0).toUpperCase() + r.error.slice(1) : "") }
      else if (pg.writing && r.error && !/channel closed/.test(r.error)) pg.failApply(Th.t("Headphones did not answer"))
      pg.writing = false
      return
    }
    pg.st = r
    pg.want = ({})
    pg.release()
    pg.sent = true
    if (pg.queue.length) pg.flush()
    pg.writing = false
    if (r.mode) pg.lastMode = r.mode === "wind" ? "anc" : r.mode
  }
  Timer { id: wantT; interval: 3500; onTriggered: pg.want = ({}) }
  // ---- applying state: the control shows it at the click; the ack from the headset (the helper answers at the ACK) says saved,
  // a rejected value says failed + Retry. The sound settings themselves are already shown as asked (want / localApply).
  ApplyState { id: ap }
  property alias applyStore: ap
  property var asked: ({})   // control id -> the value asked last (the preset pill that was clicked)
  function ackName(k) { return k.indexOf("band") === 0 ? "eq-band" : k }
  function acked(name) { for (const k in ap.map) if (ap.map[k] === "applying" && ackName(k) === name && !held[k]) ap.ok(k) }
  function failApply(why) { for (const k in ap.map) if (ap.map[k] === "applying") ap.fail(k, why) }
  function rejectApply(why) {
    const n = Date.now()
    for (const k in ap.map) if (ap.map[k] === "applying" || (ap.map[k] === "saved" && ap.t[k] && n - ap.t[k].saved < 2500)) ap.fail(k, why || Th.t("Not saved"))
  }
  // one write goes down the open channel; the answer is the fresh state
  // a change shows on screen at once; the watcher owns the one connection, queues the write until it is live,
  // and says so if the headset did not take it (then the next state line rolls the screen back)
  property var queue: []
  function send(line, w) {
    if (!shown) return false
    if (w) { pg.want = Object.assign({}, pg.want, w); wantT.restart() }
    if (watch.running && sent) { watch.write(line + "\n") }
    else { queue = queue.filter(l => l.id !== line.split(" ").slice(1, line.startsWith("set eq-band") ? 3 : 2).join(" ")).concat([{ id: line.split(" ").slice(1, line.startsWith("set eq-band") ? 3 : 2).join(" "), line: line }]); start() }
    return true
  }
  property bool sent: false   // the watcher process is up and reading its input
  function flush() { const q2 = queue; queue = []; q2.forEach(l => watch.write(l.line + "\n")) }
  // sliders: at most one write per 120 ms while dragging, latest wins; the release sends the final value at once
  property var slidePend: ({})
  function slide(id, line, w) {
    if (w) { pg.want = Object.assign({}, pg.want, w); wantT.restart() }
    if (slideT.running) { slidePend[id] = line } else { send(line); slideT.start() }
  }
  Timer { id: slideT; interval: 120; onTriggered: {
    const ks = Object.keys(pg.slidePend)
    if (ks.length) { ks.forEach(k => pg.send(pg.slidePend[k])); pg.slidePend = ({}); slideT.start() }
  } }
  function slideEnd(id, line, w) { delete slidePend[id]; if (send(line, w)) ap.begin(id, function() { pg.slideEnd(id, line, w) }) }
  function bandLocal(i, v) {
    if (st && st.eq) { const e = Object.assign({}, st.eq); if (i === 0) e.bass = v; else { e.bands = e.bands.slice(); e.bands[i - 1] = v } st = Object.assign({}, st, { eq: e }) }
  }
  function localApply(k, v) {
    if (!st) return
    const o = Object.assign({}, st), on = v === "on"
    if (k === "dsee" || k === "stc" || k === "wear" || k === "touch" || k === "vguide") o[k] = on
    else if (k === "apo") o.apo = v
    else if (k === "stc-sens") o.stc_sens = v
    else if (k === "stc-timeout") o.stc_timeout = v
    else if (k === "stc-focus") o.stc_focus = on
    else if (k === "eq-preset") o.eq = Object.assign({}, o.eq, { preset: v })
    st = o
  }
  // one write per control at a time: a pick made while the control's last write is still unconfirmed is held
  // (latest wins), shown on the chip at once, and sent right after the confirming state line
  property var flight: ({})
  property var held: ({})
  function put(id, line, w, k, v, replay) {
    if (!shown) return
    if (k) localApply(k, v)
    if (!replay) {
      asked = Object.assign({}, asked, { [id]: v !== undefined ? v : "" })
      ap.begin(id, function() { pg.put(id, line, w, k, v) })
    }
    if (flight[id]) {
      held[id] = { line: line, w: w, k: k, v: v }
      if (w) { pg.want = Object.assign({}, pg.want, w); wantT.restart() }
      return
    }
    if (send(line, w)) { flight[id] = true; flightT.restart() }
  }
  function release() {
    flightT.stop()
    flight = ({})
    const h = held
    held = ({})
    Object.keys(h).forEach(id => put(id, h[id].line, h[id].w, h[id].k, h[id].v, true))
  }
  Timer { id: flightT; interval: 6000; onTriggered: { pg.failApply(Th.t("No answer")); pg.release() } }
  function setMode(m) { if (m !== modeNow) put("mode", "set mode " + m, { mode: m }, "", m) }
  function setLevel(v) { v = Math.max(1, Math.min(20, Math.round(v))); if (v !== level || modeNow !== "ambient") put("level", "set level " + v, { level: v, mode: "ambient" }, "", v) }
  function setVoice(on) { put("voice", "set voice " + (on ? "on" : "off"), { voice: on }, "", on ? "on" : "off") }
  function setKey(k, v) { put(k, "set " + k + " " + v, null, k, v) }
  function setBand(i, v) {
    if (st && st.eq) { const e = Object.assign({}, st.eq); if (i === 0) e.bass = v; else { e.bands = e.bands.slice(); e.bands[i - 1] = v } st = Object.assign({}, st, { eq: e }) }
    send("set eq-band " + i + " " + v)
  }

  Process {
    id: watch
    command: [pg.helper, "watch"].concat(pg.addr)
    stdinEnabled: true
    stdout: SplitParser { onRead: function(line) { pg.onLine(line) } }
    onExited: { pg.sent = false; if (pg.active && !pg.verifying) retryT.restart() }
  }
  // a busy or dropped channel is tried again: another program may let go, the headset may come back
  Timer { id: retryT; interval: 6000; onTriggered: pg.start() }
  function start() {
    if (active && !verifying && !watch.running) watch.running = true
    // paint the last known status at once; the live line replaces it
    if (active && !st && !lastProc.running) lastProc.running = true
  }
  Process {
    id: lastProc
    command: [pg.helper, "last"]
    stdout: SplitParser { onRead: function(line) { if (!pg.st || pg.st.stale) { try { const r = JSON.parse(line); if (r.ok) pg.st = r } catch (x) {} } } }
  }
  function stop() { retryT.stop(); wantT.stop(); sent = false; watch.running = false }
  onActiveChanged: if (active) start(); else stop()
  Component.onCompleted: start()
  Component.onDestruction: watch.running = false

  // ---- verify: the proof run (read, write, read back, restore, read back) on this headset, one click
  Process {
    id: verifyProc
    command: [pg.helper, "verify"].concat(pg.addr)
    stdout: SplitParser { onRead: function(line) {
      let r = null
      try { r = JSON.parse(line) } catch (x) { return }
      if (r.progress) { pg.verifyNow = r.progress; pg.verifyDone = pg.verifyDone + 1 }
      else if (r.results || r.ok === false) pg.verifyRes = r
    } }
    onExited: {
      pg.verifying = false
      const r = pg.verifyRes
      if (!r) pg.verifyRes = { ok: false, error: "no answer" }
      pg.start()
    }
  }
  // what the last check found, kept on the Device tab until the next run
  property var verifyRes: null
  property string verifyNow: ""
  property int verifyDone: 0
  readonly property string verifyText: {
    if (verifying) return verifyNow === "" ? Th.t("Starting the check…") : Th.t("Checking %1 (step %2)").arg(verifyNow).arg(verifyDone)
    const r = verifyRes
    if (!r) return ""
    if (!r.results) return Th.t("Verification failed") + (r.error ? ": " + r.error : "")
    return ""
  }
  // the same plain names the page shows for each proved setting (ids are the helper's)
  readonly property var featNames: ({
    mode: Th.t("Sound mode"), level: Th.t("Ambient level"), voice: Th.t("Focus on voice"), dsee: "DSEE Extreme",
    stc: Th.t("Speak-to-chat"), stc_cfg: Th.t("Speak-to-chat settings"), wear: Th.t("Pause when taken off"),
    touch: Th.t("Touch panel"), vguide: Th.t("Voice guidance"), apo: Th.t("Auto power off"), eq: Th.t("Equalizer"),
    eq_bands: Th.t("Equalizer bands"), pressure: Th.t("Air pressure"), optimizer: Th.t("Optimize noise canceling"),
    battery: Th.t("Battery"), codec: Th.t("Codec"), fw: Th.t("Firmware"), button: Th.t("Custom button")
  })
  function featName(k) { return featNames[k] !== undefined ? featNames[k] : k }
  readonly property var verifyBad: verifyRes && verifyRes.results ? Object.keys(verifyRes.results).filter(k => !verifyRes.results[k]).map(featName) : []
  readonly property var verifyOk: verifyRes && verifyRes.results ? Object.keys(verifyRes.results).filter(k => verifyRes.results[k]).map(featName) : []
  // ---- restore: a verify run that stopped midway left a backup; this puts those settings back
  readonly property bool hasBackup: !!st && !!st.verify_backup
  property bool restoring: false
  Process {
    id: restoreProc
    command: [pg.helper, "restore-backup"].concat(pg.addr)
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      let r = null
      try { r = JSON.parse(text.trim().split("\n").pop()) } catch (x) { r = null }
      if (r && r.ok) pg.st = r
      if (r && r.ok) ap.ok("restore"); else ap.fail("restore", (r && r.error) ? r.error : Th.t("Restore failed"))
    } }
    onExited: { pg.restoring = false; pg.start() }
  }
  function runRestore() {
    if (restoring || verifying || !linked) return
    restoring = true
    ap.begin("restore", function() { pg.runRestore() })
    stop()
    restoreProc.running = true
  }
  function runVerify() {
    if (verifying || !linked) return
    verifying = true
    verifyRes = null; verifyNow = ""; verifyDone = 0
    stop()
    verifyProc.running = true
  }

  component CRow: Item {
    id: crow
    property string label: ""
    default property alias content: slot.data
    property bool shown: true
    // feat/field: the feature that unlocks the row and the state key it shows. Not proved yet -> the row stays, with
    // "Checking this headset…" (first read running) or "This headset did not answer", and its control is hidden.
    property string feat: ""
    property string field: ""
    readonly property bool ready: feat === "" || (pg.has(feat) && !!pg.st && pg.st[field === "" ? feat : field] !== undefined)
    readonly property string hint: ready ? "" : pg.note(feat)
    visible: ready || hint !== ""
    // a row that is off stays visible but dimmed and disabled (46 px kept), so DSEE and the equalizer stay at the same y in every mode
    width: 600; height: 46; opacity: shown ? 1 : 0.38; enabled: shown   // no clip: the Retry pill sits above the control
    Behavior on opacity { NumberAnimation { duration: Style.duration(180) } }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
    PText { width: 190; anchors.verticalCenter: parent.verticalCenter; text: crow.label; color: Th.mu; px: 13; font.weight: Font.Normal }
    Item { id: slot; x: 210; width: 390; height: parent.height; visible: crow.ready }
    PText { visible: crow.hint !== ""; x: 210; anchors.verticalCenter: parent.verticalCenter; text: crow.hint; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
  }

  // vertical equalizer band: drag, release writes once
  component Band: Item {
    id: bd
    property string label: ""
    property int value: 0
    property color tone: Th.c
    property string applyState: ""
    property string applyMsg: ""
    signal retry()
    signal committed(int v)
    signal previewed(int v)
    property int drag: -999
    readonly property int shown: drag > -999 ? drag : value
    width: 64; height: 128
    function yOf(v) { return 8 + (10 - v) / 20 * 80 }
    Rectangle { x: 31; y: 8; width: 2; height: 80; radius: 1; color: Th.fa(0.12) }
    Rectangle { x: 31; y: Math.min(bd.yOf(0), bd.yOf(bd.shown)); width: 2; height: Math.abs(bd.yOf(bd.shown) - bd.yOf(0)); color: bd.tone }
    Rectangle { x: 24; y: bd.yOf(0); width: 16; height: 1; color: Th.fa(0.2) }
    Rectangle { x: 24; y: bd.yOf(bd.shown) - 8; width: 16; height: 16; radius: 8; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
      Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: "transparent"; border.width: 1; border.color: Qt.alpha(bd.tone, 0.4) }
      ApplyMark { state: bd.applyState; message: bd.applyMsg; tone: bd.tone; radius: 8; onRetry: bd.retry() } }
    PText { y: 94; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: (bd.shown > 0 ? "+" : "") + bd.shown; mono: true; px: 12; color: Th.fg2; font.weight: Font.Normal }
    PText { y: 110; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: bd.label; mono: true; px: 11; color: Th.mu; font.weight: Font.Normal }
    Hit { name: bd.label; description: String(bd.shown); role: Accessible.Slider
onStepped: function(d) { const v = Math.max(-10, Math.min(10, bd.value + d)); if (v !== bd.value) bd.committed(v) }

      x: 0; y: 0; width: parent.width; height: 96; cursorShape: Qt.PointingHandCursor
      function val(m) { return Math.max(-10, Math.min(10, Math.round(10 - (m.y - 8) / 80 * 20))) }
      onPressed: function(m) { bd.drag = val(m); bd.previewed(bd.drag) }
      onPositionChanged: function(m) { if (pressed) { bd.drag = val(m); bd.previewed(bd.drag) } }
      onReleased: { const v = bd.drag; bd.drag = -999; if (v > -999 && v !== bd.value) bd.committed(v) }
      onCanceled: bd.drag = -999
    }
  }

  DeviceFrame {
    id: fr
    modeName: (pg.modeNow !== "" ? pg.modeNow : pg.lastMode)
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab
    fxKind: "audio"
    fxSpeed: 0.4
    cap1: "WH-1000XM4"
    cap2: "BLUETOOTH" + (pg.codec !== "" ? " · " + pg.codec.toUpperCase() : "")
    switcher: pg.modes.map((m, i) => ({ ic: m.ic, n: Th.t(m.n), tc: Th.mode(i), num: i + 1, on: (pg.modeNow !== "" ? pg.modeNow : pg.lastMode) === m.k, enabled: pg.shown }))
    onSwitchPick: function(i) { pg.setMode(pg.modes[i].k) }
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: pg.battery >= 0 ? "battery" : "chip"
    batteryPct: pg.battery
    batteryCharging: !!pg.st && !!pg.st.charging
    statusIcon: "bt"
    statusText: pg.busy ? Th.t("Channel busy") : (pg.linked ? "Bluetooth" : Th.t("Connecting…"))
    statusTone: pg.busy ? Th.warn : Th.fg2
    hints: pg.modeNow === "ambient" ? [ { k: "1-3", t: "mode" }, { k: "[ ]", t: "level" }, { k: "F", t: "voice" }, { k: "Tab", t: "focus" } ]
                                    : [ { k: "1-3", t: "mode" }, { k: "Tab", t: "focus" } ]

    listMode: pg.tab !== 0
    eyebrow: pg.tab === 0 ? "WH-1000XM4" : (pg.tab === 1 ? Th.t("CONTROLS") : (pg.tab === pg.connTab ? Th.t("CONNECTION") : Th.t("DEVICE")))
    eyebrowMeta: pg.tab === pg.connTab ? Th.t("Codec and delay") : pg.tab === 0 ? (pg.shown ? Th.t("Listening mode") : pg.waitText) : (!pg.shown ? pg.waitText : (pg.tab === 1 ? Th.t("Buttons and automatic features") : Th.t("Read from the headphones")))
    numValue: -1
    numText: ""
    unit: ""
    // the Sound hero is the listening mode, one line at the Yeti verdict size; the cached mode shows at once, dimmed until live
    headExtra: [
      PText { visible: pg.tab === 0 && pg.shown; y: 10; width: 590; text: pg.modeName; color: Th.fg; px: 56; font.weight: Font.DemiBold; elide: Text.ElideRight },
      PText { visible: pg.tab === 0 && pg.shown; y: 84; width: 590; text: pg.modeInfo; color: Th.fg2; px: 14; font.weight: Font.Normal; elide: Text.ElideRight },
      Item { visible: pg.tab === 0 && pg.shown; x: 560; y: 30; width: 26; height: 26
        ApplyMark { state: ap.state("mode"); message: ap.msg("mode"); tone: pg.tone; radius: 13; onRetry: ap.retry("mode") } },
      PText { visible: pg.tab === 0 && !pg.shown; y: 40; width: 590; text: pg.waitText; color: Th.mu; px: 16; font.weight: Font.Normal; elide: Text.ElideRight }
    ]

    // ===== Sound =====
    Item {
      visible: pg.tab === 0; width: 600; height: soundCol.height + (pg.shown ? 0 : 60)
      PText { visible: !pg.shown; width: 560; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.mu; px: 13; font.weight: Font.Normal
        text: pg.busy && pg.holder !== "xm4" ? Th.t("Close the other app that controls these headphones and this page connects by itself.") : pg.waitText }
      Column {
        y: pg.shown ? 0 : 60
        id: soundCol
        width: 600
        CRow {
          // level and voice only act in Ambient: shown dimmed and disabled elsewhere, so nothing moves
          shown: pg.modeNow === "ambient"
          label: Th.t("Ambient level")
          MxSlider { accName: Th.t("Ambient level"); x: 0; y: 6; width: 220; height: 34; compact: true; from: 1; to: 20; step: 1; value: pg.level; tone: pg.tone; enabledState: pg.shown; applyState: ap.state("level"); applyMsg: ap.msg("level"); onRetry: ap.retry("level"); onPreviewed: function(v) { pg.slide("level", "set level " + Math.round(v), { level: Math.round(v), mode: "ambient" }) } onCommitted: function(v) { pg.slideEnd("level", "set level " + Math.round(v), { level: Math.round(v), mode: "ambient" }) } }
          PText { x: 232; anchors.verticalCenter: parent.verticalCenter; text: pg.level + " / 20"; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
        }
        CRow {
          shown: pg.modeNow === "ambient"
          label: Th.t("Focus on voice")
          Tog { accName: Th.t("Focus on voice"); y: 12; on: pg.voice; tone: pg.tone; applyState: ap.state("voice"); applyMsg: ap.msg("voice"); onRetry: ap.retry("voice"); onToggled: pg.setVoice(!pg.voice) }
        }
        CRow {
          feat: "dsee"; label: "DSEE Extreme"
          Tog { accName: "DSEE Extreme"; y: 12; on: !!pg.st && !!pg.st.dsee; tone: pg.tone; applyState: ap.state("dsee"); applyMsg: ap.msg("dsee"); onRetry: ap.retry("dsee"); onToggled: pg.setKey("dsee", pg.st.dsee ? "off" : "on") }
        }
        Item {
          readonly property bool ready: pg.has("eq") && !!pg.eq
          visible: ready || pg.note("eq") !== ""; width: 600; height: ready ? 30 + presetFlow.height + 14 : 36
          PText { y: 8; text: Th.t("Equalizer"); color: Th.mu; px: 13; font.weight: Font.Normal }
          PText { visible: !parent.ready; x: 210; y: 8; text: pg.note("eq"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
          Flow {
            id: presetFlow
            visible: parent.ready
            y: 30; width: 600; spacing: 6
            Repeater {
              model: pg.presets
              Rectangle {
                id: pill
                required property var modelData
                readonly property bool on: !!pg.eq && pg.eq.preset === modelData[0]
                width: pt.implicitWidth + 28; height: 28; radius: 10
                color: on ? Qt.alpha(pg.tone, 0.17) : (pm.containsMouse ? Th.fa(0.06) : "transparent")
                border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.6) : Th.fa(0.1)
                Behavior on color { ColorAnimation { duration: Style.duration(120) } }
                PText { id: pt; anchors.centerIn: parent; text: Th.t(pill.modelData[1]); px: 12.5; color: pill.on ? pg.tone : Th.mu; font.weight: pill.on ? Font.DemiBold : Font.Medium }
                ApplyMark { state: pg.asked["eq-preset"] === pill.modelData[0] ? ap.state("eq-preset") : ""; message: ap.msg("eq-preset"); tone: pg.tone; radius: 10; onRetry: ap.retry("eq-preset") }
                Hit { name: Th.t(pill.modelData[1]); role: Accessible.RadioButton; checked: pill.on; id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.setKey("eq-preset", pill.modelData[0]) }
              }
            }
          }
        }
        Item {
          visible: pg.has("eq_bands") && !!pg.eq; width: 600; height: 134
          Row {
            x: 0; y: 0; spacing: 0
            Repeater {
              model: [ { l: Th.t("Bass"), i: "bass" }, { l: "400", i: "1" }, { l: "1k", i: "2" }, { l: "2.5k", i: "3" }, { l: "6.3k", i: "4" }, { l: "16k", i: "5" } ]
              Band {
                required property var modelData
                required property int index
                label: modelData.l; tone: pg.tone
                applyState: ap.state("band" + modelData.i); applyMsg: ap.msg("band" + modelData.i); onRetry: ap.retry("band" + modelData.i)
                value: pg.eq ? (index === 0 ? pg.eq.bass : pg.eq.bands[index - 1]) : 0
                onPreviewed: function(v) { pg.slide("band" + modelData.i, "set eq-band " + modelData.i + " " + Math.round(v)) } onCommitted: function(v) { pg.bandLocal(index, Math.round(v)); pg.slideEnd("band" + modelData.i, "set eq-band " + modelData.i + " " + Math.round(v)) }
              }
            }
          }
          PText { x: 400; y: 40; width: 200; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 4; color: Th.dim; px: 11.5; font.weight: Font.Normal
            text: Th.t("Dragging a band writes it to the Custom 1 slot.") }
        }
      }
    }

    // ===== Controls =====
    Item {
      visible: pg.tab === 1; width: 600; height: ctlCol.height
      Column {
        id: ctlCol
        y: FrameMetrics.listRow(0); width: 600
        CRow { feat: "stc"; field: "stc"; label: Th.t("Speak-to-chat")
          Tog { accName: Th.t("Speak-to-chat"); y: 12; on: !!pg.st && !!pg.st.stc; tone: pg.tone; applyState: ap.state("stc"); applyMsg: ap.msg("stc"); onRetry: ap.retry("stc"); onToggled: pg.setKey("stc", pg.st.stc ? "off" : "on") } }
        Item { visible: pg.has("stc") && pg.st.stc !== undefined; width: 600; height: visible ? 26 : 0
          PText { x: 210; width: 390; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Detection is done by the headphones") + (pg.st && pg.st.stc_sens !== "low" ? " · " + Th.t("starts by itself? pick Low") : ""); color: Th.mu; px: 11; font.weight: Font.Normal; elide: Text.ElideRight } }
        CRow { feat: "stc_cfg"; field: "stc_sens"; label: Th.t("Chat sensitivity")
          Seg { accName: Th.t("Chat sensitivity"); y: 6; model: [Th.t("Auto"), Th.t("High"), Th.t("Low")]; index: pg.st ? pg.sensKeys.indexOf(pg.st.stc_sens) : -1; tone: pg.tone; applyState: ap.state("stc-sens"); applyMsg: ap.msg("stc-sens"); onRetry: ap.retry("stc-sens"); onPicked: function(i) { pg.setKey("stc-sens", pg.sensKeys[i]) } } }
        CRow { feat: "stc_cfg"; field: "stc_timeout"; label: Th.t("Back to music after")
          Seg { accName: Th.t("Back to music after"); y: 6; model: [Th.t("Off"), Th.t("Short"), Th.t("Standard"), Th.t("Long")]; index: pg.st ? pg.tmoKeys.indexOf(pg.st.stc_timeout) : -1; tone: pg.tone; applyState: ap.state("stc-timeout"); applyMsg: ap.msg("stc-timeout"); onRetry: ap.retry("stc-timeout"); onPicked: function(i) { pg.setKey("stc-timeout", pg.tmoKeys[i]) } } }
        CRow { feat: "stc_cfg"; field: "stc_focus"; label: Th.t("Chat focuses on voice")
          Tog { accName: Th.t("Chat focuses on voice"); y: 12; on: !!pg.st && !!pg.st.stc_focus; tone: pg.tone; applyState: ap.state("stc-focus"); applyMsg: ap.msg("stc-focus"); onRetry: ap.retry("stc-focus"); onToggled: pg.setKey("stc-focus", pg.st.stc_focus ? "off" : "on") } }
        CRow { feat: "wear"; field: "wear"; label: Th.t("Pause when taken off")
          Tog { accName: Th.t("Pause when taken off"); y: 12; on: !!pg.st && !!pg.st.wear; tone: pg.tone; applyState: ap.state("wear"); applyMsg: ap.msg("wear"); onRetry: ap.retry("wear"); onToggled: pg.setKey("wear", pg.st.wear ? "off" : "on") } }
        CRow { feat: "apo"; field: "apo"; label: Th.t("Auto power off")
          Seg { accName: Th.t("Auto power off"); y: 6; model: [Th.t("Off"), Th.t("Taken off")]; index: pg.st ? pg.apoKeys.indexOf(pg.st.apo) : -1; tone: pg.tone; applyState: ap.state("apo"); applyMsg: ap.msg("apo"); onRetry: ap.retry("apo"); onPicked: function(i) { pg.setKey("apo", pg.apoKeys[i]) } } }
        CRow { feat: "pressure"; field: "pressure"; label: Th.t("Air pressure")
          PText { y: 8; text: pg.st ? Th.t("%1 atm").replace("%1", Number(pg.st.pressure).toFixed(2)) : ""; color: Th.mu; px: 13.5; font.weight: Font.Normal } }
        CRow { feat: "optimizer"; field: "optimizer"; label: Th.t("Optimize noise canceling")
          Btn { y: 4; icon: "check"; text: pg.st && pg.st.optimizer === "running" ? Th.t("Optimizing…") : Th.t("Optimize")
            enabledState: pg.linked && !!pg.st && pg.st.optimizer === "idle"
            applyState: ap.state("optimize"); applyMsg: ap.msg("optimize"); onRetry: ap.retry("optimize"); onClicked: pg.put("optimize", "set optimize 1", null, "", "1") } }
        CRow { feat: "touch"; field: "touch"; label: Th.t("Touch panel")
          Tog { accName: Th.t("Touch panel"); y: 12; on: !!pg.st && !!pg.st.touch; tone: pg.tone; applyState: ap.state("touch"); applyMsg: ap.msg("touch"); onRetry: ap.retry("touch"); onToggled: pg.setKey("touch", pg.st.touch ? "off" : "on") } }
        CRow { feat: "button"; field: "button"; label: Th.t("Custom button")
          Seg { accName: Th.t("Custom button"); y: 6; model: [Th.t("Ambient"), "Google", "Alexa"]; index: pg.st ? pg.btnKeys.indexOf(pg.st.button) : -1; tone: pg.tone; applyState: ap.state("button"); applyMsg: ap.msg("button"); onRetry: ap.retry("button"); onPicked: function(i) { pg.setKey("button", pg.btnKeys[i]) } } }
        CRow { feat: "vguide"; field: "vguide"; label: Th.t("Voice guidance")
          Tog { accName: Th.t("Voice guidance"); y: 12; on: !!pg.st && !!pg.st.vguide; tone: pg.tone; applyState: ap.state("vguide"); applyMsg: ap.msg("vguide"); onRetry: ap.retry("vguide"); onToggled: pg.setKey("vguide", pg.st.vguide ? "off" : "on") } }
      }
      PText {
        visible: ctlCol.height < 10; y: FrameMetrics.listRow(0) + 6; width: 560; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.mu; px: 13; font.weight: Font.Normal
        text: Th.t("Nothing here answered on your headphones yet. Open Device and press Verify settings.")
      }
    }

    // ===== Connection: codec, quality, low latency, from the codecs the BlueZ card offers =====
    Item {
      visible: pg.tab === pg.connTab; width: 600; height: FrameMetrics.listRow(0) + codecRow.height + 8
      BtCodecRow { id: codecRow; y: FrameMetrics.listRow(0); address: pg.e.address || ""; active: pg.active; tone: pg.tone; bt: pg.bt; onUpdated: function(r) { pg.bt = r } }
    }

    // ===== Device =====
    Item {
      visible: pg.tab === pg.infoTab; width: 600; height: FrameMetrics.listRow(7) + 90 + (pg.hasBackup ? 70 : 0)
      Column {
        y: FrameMetrics.listRow(0); width: 600
        Repeater {
          model: [
            [Th.t("Model"), "Sony WH-1000XM4"],
            [Th.t("Battery"), pg.battery >= 0 ? pg.battery + "%" + (pg.st && pg.st.charging ? " · " + Th.t("Charging") : "") : "–"],
            [Th.t("Codec"), pg.codec !== "" ? pg.codec : "–"],
            [Th.t("Firmware"), pg.st && pg.st.fw ? pg.st.fw : "–"],
            [Th.t("Address"), pg.e.address || "–"],
            [Th.t("Channel"), pg.linked ? Th.t("Open on this page") : (pg.busy ? Th.t("Held by another program") : Th.t("Closed"))],
            [Th.t("Proved settings"), pg.st && pg.st.verified ? Th.t("%1 settings").arg(pg.st.verified.length) : "–"]
          ]
          Item {
            required property var modelData
            width: 600; height: 38
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
            PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
            PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 450; text: modelData[1]; px: 13.5; elide: Text.ElideMiddle }
          }
        }
      }
      Item {
        y: FrameMetrics.listRow(7) + 16; width: 600; height: 60
        Btn { icon: "check"; text: pg.verifying ? Th.t("Verifying…") : Th.t("Verify settings"); enabledState: pg.linked && !pg.verifying; onClicked: pg.runVerify() }
        PText { x: 170; width: 430; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.dim; px: 11.5; font.weight: Font.Normal
          text: Th.t("Changes each setting for a moment, so the sound will change briefly, and puts it back (about a minute). A row that did not answer on its own is tested here.") }
      }
      Column {
        id: verifyOut
        visible: pg.verifyText !== "" || pg.verifyBad.length > 0 || pg.verifyOk.length > 0
        x: 0; y: FrameMetrics.listRow(7) + 66; width: 600; spacing: 2
        PText { visible: pg.verifyText !== ""; width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 4
          color: pg.verifying ? Th.mu : Th.warn; px: 12; font.weight: Font.Normal; text: pg.verifyText }
        PText { objectName: "verifyBad"; visible: pg.verifyBad.length > 0; width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3
          color: Th.warn; px: 12; font.weight: Font.Normal; text: Th.t("Failed: %1").arg(pg.verifyBad.join(", ")) }
        PText { objectName: "verifyOk"; visible: pg.verifyOk.length > 0; width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 4
          color: Th.mu; px: 12; font.weight: Font.Normal; text: Th.t("Passed: %1").arg(pg.verifyOk.join(", ")) }
      }
      Item {
        visible: pg.hasBackup; y: Math.max(FrameMetrics.listRow(7) + 130, verifyOut.y + verifyOut.height + 8); width: 600; height: 60
        Btn { icon: "undo"; text: pg.restoring ? Th.t("Restoring…") : Th.t("Restore"); applyState: ap.state("restore"); applyMsg: ap.msg("restore"); onRetry: ap.retry("restore"); enabledState: pg.linked && !pg.restoring && !pg.verifying; onClicked: pg.runRestore() }
        PText { x: 170; width: 430; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.dim; px: 11.5; font.weight: Font.Normal
          text: Th.t("A settings check stopped before it could put everything back. Restore puts your earlier settings back.") }
      }
    }
  }
}
