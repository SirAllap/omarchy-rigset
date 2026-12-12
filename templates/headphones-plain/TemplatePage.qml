import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE headphones-plain: plain Bluetooth headphones: Rigset Output chain, EQ, codec, low latency.
// Derived from qml/Atm50Page.qml (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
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

  readonly property var tabs: [ { ic: "note", n: "Sound" }, { ic: "bt", n: "Connection" }, { ic: "chip", n: "Device" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // TODO(keys): digit and letter shortcuts of the panel land here (call ask() from them, like a click; ask() runs the same applying / saved / failed states). No keys: leave empty.
  function key(k) { }
  readonly property color tone: pg.d.chain ? Th.athMode(Math.max(0, pg.presetValues.indexOf(pg.d.preset))) : Th.athBase    // the colour of the Rigset Output preset, like the source page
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
  readonly property var presetValues: ["flat", "gaming", "music", "movie", "voice"]
  property var bt: null    // the last helpers/bt-ctl status, fed back by BtCodecRow
  readonly property var bandSpec: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }]
  readonly property string eqSig: [d.eq_on, d.eq0, d.eq1, d.eq2, d.eq3, d.eq4].join("|")
  readonly property var presetLabels: ["Flat", "Gaming", "Music", "Movie", "Voice clarity"]

  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "Acme Studio Headphones").toUpperCase()
    cap2: (pg.linkText + (pg.present && pg.d.codec ? " · " + String(pg.d.codec) : "")).toUpperCase()   // TODO(caption)
    // TODO(read): battery. statusKind "battery" shows the pill with the percent; a device without battery uses "chip".
    statusKind: pg.present && pg.d.battery !== undefined ? "battery" : "chip"
    batteryPct: pg.present && pg.d.battery !== undefined ? pg.d.battery : -1
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: Th.good

    hints: [ { k: "Tab", t: "section" } ]
    artBack: false
    fxKind: "audio"      // the animated sound backdrop of the headphone pages
    fxSpeed: 0.4

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: true
    eyebrow: [ String(pg.e.name || "Acme Studio Headphones"), Th.t("CONNECTION"), Th.t("DEVICE") ][pg.tab]
    eyebrowMeta: [ pg.d.chain ? Th.t("Rigset Output") + " · " + Th.t(pg.presetLabels[Math.max(0, pg.presetValues.indexOf(pg.d.preset))]) : Th.t("Sound goes straight to the headphones"), Th.t("Bluetooth link and codec"), Th.t("Read from the device") ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
    numValue: -1    // no numeral on this page: every tab is a list, like the source page
    // ---- tab 0: Sound (from Atm50Page Sound: preset pills, Rigset Output chain, 5-band EQ, preamp, bass boost)
    Item {
      visible: pg.tab === 0; width: 600; height: col0.y + col0.height + 8
      Column {
        id: col0
        y: 0; width: 600; spacing: 0
        KitPills { key: "preset"; ap: pg.ap; write: pg.put; absent: !pg.has("preset"); disabled: !pg.present
          model: [Th.t("Flat"), Th.t("Gaming"), Th.t("Music"), Th.t("Movie"), Th.t("Voice clarity")]; values: pg.presetValues; value: pg.d.preset }
        KitToggleRow { label: Th.t("Rigset Output"); key: "chain"; ap: pg.ap; write: pg.put; absent: !pg.has("chain"); disabled: !pg.present; tone: pg.tone; value: pg.d.chain; inline: true }
        KitEq { key: "eq"; ap: pg.ap; write: pg.put; absent: !pg.has("eq"); disabled: !pg.present; opacity: pg.d.chain ? 1 : 0.6
          prefix: "eq"; curveH: 260; below: 6; tone: pg.tone; bands: pg.bandSpec; sig: pg.eqSig; eqOn: pg.d.eq_on
          gains: [pg.d.eq0, pg.d.eq1, pg.d.eq2, pg.d.eq3, pg.d.eq4] }
        KitSliderRow { label: Th.t("Preamp"); key: "pre"; ap: pg.ap; write: pg.put; absent: !pg.has("pre"); disabled: !pg.present; opacity: pg.d.chain ? 1 : 0.6
          from: -12; to: 12; step: 0.5; tone: pg.tone; value: pg.d.pre; readout: true; unit: "dB" }
        KitSliderRow { label: Th.t("Bass boost"); key: "bass"; ap: pg.ap; write: pg.put; absent: !pg.has("bass"); disabled: !pg.present; opacity: pg.d.chain ? 1 : 0.6
          from: 0; to: 12; step: 0.5; tone: pg.tone; value: pg.d.bass; readout: true; unit: "dB" }
      }
    }

    // ---- tab 1: Connection (from Atm50Page Connection: BtCodecRow (codec, LDAC quality, low delay))
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        // the shared codec controls (qml/BtCodecRow.qml, helpers/bt-ctl): pass the address and keep the last status; never copy its rows
        BtCodecRow { id: codecRow; address: pg.e.address || ""; active: pg.active; tone: pg.tone; bt: pg.bt; onUpdated: function(r) { pg.bt = r } }
      }
    }

    // ---- tab 2: Device (Atm50Page Device)
    Item {
      visible: pg.tab === 2; width: 600; height: FrameMetrics.listRow(7)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Latency"), pg.present && pg.d.latency !== undefined ? String(pg.d.latency) : "–"],
          [Th.t("Services"), pg.present && pg.d.services !== undefined ? String(pg.d.services) : "–"],
          // TODO(read): more facts the helper reads (firmware, serial...). Read only.
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }
  }
}
