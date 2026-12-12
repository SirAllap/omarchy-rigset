import QtQuick
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import qs.Commons
import "../js/devpage.js" as DP
import "../js/modetone.js" as MT

// Blue Yeti Nano page, same 1128 x 748 card as the G PRO and the Q3: photo stage on
// the left with the voice-profile switcher (keys 1-4), tabs and a big headline on
// the right. Tabs: Input (ALSA hardware gain, mute, headphones, live level),
// Profiles (PipeWire voice sources, start with the computer), Device.
// Everything shown is real: ALSA and yeti-ctl for the controls, PipeWire (wpctl) for the
// profiles. Nothing polls; the level meter runs only while this page is on the Input tab
// and the panel is open (Auto mode: the page only watches the json of the yeti-autogain unit). The Nano has no sidetone, polar pattern or LED control: none is shown.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  // one colour per profile, the same four accents as the PRO X profiles (Voice, Gaming, Streaming, Natural)
  readonly property int modeIdx: MT.yetiIdx(effKey)   // custom / unknown: no mode colour
  readonly property color tone: modeIdx >= 0 ? Th.modeTone(modeIdx) : Th.acc(0)   // Custom keeps the page accent, only the chip says Custom
  readonly property var tabs: [
    { ic: "mic", n: "Input" }, { ic: "layers", n: "Profiles" }, { ic: "dpi", n: "Voice" }, { ic: "eye", n: "Check" }, { ic: "chip", n: "Device" }
  ]
  readonly property int checkTab: 3
  readonly property int infoTab: 4
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  readonly property bool blockKeys: false
  // 1-4 pick a voice profile, M mutes the mic, A switches Auto/Manual gain
  function key(k) {
    if (k >= "1" && k <= "4") useProfile(profs[parseInt(k) - 1])
    else if (k === "m" || k === "M") toggleMute()
    else if (k === "a" || k === "A") setAuto(!autoShown)
  }
  readonly property string helper: Th.helper("yeti-ctl")
  readonly property string eid: e.id || ""

  // ---- state, read when the page opens
  property var store: null       // the shell store (MicMute writes micMuted there from the level stream, on every tab)
  readonly property bool shellMuted: !!store && store.micMuted
  property var st: null          // last yeti-ctl answer: mic, pcm, profiles, unit, usb
  property string err: ""
  property var ids: ({ voz: -1, juego: -1, stream: -1, nat: -1 })
  property string defName: ""
  property string natName: ""
  readonly property var mic: st ? st.mic : null
  readonly property var pcm: st ? st.pcm : null
  readonly property var unit: st ? st.unit : null
  readonly property var chain: st ? st.profiles : []
  readonly property bool micMuted: !!mic && !(want.mic_on !== undefined ? want.mic_on : mic.on)
  // the front-knob mute is not reported over USB; the mic then sends exact digital silence (-120), while a live
  // room never goes below about -60, so "silent" with the PC mute off means muted at the knob
  readonly property bool knobMuted: live && !micMuted && lv.verdict === "silent"
  readonly property bool hpMuted: !!pcm && !(want.hp_on !== undefined ? want.hp_on : pcm.on)
  readonly property int gain: mic ? (want.gain !== undefined ? want.gain : mic.val) : -1
  readonly property int hp: pcm ? (want.hp !== undefined ? want.hp : pcm.val) : -1
  readonly property bool hpOut: want.hpout !== undefined ? want.hpout : !!(st && st.hpout && st.hpout.default)
  function setHpOut(on) {
    send("hpout", ["hpout", on ? "on" : "off"], { hpout: on }, function() { pg.setHpOut(on) }, function(r) {
      if (pg.st) { const s = Object.assign({}, pg.st); s.hpout = r; pg.st = s }
    })
  }
  readonly property bool autostart: !!unit && unit.file && (want.autostart !== undefined ? want.autostart : unit.enabled)

  readonly property var profs: [
    { key: "voz", n: "Voice", d: "Discord, clean voice", ic: "mic" },
    { key: "juego", n: "Gaming", d: "Loud room, noise cut", ic: "swords" },
    { key: "stream", n: "Streaming", d: "Broadcast, fuller sound", ic: "play" },
    { key: "natural", n: "Natural", d: "Almost raw: only a high-pass", ic: "shield" }
  ]
  readonly property var nodeOf: ({ voz: "yeti_voz", juego: "yeti_juego", stream: "yeti_stream" })
  // conf entry of a profile, from yeti-ctl (generated from yeti-profiles.conf)
  function confOf(key) { return chain.find(c => c.node === nodeOf[key]) || null }
  function vTags(params) {
    const v = params || vp, t = []
    if (v.hpf_on) t.push("HP " + Math.round(v.hpf_freq) + " Hz")
    if (v.nr_on) t.push("RNNoise " + Math.round(v.nr_vad) + " %")
    if (v.gate_on) t.push("Gate " + Math.round(v.gate_thr) + " dB")
    if (v.comp_on) t.push("Comp " + v.comp_ratio + ":1")
    if (v.eq_on) t.push("EQ")
    return t.length ? t.join(" · ") : Th.t("No processing")
  }
  readonly property var nameOfKey: ({ voz: "Voice", juego: "Gaming", stream: "Streaming", natural: "Natural" })
  function tagsOf(key) {
    // each profile card shows its own preset (all of them set the one Rigset Voice chain)
    const pp = vs && vs.preset_params ? vs.preset_params[nameOfKey[key]] : null
    if (pp) return vTags(pp)
    if (defName === "rigset_voice") return vTags()
    const c = confOf(key); return key === "natural" ? Th.t("Raw source · no processing") : (c ? (c.parts ? c.parts.map(partTag) : c.tags).join(" · ") : "–") }
  // the helper sends stable ids + numbers (parts); the tag text is built here so it translates ("tags" stays as the English fallback)
  function partTag(p) {
    const f = p.freq, k = f >= 1000 ? (f / 1000).toFixed(1).replace(/\.0$/, "") : String(f), u = f >= 1000 ? " kHz" : " Hz", g = (p.gain >= 0 ? "+" : "") + p.gain
    switch (p.id) {
    case "rnnoise": return Th.t("tag.rnnoise").replace("%1", Math.round(p.vad))
    case "bq_highpass": return Th.t("tag.hp").replace("%1", String(f))
    case "bq_lowpass": return Th.t("tag.lp").replace("%1", k + u)
    case "bq_peaking": return Th.t("tag.presence").replace("%1", g)
    case "bq_lowshelf": return Th.t("tag.warm").replace("%1", g)
    case "bq_highshelf": return Th.t("tag.air").replace("%1", g)
    default: return p.id }
  }
  function profAvail(p) { return DP.profileAvailable(ids, p.key, !!vs) }
  function idFor(p) { const v = ids[p.key === "natural" ? "nat" : p.key]; return v === undefined ? -1 : v }
  // the profiles 1-4 are presets of the one Rigset Voice chain; a hand edit makes it "custom"
  readonly property var keyOfPreset: ({ Voice: "voz", Gaming: "juego", Streaming: "stream", Natural: "natural" })
  readonly property string curKey: defName === "rigset_voice" ? (keyOfPreset[vs ? vs.preset : ""] || "custom") : DP.keyFor(defName)
  // the pick shows at once; the real default input catches up when wpctl and the status read are done
  property string keyWant: ""
  readonly property string effKey: keyWant !== "" ? keyWant : curKey
  onCurKeyChanged: if (curKey === keyWant) keyWant = ""
  Timer { id: keyWantTimer; interval: 6000; onTriggered: pg.keyWant = "" }
  property string presetWant: ""
  readonly property var curProf: profs.find(p => p.key === curKey) || null
  // profile shown in the chain panel: the card under the pointer, else the default input
  property string peek: ""
  readonly property string shownKey: peek !== "" ? peek : (curKey !== "" ? curKey : "voz")
  readonly property var shownProf: profs.find(p => p.key === shownKey) || profs[0]
  readonly property var shownConf: confOf(shownKey)
  readonly property bool voicesUp: voiceOn || ids.voz >= 0 || ids.juego >= 0 || ids.stream >= 0

  onActiveChanged: if (active) refresh()
  onTabChanged: { if (tab !== checkTab) stopClip(); if (tab !== 1 && listen !== "") setListen(""); if (active && tab !== checkTab) refresh() }   // what changed outside (default input, voice chain, unplug) shows when you come back to a tab
  onEidChanged: { tab = 0; if (active) refresh() }
  function refresh() { run(["read"], function(r) { pg.accept(r) }); if (!statusProc.running) statusProc.running = true; voiceRefresh() }
  function accept(r) { if (r.ok) { pg.err = ""; pg.st = r; if (r.auto) pg.autoOn = !!r.auto.active; if (r.knob) { pg.knobMode = r.knob.mode; pg.knobFile = r.knob.file || "" } }
    else { pg.err = Th.err(r); if (!r.mic) pg.st = null } }   // the card is gone (unplugged): stop showing its last gain

  // ---- helper: one lane per helper file (HelperLanes), one request in flight
  HelperQueue { id: hq; helper: pg.helper }
  function run(args, done) { hq.run(args, done) }
  // ---- the applying state of each control (ApplyState / ApplyMark). A click shows its value and the "applying" mark in the same
  // frame (want = what the control shows until the helper answers); the answer turns the mark to Saved, or reverts the value (Not saved).
  ApplyState { id: ap }
  property alias applier: ap
  property var want: ({})
  property var seq: ({})
  function send(key, args, w, again, onOk) {
    const n = seq[key] = (seq[key] || 0) + 1
    if (w) want = Object.assign({}, want, w)
    ap.begin(key, again)
    run(args, function(r) {
      if (r.ok && onOk) onOk(r)
      if (seq[key] !== n) return                      // a newer click on this control owns the mark
      if (w) { const x = Object.assign({}, pg.want); for (const k in w) delete x[k]; pg.want = x }
      if (r.ok) ap.ok(key); else { pg.err = Th.err(r); ap.fail(key, pg.err) }
    })
  }
  readonly property int profIdx: profs.findIndex(p => p.key === effKey)
  // every write: yeti-ctl answers with the fresh state, so the page re-reads what the card really holds
  function write(key, args, w) {
    send(key, args, w, function() { pg.write(key, args, w) }, function(r) { pg.accept(r) })
  }
  function setGain(v) { if (v !== gain) write("gain", ["gain", v], { gain: v }) }
  function toggleMute() {
    if (knobMuted) { ap.begin("mute", function() { pg.toggleMute() }); ap.fail("mute", Th.t("Muted with the knob: press the knob to switch it on")); return }
    if (mic) write("mute", ["mute", micMuted ? "off" : "on"], { mic_on: micMuted })
  }
  function setHp(v) { if (v !== hp) write("hp", ["hp", v], { hp: v }) }
  function toggleHpMute() { if (pcm) write("hpmute", ["hpmute", hpMuted ? "off" : "on"], { hp_on: hpMuted }) }
  function toggleAutostart() { if (unit) write("autostart", ["autostart", autostart ? "off" : "on"], { autostart: !autostart }) }

  // ---- PipeWire: node ids, default input, raw source name (async, read on activation)
  Process {
    id: statusProc
    command: ["wpctl", "status"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      pg.ids = DP.parseStatus(text)
      if (!defProc.running) defProc.running = true
      if (pg.ids.nat >= 0) { natProc.command = ["wpctl", "inspect", String(pg.ids.nat)]; if (!natProc.running) natProc.running = true }
    } }
  }
  Process {
    id: defProc
    command: ["wpctl", "inspect", "@DEFAULT_AUDIO_SOURCE@"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: pg.defName = DP.parseNodeName(text) }
  }
  Process {
    id: natProc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: pg.natName = DP.parseNodeName(text) }
  }
  // profile = default input; only the unit's own sources (or the raw Yeti source) are ever selected
  Process { id: setProc; onExited: { if (!statusProc.running) statusProc.running = true } }
  Timer { id: relistenT; interval: 1500; onTriggered: if (pg.listen === "" && pg.relisten !== "") { pg.setListen(pg.relisten); pg.relisten = "" } }
  property string relisten: ""
  function useProfile(p) {
    if (listen !== "") { relisten = listen; setListen(""); relistenT.restart() }
    keyWant = p.key; keyWantTimer.restart()
    const i = profs.findIndex(x => x.key === p.key)
    presetWant = p.n
    profMark = p.key
    const n = seq.profile = (seq.profile || 0) + 1
    ap.begin("profile", function() { pg.useProfile(p) })
    const bad = function(r) { if (seq.profile !== n) return; pg.presetWant = ""; pg.keyWant = ""; pg.err = Th.err(r); ap.fail("profile", pg.err) }
    run(["voice", "preset", p.n], function(r) {
      if (!r.ok) { bad(r); return }
      pg.vs = r
      run(["voice", "default"], function(d) {
        if (d.ok) { pg.defName = "rigset_voice"; if (!statusProc.running) statusProc.running = true }
        if (seq.profile !== n) return
        pg.presetWant = ""
        if (d.ok) ap.ok("profile"); else bad(d)
      })
    })
  }
  property string profMark: ""         // the profile card that carries the applying / saved mark

  // ---- live input level: yeti-ctl monitor (pw-record of the RAW source -> analyser), ~10 json lines/s.
  // Manual mode: the page runs the monitor itself, only while the Input tab is on screen with the panel open.
  // Auto mode: the transient unit yeti-autogain measures and drives the gain; the page only watches its json.
  readonly property bool meterOn: active && tab === 0 && natName !== "" && st !== null
  property var lv: null          // last analyser json
  property double lvRx: 0
  property bool stale: false
  property real lvl: -120        // peak bar, falls by itself
  property real rmsLvl: -120
  property real pk: -120         // peak-hold tick
  property int clipBase: -1      // clip_total seen when the page opened; the lamp latches above it
  property bool autoOn: false
  property string knobMode: "volume"   // front knob: "volume" = PC output volume, "gain" = ALSA Mic gain (unit yeti-knob)
  property string knobFile: ""         // yeti-knob.json, written by the unit on every knob step
  readonly property bool live: !!lv && !stale
  readonly property real pwVol: lv && lv.pw ? lv.pw.vol : -1
  readonly property bool pwHigh: pwVol > 1.005
  // ONE clip line: the lamp (click resets it) and this text; "last minute" only shows when it is not zero
  readonly property string clipText: clipLamp ? "CLIP" : (!live || lv.clips_10m === 0 ? Th.t("No clips in the last 10 min")
    : Th.tn(lv.clips_10m, "%1 clip in the last 10 min", "%1 clips in the last 10 min") + (lv.clips_60s > 0 ? " · " + String(lv.clips_60s) + " " + Th.t("in the last minute") : ""))
  readonly property bool clipLamp: live && clipBase >= 0 && lv.clip_total > clipBase
  readonly property string vkey: !live ? "off" : (micMuted ? "muted" : lv.verdict)
  readonly property var vmap: ({
    clipping: { t: "Clipping", c: Th.urgent }, hot: { t: "Too hot", c: Th.warn }, good: { t: "Good", c: Th.good },
    quiet: { t: "Too quiet", c: Th.warn }, silent: { t: "Knob muted", c: Th.urgent }, floor: { t: "Gain at 0", c: Th.warn }, idle: { t: "Listening", c: Th.mu },
    muted: { t: "Mic muted", c: Th.urgent }, off: { t: "No data", c: Th.mu } })
  readonly property var vinfo: vmap[vkey]
  readonly property string advice: adviceText()
  onMeterOnChanged: { lv = null; lvl = -120; rmsLvl = -120; pk = -120; clipBase = -1; stale = false }
  function adviceText() {
    if (!live) return Th.t("Waiting for the level monitor.")
    if (micMuted) return Th.t("The mic is muted here. Press M to switch it on.")
    const s = lv.suggest_gain, g = gain
    const lower = Th.t("Lower gain to") + " " + (s !== null && s < g ? s : Math.max(0, g - 2)) + " dB."
    switch (lv.verdict) {
    case "clipping":
      if (pwHigh) return Th.t("PipeWire volume is over 100 %: set it to 100 % first.")
      return g <= 0 ? Th.t("Gain is already 0 dB. Speak further from the mic or lower the volume in the app.") : lower
    case "hot": return Th.t("Peaks are close to clipping.") + " " + lower
    case "quiet": return g >= 33 ? Th.t("Gain is at the maximum. Move closer to the mic.") : Th.t("Raise gain to") + " " + (s !== null && s > g ? s : g + 2) + " dB."
    case "floor": return Th.t("Mic gain is at 0, so the signal is silent. Raise the gain.")
    case "silent": return Th.t("Muted with the front knob (red ring). Press the knob to switch it on.")
    case "good": return pwHigh ? Th.t("PipeWire volume is over 100 %: set it to 100 %.") : Th.t("Level is fine. Keep it here.")
    }
    return Th.t("Speak normally for a few seconds to measure.")
  }
  function onLevel(line) {
    let o
    try { o = typeof line === "string" ? JSON.parse(line) : line } catch (x) { return }
    if (!o || !o.ok || o.peak_db === undefined) return
    lv = o; lvRx = Date.now(); stale = false
    lvl = o.peak_db > lvl ? o.peak_db : Math.max(o.peak_db, lvl - 3)
    rmsLvl = o.rms_db > rmsLvl ? o.rms_db : Math.max(o.rms_db, rmsLvl - 1.5)
    pk = o.hold_db
    if (clipBase < 0 || o.clip_total < clipBase) clipBase = o.clip_total
    // auto gain moved the ALSA gain: follow it, unless our own write is pending (the slider drag keeps its own value)
    if (o.alsa && o.alsa.val >= 0 && st && st.mic && want.gain === undefined && o.alsa.val !== st.mic.val) {
      const s = Object.assign({}, st)
      s.mic = Object.assign({}, st.mic, { val: o.alsa.val, db: o.alsa.val })
      st = s
    }
    // the mic switch moved elsewhere (alsamixer, another app): follow it, unless our own mute click is pending
    if (o.alsa && typeof o.alsa.on === "boolean" && st && st.mic && want.mic_on === undefined && o.alsa.on !== st.mic.on) {
      const s = Object.assign({}, st)
      s.mic = Object.assign({}, st.mic, { on: o.alsa.on })
      st = s
    }
  }
  Process {
    id: monProc
    running: pg.meterOn && !pg.autoOn
    command: [pg.helper, "monitor", "--stdout", "--source", pg.natName]
    stdout: SplitParser { onRead: function(line) { pg.onLevel(line) } }
  }
  Process {
    id: watchProc
    running: pg.meterOn && pg.autoOn
    command: [pg.helper, "watch"]
    stdout: SplitParser { onRead: function(line) { pg.onLevel(line) } }
  }
  // no line for 3.5 s: the monitor or the auto unit stopped, or the mic was unplugged: read the real state again
  onStaleChanged: if (stale && active) refresh()
  Timer { running: pg.meterOn; interval: 1000; repeat: true; onTriggered: pg.stale = Date.now() - pg.lvRx > 3500 }

  // auto mode = the user unit yeti-autogain (started and stopped by yeti-ctl auto on|off)
  // compare with the last requested mode, not the confirmed one: starting or stopping the unit takes a few
  // seconds, and a second click in that window must not be dropped
  readonly property bool autoShown: want.auto !== undefined ? want.auto : autoOn
  function setAuto(on) {
    if (on === autoShown) return
    send("auto", ["auto", on ? "on" : "off"], { auto: on }, function() { pg.setAuto(on) }, function(r) { pg.autoOn = !!r.active })
  }
  // ---- sound check (yeti-ctl check run: records raw + what the apps get, measures, renders Discord / bad-Meet)
  property string ckStage: ""          // "" | recording | analysing | done | error
  property var ck: null
  property real ckT0: 0
  property real ckNow: 0
  property string ckPlaying: ""
  // the check turns into changes: plan from yeti-ctl (louder to about -18 LUFS, the tone to its filter...), one click applies
  // them to the Rigset Voice chain, which then reads Custom
  readonly property var ckPlan: ck && ck.plan && ck.plan.why && ck.plan.why.length ? ck.plan : null
  property bool ckFixed: false
  onCkChanged: ckFixed = false
  // the profile named here is the real one now (a preset picked after the fix replaces the Custom chain)
  readonly property string ckProfName: profIdx >= 0 ? Th.t(profs[profIdx].n) : Th.t("Custom")
  readonly property string ckFixText: ckFixed ? (effKey === "custom" ? Th.t("Applied to your voice. It is now your Custom profile: check again to hear the difference.")
      : Th.t("Applied to your voice earlier. Your profile now is %1: check again to hear it.").arg(ckProfName))
    : (ckPlan ? pg.ckHead.s + "\n" + Th.t("Fix:") + " " + ckPlan.why.join(" · ") : pg.ckHead.s) + (ckTake > 0 && ckStage === "done" ? "\n" + Th.t("Take %1 · %2").arg(ckTake).arg(ckAt) : "")
  property int ckTake: 0               // each finished recording is a new take; the stamp shows Check again really measured again
  property string ckAt: ""
  // the last check survives a reload: its result is on disk
  Component.onCompleted: run(["check", "last"], function(r) { if (r.ok && !pg.ck) { pg.ck = r; pg.ckStage = "done"; pg.ckFixed = !!r.fixed } })
  function fixCheck() {
    send("fix", ["check", "fix"], null, function() { pg.fixCheck() }, function(r) {
      pg.ckFixed = true
      if (r.voice && r.voice.params) pg.vs = r.voice
      if (!statusProc.running) statusProc.running = true
    })
  }
  Timer { running: pg.ckStage === "recording" || pg.ckStage === "ready"; interval: 100; repeat: true; onTriggered: pg.ckNow = Date.now() }
  Process {
    id: ckProc
    command: [pg.helper, "check", "run"]
    stdout: SplitParser { onRead: function(line) {
      let o; try { o = JSON.parse(line) } catch (x) { return }
      if (!o.ok) { pg.ckStage = "error"; pg.ck = o; return }
      if (o.stage === "recording") { pg.ckT0 = Date.now(); pg.ckNow = pg.ckT0 }
      if (o.stage === "done") { pg.ck = o; pg.ckTake++; pg.ckAt = Qt.formatTime(new Date(), "HH:mm:ss") }
      pg.ckStage = o.stage
    } }
    onExited: if (pg.ckStage !== "done") pg.ckStage = pg.ck && !pg.ck.ok ? "error" : ""
  }
  // one clip at a time: a click on another clip stops this one and starts that one; a click on the playing one stops it
  property string ckNext: ""
  Process { id: ckPlay; onExited: { pg.ckPlaying = ""; if (pg.ckNext !== "") { const n = pg.ckNext; pg.ckNext = ""; pg.startClip(n) } } }
  // 4 s to read the text first, then 15 s of recording
  Timer { id: ckReadyT; interval: 4000; onTriggered: { pg.ckStage = "recording"; pg.ckT0 = Date.now(); ckProc.running = true } }
  function runCheck() { if (ckProc.running || ckReadyT.running) return; if (listen !== "") setListen(""); ck = null; ckStage = "ready"; ckT0 = Date.now(); ckNow = ckT0; ckReadyT.start() }
  function startClip(n) { if (listen !== "") setListen(""); ckPlaying = n; ckPlay.command = [helper, "check", "play:" + n]; ckPlay.running = true }
  function playCheck(n) {
    if (ckPlay.running) { ckNext = ckPlaying === n ? "" : n; ckPlaying = ckNext; ckPlay.running = false; return }
    startClip(n)
  }
  function ckItem(k) { if (!ck || !ck.verdicts) return null; for (let i = 0; i < ck.verdicts.length; i++) if (ck.verdicts[i].k === k) return ck.verdicts[i]; return null }
  function sevCol(s) { return s === "bad" ? Th.urgent : (s === "warn" ? Th.warn : Th.good) }
  function ckValue(it) {
    if (!it) return "–"
    if (it.k === "volume") return it.v.toFixed(1) + " LUFS"
    if (it.k === "distortion") return it.v + " " + Th.t("clips")
    if (it.k === "cuts") return it.v + " " + Th.t("cuts")
    if (it.k === "noise") return it.v.toFixed(0) + " dB SNR"
    if (it.k === "tone") return Th.t(it.say)
    if (it.k === "filters") { const n = Math.max(0, it.v).toFixed(1); return (n === "0.0" ? "" : "-") + n + " dB " + Th.t("highs") }
    return ""
  }
  function ckSay(it) {
    if (!it) return ""
    const m = {
      "volume:quiet": "Quiet: they will turn you up and hear the noise too. Raise the gain or get closer.",
      "volume:good": "Right level for calls.",
      "volume:loud": "Loud: close to breaking. Lower the gain a little.",
      "distortion:mic": "Broken: the mic itself clips. Lower the gain or move back.",
      "distortion:chain": "Broken after the filters: lower the make-up or output gain.",
      "distortion:clean": "No distortion: you do not sound broken.",
      "cuts:gate": "The gate cuts your words: lower its threshold.",
      "cuts:usb": "Sound drops out on the way (USB or PipeWire).",
      "cuts:none": "No cut-outs.",
      "noise:noisy": "A lot of background noise behind your voice.",
      "noise:some": "Some background noise: noise reduction helps.",
      "noise:clean": "Quiet background.",
      "tone:boomy": "Boomy: too much bass. Move back a little or raise the high-pass.",
      "tone:muffled": "Muffled: speak towards the top of the mic, not the side.",
      "tone:harsh": "Harsh: too much treble. Lower the 3.5k band.",
      "tone:dull": "Dull: highs are missing. Less noise reduction.",
      "tone:balanced": "Natural tone.",
      "filters:eats_highs": "The filters eat your highs: lower noise reduction.",
      "filters:fine": "The filters keep your voice intact."
    }
    return Th.t(m[it.k + ":" + it.say] || "")
  }
  readonly property var ckHead: {
    if (!ck || !ck.ok) return { t: Th.t("How do I sound?"), c: Th.fg, s: Th.t("Read the text out loud for 15 s. Rigset measures the raw mic and what the apps get, and plays it back as Discord and Meet would.") }
    const d = ckItem("distortion"), c = ckItem("cuts"), v = ckItem("volume")
    if (d && d.sev === "bad") return { t: Th.t("You sound broken"), c: Th.urgent, s: ckSay(d) }
    if (c && c.sev === "bad") return { t: Th.t("You cut out"), c: Th.urgent, s: ckSay(c) }
    if (ck.worst === "bad") return { t: Th.t("They hear you badly"), c: Th.urgent, s: Th.t("Look at the red rows below.") }
    if (ck.worst === "warn") return { t: Th.t("They hear you, with a catch"), c: Th.warn, s: Th.t("Look at the yellow rows below.") }
    return { t: Th.t("You sound clear"), c: Th.good, s: Th.t("Level, tone and background are fine.") }
  }

  // ---- live self-listen (yeti-ctl listen raw|voice = a pw-loopback to the default output); stops when the panel closes
  property string listen: ""
  property string listenErr: ""
  Process {
    id: listenProc
    running: false
    stdout: SplitParser { onRead: function(line) { let o; try { o = JSON.parse(line) } catch (x) { return } pg.listenErr = o.ok ? "" : Th.err(o) } }
    onExited: function(code) { if (code !== 0 && code !== 15 && pg.listen !== "" && pg.listenErr === "") pg.listenErr = Th.t("listening stopped") }
  }
  function setListen(which) {
    listenErr = ""
    listen = which
    listenProc.running = false
    if (which !== "") { listenProc.command = [helper, "listen", which]; Qt.callLater(function() { listenProc.running = true }) }
  }
  onVisibleChanged: if (!visible) { if (listen !== "") setListen(""); stopClip() }
  function stopClip() { ckNext = ""; if (ckPlay.running) ckPlay.running = false }
  Component.onDestruction: listenProc.running = false

  // ---- polar pattern: read live from the mic (HID++ 0x8330), set over the same channel; the rear lights follow
  property string pattern: ""
  property string patternWant: ""
  Process {
    running: pg.visible
    command: [pg.helper, "pattern", "watch"]
    stdout: SplitParser { onRead: function(line) { let o; try { o = JSON.parse(line) } catch (x) { return } pg.pattern = o && o.ok ? (o.pattern || "") : "" ; if (pg.patternWant === pg.pattern) pg.patternWant = "" } }
  }
  Process {
    id: patProc
    property string want: ""
    stdout: StdioCollector { id: patOut }
    onExited: {
      let o; try { o = JSON.parse(patOut.text.trim().split("\n").pop()) } catch (x) { o = { ok: false } }
      if (o.ok) { pg.pattern = o.pattern; ap.ok("pattern") }
      else ap.fail("pattern", o.error ? Th.err(o) : Th.t("The mic did not change pattern"))
      pg.patternWant = ""
    }
  }
  property string patMark: ""
  function setPattern(name) {
    if (patProc.running || name === pattern) return
    patternWant = name; patProc.want = name; patMark = name
    ap.begin("pattern", function() { pg.setPattern(name) })
    patProc.command = [helper, "pattern", name]; patProc.running = true
  }
  readonly property string knobEff: want.knob !== undefined ? want.knob : knobMode
  function setKnob(gain) { write("knob", ["knob", gain ? "gain" : "volume"], { knob: gain ? "gain" : "volume" }) }   // a failure shows on the control, through send()
  // the unit writes {mode, gain, t} on every knob step: move the numeral and the slider while the page is open
  function onKnob(txt) {
    let o
    try { o = JSON.parse(txt) } catch (x) { return }
    if (!o || o.mode !== "gain") return
    if (pg.autoOn && Date.now() / 1000 - o.t < 3) pg.autoOn = false     // a knob move switches auto gain off
    if (!st || !st.mic || o.gain < 0 || o.gain === st.mic.val) return
    const s = Object.assign({}, st)
    s.mic = Object.assign({}, st.mic, { val: o.gain, db: o.gain })
    st = s
  }
  FileView {
    path: pg.active && pg.knobMode === "gain" ? pg.knobFile : ""
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: pg.onKnob(text())
  }
  function setPw100() {
    send("pw100", ["pwvol", 100], null, function() { pg.setPw100() }, function(r) { if (pg.lv && r.pw) { const o = Object.assign({}, pg.lv); o.pw = r.pw; pg.lv = o } })
  }

  // Test: record 5 s of the raw source, show its verdict, play it back
  property string testStage: ""      // "" | recording | playing | done | failed
  property var testRes: null
  readonly property bool testBusy: testStage === "recording" || testStage === "playing"
  function runTest() { if (testBusy || natName === "") return; testRes = null; testStage = "recording"; testProc.running = true }
  Process {
    id: testProc
    command: [pg.helper, "test", "--source", pg.natName]
    stdout: SplitParser { onRead: function(line) {
      try {
        const o = JSON.parse(line)
        if (o.ok === false) { pg.testStage = "failed"; return }
        if (o.stage) pg.testStage = o.stage
        if (o.verdict) pg.testRes = o
      } catch (x) {}
    } }
    onExited: if (pg.testStage !== "done") pg.testStage = "failed"
  }

  // slider with a drag value: commits on release (one ALSA write per drag)


  // slider for the voice chain: real values, negative ranges, commits on release; previewed() while dragging

  readonly property var voiceRows: [
    { l: "Input gain", r: 0, c: 0, a: { k: "in_gain", f: -12, t: 12, s: 0.5, u: " dB", n: "gain" } },
    { l: "High-pass", r: 0, c: 1, tk: "hpf_on", a: { k: "hpf_freq", f: 20, t: 300, s: 5, u: " Hz", n: "frequency" } },
    { l: "Noise reduction", r: 1, tk: "nr_on", a: { k: "nr_vad", f: 0, t: 99, s: 1, u: " %", n: "strength" } },
    { l: "Gate", r: 2, tk: "gate_on", a: { k: "gate_thr", f: -70, t: -20, s: 1, u: " dB", n: "threshold" }, b: { k: "gate_release", f: 10, t: 1000, s: 10, u: " ms", n: "release" } },
    { l: "De-esser", r: 3, tk: "deess_on", lv: true, a: { k: "deess_freq", f: 3000, t: 10000, s: 100, u: " Hz", n: "frequency" }, b: { k: "deess_amt", f: 0, t: 12, s: 0.5, u: " dB", n: "amount" } },
    { l: "Compressor", r: 4, tk: "comp_on", lv: true, a: { k: "comp_thr", f: -50, t: 0, s: 1, u: " dB", n: "threshold" }, b: { k: "comp_ratio", f: 1, t: 10, s: 0.5, u: " : 1", n: "ratio" } },
    { l: "Make-up", r: 5, dep: "comp_on", lv: true, a: { k: "comp_makeup", f: 0, t: 18, s: 0.5, u: " dB", n: "make-up gain" }, b: { k: "comp_release", f: 10, t: 1000, s: 10, u: " ms", n: "release" } },
    { l: "Limiter", r: 6, c: 0, tk: "lim_on", a: { k: "lim_ceil", f: -12, t: 0, s: 0.5, u: " dB", n: "ceiling" } },
    { l: "Output gain", r: 6, c: 1, a: { k: "out_gain", f: -12, t: 12, s: 0.5, u: " dB", n: "gain" } }
  ]

  // ---- Voice chain: yeti-ctl voice (own unit yeti-voice, one virtual source "Rigset Voice")
  // Edits show at once (vPend, then vSent while the answer is on its way) and are applied after a short debounce.
  property var vs: null              // last "voice status" / "voice apply" answer
  property var vPend: ({})
  property var vSent: ({})
  property bool vBusy: false
  property bool vDirty: false
  readonly property var vp: vs && vs.params ? vs.params : ({})
  readonly property bool voiceOn: want.voice !== undefined ? want.voice : (!!vs && vs.active)
  readonly property bool voiceDefault: want.vdefault !== undefined ? want.vdefault : defName === "rigset_voice"
  readonly property bool lv2Missing: !!vs && !!vs.lv2 && !vs.lv2.present
  function vv(k) { return vPend[k] !== undefined ? vPend[k] : (vSent[k] !== undefined ? vSent[k] : vp[k]) }
  function vset(k, v, now) {
    const o = Object.assign({}, vPend)
    o[k] = v
    vPend = o
    if (now) vFlush(); else vDeb.restart()
  }
  // each edited control has its own mark, key "v:<param>"; a mark waits for the newest value of its param
  function vAgain(k, v) { return function() { pg.vset(k, v, true) } }
  function vGroup(keys) {                                  // one mark for several params (the EQ box): failed > applying > saved
    let s = ""
    for (const k of keys) { const x = ap.state("v:" + k); if (x === "failed") return x; if (x === "applying" || (x && !s)) s = x }
    return s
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
    run(["voice", "apply"].concat(keys.map(k => k + "=" + (typeof sent[k] === "boolean" ? (sent[k] ? "on" : "off") : sent[k]))), function(r) {
      vBusy = false; vSent = ({})
      if (r.ok) pg.vs = r; else { pg.err = Th.err(r); pg.voiceRefresh() }
      for (const k of keys) if (vPend[k] === undefined) { if (r.ok) ap.ok("v:" + k); else ap.fail("v:" + k, Th.err(r)) }
      if (vDirty || Object.keys(vPend).length) vFlush()
    })
  }
  Timer { id: vDeb; interval: 450; repeat: false; onTriggered: pg.vFlush() }
  function voiceRefresh() { run(["voice", "status"], function(r) { if (r.ok && !pg.vBusy) pg.vs = r }) }
  function voicePreset(name) {
    // a preset picked here is the same thing as profile 1-4: apply it and use it as the input
    const pf = profs.find(p => p.n === name)
    if (pf) { if (name !== presetWant) useProfile(pf); return }
    if (name === presetWant) return
    for (const k in vPend) ap.clear("v:" + k)
    vPend = ({}); vSent = ({})
    presetWant = name
    const n = seq.preset = (seq.preset || 0) + 1
    ap.begin("preset", function() { pg.voicePreset(name) })
    run(["voice", "preset", name], function(r) {
      if (r.ok) pg.vs = r
      if (seq.preset !== n) return
      pg.presetWant = ""
      if (r.ok) ap.ok("preset"); else { pg.err = Th.err(r); ap.fail("preset", pg.err) }
    })
  }
  function voiceToggle() {
    const on = !voiceOn
    send("voice", ["voice", on ? "on" : "off"], { voice: on }, function() { pg.voiceToggle() }, function(r) { pg.vs = r })
  }
  function voiceStart() { send("voice", ["voice", "on"], { voice: true }, function() { pg.voiceStart() }, function(r) { pg.vs = r }) }
  function voiceUseDefault() {
    send("vdefault", ["voice", "default"], { vdefault: true }, function() { pg.voiceUseDefault() }, function() { pg.defName = "rigset_voice"; if (!statusProc.running) statusProc.running = true })
  }
  // A/B: the last Test recording, raw or through the chain (offline, in a private null path: nothing else hears it)
  property string abStage: ""        // "" | processing | playing | done | failed
  property string abWhich: ""
  readonly property bool abBusy: abStage === "processing" || abStage === "playing"
  function abPlay(which) { if (abBusy || !(vs && vs.test)) return; abWhich = which; abStage = "playing"; abProc.command = [helper, "voice", "ab", which]; abProc.running = true }
  Process {
    id: abProc
    stdout: SplitParser { onRead: function(line) {
      try { const o = JSON.parse(line); if (o.ok === false) { pg.abStage = "failed"; return } if (o.stage) pg.abStage = o.stage } catch (x) {}
    } }
    onExited: if (pg.abStage !== "done") pg.abStage = pg.abStage === "failed" ? "failed" : ""
  }

  // ---- the shared device frame: photo, switcher, tabs, status, headline, hints
  DeviceFrame {
    id: fr
    modeName: pg.effKey
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab
    artAlert: pg.micMuted || pg.knobMuted || pg.shellMuted   // the level meter runs on the Input tab only; the shell-wide mute watcher covers every other tab
    artBack: pg.tab === pg.infoTab
    artPattern: pg.patternWant || pg.pattern
    // backdrop follows the live input level (-60..0 dB peak); a calm pulse when there is no meter
    fxKind: "level"
    fxFlat: pg.micMuted || pg.knobMuted || pg.shellMuted
    fxLevel: pg.live ? Math.max(0, Math.min(1, (pg.lvl + 60) / 60)) : -1
    // the readouts sit on top of the effect: keep it faint so the text stays readable
    fxStrength: 0.3
    cap1: "YETI NANO"
    cap2: "24-BIT · 48 KHZ · USB-C"
    // a hand-edited chain shows as Custom beside the four profiles, so one is always marked
    switcher: pg.profs.map((p, i) => ({ ic: p.ic, n: Th.t(p.n), tc: Th.mode(i), num: i + 1, on: pg.effKey === p.key, enabled: true }))
      .concat(pg.effKey === "custom" ? [{ ic: "check", n: Th.t("Custom"), num: 0, on: true, enabled: true }] : [])
    onSwitchPick: function(i) { if (i < pg.profs.length) pg.useProfile(pg.profs[i]); else pg.setTab(2) }
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: "chip"
    statusIcon: "mic"
    statusText: pg.curKey !== "" || pg.voiceDefault ? Th.t("Default input") : Th.t("Not default")
    statusTone: pg.curKey !== "" ? pg.tone : (pg.voiceDefault ? Th.good : Th.warn)
    hints: [ { k: "1-4", t: "profile" }, { k: "M", t: "mute" }, { k: "A", t: "auto" }, { k: "Tab", t: "focus" } ]

    // headline: hardware gain in dB; beside it the verdict and one sentence of advice
    listMode: pg.tab !== 0
    eyebrow: pg.tab === 0 ? (pg.curProf ? Th.t(pg.curProf.n).toUpperCase() : "YETI NANO") : (pg.tab === 1 ? Th.t("PROFILES") : (pg.tab === 2 ? Th.t("VOICE") : (pg.tab === pg.checkTab ? Th.t("SOUND CHECK") : Th.t("DEVICE"))))
    eyebrowMeta: pg.tab === 0 ? (pg.curProf ? pg.tagsOf(pg.curProf.key) : pg.voiceDefault ? (pg.vTags() + " · " + Th.t("Custom")) : Th.t("Other source is the default input"))
      : (pg.tab === 1 ? Th.t("Click applies the whole voice chain · editing it in Voice makes it Custom") : (pg.tab === 2 ? Th.t("Rigset Voice · one virtual source, your own chain") : (pg.tab === pg.checkTab ? Th.t("How the others hear you, measured") : Th.t("Read from ALSA, PipeWire and sysfs"))))
    numValue: pg.gain >= 0 ? Math.max(0, gainTab.gainShown) : -1
    numText: pg.gain >= 0 ? "" : "–"
    numColor: pg.gain >= 0 && !pg.micMuted ? Th.fg : Th.mu
    unit: pg.gain >= 0 ? "dB " + Th.t("GAIN") : ""
    glowColor: pg.vinfo.c
    headExtra: [
      Row {
        visible: pg.gain >= 0; x: 12; y: 4; spacing: 10
        Rectangle { width: 12; height: 12; radius: 6; color: pg.vinfo.c; y: 17 }
        PText { text: Th.t(pg.vinfo.t); color: pg.vinfo.c; px: 32; font.weight: Font.DemiBold }
      },
      PText { visible: pg.gain >= 0; x: 12; y: 52; width: 378; text: pg.advice; color: Th.fg2; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2 },
      // live readouts beside the numeral: clip lamp (click to reset) and counters, peak / RMS, the note about app gain
      Row {
        visible: pg.gain >= 0 && pg.tab === 0; x: 12; y: 90; spacing: 8
        Item {
          width: lampTx.implicitWidth + 22; height: 26
          Rectangle { id: lamp; y: 7; width: 12; height: 12; radius: 6
            color: pg.clipLamp ? Th.urgent : Th.fa(0.12); border.width: 1; border.color: pg.clipLamp ? Qt.alpha(Th.urgent, 0.6) : Th.fa(0.08) }
          PText { id: lampTx; x: 20; anchors.verticalCenter: parent.verticalCenter; text: pg.clipText; px: 12; color: pg.clipLamp ? Th.urgent : Th.fg2; font.weight: pg.clipLamp ? Font.DemiBold : Font.Normal }
          Hit { name: Th.t("Reset the clip counter"); anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: if (pg.lv) pg.clipBase = pg.lv.clip_total }
        }
      },
      PText {
        visible: pg.gain >= 0 && pg.tab === 0; x: 148; y: 130; width: 318
        text: pg.live ? Th.t("peak") + " " + pg.lv.peak_db.toFixed(1) + " · RMS " + pg.lv.rms_db.toFixed(1) + (pg.lv.noise_floor_db !== null ? " · " + Th.t("floor") + " " + pg.lv.noise_floor_db.toFixed(0) : "") + " dBFS" : ""
        color: Th.mu; px: 12; font.weight: Font.Normal
      },
      PText {
        visible: pg.gain >= 0 && pg.tab === 0; x: 12; y: 170; width: 363; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2
        text: Th.t("Discord, Meet and games add their own input gain that we cannot see: turn off automatic gain and set the input to 100 %.")
        color: Th.dim; px: 12; font.weight: Font.Normal
      },
      PText { visible: pg.gain < 0; y: 40; text: pg.err; color: Th.mu; px: 16 }
    ]

    // ===== Input =====
    // Everything fits the 370 px slot, nothing scrolls: the live readouts (clip lamp and counters, peak / RMS) sit
    // beside the numeral in headExtra; the Mic switch shares the Gain row; the chain is one row of pills.
    YetiGainTab { id: gainTab; pg: pg }

    YetiProfilesTab { pg: pg }


    // ===== Voice =====
    YetiVoiceTab { pg: pg }

    // ===== Sound check =====
    YetiCheckTab { pg: pg }

    YetiInfoTab { pg: pg }
  }
}
