import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE microphone: USB microphone: input gain, profiles, voice chain, check.
// Derived from qml/YetiPage.qml (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
// qml/<Vendor><Model>Page.qml and fill the TODO marks (TODO.md here, docs/wiring.md).
// Every feature section is an OPTIONAL block: it shows only when the helper's `read` lists its name in `features`; a hidden block leaves no gap.
// Built only from the shared kit (qml/Kit*.qml): every control has the same states (idle / applying / saved / failed + Retry / disabled / absent) on every device;
// the page only passes values and the write function put(). Rules baked in: it never writes on open (a write goes through put(): ignored in the first 500 ms and for a device that is not there);
// it exists only while the device answers (present); every string goes through Th.t().
Item {
  id: pg
  property var e: ({})                 // the device-list entry: { id, kind, name, link }
  property bool active: false          // the panel is open on this page
  property int tab: 0
  // TODO(helper): the name of your helper in helpers/ (a copy of template-ctl). The tests point this at the stub.
  property string helper: Th.helper("TODO-ctl")
  width: FrameMetrics.cardW; height: FrameMetrics.cardH

  readonly property var tabs: [ { ic: "mic", n: "Input" }, { ic: "layers", n: "Profiles" }, { ic: "dpi", n: "Voice" }, { ic: "eye", n: "Check" }, { ic: "chip", n: "Device" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // TODO(keys): digit and letter shortcuts of the panel land here (call ask() from them, like a click; ask() runs the same applying / saved / failed states). No keys: leave empty.
  function key(k) { }
  readonly property color tone: Th.neutral
  readonly property string linkText: e.link === "bluetooth" ? "Bluetooth" : (e.link === "display" ? Th.t("Display") : "USB")
  readonly property string linkIcon: e.link === "bluetooth" ? "bt" : (e.link === "display" ? "monitor" : "usb")

  // ---- state: the last answer of `read`. present = the device answered; when it stops answering the page is not shown.
  property var d: ({})
  property bool loaded: false
  property string error: ""
  readonly property bool present: loaded
  // a feature block shows only when the device reports it
  function has(f) { return present && Array.isArray(d.features) && d.features.indexOf(f) >= 0 }
  property double openedAt: 0
  readonly property var meta: ["ok", "set", "error", "code", "features"]
  HelperQueue { id: hq; helper: pg.helper; timeout: 20000 }
  // The ONE applying state of the page (idle / applying / saved / failed + Retry): the kit rows and the keys below drive it, nothing else does.
  ApplyState { id: apState }
  readonly property var ap: apState
  // Opening the page only READS. Never put a `set` here.
  onActiveChanged: if (active) { openedAt = Date.now(); read() }
  function read() {
    hq.run(["read"], function(r) {
      if (r.ok) { d = r; loaded = true; error = "" }
      else { loaded = false; d = ({}); error = Th.err(r) }
    })
  }
  // The write function the kit rows call: write(name, value, done). Returns false when it refuses (nothing is sent); done(ok, message) when the device answered.
  // It is the ONLY place a `set` is sent: ignored in the first 500 ms and for a device that is not there. The helper answers with the value read back.
  function put(name, v, done) {
    if (!active || !present || Date.now() - openedAt < 500) return false
    hq.run(["set", name, String(v)], function(r) {
      if (r.ok) { const n = Object.assign({}, d); for (const k in r) if (meta.indexOf(k) < 0) n[k] = r[k]; d = n; if (done) done(true, "") }
      else { if (done) done(false, Th.err(r)) }
    }, { write: true })
    return true
  }
  // A write that does not come from a kit row (a key): same states, same flow.
  function ask(name, v) { return KF.send(ap, name, function(val, done) { return pg.put(name, val, done) }, v) }
  readonly property var patternValues: ["cardioid", "stereo", "omni"]
  readonly property var profileValues: ["voice", "gaming", "streaming", "natural"]

  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "Acme Microphone").toUpperCase()
    cap2: pg.linkText.toUpperCase()   // TODO(caption)
    statusKind: "chip"
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: pg.present ? Th.good : Th.mu

    hints: [ { k: "Tab", t: "section" } ]

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: pg.tab !== 0
    eyebrow: [ String(pg.e.name || "Acme Microphone").toUpperCase(), Th.t("PROFILES"), Th.t("VOICE"), Th.t("CHECK"), Th.t("DEVICE") ][pg.tab]
    eyebrowMeta: [ pg.linkText, Th.t("Voice profiles"), Th.t("The voice chain, module by module"), Th.t("A short test of the microphone"), Th.t("Read from the device") ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
    numValue: pg.tab === 0 && pg.present && pg.d.gain !== undefined ? Math.round(pg.d.gain) : -1
    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""
    numColor: pg.present ? Th.fg : Th.mu
    unit: pg.tab === 0 && pg.present ? "% GAIN" : ""
    // ---- tab 0: Input (from YetiPage Input: gain, mute, pattern)
    Item {
      visible: pg.tab === 0; width: 600; height: col0.y + col0.height + 8
      Column {
        id: col0
        y: FrameMetrics.row(0); width: 600; spacing: 16
        KitSliderRow { label: Th.t("Gain"); key: "gain"; ap: pg.ap; write: pg.put; absent: !pg.has("gain"); disabled: !pg.present
          from: 0; to: 100; step: 1; tone: pg.tone; value: pg.d.gain }
        KitToggleRow { label: Th.t("Mute"); key: "mute"; ap: pg.ap; write: pg.put; absent: !pg.has("mute"); disabled: !pg.present; tone: pg.tone; value: pg.d.mute }
        KitSegRow { label: Th.t("Pattern"); key: "pattern"; ap: pg.ap; write: pg.put; absent: !pg.has("pattern"); disabled: !pg.present
          model: [Th.t("Cardioid"), Th.t("Stereo"), Th.t("Omni")]; values: pg.patternValues; value: pg.d.pattern }
      }
    }

    // ---- tab 1: Profiles (from YetiPage Profiles)
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitSegRow { label: Th.t("Profile"); key: "profile"; ap: pg.ap; write: pg.put; absent: !pg.has("profile"); disabled: !pg.present
          model: [Th.t("Voice"), Th.t("Gaming"), Th.t("Stream"), Th.t("Natural")]; values: pg.profileValues; value: pg.d.profile }
        InfoRows { visible: pg.has("profiles"); rows: pg.d.profiles || [] }
      }
    }

    // ---- tab 2: Voice (from YetiPage Voice (YetiVoiceTab))
    Item {
      visible: pg.tab === 2; width: 600; height: col2.y + col2.height + 8
      Column {
        id: col2
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitToggleRow { label: Th.t("Noise cut"); key: "nr"; ap: pg.ap; write: pg.put; absent: !pg.has("nr"); disabled: !pg.present; tone: pg.tone; value: pg.d.nr }
        KitToggleRow { label: Th.t("Gate"); key: "gate"; ap: pg.ap; write: pg.put; absent: !pg.has("gate"); disabled: !pg.present; tone: pg.tone; value: pg.d.gate }
        KitToggleRow { label: Th.t("Compressor"); key: "comp"; ap: pg.ap; write: pg.put; absent: !pg.has("comp"); disabled: !pg.present; tone: pg.tone; value: pg.d.comp }
        KitToggleRow { label: Th.t("Limiter"); key: "limiter"; ap: pg.ap; write: pg.put; absent: !pg.has("limiter"); disabled: !pg.present; tone: pg.tone; value: pg.d.limiter }
        KitToggleRow { label: Th.t("EQ"); key: "voiceeq"; ap: pg.ap; write: pg.put; absent: !pg.has("voiceeq"); disabled: !pg.present; tone: pg.tone; value: pg.d.voiceeq }
      }
    }

    // ---- tab 3: Check (from YetiPage Check (YetiCheckTab))
    Item {
      visible: pg.tab === 3; width: 600; height: col3.y + col3.height + 8
      Column {
        id: col3
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("check"); rows: pg.d.check || [] }
      }
    }

    // ---- tab 4: Device (YetiPage Device)
    Item {
      visible: pg.tab === 4; width: 600; height: FrameMetrics.listRow(7)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Card"), pg.present && pg.d.card !== undefined ? String(pg.d.card) : "–"],
          [Th.t("Rate"), pg.present && pg.d.rate !== undefined ? String(pg.d.rate) : "–"],
          // TODO(read): more facts the helper reads (firmware, serial...). Read only.
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }
  }
}
