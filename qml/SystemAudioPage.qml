import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/modetone.js" as MT
import "../js/biquad.js" as Bq

// System audio page (mockup 13, "mirror card"): Output = the output in use as a tall card (photo, name, ONE volume) on the left,
// what the output controls and every output to switch to on the right; Sound = EQ + chain controls left, presets right. Bluetooth
// headphones with their own EQ: the sound is theirs (locked) until "Shape the sound here as well" is on. Backend: audio-ctl, and
// xm4-ctl last (read only, no channel) for what the XM4 sets. The default sink only changes on a click here.
// Nothing polls except one cheap file read every 5 s while a locked XM4 is on screen; audio-ctl watch (pactl subscribe) says when to re-read.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  readonly property var dev: ({ id: "sysaudio", name: "System audio", kind: "system", short: "System audio" })
  readonly property var tabs: [ { ic: "headphones", n: "Output" }, { ic: "dpi", n: "Sound" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  readonly property bool blockKeys: false
  // 1-5 pick a preset, M mutes the current output, C switches the chain off (on is the toggle click)
  function key(k) {
    // Bluetooth headphones with their own EQ: a locked key makes no audio-ctl call, it asks first (voicePreset / chainToggle)
    if (askOpen) { askOpen = false; return }
    if (k >= "1" && k <= "5") voicePreset(presets[parseInt(k) - 1])
    else if (k === "m" || k === "M") toggleMute()
    else if ((k === "c" || k === "C") && routing) chainToggle()   // the key only switches the chain OFF: starting it is a click on the toggle
  }
  readonly property string helper: Th.helper("audio-ctl")
  // frame coordinates of both tabs (mockup 13 shifted to the 1128 px card: 32 px margins)
  readonly property real padX: 32
  readonly property real topY: 80
  readonly property real cardBot: 696
  readonly property real rx: 456
  readonly property real rw: 640
  readonly property real eqW: 750
  readonly property real px2: 806
  readonly property real pw: 290
  // Sound tab: the left column ends at soundBot whatever the state; the EQ takes the height that is left
  readonly property real soundBot: 620
  // the Rigset Output master switch (and its one static line) sits first; every control below it is live only while it is on
  readonly property real mastH: !!chain && !locked ? chainMaster.blockH + 14 : 0
  readonly property real presetH: Math.min(84, (soundBot - topY - mastH - 34 - 4 * 12) / 5)
  readonly property real eqH: locked ? soundBot - topY - 34 - 16 - 92 : soundBot - topY - mastH - 34 - 14 - (2 * 54 + 3 * 14 + 8) - (lv2Missing ? 34 : 0)

  // ---- state
  property var st: null          // last audio-ctl status: default, sinks, jack, chain, autoswitch
  property string err: ""
  // what the page shows = the last answer + the clicks the helper has not answered yet (want, see send())
  readonly property var sinks: {
    const raw = st ? st.sinks : []
    const wd = want.default, wv = want.vol, wm = want.mute, wp = want.port
    if (wd === undefined && wv === undefined && wm === undefined && wp === undefined) return raw
    return raw.map(s => {
      const o = Object.assign({}, s)
      if (wd !== undefined) o.default = s.name === wd
      if (wv !== undefined && s.name === wv.n) o.vol = wv.v
      if (wm !== undefined && s.name === wm.n) o.mute = wm.v
      if (wp !== undefined && s.alc) o.active_port = wp
      return o
    })
  }
  readonly property var cur: sinks.find(s => s.default) || null
  readonly property var alc: sinks.find(s => s.alc) || null
  readonly property var chain: st ? st.chain : null
  readonly property bool plugged: !!st && !!st.jack && st.jack.plugged
  readonly property bool autoSw: want.auto !== undefined ? want.auto : (!!st && !!st.autoswitch && st.autoswitch.active)
  readonly property var presets: chain ? chain.presets : ["flat", "gaming", "music", "movie", "voice_clarity"]
  readonly property string effPreset: chain ? (presetWant !== "" ? presetWant : chain.preset) : ""
  readonly property int presetIdx: presets.indexOf(effPreset)
  // the marked card: the preset whose values the controls show right now (on or off, any route); while one is applying, that one
  readonly property int valIdx: {
    if (!chain) return -1
    if (presetWant !== "") return presets.indexOf(presetWant)
    const pp = chain.preset_params
    if (!pp) return presetIdx
    return presets.findIndex(id => { const p = pp[id]; return !!p && Object.keys(p).every(k => Math.abs(Number(vv(k)) - Number(p[k])) < 0.05) })
  }
  readonly property int modeIdx: MT.audioIdx(chain, presetWant)
  readonly property color tone: Th.sysBase
  readonly property bool chainOn: !!chain && chain.active
  readonly property bool chainDefault: !!chain && chain.default
  // the toggle: sound goes through the chain only while it runs AND is the default output
  readonly property bool routing: want.route !== undefined ? want.route : (chainOn && chainDefault)
  readonly property var tgt: chain ? sinks.find(s => s.name === chain.target) || null : null
  readonly property var shownOut: routing && tgt ? tgt : cur   // where the sound really ends up
  // Sony XM4 and other Bluetooth headphones: every sound control is locked until "Shape the sound here as well" is on for that device
  readonly property var lockInfo: {
    const li = chain && chain.lock ? chain.lock : ({ device: "", bluetooth: false, shape: false, locked: false })
    return want.shape !== undefined && li.bluetooth ? Object.assign({}, li, { shape: want.shape, locked: !want.shape }) : li
  }
  readonly property bool locked: !!lockInfo.locked
  readonly property bool btOut: !!lockInfo.bluetooth
  property string xm4Id: ""
  signal openDevice(string id)
  // ---- the confirm card: a click on a locked control asks "Shape here as well?"; the default answer is to do nothing
  property bool askOpen: false
  property var askPend: null     // { k: "preset", n } | { k: "chain" } | null (EQ, sliders: only unlock)
  readonly property string btName: { const s = sinks.find(x => x.name === lockInfo.device); return s ? s.label : "" }
  function askShape(pend) { askPend = pend; askOpen = true }
  function shapeHere() {
    const pend = askPend
    askOpen = false; askPend = null
    send("shape", ["chain", "shape", "on"], { shape: true }, function() { pg.setShape(true) }, function() {
      if (pend && pend.k === "preset") pg.voicePreset(pend.n); else if (pend && pend.k === "chain") pg.chainToggle()
    })
  }
  function setShape(on) { send("shape", ["chain", "shape", on ? "on" : "off"], { shape: on }, function() { pg.setShape(on) }) }
  readonly property bool eqBypassed: !!chain && !!chain.bypassed
  readonly property bool lv2Missing: !!chain && !!chain.lv2 && !chain.lv2.present
  readonly property string presetWant: want.preset || ""
  property string presetMark: ""      // the preset row that carries the applying / saved mark
  property string useMark: ""         // same, for the output rows
  property string portMark: ""
  readonly property string portDesc: { const p = shownOut ? shownOut.ports.find(x => x.n === shownOut.active_port) : null; return p ? p.d : "" }
  // the sound card's own jack and port: only while the output in use is the card (never Bluetooth)
  readonly property bool cardOut: !!st && !!alc && !!shownOut && !!shownOut.alc && !btOut
  // the output on the big card: photo when there is one, else the line-art kind
  function photoFor(label) { return /WH-1000XM/i.test(label || "") ? "art/xm4-art.png" : (/ATH-M50x/i.test(label || "") ? "art/ath-art.png" : (/yeti/i.test(label || "") ? "art/yeti-art.png" : (/FreeBuds Pro/i.test(label || "") ? "art/huawei-art.png" : ""))) }
  // scale that fits the opaque part (ow x oh of the file) inside bw x bh, keeping the file's aspect ratio
  function artFit(iw, ih, ow, oh, bw, bh) { return iw > 0 && ih > 0 ? Math.min(bw / (iw * Math.max(0.01, ow)), bh / (ih * Math.max(0.01, oh))) : 0 }
  readonly property string shownPhoto: shownOut ? photoFor(shownOut.label) : ""
  readonly property string shownIcon: { const i = shownOut ? sinkIcon(shownOut) : "speaker"; return i === "bt" ? "headphones" : (i === "rigset" ? "speaker" : i) }
  // " · LDAC · 660 kbps": the codec the headphones or PipeWire report; the rate only when PipeWire/BlueZ gives one (never guessed)
  function codecText(s) {
    const c = (xm && xm.codec) ? xm.codec : (s.codec ? String(s.codec).replace(/_/g, "-").toUpperCase() : "")
    return c === "" ? "" : " · " + c + (s.kbps > 0 ? " · " + s.kbps + " kbps" : "")
  }
  // the big card shows the number its slider shows and changes: the default sink (the Rigset sink while Output is on), not the target sink
  function bigVol(s) { return cur ? cur.vol : s.vol }
  // "Line Out · analog" / "Bluetooth · LDAC" / "USB" ...; big = the big card (adds the codec the headphones report)
  function kindText(s, big) {
    if (s.chain) return Th.t("Rigset Output")
    if (s.name.indexOf("bluez_") === 0) return Th.t("Bluetooth") + (big ? codecText(s) : "") + (big ? " · " + bigVol(s) + " %" : "")
    if (s.alc) { const p = (s.ports || []).find(x => x.n === s.active_port); return p ? p.d : Th.t("Analog") }
    if (/hdmi|displayport/i.test(s.name)) return "HDMI · DisplayPort"
    if (/usb/i.test(s.name)) return "USB" + (big ? " · " + bigVol(s) + " %" : "")
    return Th.t("Output")
  }
  // XM4: "WH-1000XM4" -> "XM4" on buttons; any other headphones keep their name
  readonly property string btShort: { const m = /WH-1000(XM\d)/i.exec(btName); return m ? m[1] : btName }
  // what the headphones set now: the XM4 answers through xm4-ctl last; other Bluetooth headphones give only what PipeWire gives
  property var xm: null
  readonly property var modeNames: ({ off: "Off", anc: "Noise cancelling", ambient: "Ambient sound", wind: "Wind reduction" })
  readonly property var ctlRows: {
    if (xm4Id !== "" && xm && xm.ok) {
      const r = []
      if (xm.mode) r.push({ k: "Sound mode", v: Th.t(modeNames[xm.mode] || xm.mode) })
      if (xm.eq && xm.eq.preset) r.push({ k: "EQ on headphones", v: xm.eq.preset.charAt(0).toUpperCase() + xm.eq.preset.slice(1) })
      if (xm.codec) r.push({ k: "Codec", v: xm.codec })
      if (xm.stc !== undefined) r.push({ k: "Speak-to-chat", v: xm.stc ? Th.t("On") : Th.t("Off") })
      if (r.length) return r
    }
    return cur ? [{ k: "Connection", v: "Bluetooth" }, { k: "Volume", v: cur.vol + " %" + (cur.mute ? " · " + Th.t("Muted") : "") }] : []
  }
  // the headphones' own EQ for the read-only Sound view: bass + 5 bands
  readonly property var hpEq: {
    if (!(xm4Id !== "" && xm && xm.ok && xm.eq && xm.eq.bands && xm.eq.bands.length === 5)) return null
    const f = ["Bass", "400", "1k", "2.5k", "6.3k", "16k"], g = [xm.eq.bass].concat(xm.eq.bands)
    return g.map((v, i) => ({ f: f[i], g: Number(v) }))
  }
  readonly property string ctlTitle: btOut ? (routing ? Th.t("Playing on %1 through Rigset Output").replace("%1", btName)
      : (locked ? Th.t("Sound is set on the headphones") : Th.t("Shaping the sound here as well · the headphones keep their own EQ")))
    : (routing ? Th.t("Preset") + " " + presetName(effPreset) + " · " + Th.t("limiter") + " " + (vv("lim_on") ? Th.t("on") : Th.t("off")) : Th.t("Sound goes straight to the output"))
  function sinkIcon(s) { return s.chain ? "rigset" : (s.name.indexOf("bluez_") === 0 ? "bt" : (s.alc ? "speaker" : (/hdmi|displayport/i.test(s.name) ? "monitor" : (/usb/i.test(s.name) ? "usb" : "speaker")))) }
  function isEnd(s) { return routing && !!chain && s.name === chain.target && !s.chain }
  readonly property var presetIcons: ({ "flat": "flat", "gaming": "gamepad", "music": "note", "movie": "film", "voice_clarity": "mic" })
  // the helper sends stable preset ids; the text is translated here (chain.preset_text keeps the English fallback)
  function presetName(id) {
    const m = { flat: Th.t("audio.preset.flat"), gaming: Th.t("audio.preset.gaming"), music: Th.t("audio.preset.music"),
      movie: Th.t("audio.preset.movie"), voice_clarity: Th.t("audio.preset.voice_clarity"), custom: Th.t("Custom") }
    return m[id] || (chain && chain.preset_text && chain.preset_text[id]) || id
  }

  // ---- live level of the real output (monitor of the sink the sound ends up on), only while the page is on screen
  readonly property string meterSink: shownOut ? shownOut.name : ""
  property real lvL: -120
  property real lvR: -120
  property real pkHold: -120
  readonly property real level: Math.max(0, Math.min(1, (Math.max(lvL, lvR) + 60) / 60))
  Process {
    running: pg.active && pg.meterSink !== ""
    command: [pg.helper, "meter", pg.meterSink]
    stdout: SplitParser { onRead: function(line) { try { const o = JSON.parse(line); pg.lvL = Math.max(o.l, pg.lvL - 6); pg.lvR = Math.max(o.r, pg.lvR - 6); pg.pkHold = Math.max(pg.pkHold, Math.max(o.l, o.r)) } catch (x) {} } }
  }
  Timer { running: pg.active; interval: 100; repeat: true; onTriggered: { pg.lvL = Math.max(-120, pg.lvL - 3); pg.lvR = Math.max(-120, pg.lvR - 3); pg.pkHold = Math.max(-120, pg.pkHold - 1.2) } }
  Process {
    id: xmP
    command: [Th.helper("xm4-ctl"), "last"]
    stdout: SplitParser { onRead: function(line) { try { const r = JSON.parse(line); if (r.ok) pg.xm = r } catch (x) {} } }
  }
  readonly property bool xmWanted: active && btOut && xm4Id !== ""
  function xmRead() { if (xmWanted && !xmP.running) xmP.running = true }
  onXmWantedChanged: { if (xmWanted) xmRead(); else xm = null }
  Timer { running: pg.xmWanted; interval: 5000; repeat: true; onTriggered: pg.xmRead() }
  onActiveChanged: { if (active) { retryMs = 2000; refresh() } else { retryT.stop(); lvL = -120; lvR = -120; pkHold = -120 } }

  // magnitude (dB) of a biquad at f, shared by the stage curve and the EQ canvas
  function mag(t, f0, q, gdb, f) { return Bq.mag(t, f0, q, gdb, f) }
  readonly property var bandSpec: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }]
  // the EQ plus the bass boost (low shelf at 80 Hz): what is heard
  function eqResp(f) {
    let d = 0
    if (vv("eq_on")) for (let i = 0; i < 5; i++) d += mag(bandSpec[i].t, bandSpec[i].f, bandSpec[i].q, Number(vv("eq" + i)), f)
    return d + mag("ls", 80, 0.7, Number(vv("bass")), f)
  }
  readonly property string eqSig: [vv("eq_on"), vv("bass"), vv("eq0"), vv("eq1"), vv("eq2"), vv("eq3"), vv("eq4")].join("|")
  onTabChanged: if (active && tab === 1) refresh()

  // ---- helper: one lane per helper file (HelperLanes), one request in flight
  HelperQueue { id: hq; helper: pg.helper }
  function run(args, done) { hq.run(args, done) }
  // ---- the applying state of each control (ApplyState / ApplyMark): a click shows its value and the "applying" mark in the same
  // frame (want = what the page shows until the helper answers); the answer (which already carries the fresh state) turns the mark to
  // Saved or reverts the value (Not saved). The page does not read again after a write: the answer is the read-back.
  ApplyState { id: ap }
  property alias applier: ap
  property var want: ({})
  property var seq: ({})
  property double wroteAt: 0          // the sound server's own events right after our write say nothing new: no re-read for them
  function send(key, args, w, again, then) {
    const n = seq[key] = (seq[key] || 0) + 1
    if (w) want = Object.assign({}, want, w)
    ap.begin(key, again)
    run(args, function(r) {
      if (r.ok) { pg.accept(r); pg.wroteAt = Date.now() }
      if (seq[key] !== n) return                      // a newer click on this control owns the mark
      if (w) { const x = Object.assign({}, pg.want); for (const k in w) delete x[k]; pg.want = x }
      if (r.ok) { ap.ok(key); if (then) then(r) } else { pg.err = Th.err(r); ap.fail(key, pg.err) }
    })
  }
  // one coalesced status read once the lane is idle (never in front of a click)
  Timer { id: soonT; interval: 250; onTriggered: if (hq.busy) soonT.restart(); else pg.refresh() }
  function readSoon() { soonT.restart() }
  // a status answer replaces the state; a chain answer only the chain part
  function accept(r) {
    if (r.sinks) { pg.err = ""; pg.srvBusy = false; pg.retryMs = 2000; pg.st = r; pg.xmRead() }
    else if (r.presets && pg.st) { const o = Object.assign({}, pg.st); o.chain = r; pg.st = o }
  }
  function refresh() { run(["status"], function(r) { if (r.ok) pg.accept(r); else { pg.err = Th.err(r); pg.busyRetry() } }) }
  // the sound server refused or did not answer: keep what is on screen, say so in one line, try again (2 s, 4 s ... 30 s)
  property bool srvBusy: false
  property int retryMs: 2000
  function busyRetry() { srvBusy = true; retryT.interval = retryMs; retryT.restart(); retryMs = Math.min(30000, retryMs * 2) }
  Timer { id: retryT; repeat: false; onTriggered: if (pg.active && !hq.busy) pg.refresh() }

  // live: pactl subscribe, only while the page is on screen
  Process {
    id: watchP
    running: pg.active && pg.watchGo
    command: [pg.helper, "watch"]
    stdout: SplitParser { onRead: function(line) { try { const o = JSON.parse(line); if (o.event) { if (Date.now() - pg.wroteAt > 800) watchT.restart() } else if (o.sinks && !hq.busy) pg.accept(o); else if (o.ok === false && !o.sinks) pg.srvBusy = true } catch (x) {} } }
    // the watcher ended (another one holds the lock, or it died): start it again later, never in a tight loop
    onRunningChanged: if (!running && pg.active) { pg.watchGo = false; watchRestart.restart() }
  }
  Timer { id: watchRestart; interval: 5000; onTriggered: pg.watchGo = true }
  property bool watchGo: true
  Timer { id: watchT; interval: 200; onTriggered: if (!hq.busy) pg.refresh() }

  // headphones with no Rigset page yet: open a prefilled device request (rigset-ctl newdev-offer) for the output in use
  Process { id: offerP; command: ["python3", "-I", Th.helper("rigset-ctl"), "newdev-offer", pg.btName]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { let r = ({}); try { r = JSON.parse(text) } catch (e) {} if (r.ok && r.url) { Qt.openUrlExternally(r.url); ap.ok("offer") } else if (r.ok) ap.fail("offer", Th.t("No request page is set up")); else ap.fail("offer", Th.err(r)) } } }
  function offerSetup() { if (!offerP.running) { ap.begin("offer", function() { pg.offerSetup() }); offerP.running = true } }

  // ---- Output tab actions
  function setPort(name, text) {
    if (!alc || alc.active_port === name) return
    portMark = name
    send("port", ["port", alc.name, name], { port: name }, function() { pg.setPort(name, text) })
  }
  function setVol(v) { if (cur) { const n = cur.name; send("vol", ["vol", n, v], { vol: { n: n, v: v } }, function() { pg.setVol(v) }) } }
  function toggleMute() {
    if (!cur) return
    const n = cur.name, m = !cur.mute
    send("mute", ["mute", n, m ? "on" : "off"], { mute: { n: n, v: m } }, function() { pg.toggleMute() })
  }
  function useSink(s) { useMark = s.name; send("use", ["default", s.name], { default: s.name }, function() { pg.useSink(s) }) }
  function toggleAuto() { const on = !autoSw; send("auto", ["autoswitch", on ? "on" : "off"], { auto: on }, function() { pg.toggleAuto() }) }

  // ---- Sound tab: edits show at once (vPend, then vSent while the answer is on its way), applied after a short debounce
  property var vPend: ({})
  property var vSent: ({})
  property bool vBusy: false
  property bool vDirty: false
  readonly property var vp: chain && chain.params ? chain.params : ({})
  function vv(k) { return vPend[k] !== undefined ? vPend[k] : (vSent[k] !== undefined ? vSent[k] : vp[k]) }
  function vset(k, v, now) {
    if (!routing) return                 // Rigset Output off: the chain is not heard, so nothing of it is written
    const o = Object.assign({}, vPend)
    o[k] = v
    vPend = o
    if (now) vFlush(); else vDeb.restart()
  }
  // each edited control has its own mark, key "v:<param>"; a mark waits for the newest value of its param
  function vAgain(k, v) { return function() { pg.vset(k, v, true) } }
  function vGroup(keys) {                                  // one mark for several params (the EQ box): failed > applying > saved
    let g = ""
    for (const k of keys) { const x = ap.state("v:" + k); if (x === "failed") return x; if (x === "applying" || (x && !g)) g = x }
    return g
  }
  function vRetry(keys) { for (const k of keys) if (ap.state("v:" + k) === "failed") ap.retry("v:" + k) }
  function vFlush() {
    vDeb.stop()
    for (const k in vPend) ap.begin("v:" + k, vAgain(k, vPend[k]))
    if (vBusy) { vDirty = true; return }
    const keys = Object.keys(vPend)
    if (!keys.length) return
    vBusy = true; vDirty = false
    vSent = vPend; vPend = ({})
    const sent = vSent
    run(["chain", "set"].concat(keys.map(k => k + "=" + (typeof sent[k] === "boolean" ? (sent[k] ? "on" : "off") : sent[k]))), function(r) {
      vBusy = false; vSent = ({})
      if (r.ok) { pg.accept(r); pg.wroteAt = Date.now() } else { pg.err = Th.err(r); pg.refresh() }
      for (const k of keys) if (vPend[k] === undefined) { if (r.ok) ap.ok("v:" + k); else ap.fail("v:" + k, Th.err(r)) }
      if (vDirty || Object.keys(vPend).length) vFlush()
    })
  }
  Timer { id: vDeb; interval: 450; repeat: false; onTriggered: pg.vFlush() }
  // a preset applies only while the sound goes through the chain: with Rigset Output off a click or a key does nothing and writes nothing
  function voicePreset(name) {
    if (!name || (name === effPreset && routing)) return
    if (locked) { askShape({ k: "preset", n: name }); return }
    if (!routing) return
    for (const k in vPend) ap.clear("v:" + k)
    vPend = ({}); vSent = ({})
    const wasOn = routing
    presetMark = name
    send("preset", ["chain", "preset", name], { preset: name }, function() { pg.voicePreset(name) })
  }
  // the toggle is the click that routes the sound (audio-ctl saves the current default output and restores it on off)
  function chainToggle() {
    if (locked && !routing) { askShape({ k: "chain" }); return }
    const on = !routing
    send("chain", ["chain", on ? "on" : "off"], { route: on }, function() { pg.chainToggle() }, function() { pg.readSoon() })
  }

  // ---- small pieces of the page (Th tokens only)
  // caps section title, as on the device pages
  component SecHead: Item {
    property string text: ""
    height: 16
    PText { y: 0; text: parent.text; color: Th.dim; mono: true; px: 11; font.letterSpacing: 2.6; font.weight: Font.Normal }
  }
  component Card: Rectangle {
    radius: 14; color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
  }
  // label left, value right, hairline above (not on the first row)
  component KvRow: Item {
    property string k: ""
    property string v: ""
    property bool first: false
    width: parent ? parent.width : 0; height: 31
    Rectangle { visible: !parent.first; width: parent.width; height: 1; color: Th.fa(0.06) }
    PText { anchors.verticalCenter: parent.verticalCenter; text: Th.t(parent.k); color: Th.mu; px: 13; font.weight: Font.Normal }
    PText { anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right; text: parent.v; color: Th.fg2; mono: true; px: 12.5; font.weight: Font.Normal }
  }
  // one slider of the chain: label, value, optional switch; spec { k, f, t, s, u, n }
  component SCell: Item {
    id: sc
    property string label: ""
    property string tk: ""
    property var a: null
    readonly property bool on: sc.tk !== "" ? !!pg.vv(sc.tk) : true
    // the chain builds no bass or EQ nodes on a Bluetooth output; the limiter and the rest stay live
    readonly property bool off: pg.eqBypassed && sc.tk === "" && sc.a && sc.a.k === "bass"
    width: 346; height: 54
    enabled: pg.routing && !sc.off; opacity: pg.routing && !sc.off ? 1 : 0.4
    Tog { accName: sc.a ? Th.t(sc.a.n) : sc.label; visible: sc.tk !== ""; x: 0; y: -2; on: sc.on; tone: pg.tone; applyState: pg.applier.state("v:" + sc.tk); applyMsg: pg.applier.msg("v:" + sc.tk); onRetry: pg.applier.retry("v:" + sc.tk); onToggled: pg.vset(sc.tk, !sc.on, true) }
    PText { x: sc.tk !== "" ? 48 : 0; y: 0; text: Th.t(sc.label); color: sc.on ? Th.fg : Th.mu; px: 12.5; font.weight: Font.Normal }
    PText { x: 96; y: 1; width: 140; text: sc.a ? Th.t(sc.a.n) : ""; color: Th.dim; px: 11.5; font.weight: Font.Normal; elide: Text.ElideRight; visible: sc.tk === "" }
    PText { anchors.right: parent.right; y: 0; text: sc.a ? sc.fmt(sl.shown, sc.a) : ""; color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
    ASlider { accName: sc.a ? Th.t(sc.a.n) : ""; tone: pg.tone; id: sl; y: 28; width: parent.width; from: sc.a ? sc.a.f : 0; to: sc.a ? sc.a.t : 1; step: sc.a ? sc.a.s : 1; value: sc.a ? Number(pg.vv(sc.a.k)) : 0; dim: !sc.on
      applyState: sc.a ? pg.applier.state("v:" + sc.a.k) : ""; applyMsg: sc.a ? pg.applier.msg("v:" + sc.a.k) : ""; onRetry: pg.applier.retry("v:" + sc.a.k)
      onPreviewed: function(v) { pg.vset(sc.a.k, v, false) }; onCommitted: function(v) { pg.vset(sc.a.k, v, true) } }
    function fmt(v, sp) { return (sp.s < 1 ? v.toFixed(1) : String(Math.round(v))) + sp.u }
  }
  readonly property var soundRows: [
    { l: "Preamp", c: 0, r: 0, a: { k: "pre", f: -12, t: 12, s: 0.5, u: " dB", n: "gain" } },
    { l: "Bass boost", c: 1, r: 0, a: { k: "bass", f: 0, t: 12, s: 0.5, u: " dB", n: "low shelf" } },
    { l: "Limiter", c: 0, r: 1, tk: "lim_on", a: { k: "lim_ceil", f: -12, t: 0, s: 0.5, u: " dB", n: "ceiling" } },
    { l: "Balance", c: 1, r: 1, a: { k: "bal", f: -100, t: 100, s: 5, u: " %", n: "left · right (minus = left)" } }
  ]

  // ---- the shared frame gives the tabs, the status chip and the hints; both tabs are laid out in frame coordinates
  DeviceFrame {
    id: fr
    modeName: pg.effPreset
    e: pg.dev; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab
    switcher: []
    onTabPick: function(i) { pg.setTab(i) }
    // top right: where the sound is set (amber while the headphones own it, green while Rigset shapes it)
    statusKind: pg.locked || pg.routing ? "chip" : "none"
    statusIcon: pg.locked ? "lock" : "unlock"
    statusText: pg.locked ? Th.t("Set on headphones") : Th.t("Rigset sound on")
    statusTone: pg.locked ? Th.warn : Th.good
    photoVisible: false
    hints: [ { k: "1-5", t: "preset" }, { k: "M", t: "mute" }, { k: "C", t: "chain" }, { k: "Tab", t: "focus" } ]
    listMode: true

    // both tabs sit in frame coordinates (the stage slot), not in the scrolling body
    stage: [
    // ===== Output =====
    Item {
      id: outTab
      visible: pg.tab === 0
      // left: the output in use, big (its photo, or the line-art kind), name, kind and ONE volume (the default output)
      Card {
        id: outCard
        x: pg.padX; y: pg.topY; width: 400; height: pg.cardBot - pg.topY
        clip: true
        Rectangle { width: parent.width; height: 300; radius: 14; gradient: Gradient { GradientStop { position: 0; color: Qt.alpha(pg.tone, Th.light ? 0.1 : 0.12) } GradientStop { position: 1; color: "transparent" } } }
        Glow { x: 0; y: 0; width: parent.width; height: 420; color: pg.tone; strength: Th.light ? 0.12 : 0.1 }
        Item {
          id: artBox
          x: 24; y: 24; width: parent.width - 48; height: parent.height - 24 - 24 - 112 - 26
          // line-art stand-in: a ring and the kind icon (no photo for this output)
          Rectangle { visible: pg.shownPhoto === ""; anchors.centerIn: parent; width: Math.min(parent.width, parent.height) - 20; height: width; radius: width / 2
            color: Qt.alpha(pg.tone, 0.06); border.width: 1; border.color: Th.fa(0.1) }
          Icon { visible: pg.shownPhoto === ""; anchors.centerIn: parent; name: pg.shownIcon; size: 120; weight: 1.3; color: pg.tone }
          // every art keeps its own aspect and is sized so its OPAQUE part fits one fixed box (artFit): all devices read about the same size
          DevicePhoto { objectName: "bigArt"; visible: pg.shownPhoto !== ""; source: pg.shownPhoto !== "" ? Th.asset(pg.shownPhoto) : ""; tint: pg.tone; sourceHeight: 720
            readonly property real fit: pg.artFit(implicitWidth, implicitHeight, opW, opH, Math.min(300, parent.width), Math.min(380, parent.height))
            width: implicitWidth * fit; height: implicitHeight * fit
            x: (parent.width - width * (opBox[0] + opBox[2])) / 2; y: (parent.height - height * (opBox[1] + opBox[3])) / 2 }
        }
        PText { x: 24; y: parent.height - 24 - 112; width: parent.width - 48; text: pg.shownOut ? pg.shownOut.label : Th.t("System audio"); color: Th.fg; px: 26; font.weight: Font.DemiBold; elide: Text.ElideRight }
        PText { x: 24; y: parent.height - 24 - 112 + 38; width: parent.width - 48; text: pg.shownOut ? pg.kindText(pg.shownOut, true) : ""; color: Th.mu; px: 13; font.weight: Font.Normal; elide: Text.ElideRight }
        // ONE volume: the default output (what every app plays on); the speaker is the mute button
        Item {
          visible: !!pg.cur; x: 24; y: parent.height - 24 - 28; width: parent.width - 48; height: 24
          Item { id: muteBtn; x: 0; y: 2; width: 22; height: 20
            Icon { anchors.centerIn: parent; name: pg.cur && pg.cur.mute ? "speaker-off" : "speaker"; size: 16; color: pg.cur && pg.cur.mute ? Th.warn : Th.mu }
            Hit { name: Th.t("Mute"); role: Accessible.CheckBox; checked: !!pg.cur && pg.cur.mute; anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: pg.toggleMute() }
            ApplyMark { state: pg.applier.state("mute"); message: pg.applier.msg("mute"); radius: 6; badge: false; onRetry: pg.applier.retry("mute") } }
          ASlider { accName: Th.t("Volume"); tone: pg.tone; id: volSl; x: 32; y: 2; width: parent.width - 32 - 70; from: 0; to: 100; step: 1; value: pg.cur ? pg.cur.vol : 0; dim: !!pg.cur && pg.cur.mute
            applyState: pg.applier.state("vol"); applyMsg: pg.applier.msg("vol"); onRetry: pg.applier.retry("vol")
            onCommitted: function(v) { pg.setVol(v) } }
          PText { x: parent.width - 56; y: 3; width: 56; horizontalAlignment: Text.AlignRight; text: Math.round(volSl.shown) + " %"; color: Th.fg2; mono: true; px: 13; font.weight: Font.Normal }
        }
      }

      // right: what the output controls, then every output to switch to
      Column {
        x: pg.rx; y: pg.topY; width: pg.rw; spacing: 10
        PText { visible: !pg.st; text: pg.srvBusy ? Th.t("Sound server busy — retrying") : (pg.err !== "" ? pg.err : Th.t("Reading the audio…")); color: Th.mu; px: 14 }
        SecHead { visible: !!pg.st; width: parent.width; text: pg.btOut ? Th.t("CONTROLLED BY THE HEADPHONES") : Th.t("CONTROLLED BY RIGSET") }
        Rectangle {
          id: ctl
          visible: !!pg.st; width: parent.width; height: ctlCol.implicitHeight + 34; radius: 14
          readonly property bool amber: pg.locked
          color: amber ? Qt.alpha(Th.warn, 0.06) : Qt.alpha(Th.bg2, 0.55)
          border.width: 1; border.color: amber ? Qt.alpha(Th.warn, 0.45) : Th.fa(0.08)
          Column {
            id: ctlCol
            x: 22; y: 17; width: parent.width - 44; spacing: 4
            Row { spacing: 12; height: 24
              Icon { anchors.verticalCenter: parent.verticalCenter; name: pg.locked ? "lock" : "unlock"; size: 17; color: pg.locked ? Th.warn : Th.good }
              PText { anchors.verticalCenter: parent.verticalCenter; width: ctlCol.width - 30; elide: Text.ElideRight; color: Th.fg; px: 13; font.weight: Font.DemiBold; text: pg.ctlTitle } }
            PText { visible: !pg.btOut; width: parent.width; text: Th.t("Change in the Sound tab."); color: Th.mu; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
            Repeater { model: pg.btOut ? pg.ctlRows : []
              KvRow { required property var modelData; required property int index; k: modelData.k; v: modelData.v; first: index === 0 } }
            // headphones: the one button to their page (or the one-time setup) and the one switch that lets this page shape the sound as well
            Item { visible: pg.btOut; width: parent.width; height: 46
              Btn { x: 0; y: 10; h: 32; primary: true; icon: pg.routing ? "headphones" : ""; applyState: pg.applier.state("chain"); applyMsg: pg.applier.msg("chain"); onRetry: pg.applier.retry("chain")
                text: pg.routing ? Th.t("Back to %1 sound").replace("%1", pg.btShort) : (pg.xm4Id !== "" ? Th.t("Change on %1 page").replace("%1", pg.btShort) : Th.t("Set it up"))
                onClicked: { if (pg.routing) pg.chainToggle(); else if (pg.xm4Id !== "") pg.openDevice(pg.xm4Id); else pg.offerSetup() } }
              Tog { accName: Th.t("Shape the sound here as well"); x: parent.width - 38 - 8 - shapeTxt.implicitWidth; y: 12; on: pg.lockInfo.shape; tone: pg.tone; applyState: pg.applier.state("shape"); applyMsg: pg.applier.msg("shape"); onRetry: pg.applier.retry("shape"); onToggled: pg.setShape(!pg.lockInfo.shape) }
              PText { id: shapeTxt; anchors.right: parent.right; y: 14; text: Th.t("Shape the sound here as well"); color: pg.lockInfo.shape ? Th.fg : Th.mu; px: 12.5; font.weight: Font.Normal } }
            // the sound card's own jack and port: only while the output in use is the card (never Bluetooth)
            Item { visible: pg.cardOut && !!pg.st && !!pg.st.jack; width: parent.width; height: 40
              Rectangle { width: parent.width; height: 1; color: Th.fa(0.06) }
              Chip { y: 6; h: 28; icon: "headphones"; text: pg.plugged ? Th.t("Headphones plugged in") : Th.t("Nothing in the headphone jack"); tone: pg.plugged ? Th.good : Th.mu; tinted: pg.plugged }
              Tog { accName: Th.t("Auto-switch on jack"); x: parent.width - 38 - 8 - autoTxt.implicitWidth; y: 9; on: pg.autoSw; tone: pg.tone; applyState: pg.applier.state("auto"); applyMsg: pg.applier.msg("auto"); onRetry: pg.applier.retry("auto"); onToggled: pg.toggleAuto() }
              PText { id: autoTxt; anchors.right: parent.right; y: 11; text: Th.t("Auto-switch on jack"); color: pg.autoSw ? Th.fg : Th.mu; px: 12.5; font.weight: Font.Normal } }
            Item { visible: pg.cardOut; width: parent.width; height: 40
              Rectangle { width: parent.width; height: 1; color: Th.fa(0.06) }
              PText { y: 13; text: Th.t("Port"); color: Th.mu; px: 13; font.weight: Font.Normal }
              Btn { x: 100; y: 5; h: 30; icon: "monitor"; text: Th.t("Speakers (Line Out)"); primary: !!pg.alc && pg.alc.active_port === "analog-output-lineout"
                applyState: pg.portMark === "analog-output-lineout" ? pg.applier.state("port") : ""; applyMsg: pg.applier.msg("port"); onRetry: pg.applier.retry("port")
                onClicked: pg.setPort("analog-output-lineout", Th.t("Speakers (Line Out)")) }
              Btn { x: 100 + 196; y: 5; h: 30; icon: "headphones"; text: Th.t("Headphones"); primary: !!pg.alc && pg.alc.active_port === "analog-output-headphones"
                applyState: pg.portMark === "analog-output-headphones" ? pg.applier.state("port") : ""; applyMsg: pg.applier.msg("port"); onRetry: pg.applier.retry("port")
                enabledState: pg.plugged
                onClicked: pg.setPort("analog-output-headphones", Th.t("Headphones")) } }
          }
        }
        Item { visible: !!pg.st; width: 1; height: 8 }
        SecHead { visible: !!pg.st; width: parent.width; text: Th.t("SWITCH OUTPUT") }
        Column {
          width: parent.width; spacing: 8
          Repeater {
            model: pg.sinks.filter(x => !x.chain)
            Rectangle {
              id: sr
              required property var modelData
              readonly property bool here: modelData.default || pg.isEnd(modelData)
              readonly property string photo: pg.photoFor(modelData.label)
              width: pg.rw; height: 48; radius: 12
              color: here ? Qt.alpha(pg.tone, 0.08) : (rowM.containsMouse ? Th.fa(0.05) : Qt.alpha(Th.bg2, 0.55))
              border.width: 1; border.color: here ? Qt.alpha(pg.tone, 0.35) : Th.fa(0.07)
              Rectangle { x: 9; y: 6; width: 36; height: 36; radius: 9; color: Th.fa(0.05)
                Icon { visible: sr.photo === ""; anchors.centerIn: parent; name: pg.sinkIcon(sr.modelData); size: 16; color: sr.here ? pg.tone : Th.mu }
                DevicePhoto { objectName: "thumbArt"; visible: sr.photo !== ""; source: sr.photo !== "" ? Th.asset(sr.photo) : ""; tint: pg.tone; sourceHeight: 96
                  readonly property real fit: pg.artFit(implicitWidth, implicitHeight, opW, opH, 30, 30)
                  width: implicitWidth * fit; height: implicitHeight * fit
                  x: (parent.width - width * (opBox[0] + opBox[2])) / 2; y: (parent.height - height * (opBox[1] + opBox[3])) / 2 } }
              PText { x: 58; y: 7; width: parent.width - 58 - 150; text: modelData.label; color: sr.here ? Th.fg : Th.fg2; px: 13.5; font.weight: Font.DemiBold; elide: Text.ElideRight }
              PText { x: 58; y: 26; width: parent.width - 58 - 150; text: pg.kindText(modelData, false) + " · " + modelData.vol + " %" + (modelData.mute ? " · " + Th.t("Muted") : ""); color: Th.dim; px: 11.5; font.weight: Font.Normal; elide: Text.ElideRight }
              ApplyMark { state: sr.modelData.name === pg.useMark ? pg.applier.state("use") : ""; message: pg.applier.msg("use"); radius: 12; onRetry: pg.applier.retry("use") }
              Hit { name: sr.modelData.label; role: Accessible.RadioButton; checked: sr.here; id: rowM; anchors.fill: parent; hoverEnabled: true; enabled: !sr.here; cursorShape: Qt.PointingHandCursor; onClicked: pg.useSink(sr.modelData) }
              Chip { visible: sr.here; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; h: 26; icon: "check"; text: Th.t("In use"); tone: pg.tone; tinted: true }
                            Btn { visible: !sr.here; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; h: 28; text: Th.t("Use"); onClicked: pg.useSink(sr.modelData) }
            }
          }
        }
      }
    },

    // ===== Sound =====
    Item {
      id: soundTab
      visible: pg.tab === 1
      // left: the EQ (read only while the headphones own the sound), then the banner or the chain controls
      Item {
        id: eqHead
        x: pg.padX; y: pg.topY + pg.mastH; width: pg.eqW; height: 26
        SecHead { y: 5; width: 300; text: pg.locked ? Th.t("EQ ON THE HEADPHONES") : Th.t("EQUALISER") }
        Chip { visible: pg.locked; anchors.right: parent.right; h: 26; icon: "lock"; text: Th.t("Read only"); tone: Th.warn; tinted: true }
        Tog { accName: Th.t("EQUALISER"); id: eqTog; visible: !pg.locked && !!pg.chain; anchors.right: parent.right; y: 2; on: !!pg.vv("eq_on"); tone: pg.tone; enabled: pg.routing && !pg.eqBypassed; opacity: pg.routing && !pg.eqBypassed ? 1 : 0.4
          applyState: pg.applier.state("v:eq_on"); applyMsg: pg.applier.msg("v:eq_on"); onRetry: pg.applier.retry("v:eq_on")
          onToggled: pg.vset("eq_on", !pg.vv("eq_on"), true) }
        Chip { visible: !pg.locked && pg.presetWant === "" && pg.routing && !!pg.chain; anchors.right: eqTog.left; anchors.rightMargin: 10; h: 26; text: pg.presetIdx < 0 ? Th.t("Custom") : pg.presetName(pg.effPreset); tone: pg.tone; tinted: true }
        Chip { visible: !pg.locked && pg.presetWant !== ""; anchors.right: eqTog.left; anchors.rightMargin: 10; h: 26; text: Th.t("Applying…"); tone: pg.tone; tinted: true
          SequentialAnimation on opacity { running: pg.presetWant !== "" && parent.visible; loops: Animation.Infinite; NumberAnimation { to: 0.45; duration: 450 } NumberAnimation { to: 1; duration: 450 } } }
      }
      PText { visible: !pg.chain; x: pg.padX; y: pg.topY + pg.mastH + 40; text: Th.t("Reading the audio…"); color: Th.dim; px: 12; font.weight: Font.Normal }
      Rectangle {
        id: eqBox
        visible: !!pg.chain
        x: pg.padX; y: pg.topY + pg.mastH + 34; width: pg.eqW; height: pg.eqH; radius: 14
        color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
        // Bluetooth output: the headphones use their own EQ, the chain builds no EQ nodes
        EqBox {
          anchors.fill: parent; header: false; color: "transparent"; border.width: 0
          visible: !pg.locked || !pg.hpEq
          enabled: pg.routing && !pg.eqBypassed && !pg.locked; opacity: pg.routing && !pg.eqBypassed && !pg.locked ? 1 : 0.4
          tone: pg.tone; bands: pg.bandSpec; sig: pg.eqSig; resp: pg.eqResp; eqOn: !!pg.vv("eq_on")
          gains: [pg.vv("eq0"), pg.vv("eq1"), pg.vv("eq2"), pg.vv("eq3"), pg.vv("eq4")]
          onBandEdited: function(i, v) { pg.vset("eq" + i, v, false); if (!pg.vv("eq_on")) pg.vset("eq_on", true, false) }
          onReleased: pg.vFlush()
          readonly property var ks: ["eq0", "eq1", "eq2", "eq3", "eq4"]
          applyState: pg.vGroup(ks); applyMsg: Th.t("Not saved"); onRetry: pg.vRetry(ks)
        }
        // locked and the headphones answered: THEIR EQ, read only (bass and 5 bands, as the headset reports them)
        Item {
          id: hpBox
          visible: pg.locked && pg.hpEq; anchors.fill: parent; opacity: 0.85
          readonly property real ch: height - 80          // curve area, as in EqBox: starts at y 20
          readonly property real zy: 20 + ch / 2          // the 0 dB line
          Rectangle { x: 24; y: hpBox.zy; width: parent.width - 48; height: 1; color: Th.fa(0.22) }
          Repeater {
            model: pg.hpEq ? pg.hpEq : []
            Item {
              required property var modelData
              required property int index
              readonly property real cx: 24 + (eqBox.width - 48) * (index + 0.5) / 6
              readonly property real gy: hpBox.zy - modelData.g / 10 * hpBox.ch / 2
              Rectangle { x: parent.cx - 0.5; y: 20; width: 1; height: hpBox.ch; color: Th.fa(0.1) }
              Rectangle { x: parent.cx - 0.5; y: modelData.g >= 0 ? parent.gy : hpBox.zy; width: 1; height: Math.abs(modelData.g) / 10 * hpBox.ch / 2; color: Qt.alpha(Th.warn, 0.55) }
              Rectangle { x: parent.cx - 7; y: parent.gy - 7; width: 14; height: 14; radius: 7; color: Th.fg2; border.width: Th.knobBw; border.color: Th.knobEdge }
              PText { x: parent.cx - 32; y: 20 + hpBox.ch + 12; width: 64; horizontalAlignment: Text.AlignHCenter; text: modelData.f; color: Th.dim; mono: true; px: 11; font.weight: Font.Normal }
              PText { x: parent.cx - 32; y: 20 + hpBox.ch + 28; width: 64; horizontalAlignment: Text.AlignHCenter; text: (modelData.g > 0 ? "+" : "") + modelData.g.toFixed(1); color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
            }
          }
        }
        // a click on the locked EQ asks the same question as a locked preset
        MouseArea { /* a11y: covers the page while the voice chain is locked and asks to reshape; the "Shape here" button is the keyboard way */ anchors.fill: parent; enabled: pg.locked; cursorShape: Qt.ArrowCursor; onClicked: pg.askShape(null) }
      }

      // locked: the banner (what, why, the page, the one switch)
      Rectangle {
        visible: !!pg.chain && pg.locked
        x: pg.padX; y: pg.topY + pg.mastH + 34 + pg.eqH + 16; width: pg.eqW; height: 92; radius: 14
        color: Qt.alpha(Th.warn, 0.06); border.width: 1; border.color: Qt.alpha(Th.warn, 0.45)
        Icon { x: 20; y: 20; name: "lock"; size: 18; color: Th.warn }
        PText { x: 54; y: 14; width: parent.width - 54 - 230; text: Th.t("Sound is set on the headphones"); color: Th.fg; px: 13.5; font.weight: Font.DemiBold; elide: Text.ElideRight }
        PText { x: 54; y: 36; width: parent.width - 54 - 230; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.mu; px: 12.5; font.weight: Font.Normal
          text: Th.t("The %1 apply their own EQ and sound mode. Rigset does not add a second one on top.").replace("%1", pg.btName) }
        Btn { anchors.right: parent.right; anchors.rightMargin: 18; y: 14; h: 32; applyState: pg.xm4Id === "" ? ap.state("offer") : ""; applyMsg: ap.msg("offer"); onRetry: ap.retry("offer"); icon: pg.xm4Id !== "" ? "external" : ""; text: pg.xm4Id !== "" ? Th.t("Open %1 page").replace("%1", pg.btShort) : Th.t("Set it up")
          onClicked: { if (pg.xm4Id !== "") pg.openDevice(pg.xm4Id); else pg.offerSetup() } }
        Tog { accName: Th.t("Shape the sound here as well"); anchors.right: shapeTxt2.left; anchors.rightMargin: 8; y: 58; on: pg.lockInfo.shape; tone: pg.tone; applyState: pg.applier.state("shape"); applyMsg: pg.applier.msg("shape"); onRetry: pg.applier.retry("shape"); onToggled: pg.setShape(!pg.lockInfo.shape) }
        PText { id: shapeTxt2; anchors.right: parent.right; anchors.rightMargin: 18; y: 60; text: Th.t("Shape the sound here as well"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      }

      // unlocked: the master switch comes first (it gates everything below), then the EQ, then the four sliders
      ChainMaster {
        id: chainMaster
        visible: !!pg.chain && !pg.locked
        card: true; x: pg.padX; y: pg.topY; width: pg.eqW
        on: pg.routing; tone: pg.tone; device: pg.tgt ? pg.tgt.label : Th.t("the output")
        onText: pg.shownOut ? pg.shownOut.label : ""
        applyState: pg.applier.state("chain"); applyMsg: pg.applier.msg("chain"); onRetry: pg.applier.retry("chain"); onToggled: pg.chainToggle()
      }
      PText {
        visible: !!pg.chain && !pg.locked && pg.lv2Missing; x: pg.padX; y: pg.topY + pg.mastH + 34 + pg.eqH + 6; width: pg.eqW; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2
        text: Th.t("Optional: the soft limiter needs one package, lsp-plugins-lv2. Without it the limiter is a hard clamp.")
        color: Th.warn; px: 12; font.weight: Font.Normal
      }
      Rectangle {
        visible: !!pg.chain && !pg.locked
        x: pg.padX; y: pg.topY + pg.mastH + 34 + pg.eqH + 14 + (pg.lv2Missing ? 34 : 0); width: pg.eqW; height: 2 * 54 + 3 * 14 + 8; radius: 14
        color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
        enabled: pg.routing
        Repeater {
          model: pg.chain ? pg.soundRows : []
          SCell {
            required property var modelData
            x: 24 + modelData.c * (346 + 10); y: 18 + modelData.r * (54 + 14)
            label: modelData.l; tk: modelData.tk || ""; a: modelData.a
          }
        }
      }

      // right: presets, one per row (the same five the 1-5 keys pick)
      SecHead { x: pg.px2; y: pg.topY + pg.mastH + 5; width: pg.pw; text: Th.t("PRESETS") }
      Column {
        visible: !!pg.chain
        x: pg.px2; y: pg.topY + pg.mastH + 34; width: pg.pw; spacing: 12
        Repeater {
          model: pg.presets
          Rectangle {
            required property string modelData
            required property int index
            readonly property bool sel: pg.valIdx === index
            width: pg.pw; height: pg.presetH; radius: 12
            opacity: pg.locked || !pg.routing ? 0.45 : 1
            color: sel ? Qt.alpha(pg.tone, Th.light ? 0.16 : 0.22) : (pm.containsMouse ? Th.fa(0.05) : Qt.alpha(Th.bg2, 0.55))
            border.width: sel ? 2 : 1; border.color: sel ? pg.tone : Th.fa(0.07)
            Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; name: pg.presetIcons[modelData] || "dpi"; size: 15; color: sel ? pg.tone : Th.mu }
            PText { x: 44; anchors.verticalCenter: parent.verticalCenter; text: pg.presetName(modelData); color: sel ? Th.fg : Th.fg2; px: 13.5; font.weight: sel ? Font.DemiBold : Font.Normal }
            PText { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; text: String(index + 1); color: Th.dim; mono: true; px: 11; font.weight: Font.Normal }
            ApplyMark { state: modelData === pg.presetMark ? pg.applier.state("preset") : ""; message: pg.applier.msg("preset"); radius: 12; onRetry: pg.applier.retry("preset") }
            Hit { name: pg.presetName(modelData); role: Accessible.RadioButton; checked: parent.sel; id: pm; anchors.fill: parent; enabled: pg.locked || pg.routing; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.voicePreset(modelData) }
          }
        }
      }
    }
    ]
  }

  // ---- confirm card (default answer: nothing happens; a click outside or any key closes it)
  Rectangle { visible: pg.askOpen; anchors.fill: parent; z: 99; color: Qt.rgba(0, 0, 0, 0.4)
    MouseArea { /* a11y: closes the ask sheet by a click outside it; Esc closes it from the keyboard */ anchors.fill: parent; onClicked: pg.askOpen = false } }
  Rectangle {
    visible: pg.askOpen; z: 100; x: 264; y: 250; width: 600; height: 156; radius: 16
    color: Th.bg1; border.width: 1; border.color: Qt.alpha(pg.tone, 0.45)
    MouseArea { /* a11y: swallows clicks behind the ask sheet */ anchors.fill: parent }
    Icon { x: 22; y: 22; name: "headphones"; size: 18; color: pg.tone }
    PText { x: 54; y: 20; width: 520; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 3; color: Th.fg; px: 14; font.weight: Font.DemiBold
      text: Th.t("Everything plays through %1 with its own sound settings. Shape the sound here as well?").replace("%1", pg.btName) }
    Btn { x: 54; y: 100; h: 34; icon: "headphones"; text: Th.t("Open %1 settings").replace("%1", pg.btName); visible: pg.xm4Id !== ""; onClicked: { pg.askOpen = false; pg.openDevice(pg.xm4Id) } }
    Btn { anchors.right: parent.right; anchors.rightMargin: 22; y: 100; h: 34; icon: "dpi"; text: Th.t("Shape here"); primary: true; onClicked: pg.shapeHere() }
  }
}
