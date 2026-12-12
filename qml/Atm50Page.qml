import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/biquad.js" as Bq
import "../js/modetone.js" as MT

// Audio-Technica ATH-M50xBT2 page, same 1128 x 748 card as the XM4 page (Xm4Page.qml is the template).
// Linux cannot talk to the headphones' own app protocol (not documented, not reachable over BlueZ), so every control here is one that
// BlueZ or PipeWire really has: Sound = the Rigset output chain (presets, 5-band EQ, preamp, bass) in front of the headphones,
// Connection = codec, LDAC quality and a low-latency pick from the codecs the BlueZ card offers, Device = what BlueZ reads.
// What only the Audio-Technica Connect app can change is listed as text, never as a control. No vendor command is ever sent.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  signal openSound()   // the one equaliser is System audio > Sound
  width: 1128; height: 748
  readonly property var pw: e.power || null
  readonly property int battery: pw && pw.pct >= 0 ? pw.pct : (bt && bt.battery >= 0 ? bt.battery : -1)
  // the one mode is the Rigset Output preset (js/modetone.js, same call as the startup probe); Output off = the ATH's base tone
  readonly property int modeIdx: MT.athIdx(chain, sinkName, presetWant)
  readonly property color tone: modeIdx >= 0 ? Th.athMode(modeIdx) : Th.athBase
  readonly property var tabs: [ { ic: "note", n: "Sound" }, { ic: "bt", n: "Connection" }, { ic: "chip", n: "Device" } ]
  readonly property int infoTab: 2
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // no keys on this page
  function key(k) { }
  readonly property string sinkPrefix: e.address ? "bluez_output." + String(e.address).replace(/:/g, "_") : ""
  readonly property int connRowsH: codecRow.height + 40 + 40   // codec rows, Latency, Other devices
  readonly property var appOnly: [ "Equaliser saved on the headphones", "Low latency mode of the headphones (only the app sets it)", "Multipoint (two phones at once)", "Button actions", "Firmware update" ]

  // ---- the output chain and the headphones' sink, from audio-ctl (pactl); only while the page is open
  readonly property string helper: Th.helper("audio-ctl")
  property var st: null
  readonly property var sink: st && st.sinks && sinkPrefix !== "" ? (st.sinks.find(x => x.name.indexOf(sinkPrefix) === 0) || null) : null
  readonly property string sinkName: sink ? sink.name : ""
  readonly property var chain: st ? st.chain : null
  readonly property bool routing: want.route !== undefined ? want.route : (!!chain && chain.active && chain.default && !!sink && chain.target === sink.name)
  readonly property var presets: chain ? chain.presets : ["flat", "gaming", "music", "movie", "voice_clarity"]
  readonly property string presetWant: want.preset || ""
  readonly property string effPreset: chain ? (presetWant !== "" ? presetWant : chain.preset) : ""
  readonly property int presetIdx: presets.indexOf(effPreset)
  HelperQueue { id: hq; helper: pg.helper }
  function refresh() { hq.run(["status"], function(r) { if (r.ok && r.sinks) pg.st = r }) }
  // one coalesced status read once the lane is idle (never in front of a click)
  Timer { id: soonT; interval: 250; onTriggered: if (hq.busy) soonT.restart(); else pg.refresh() }
  function readSoon() { soonT.restart() }
  // an answer carries the fresh state: merge it, no read after it
  function merge(r) { if (r.ok && r.sinks) pg.st = r; else if (r.ok && r.presets && pg.st) { const o = Object.assign({}, pg.st); o.chain = r; pg.st = o } }
  function act(args, done) { hq.run(args, function(r) { merge(r); if (!r.ok) pg.actErr = Th.err(r); if (done) done(r); else if (!r.sinks) pg.readSoon() }) }
  // ---- the applying state of each control (ApplyState / ApplyMark): a click shows its value and the "applying" mark in the same
  // frame (want = what the page shows until the helper answers); the answer turns the mark to Saved, or reverts the value (Not saved).
  ApplyState { id: ap }
  property alias applier: ap
  property string actErr: ""   // last helper error of this Sound tab, shown under the control that caused it
  property var want: ({})
  property var seq: ({})
  function send(q, key, args, w, again, then, opts, fail) {
    actErr = ""
    const n = seq[key] = (seq[key] || 0) + 1
    if (w) want = Object.assign({}, want, w)
    ap.begin(key, again)
    q.run(args, function(r) {
      merge(r)
      if (r.address) pg.bt = r
      if (seq[key] !== n) return                      // a newer click on this control owns the mark
      if (w) { const x = Object.assign({}, pg.want); for (const k in w) delete x[k]; pg.want = x }
      if (r.ok) { ap.ok(key); if (then) then(r) } else { pg.actErr = Th.err(r); if (fail) fail(r); ap.fail(key, pg.actErr) }
    }, opts)
  }
  function setVol(v) { if (sink) act(["vol", sink.name, v]) }
  function toggleMute() { if (sink) act(["mute", sink.name, sink.mute ? "off" : "on"]) }
  function useOutput() { if (sink) act(["default", sink.name]) }
  function presetName(id) {
    const m = { flat: Th.t("audio.preset.flat"), gaming: Th.t("audio.preset.gaming"), music: Th.t("audio.preset.music"),
      movie: Th.t("audio.preset.movie"), voice_clarity: Th.t("audio.preset.voice_clarity"), custom: Th.t("Custom") }
    return m[id] || id
  }
  property string presetMark: ""      // the preset pill that carries the applying / saved mark
  function voicePreset(id) {
    if (!routing) return           // Rigset Output off: the chain is not heard, so a preset writes nothing
    presetMark = id
    for (const k in vPend) ap.clear("v:" + k)
    vPend = ({}); vSent = ({})
    send(hq, "preset", ["chain", "preset", id].concat(sinkName !== "" ? [sinkName] : []), { preset: id }, function() { pg.voicePreset(id) })
  }
  // the toggle routes the sound of these headphones through the chain; the chain saves the output it replaced and gives it back on off
  function chainToggle() {
    if (!sink) return
    const on = !routing, n = sink.name
    // "chain on SINK": the chain ends on these headphones; the current default is saved as it is and comes back on off
    send(hq, "chain", on ? ["chain", "on", n] : ["chain", "off"], { route: on }, function() { pg.chainToggle() }, function() { pg.readSoon() })
  }
  // EQ and sliders: edits show at once (vPend), go down after a short pause, one write in flight
  readonly property var vp: chain && chain.params ? chain.params : ({})
  property var vPend: ({})
  property var vSent: ({})
  property bool vBusy: false
  function vv(k) { return vPend[k] !== undefined ? vPend[k] : (vSent[k] !== undefined ? vSent[k] : vp[k]) }
  function vset(k, v, now) { if (!pg.routing) return; const o = Object.assign({}, vPend); o[k] = v; vPend = o; if (now) vFlush(); else vDeb.restart() }
  // each edited control has its own mark, key "v:<param>"; a mark waits for the newest value of its param
  function vAgain(k, v) { return function() { pg.vset(k, v, true) } }
  function vGroup(keys) {                                  // one mark for several params (the EQ box): failed > applying > saved
    let g = ""
    for (const k of keys) { const x = ap.state("v:" + k); if (x === "failed") return x; if (x === "applying" || (x && !g)) g = x }
    return g
  }
  function vRetry(keys) { for (const k of keys) if (ap.state("v:" + k) === "failed") ap.retry("v:" + k) }
  property bool vDirty: false
  function vFlush() {
    vDeb.stop()
    for (const k in vPend) ap.begin("v:" + k, vAgain(k, vPend[k]))
    if (vBusy) { vDirty = true; return }                   // the answer in flight sends it at once: no new pause
    const keys = Object.keys(vPend)
    if (!keys.length) return
    vBusy = true; vDirty = false; vSent = vPend; vPend = ({})
    const sent = vSent
    act(["chain", "set"].concat(keys.map(k => k + "=" + (typeof sent[k] === "boolean" ? (sent[k] ? "on" : "off") : sent[k]))), function(r) {
      pg.vBusy = false; pg.vSent = ({})
      if (!r.ok) pg.refresh()
      for (const k of keys) if (pg.vPend[k] === undefined) { if (r.ok) ap.ok("v:" + k); else ap.fail("v:" + k, Th.t("Not saved")) }
      if (pg.vDirty || Object.keys(pg.vPend).length) pg.vFlush()
    })
  }
  Timer { id: vDeb; interval: 450; onTriggered: pg.vFlush() }
  readonly property var bandSpec: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }]
  function eqResp(f) {
    let d = 0
    if (vv("eq_on")) for (let i = 0; i < 5; i++) d += Bq.mag(bandSpec[i].t, bandSpec[i].f, bandSpec[i].q, Number(vv("eq" + i)), f)
    return d + Bq.mag("ls", 80, 0.7, Number(vv("bass")), f)
  }
  readonly property string eqSig: [vv("eq_on"), vv("bass"), vv("eq0"), vv("eq1"), vv("eq2"), vv("eq3"), vv("eq4")].join("|")

  // ---- codec, quality and latency: BtCodecRow (bt-ctl); the page keeps its last status for the footer and the Device tab
  property var bt: null
  readonly property string codec: bt && bt.active_label ? bt.active_label : ""
  function load() { refresh(); codecRow.refresh() }
  onActiveChanged: if (active) load()
  onTabChanged: if (active) load()
  Component.onCompleted: if (active) load()

  component Row40: Item {
    property string label: ""
    property int pitch: 40
    property string hint: ""   // one short line (2 if needed) under the label that says what the control does; never elided
    width: 600; height: hint === "" ? pitch : pitch + 22
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
    PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: hint === "" ? parent.verticalCenter : undefined; y: (pitch - implicitHeight) / 2; text: parent.label; color: Th.mu; px: 13; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap }
    PText { visible: hint !== ""; y: pitch - 4; width: 580; text: parent.hint; color: Th.dim; px: 12; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap }
  }

  DeviceFrame {
    id: fr
    modeName: pg.effPreset
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; modeClears: true; tabs: pg.tabs; tab: pg.tab
    artBack: false
    fxKind: "audio"
    fxSpeed: 0.4
    cap1: "ATH-M50xBT2"
    cap2: "BLUETOOTH" + (pg.codec !== "" ? " · " + pg.codec.toUpperCase() : "")
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: pg.battery >= 0 ? "battery" : "chip"
    batteryPct: pg.battery
    batteryCharging: !!pg.pw && pg.pw.state === "charging"
    statusIcon: "bt"
    statusText: "Bluetooth"
    statusTone: Th.good

    listMode: true
    eyebrow: pg.tab === 0 ? "ATH-M50xBT2" : (pg.tab === 1 ? Th.t("CONNECTION") : Th.t("DEVICE"))
    eyebrowMeta: pg.tab === 0 ? (pg.routing ? Th.t("Rigset Output") + " · " + pg.presetName(pg.effPreset) : Th.t("Sound goes straight to the headphones")) : Th.t("Read from BlueZ and PipeWire")

    // ===== Sound: the Rigset output chain in front of the headphones (their own EQ is in the Audio-Technica app, Linux cannot reach it) =====
    Item {
      visible: pg.tab === 0; width: 600; height: chainMaster.blockH + 12 + 34 + 12 + 40 + 6 + 2 * 40
      PText { visible: !pg.chain; y: 4; text: Th.t("Reading the audio…"); color: Th.dim; px: 12; font.weight: Font.Normal }
      // the master switch comes first and gates everything below it (shared kit block)
      ChainMaster {
        id: chainMaster
        visible: !!pg.chain; y: 0; width: 600
        on: pg.routing; tone: pg.tone; canToggle: !!pg.sink; device: pg.e.name || "ATH-M50xBT2"
        note: pg.actErr !== "" ? pg.actErr : (!pg.sink ? Th.t("Headphones not connected") : ""); noteWarn: pg.actErr !== ""
        applyState: pg.applier.state("chain"); applyMsg: pg.applier.msg("chain"); onRetry: pg.applier.retry("chain"); onToggled: pg.chainToggle()
      }
      Flow {
        id: presetSeg
        visible: !!pg.chain; y: chainMaster.blockH + 12; width: 600; spacing: 6
        enabled: pg.routing; opacity: pg.routing ? 1 : 0.4
        readonly property int sel: pg.presetIdx
        Repeater {
          model: pg.presets
          Rectangle {
            id: pill
            required property int index
            required property string modelData
            readonly property bool on: presetSeg.sel === index
            width: pt.implicitWidth + 28 + 22; height: 28; radius: 10
            color: on ? Qt.alpha(pg.tone, 0.2) : (pm.containsMouse ? Th.fa(0.06) : "transparent")
            border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.7) : Th.fa(0.1)
            Behavior on color { ColorAnimation { duration: Style.duration(120) } }
            PText { id: pt; x: 14; anchors.verticalCenter: parent.verticalCenter; text: pg.presetName(pill.modelData); px: 12.5; color: pill.on ? Th.fg : Th.mu; font.weight: pill.on ? Font.DemiBold : Font.Medium }
            ApplyMark { glyph: true; tone: pg.tone; state: pill.on && pg.presetMark === pill.modelData ? pg.applier.state("preset") : ""; message: pg.applier.msg("preset"); radius: 10; onRetry: pg.applier.retry("preset") }
            Hit { name: pg.presetName(pill.modelData); role: Accessible.RadioButton; checked: pill.on; id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.voicePreset(pill.modelData) }
          }
        }
      }
      // the one equaliser lives in System audio > Sound; this page only points at it
      Row40 {
        id: eqRow
        visible: !!pg.chain; y: chainMaster.blockH + 12 + 34 + 12; label: Th.t("Equaliser")
        PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; text: pg.presetName(pg.effPreset); color: Th.fg; px: 13.5; font.weight: Font.Normal }
        Btn { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; h: 28; text: Th.t("Open sound"); onClicked: pg.openSound() }
      }
      Repeater {
        model: pg.chain ? [ { l: "Preamp", k: "pre", f: -12, t: 12 }, { l: "Bass boost", k: "bass", f: 0, t: 12 } ] : []
        Item {
          required property var modelData
          required property int index
          y: chainMaster.blockH + 12 + 34 + 12 + 40 + 6 + index * 40; width: 600; height: 40; enabled: pg.routing; opacity: pg.routing ? 1 : 0.4
          PText { y: 3; width: 150; text: Th.t(modelData.l); color: Th.fg; px: 12.5; font.weight: Font.Normal }
          PText { anchors.right: parent.right; y: 3; text: sl.shown.toFixed(1) + " dB"; color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
          ASlider { accName: Th.t(modelData.l); id: sl; tone: pg.tone; x: 160; y: 17; width: 440 - 0; from: modelData.f; to: modelData.t; step: 0.5; value: Number(pg.vv(modelData.k))
            applyState: pg.applier.state("v:" + modelData.k); applyMsg: pg.applier.msg("v:" + modelData.k); onRetry: pg.applier.retry("v:" + modelData.k)
            onPreviewed: function(v) { pg.vset(modelData.k, v, false) }; onCommitted: function(v) { pg.vset(modelData.k, v, true) } }
        }
      }
    }

    // ===== Connection: codec, quality, low latency, from the codecs the BlueZ card offers =====
    Item {
      visible: pg.tab === 1; width: 600; height: FrameMetrics.listRow(0) + pg.connRowsH + 14 + 24 + 3 * 22 + 8
      Column {
        y: FrameMetrics.listRow(0); width: 600
        BtCodecRow { id: codecRow; address: pg.e.address || ""; active: pg.active; tone: pg.tone; bt: pg.bt; onUpdated: function(r) { pg.bt = r } }
        Row40 { label: Th.t("Latency")
          PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; px: 13.5; mono: true
            text: pg.bt && pg.bt.latency_ms ? "~" + pg.bt.latency_ms + " ms" : "–" }
          PText { visible: !!(pg.bt && pg.bt.latency_ms); x: FrameMetrics.listValueX + 90; anchors.verticalCenter: parent.verticalCenter; text: Th.t("audio buffer + Bluetooth delay"); color: Th.dim; px: 12; font.weight: Font.Normal }
          PText { visible: !pg.bt || !pg.bt.latency_ms; x: FrameMetrics.listValueX + 60; anchors.verticalCenter: parent.verticalCenter; text: Th.t("measured while sound plays"); color: Th.dim; px: 12; font.weight: Font.Normal }
        }
        Row40 { label: Th.t("Other devices")
          PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 450; elide: Text.ElideNone; wrapMode: Text.WordWrap; text: Th.t("BlueZ does not show which hosts are connected"); color: Th.dim; px: 13; font.weight: Font.Normal }
        }
      }
      PText { y: FrameMetrics.listRow(0) + pg.connRowsH + 14; text: Th.t("IN THE AUDIO-TECHNICA CONNECT APP"); color: Th.dim; mono: true; px: 12; font.letterSpacing: 2.6; font.weight: Font.Normal }
      Column {
        y: FrameMetrics.listRow(0) + pg.connRowsH + 14 + 24; width: 600
        Repeater { model: pg.appOnly
          PText { required property string modelData; width: 600; height: 22; text: Th.t(modelData); color: Th.mu; px: 12.5; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap } }
      }
    }

    // ===== Device =====
    Item {
      visible: pg.tab === pg.infoTab; width: 600; height: FrameMetrics.listRow(0) + devCol.height + 20
      Column {
        id: devCol
        y: FrameMetrics.listRow(0); width: 600
        Repeater {
          model: [
            [Th.t("Model"), "Audio-Technica ATH-M50xBT2"],
            [Th.t("Battery"), pg.battery >= 0 ? pg.battery + "%" : "–"],
            [Th.t("Firmware"), pg.bt && pg.bt.firmware ? pg.bt.firmware : Th.t("not readable here · Audio-Technica Connect app")],
            [Th.t("Codec"), pg.codec !== "" ? pg.codec : Th.t("not connected")],
            [Th.t("Address"), pg.e.address || "–"],
            [Th.t("Output"), pg.sinkName !== "" ? pg.sinkName : "–"],
            [Th.t("Services"), pg.bt && pg.bt.service_names && pg.bt.service_names.length ? pg.bt.service_names.join(", ") : Th.t("none listed")]
          ]
          Item {
            required property var modelData
            width: 600; height: Math.max(38, val.implicitHeight + 16)
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
            PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
            PText { id: val; x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 450; text: modelData[1]; px: 13.5; elide: Text.ElideNone; wrapMode: Text.Wrap }
          }
        }
      }
    }
  }
}
