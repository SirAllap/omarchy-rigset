import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE mouse-gaming: gaming mouse: DPI stages, report rate, onboard profiles, buttons, games.
// Derived from qml/CardView.qml (the gaming mouse page) (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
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

  readonly property var tabs: [ { ic: "dpi", n: "Performance" }, { ic: "mouse", n: "Buttons" }, { ic: "layers", n: "Profiles & Games" }, { ic: "chip", n: "Device" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // digit keys pick a pill, "?" lists the keys (like the source page); TODO(keys): more shortcuts
  function key(k) { if (k === "?") { keysOverlay = !keysOverlay; return } const i = parseInt(k) - 1; if (i >= 0 && i < swValues.length) ask("profile", swValues[i]) }
  readonly property color tone: pg.present && pg.d.profile > 0 ? Th.mode(pg.d.profile - 1) : Th.neutral    // one colour per profile, like the source page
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

  // ---- Performance: the controls of the gaming mouse page (qml/PerfControls.qml: ruler with stage dots and +/-, stage strip with numbers and star, report rate and its note).
  // PerfControls reads a Store; this adapter gives it the same members from the helper's `read` and sends every change through ask() (the kit's applying / saved / failed states).
  readonly property var stageValues: [400, 800, 1600, 3200, 6400]
  readonly property var rateValues: [125, 250, 500, 1000]
  readonly property var swValues: [1, 2, 3, 4]
  QtObject {
    id: perf
    property bool dragging: false
    property int dragDpi: 0
    property int stage: 0
    readonly property int want: pg.stageValues.indexOf(pg.d.stage)
    onWantChanged: if (want >= 0) stage = want
    readonly property bool held: dragging || pg.ap.state("dpi") === "applying"
    readonly property int dpi: held ? dragDpi : Math.round(pg.d.dpi || 0)
    readonly property var stages: { const a = pg.stageValues.slice(); if (dpi > 0 && stage >= 0 && stage < a.length) a[stage] = dpi; return a }
    readonly property int cur: pg.d.profile > 0 ? pg.d.profile - 1 : -1
    readonly property int slotCount: parseInt(pg.d.slots) > 0 ? parseInt(pg.d.slots) : 5
    readonly property int rate: pg.d.rate > 0 ? Math.round(1000 / pg.d.rate) : 1
    readonly property string meta: Th.t("Onboard slot %1 / %2").arg((cur >= 0 ? cur : 0) + 1).arg(slotCount) + "  " + Th.t("Stage %1 / 5").arg(stage + 1)
    function clamp(v) { return Math.max(100, Math.min(25600, Math.round(v / 50) * 50)) }
    function previewDpi(v) { }
    function dragTo(v) { dragging = true; dragDpi = clamp(v) }
    function commitDpi() { if (!dragging) return; dragging = false; if (!pg.ask("dpi", dragDpi)) dragDpi = Math.round(pg.d.dpi || 0) }
    function nudge(dd) { dragDpi = clamp((dpi > 0 ? dpi : 800) + dd); dragging = true; commitDpi() }
    function setStage(i) { if (i < 0 || i >= pg.stageValues.length) return; stage = i; pg.ask("stage", pg.stageValues[i]); if (pg.has("dpi")) pg.ask("dpi", pg.stageValues[i]) }
    function setRate(ms) { pg.ask("rate", Math.round(1000 / ms)) }
  }


  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "Acme Gaming Mouse").toUpperCase()
    cap2: pg.linkText.toUpperCase()   // TODO(caption)
    // TODO(read): battery. statusKind "battery" shows the pill with the percent; a device without battery uses "chip".
    statusKind: pg.present && pg.d.battery !== undefined ? "battery" : "chip"
    batteryPct: pg.present && pg.d.battery !== undefined ? pg.d.battery : -1
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: Th.good
    // the 4 profile pills of the gaming mouse page (the same pills, the same call)
    switcher: [ { ic: "mouse", n: Th.t("Profile 1"), tc: Th.mode(0), num: 1, on: pg.present && pg.d.profile === pg.swValues[0] }, { ic: "mouse", n: Th.t("Profile 2"), tc: Th.mode(1), num: 2, on: pg.present && pg.d.profile === pg.swValues[1] }, { ic: "mouse", n: Th.t("Profile 3"), tc: Th.mode(2), num: 3, on: pg.present && pg.d.profile === pg.swValues[2] }, { ic: "mouse", n: Th.t("Profile 4"), tc: Th.mode(3), num: 4, on: pg.present && pg.d.profile === pg.swValues[3] } ]
    onSwitchPick: function(i) { pg.ask("profile", pg.swValues[i]) }
    hints: [ { k: "1-4", t: "profile" }, { k: "Tab", t: "section" }, { k: "?", t: "all keys" } ]

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: pg.tab !== 0
    eyebrow: [ String(pg.e.name || "Acme Gaming Mouse").toUpperCase(), Th.t("BUTTONS"), Th.t("PROFILES & GAMES"), Th.t("DEVICE") ][pg.tab]
    eyebrowMeta: [ perf.meta, Th.t("Buttons reported by the mouse"), Th.t("Profiles that follow the focused window"), Th.t("Read from the device") ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
    numValue: pg.tab === 0 && pg.present && pg.d.dpi !== undefined ? Math.round(pg.d.dpi) : -1
    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""
    numColor: pg.present ? Th.fg : Th.mu
    unit: pg.tab === 0 && pg.present ? "DPI" : ""
    // ---- tab 1: Buttons (from CardView > ButtonsPage)
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("buttons"); rows: pg.d.buttons || [] }
      }
    }

    // ---- tab 2: Profiles & Games (from CardView > ProfilesPage)
    Item {
      visible: pg.tab === 2; width: 600; height: col2.y + col2.height + 8
      Column {
        id: col2
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitToggleRow { label: Th.t("Per game"); key: "autoswitch"; ap: pg.ap; write: pg.put; absent: !pg.has("autoswitch"); disabled: !pg.present; tone: pg.tone; value: pg.d.autoswitch }
        InfoRows { visible: pg.has("games"); rows: pg.d.games || [] }
      }
    }

    // ---- tab 3: Device (CardView > Device tab)
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.listRow(8)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Sensor"), pg.present && pg.d.sensor !== undefined ? String(pg.d.sensor) : "–"],
          [Th.t("Weight"), pg.present && pg.d.weight !== undefined ? String(pg.d.weight) : "–"],
          [Th.t("Memory"), pg.present && pg.d.slots !== undefined ? String(pg.d.slots) : "–"],
          // TODO(read): more facts the helper reads (firmware, serial...). Read only.
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }
  }

  // the Performance controls sit over the frame at the column's own origin (the same place as on the gaming mouse page)
  PerfControls {
    x: FrameMetrics.colX
    visible: pg.tab === 0 && pg.has("dpi")
    st: perf
    c: pg.tone
  }
  // a failed write: red ring on the control and a Retry pill (the idle / applying / saved look is the source page's own: "Saving…" / "Saved" next to the numeral)
  Repeater {
    model: [ { k: "dpi", y: 352, h: 110 }, { k: "stage", y: 480, h: 54 }, { k: "rate", y: 578, h: 34 } ]
    Item {
      required property var modelData
      x: FrameMetrics.colX; y: modelData.y; width: 600; height: modelData.h; visible: pg.tab === 0
      ApplyMark { state: pg.ap.state(parent.modelData.k) === "failed" ? "failed" : ""; message: pg.ap.msg(parent.modelData.k); radius: 14; onRetry: pg.ap.retry(parent.modelData.k) }
    }
  }
  // "?": what this page answers to
  property bool keysOverlay: false
  KitKeys { shown: pg.keysOverlay; rows: [ [Th.t("Switch profile"), "1 - 4"], [Th.t("Next section"), "Tab"], [Th.t("All keys"), "?"] ]; onClosed: pg.keysOverlay = false }
}
