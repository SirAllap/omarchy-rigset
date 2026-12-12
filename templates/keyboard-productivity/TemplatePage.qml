import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE keyboard-productivity: productivity keyboard: backlight, Fn keys, Easy-Switch, apps.
// Derived from qml/MxKeysPage.qml (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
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

  readonly property var tabs: [ { ic: "kbd", n: "Keys" }, { ic: "bolt", n: "Backlight" }, { ic: "bt", n: "Easy-Switch" }, { ic: "chip", n: "Device" }, { ic: "layers", n: "Apps" } ]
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
  readonly property var fnValues: ["media", "function"]
  readonly property var backlightValues: ["off", "auto", "on"]
  readonly property var swValues: [1, 2, 3]

  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "Acme Office Keyboard").toUpperCase()
    cap2: pg.linkText.toUpperCase()   // TODO(caption)
    // TODO(read): battery. statusKind "battery" shows the pill with the percent; a device without battery uses "chip".
    statusKind: pg.present && pg.d.battery !== undefined ? "battery" : "chip"
    batteryPct: pg.present && pg.d.battery !== undefined ? pg.d.battery : -1
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: Th.good
    // the Easy-Switch pills of MxKeysPage (the same pills, the same call)
    switcher: [ { ic: "monitor", n: Th.t("Host 1"), tc: Th.mode(0), num: 0, on: pg.present && pg.d.host === pg.swValues[0] }, { ic: "monitor", n: Th.t("Host 2"), tc: Th.mode(1), num: 0, on: pg.present && pg.d.host === pg.swValues[1] }, { ic: "monitor", n: Th.t("Host 3"), tc: Th.mode(2), num: 0, on: pg.present && pg.d.host === pg.swValues[2] } ]
    switchReadOnly: true
    hints: [ { k: "Tab", t: "section" } ]
    // keyboards: the "At a glance" card under the photo, [{ k, v, tone }]
    glance: [ { k: Th.t("Layout"), v: pg.present ? String(pg.d.layout || "–") : "–" }, { k: Th.t("Battery"), v: pg.present && pg.d.battery !== undefined ? pg.d.battery + " %" : "–" } ]

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: pg.tab !== 0
    eyebrow: [ String(pg.e.name || "Acme Office Keyboard").toUpperCase(), Th.t("BACKLIGHT"), Th.t("EASY-SWITCH"), Th.t("DEVICE"), Th.t("APPS") ][pg.tab]
    eyebrowMeta: [ pg.linkText, Th.t("Backlight of the keys"), Th.t("Hosts the keyboard remembers"), Th.t("Read from the device"), Th.t("Settings that follow the focused window") ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
    numValue: pg.tab === 0 && pg.present && pg.d.battery !== undefined ? Math.round(pg.d.battery) : -1
    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""
    numColor: pg.present ? Th.fg : Th.mu
    unit: pg.tab === 0 && pg.present ? "% BATTERY" : ""
    // ---- tab 0: Keys (from MxKeysPage Keys)
    Item {
      visible: pg.tab === 0; width: 600; height: col0.y + col0.height + 8
      Column {
        id: col0
        y: FrameMetrics.row(0); width: 600; spacing: 16
        KitSegRow { label: Th.t("Fn keys"); key: "fn"; ap: pg.ap; write: pg.put; absent: !pg.has("fn"); disabled: !pg.present
          model: [Th.t("Media"), Th.t("Function")]; values: pg.fnValues; value: pg.d.fn }
        KitToggleRow { label: Th.t("Swap Alt"); key: "swap"; ap: pg.ap; write: pg.put; absent: !pg.has("swap"); disabled: !pg.present; tone: pg.tone; value: pg.d.swap }
      }
    }

    // ---- tab 1: Backlight (from MxKeysPage Backlight)
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitSegRow { label: Th.t("Backlight"); key: "backlight"; ap: pg.ap; write: pg.put; absent: !pg.has("backlight"); disabled: !pg.present
          model: [Th.t("Off"), Th.t("Auto"), Th.t("On")]; values: pg.backlightValues; value: pg.d.backlight }
        KitSliderRow { label: Th.t("Level"); key: "level"; ap: pg.ap; write: pg.put; absent: !pg.has("level"); disabled: !pg.present
          from: 0; to: 6; step: 1; tone: pg.tone; value: pg.d.level }
        KitToggleRow { label: Th.t("Hands near"); key: "proximity"; ap: pg.ap; write: pg.put; absent: !pg.has("proximity"); disabled: !pg.present; tone: pg.tone; value: pg.d.proximity }
      }
    }

    // ---- tab 2: Easy-Switch (from MxKeysPage Easy-Switch)
    Item {
      visible: pg.tab === 2; width: 600; height: col2.y + col2.height + 8
      Column {
        id: col2
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("hosts"); rows: pg.d.hosts || [] }
      }
    }

    // ---- tab 3: Device (MxKeysPage Device)
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.listRow(7)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Layout"), pg.present && pg.d.layout !== undefined ? String(pg.d.layout) : "–"],
          [Th.t("Firmware"), pg.present && pg.d.fw !== undefined ? String(pg.d.fw) : "–"],
          // TODO(read): more facts the helper reads (firmware, serial...). Read only.
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }

    // ---- tab 4: Apps (from MxKeysPage Apps)
    Item {
      visible: pg.tab === 4; width: 600; height: col4.y + col4.height + 8
      Column {
        id: col4
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("apps"); rows: pg.d.apps || [] }
      }
    }
  }
}
