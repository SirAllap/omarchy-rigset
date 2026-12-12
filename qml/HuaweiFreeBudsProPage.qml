import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF
import "../js/modetone.js" as MT

// HUAWEI FreeBuds Pro (first generation): noise control modes and their strength, wear sensor, long press. From the headphones-anc kit
// (templates/headphones-anc/, itself derived from qml/Xm4Page.qml): same tabs, same frame, same components. Helper: helpers/huawei-freebuds-pro-ctl.
// Every feature section is an OPTIONAL block: it shows only when the helper's `read` lists its name in `features`; a hidden block leaves no gap.
// Built only from the shared kit (qml/Kit*.qml): every control has the same states (idle / applying / saved / failed + Retry / disabled / absent) on every device;
// the page only passes values and the write function put(). Rules baked in: it never writes on open (a write goes through put(): ignored in the first 500 ms and for a device that is not there);
// it exists only while the device answers (present); every string goes through Th.t().
Item {
  id: pg
  property var e: ({})                 // the device-list entry: { id, kind, name, link }
  property bool active: false          // the panel is open on this page
  property int tab: 0
  // the helper: helpers/huawei-freebuds-pro-ctl (Huawei SPP, RFCOMM channel 1). The tests point this at its simulated earbud.
  property string helper: Th.helper("huawei-freebuds-pro-ctl")
  width: FrameMetrics.cardW; height: FrameMetrics.cardH

  readonly property var tabs: [ { ic: "note", n: "Sound" }, { ic: "gear", n: "Controls" }, { ic: "bt", n: "Connection" }, { ic: "chip", n: "Device" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // digit keys pick a pill, like the source page; no other shortcuts
  function key(k) { const i = parseInt(k) - 1; if (i >= 0 && i < swValues.length) ask("mode", swValues[i]) }
  // the current listening mode (anc / ambient / off) is the mode colour: art, glass body, glow and chip all follow it (same as Xm4Page)
  readonly property int modeIdx: present && d.mode !== undefined ? MT.xm4Idx(String(d.mode)) : -1
  readonly property color tone: Th.modeTone(modeIdx)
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
  readonly property var levelValues: ["comfort", "normal", "ultra", "dynamic"]
  readonly property var ambientValues: ["normal", "voice"]
  readonly property var touchValues: ["off", "noise"]
  property var bt: null    // the last helpers/bt-ctl status, fed back by BtCodecRow
  readonly property var swValues: ["anc", "ambient", "off"]

  DeviceFrame {
    id: fr
    modeName: pg.present && pg.d.mode !== undefined ? String(pg.d.mode) : ""
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    // the photo is chosen in qml/DevArt.qml (assets/art/huawei-art.png)
    cap1: String(pg.e.name || "HUAWEI FreeBuds Pro").toUpperCase()
    cap2: pg.linkText.toUpperCase() + (pg.present && pg.d.codec ? " · " + String(pg.d.codec).toUpperCase() : "")
    // battery = the global percent the earbuds report (01 08). statusKind "battery" shows the pill with the percent; a device without battery uses "chip".
    statusKind: pg.present && pg.d.battery !== undefined ? "battery" : "chip"
    batteryPct: pg.present && pg.d.battery !== undefined ? pg.d.battery : -1
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: Th.good
    // the 3 mode pills of Xm4Page (keys 1-3) (the same pills, the same call)
    switcher: [ { ic: "headphones", n: Th.t("Noise cancelling"), tc: Th.mode(0), num: 1, on: pg.present && pg.d.mode === pg.swValues[0] }, { ic: "waves", n: Th.t("Ambient"), tc: Th.mode(1), num: 2, on: pg.present && pg.d.mode === pg.swValues[1] }, { ic: "hp-off", n: Th.t("Off"), tc: Th.mode(2), num: 3, on: pg.present && pg.d.mode === pg.swValues[2] } ]
    onSwitchPick: function(i) { pg.ask("mode", pg.swValues[i]) }
    hints: [ { k: "1-3", t: "mode" }, { k: "Tab", t: "focus" } ]

    // headline: kicker, numeral, unit (the kicker sits at ONE y on every tab; list tabs have no numeral)
    listMode: pg.tab !== 0
    eyebrow: [ String(pg.e.name || "HUAWEI FreeBuds Pro").toUpperCase(), Th.t("CONTROLS"), Th.t("CONNECTION"), Th.t("DEVICE") ][pg.tab]
    eyebrowMeta: [ pg.linkText, Th.t("What the earbuds do on a long press"), Th.t("Codec and delay"), Th.t("Read from the device") ][pg.tab]
    // the hero numeral: d.battery (global percent)
    numValue: pg.tab === 0 && pg.present && pg.d.battery !== undefined ? Math.round(pg.d.battery) : -1
    numText: pg.tab === 0 ? (pg.present ? "" : "–") : ""
    numColor: pg.present ? Th.fg : Th.mu
    unit: pg.tab === 0 && pg.present ? "% BATTERY" : ""
    // ---- tab 0: Sound: the strength of the active mode (cancelling level, or awareness voice boost). No EQ on this model.
    Item {
      visible: pg.tab === 0; width: 600; height: col0.y + col0.height + 8
      Column {
        id: col0
        y: FrameMetrics.row(0); width: 600; spacing: 16
        // each row exists only in its mode: the earbuds take a level only for the mode that is on
        KitSegRow { label: Th.t("Cancelling"); key: "level"; ap: pg.ap; write: pg.put; absent: !pg.has("level") || pg.d.mode !== "anc"; disabled: !pg.present
          model: [Th.t("Comfort"), Th.t("Normal"), Th.t("Ultra"), Th.t("Dynamic")]; values: pg.levelValues; value: pg.d.level }
        KitSegRow { label: Th.t("Ambient"); key: "ambient"; ap: pg.ap; write: pg.put; absent: !pg.has("ambient") || pg.d.mode !== "ambient"; disabled: !pg.present
          model: [Th.t("Normal"), Th.t("Voice boost")]; values: pg.ambientValues; value: pg.d.ambient }
      }
    }

    // ---- tab 1: Controls (from Xm4Page Controls)
    Item {
      visible: pg.tab === 1; width: 600; height: col1.y + col1.height + 8
      Column {
        id: col1
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        KitToggleRow { label: Th.t("Wear sensor"); key: "wear"; ap: pg.ap; write: pg.put; absent: !pg.has("wear"); disabled: !pg.present; tone: pg.tone; value: pg.d.wear }
        KitSegRow { label: Th.t("Long press"); key: "touch"; ap: pg.ap; write: pg.put; absent: !pg.has("touch"); disabled: !pg.present
          model: [Th.t("Off"), Th.t("Noise control")]; values: pg.touchValues; value: pg.d.touch }
      }
    }

    // ---- tab 2: Connection (from Xm4Page Connection: BtCodecRow (codec, LDAC quality, low delay))
    Item {
      visible: pg.tab === 2; width: 600; height: col2.y + col2.height + 8
      Column {
        id: col2
        y: FrameMetrics.listRow(0); width: 600; spacing: 16
        // the shared codec controls (qml/BtCodecRow.qml, helpers/bt-ctl): pass the address and keep the last status; never copy its rows
        BtCodecRow { id: codecRow; address: pg.e.address || ""; active: pg.active; tone: pg.tone; bt: pg.bt; onUpdated: function(r) { pg.bt = r } }
      }
    }

    // ---- tab 3: Device (Xm4Page Device)
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.listRow(7)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Codec"), pg.present && pg.d.codec !== undefined ? String(pg.d.codec) : "–"],
          [Th.t("Firmware"), pg.present && pg.d.fw !== undefined ? String(pg.d.fw) : "–"],
          [Th.t("Hardware"), pg.present && pg.d.hw ? String(pg.d.hw) : "–"],
          [Th.t("Left · right · case"), pg.present && pg.d.battery_l !== undefined ? pg.d.battery_l + " % · " + pg.d.battery_r + " % · " + pg.d.battery_case + " %" : "–"]
        ]
      }
    }
  }
}
