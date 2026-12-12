import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// TEMPLATE keyboard-mechanical: mechanical keyboard with QMK/VIA: keymap, layers, lighting, macros, knob.
// Derived from qml/Q3Page.qml (a page we already ship): same tabs, same feature sections, same frame, same components. Copy it to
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

  readonly property var tabs: [ { ic: "kbd", n: "Keys" }, { ic: "layers", n: "Layers" }, { ic: "bolt", n: "Lighting" }, { ic: "chip", n: "Device" }, { ic: "play", n: "Macros" } ]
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
  readonly property var layerValues: [0, 1, 2, 3]
  readonly property var knobValues: ["volume", "scroll", "zoom"]
  readonly property var effectValues: ["off", "solid", "breathe", "rainbow"]

  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // TODO(photo): the photo (your own, or one you are licensed to use) is chosen in qml/DevArt.qml (one line per model); without it the frame shows the kind's line-art icon.
    cap1: String(pg.e.name || "Acme Mechanical Keyboard").toUpperCase()
    cap2: pg.linkText.toUpperCase()   // TODO(caption)
    statusKind: "chip"
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: pg.present ? Th.good : Th.mu

    hints: [ { k: "Tab", t: "section" } ]
    // keyboards: the "At a glance" card under the photo, [{ k, v, tone }]
    glance: [ { k: Th.t("Layout"), v: pg.present ? String(pg.d.layout || "–") : "–" }, { k: Th.t("Battery"), v: pg.present && pg.d.battery !== undefined ? pg.d.battery + " %" : "–" } ]

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: pg.tab !== 0
    eyebrow: [ String(pg.e.name || "Acme Mechanical Keyboard").toUpperCase(), Th.t("LAYERS"), Th.t("LIGHTING"), Th.t("DEVICE"), Th.t("MACROS") ][pg.tab]
    eyebrowMeta: [ pg.linkText, Th.t("Layers stored in the keyboard"), Th.t("Lighting effect of the keys"), Th.t("Read from the device"), Th.t("Macros stored in the keyboard") ][pg.tab]
    // TODO(read): the field of the hero numeral. Must be a number in the helper's `read` answer.
    numValue: pg.tab === 0 && pg.present && pg.d.layer !== undefined ? Math.round(pg.d.layer) : -1
    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""
    numColor: pg.present ? Th.fg : Th.mu
    unit: pg.tab === 0 && pg.present ? "LAYER" : ""
    // ---- tab 0: Keys (from Q3Page Keys (the key map overlay stays in Q3Page: KeyOverlay))
    Item {
      visible: pg.tab === 0; width: 600; height: col0.y + col0.height + 8
      Column {
        id: col0
        y: FrameMetrics.row(0); width: 600; spacing: 16
        KitSegRow { label: Th.t("Layer"); key: "layer"; ap: pg.ap; write: pg.put; absent: !pg.has("layer"); disabled: !pg.present
          model: [Th.t("1"), Th.t("2"), Th.t("3"), Th.t("4")]; values: pg.layerValues; value: pg.d.layer }
        KitSegRow { label: Th.t("Knob"); key: "knob"; ap: pg.ap; write: pg.put; absent: !pg.has("knob"); disabled: !pg.present
          model: [Th.t("Volume"), Th.t("Scroll"), Th.t("Zoom")]; values: pg.knobValues; value: pg.d.knob }
        KitToggleRow { label: Th.t("Win lock"); key: "winlock"; ap: pg.ap; write: pg.put; absent: !pg.has("winlock"); disabled: !pg.present; tone: pg.tone; value: pg.d.winlock }
        InfoRows { visible: pg.has("keymap"); rows: pg.d.keymap || [] }
      }
    }

    // ---- tab 1: Layers (from Q3Page Layers)
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("layers"); rows: pg.d.layers || [] }
      }
    }

    // ---- tab 2: Lighting (from Q3Page Lighting)
    Item {
      visible: pg.tab === 2; width: 600; height: col2.y + col2.height + 8
      Column {
        id: col2
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitSegRow { label: Th.t("Effect"); key: "effect"; ap: pg.ap; write: pg.put; absent: !pg.has("effect"); disabled: !pg.present
          model: [Th.t("Off"), Th.t("Solid"), Th.t("Breathe"), Th.t("Rainbow")]; values: pg.effectValues; value: pg.d.effect }
        KitSliderRow { label: Th.t("Brightness"); key: "brightness"; ap: pg.ap; write: pg.put; absent: !pg.has("brightness"); disabled: !pg.present
          from: 0; to: 100; step: 5; tone: pg.tone; value: pg.d.brightness }
        KitSliderRow { label: Th.t("Hue"); key: "hue"; ap: pg.ap; write: pg.put; absent: !pg.has("hue"); disabled: !pg.present
          from: 0; to: 255; step: 5; tone: pg.tone; value: pg.d.hue }
      }
    }

    // ---- tab 3: Device (Q3Page Device)
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.listRow(8)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Layout"), pg.present && pg.d.layout !== undefined ? String(pg.d.layout) : "–"],
          [Th.t("Protocol"), pg.present && pg.d.proto !== undefined ? String(pg.d.proto) : "–"],
          [Th.t("Firmware"), pg.present && pg.d.fw !== undefined ? String(pg.d.fw) : "–"],
          // TODO(read): more facts the helper reads (firmware, serial...). Read only.
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }

    // ---- tab 4: Macros (from Q3Page Macros)
    Item {
      visible: pg.tab === 4; width: 600; height: col4.y + col4.height + 8
      Column {
        id: col4
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        InfoRows { visible: pg.has("macros"); rows: pg.d.macros || [] }
      }
    }
  }
}
