import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/modetone.js" as MT
import "../js/keys.js" as K

// MX Master 3 over Bluetooth, through logi-ctl (HID++ 2.0): Performance, Buttons,
// Wheels, Device. Read when the page becomes active (no polling); every write is
// read back by the helper and shown on the control that was clicked.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  property string logiHelper: Th.helper("logi-ctl")
  property string remapHelper: Th.helper("rigset-remap")
  width: 1128; height: 748
  readonly property int modeIdx: MT.hostIdx(d)   // the Easy-Switch host in use
  readonly property color tone: Th.modeTone(modeIdx)   // one colour per host
  readonly property var tabs: [ { ic: "dpi", n: "Performance" }, { ic: "mouse", n: "Buttons" }, { ic: "mouse", n: "Wheels" }, { ic: "chip", n: "Device" }, { ic: "layers", n: "Apps" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  function esc() { return tab === 4 && appsTab.esc() }
  function key(k) { }
  property alias logi: ctl
  onActiveChanged: if (active) ctl.read()

  readonly property var d: ctl.info
  readonly property var dpi: d.dpi || null
  readonly property var ss: d.smartshift || null
  readonly property var wh: d.wheel || null
  readonly property var th: d.thumb || null
  readonly property var bat: d.battery || null
  readonly property var hosts: d.hosts || null
  readonly property var controls: d.controls || []
  readonly property int cur: hosts ? hosts.current : 0
  readonly property string backupPath: "~/.local/state/io.github.sirallap.rigset/mx-master-3-backup.json"
  readonly property color batTone: !bat ? Th.good : (bat.charging || bat.full ? Th.good : (bat.level === "Critical" ? Th.urgent : (bat.level === "Low" ? Th.warn : Th.fg)))
  readonly property var presets: [400, 800, 1600, 2400, 4000]
  // hovered row (Buttons tab), shown on the photo
  property int hot: -1
  // Buttons tab: the row being edited (first remappable one, or the last edited), shown with the shared action picker
  property int sel: -1
  // 4 Back and 5 Forward: the two slivers on the outer side of the thumb wheel (5 front, 4 rear); 8: on the thumb wheel, kept clear of 5.
  readonly property var markerPos: [ [0.4496, 0.1456], [0.8027, 0.1286], [0.6121, 0.2045], [0.2456, 0.5605], [0.2428, 0.4527], [0.0813, 0.5897], [0.6121, 0.3915], [0.2737, 0.5021] ]
  // filled when the row is the selected one or is hovered
  function markerOn(i) { return pg.sel === i || pg.hot === i }
  property alias remapPicker: mxPicker
  readonly property var rules: d.remap_rules || ({})
  readonly property var mouseNames: [ { label: "Left click", name: "left", cid: 0x50 }, { label: "Right click", name: "right", cid: 0x51 }, { label: "Middle click", name: "middle", cid: 0x52 }, { label: "Back", name: "back", cid: 0x53 }, { label: "Forward", name: "forward", cid: 0x56 } ]
  function firstRemappable() { for (let i = 0; i < controls.length; i++) if (controls[i].reprogrammable) return i; return -1 }
  function ensureSel() { if (tab === 1 && (sel < 0 || sel >= controls.length || !controls[sel].reprogrammable)) sel = firstRemappable() }
  onControlsChanged: ensureSel()
  onTabChanged: ensureSel()
  // what a control does now: null = its own function
  function actionOf(c) {
    if (!c) return null
    const r = rules[c.cid]
    if (r) return r
    const t = parseInt(c.remap, 16)
    if (t && t !== parseInt(c.cid, 16)) { for (let i = 0; i < mouseNames.length; i++) if (mouseNames[i].cid === t) return { kind: "mouse", name: mouseNames[i].name } }
    return null
  }
  function actionText(a) {
    if (!a) return ""
    if (a.kind === "mouse") { for (let i = 0; i < mouseNames.length; i++) if (mouseNames[i].name === a.name) return Th.t("Mouse") + " \u00b7 " + Th.t(mouseNames[i].label); return Th.t("Mouse") }
    if (a.kind === "key") return Th.t("Keyboard") + " \u00b7 " + K.labelFor(a.mod, a.key)
    if (a.kind === "media") return Th.t("Media") + " \u00b7 " + Th.t(K.mediaLabel(a.code))
    return ""
  }
  function remapTo(a) {
    const c = controls[sel]
    if (!c || !c.reprogrammable) return
    const arg = a.kind === "mouse" ? "mouse:" + a.name : (a.kind === "key" ? "key:" + a.mod + ":" + a.key : "media:" + a.code)
    ctl.remap(c.cid, arg, Th.t(c.name) + ": " + actionText(a), "remap:" + c.cid)
  }
  function remapRestore(i) { const c = controls[i]; if (c) ctl.remap(c.cid, "restore", Th.t(c.name) + ": " + Th.t("original"), "remap:" + c.cid) }

  // one ApplyState for the page: the clicked control shows applying at the click, then saved, or failed + Retry
  ApplyState { id: ap }
  property alias applyStore: ap
  LogiCtl { id: ctl; kind: "master"; helperPath: pg.logiHelper; ap: ap }
  property string dpiSrc: "slider"   // which control asked for the DPI: "slider" or the preset value
  function setDpi(v, src) { dpiSrc = src === undefined ? "slider" : String(src); ctl.set(["dpi", String(Math.round(v))], "DPI " + Math.round(v), dpi ? { dpi: Object.assign({}, dpi, { cur: Math.round(v) }) } : null, "dpi") }
  function setMode(free) { ctl.set(["smartshift", free ? "free" : "ratchet", String(ss ? ss.threshold : 10)], free ? Th.t("Wheel: free-spin") : Th.t("Wheel: ratchet"), ss ? { smartshift: Object.assign({}, ss, { mode: free ? "free" : "ratchet" }) } : null, "mode") }
  function setThreshold(v) { ctl.set(["smartshift", ss && ss.mode === "free" ? "free" : "ratchet", String(Math.round(v))], Th.t("Threshold %1").arg(Math.round(v)), ss ? { smartshift: Object.assign({}, ss, { threshold: Math.round(v) }) } : null, "thr") }
  // the toggle flips at once (patch); the read-back replaces it, a failed write re-reads and puts it back
  function setBool(what, on, label) {
    const th = what === "thumb-invert", g = th ? pg.th : pg.wh, k = what === "hires" ? "hires" : "invert"
    const patch = g ? (th ? { thumb: Object.assign({}, g, { invert: on }) } : { wheel: Object.assign({}, g, { [k]: on }) }) : null
    ctl.set([what, on ? "on" : "off"], label + " " + (on ? Th.t("on") : Th.t("off")), patch, what)
  }


  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab; error: ctl.loaded && !ctl.failed ? "" : ctl.error; loading: !ctl.loaded && !ctl.failed
    // backdrop follows the wheel: ratchet = slow ticking rings, free-spin = fast flowing streaks
    fxKind: pg.ss && pg.ss.mode === "free" ? "free" : "ratchet"
    fxSpeed: pg.ss && pg.ss.mode === "free" ? 1 : 0.2
    cap1: "MX MASTER 3"
    cap2: "BLUETOOTH LE" + (pg.d.fw ? " · " + pg.d.fw : "")
    statusKind: pg.bat ? "battery" : "none"
    batteryPct: pg.bat ? pg.bat.pct : -1
    batteryWord: pg.bat ? pg.bat.level : ""
    batteryCharging: pg.bat ? pg.bat.charging : false
    switchReadOnly: true
    // the effect sits behind the big number: on list tabs it would draw under the rows
    fxShown: pg.tab === 0
    switcher: pg.hosts ? Array.from({ length: pg.hosts.count }, (_, i) => ({ ic: "monitor", tc: Th.mode(i), n: i === pg.cur ? Th.t("This PC") : Th.t("Host") + " " + (i + 1), num: 0, on: i === pg.cur })) : []
    onTabPick: function(i) { pg.tab = i }
    onRetry: ctl.read()

    // headline: eyebrow, numeral and unit per tab
    listMode: pg.tab === 1 || pg.tab === 3 || pg.tab === 4
    eyebrow: [ "MX MASTER 3", Th.t("BUTTONS"), Th.t("WHEELS"), Th.t("DEVICE"), Th.t("APPS") ][pg.tab]
    eyebrowMeta: pg.tab === 0 ? (pg.hosts ? Th.t("Easy-Switch %1 / %2 · this PC · Bluetooth").arg(pg.cur + 1).arg(pg.hosts.count) : Th.t("Bluetooth"))
      : (pg.tab === 1 ? Th.t("%1 controls reported by the mouse").arg(pg.controls.length)
      : (pg.tab === 2 ? Th.t("Scroll wheel and thumb wheel") : (pg.tab === 4 ? Th.t("Settings that follow the focused window") : Th.t("Read from the mouse over HID++ 4.5"))))
    numValue: pg.tab === 0 && pg.dpi !== null ? Math.round(dsl.shown) : -1
    numText: pg.tab === 0 ? (pg.dpi !== null ? "" : "–") : (pg.wh ? (pg.wh.hires ? Th.t("Smooth") : Th.t("Stepped")) : "–")
    numColor: pg.tab === 0 ? (pg.dpi !== null ? Th.fg : Th.mu) : (pg.wh ? Th.fg : Th.mu)
    unit: pg.tab === 0 && pg.dpi !== null ? "DPI" : ""

    // ---- Performance
    Item {
      visible: pg.tab === 0; width: 600; height: FrameMetrics.b(678) + 16
      MxSlider { accName: Th.t("DPI");
        id: dsl
        y: FrameMetrics.row(0) + 29; width: 600; tone: pg.tone   // track on the PRO X ruler line (y 389)
        from: pg.dpi ? pg.dpi.min : 200; to: pg.dpi ? pg.dpi.max : 4000; step: pg.dpi ? pg.dpi.step : 50
        log: true; enabledState: pg.dpi !== null
        value: pg.dpi ? pg.dpi.cur : 200
        ticks: [ { v: 200, t: "200" }, { v: 400, t: "400" }, { v: 800, t: "800" }, { v: 1600, t: "1.6k" }, { v: 3200, t: "3.2k" }, { v: 4000, t: "4k" } ]
        applyState: pg.dpiSrc === "slider" ? ap.state("dpi") : ""; applyMsg: ap.msg("dpi"); onRetry: ap.retry("dpi")
        onCommitted: function(v) { pg.setDpi(v, "slider") }
      }
      // presets
      Rectangle {
        y: FrameMetrics.b(480); width: 600; height: 54; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        Row {
          x: 4; y: 4; spacing: 2
          Repeater {
            model: pg.presets
            Rectangle {
              id: cell
              required property int index
              required property int modelData
              readonly property bool on: pg.dpi !== null && pg.dpi.cur === modelData
              width: (592 - 8) / 5; height: 44; radius: 10
              color: on ? Qt.alpha(pg.tone, 0.17) : (cm.containsMouse ? Th.fa(0.04) : "transparent")
              Behavior on color { ColorAnimation { duration: Style.duration(120) } }
              Row {
                anchors.centerIn: parent; spacing: 9
                PText { text: String(cell.index + 1); mono: true; px: 11; opacity: 0.65; color: cell.on ? pg.tone : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
                PText { text: String(cell.modelData); px: 16; font.weight: cell.on ? Font.DemiBold : Font.Medium; font.features: ({ "tnum": 1 }); color: cell.on ? pg.tone : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
              }
              ApplyMark { state: pg.dpiSrc === String(cell.modelData) ? ap.state("dpi") : ""; message: ap.msg("dpi"); tone: pg.tone; radius: 10; onRetry: ap.retry("dpi") }
              Hit { name: String(cell.modelData) + " DPI"; role: Accessible.RadioButton; checked: cell.on; id: cm; anchors.fill: parent; hoverEnabled: true; enabled: pg.dpi !== null; cursorShape: Qt.PointingHandCursor; onClicked: pg.setDpi(cell.modelData, cell.modelData) }
            }
          }
        }
      }
      // SmartShift
      Item {
        y: FrameMetrics.b(578); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Wheel mode"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Seg { accName: Th.t("Wheel mode");
          x: FrameMetrics.ctlX; opacity: pg.ss ? 1 : 0.4; locked: !pg.ss
          model: [Th.t("Ratchet"), Th.t("Free-spin")]
          index: pg.ss && pg.ss.mode === "free" ? 1 : 0
          tone: Th.fg
          applyState: ap.state("mode"); applyMsg: ap.msg("mode"); onRetry: ap.retry("mode")
          onPicked: function(i) { pg.setMode(i === 1) }
        }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Th.t("SmartShift"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
      }
      Item {
        y: FrameMetrics.b(628); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Threshold"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        MxSlider { accName: Th.t("Threshold");
          x: 90; width: 420; compact: true; tone: pg.tone
          from: 1; to: 50; step: 1; value: pg.ss && pg.ss.threshold <= 50 ? pg.ss.threshold : 10
          enabledState: pg.ss !== null
          applyState: ap.state("thr"); applyMsg: ap.msg("thr"); onRetry: ap.retry("thr")
          onCommitted: function(v) { pg.setThreshold(v) }
          id: tsl
        }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: pg.ss ? Th.t("%1 of 50").arg(Math.round(tsl.shown)) : "–"; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
      }
      PText { y: FrameMetrics.b(678); width: 600; text: Th.t("A fast flick past the threshold frees the wheel."); color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    }

    // ---- Buttons: the list and the shared action picker (Mouse functions / Keyboard key / Media)
    Item {
      id: btab
      visible: pg.tab === 1; width: 600; height: FrameMetrics.listRow(0) + pg.controls.length * 32 + 8 + 306 + 8
      Column {
        id: blist
        y: FrameMetrics.listRow(0); width: 600
        Repeater {
          model: pg.controls
          Rectangle {
            id: row
            required property int index
            required property var modelData
            readonly property bool on: pg.sel === index
            readonly property var act: pg.actionOf(modelData)
            width: 600; height: 32; radius: 10   // 8 rows + the 306 px picker must fit the panel
            color: on ? Qt.alpha(pg.tone, 0.11) : (rm.containsMouse && row.modelData.reprogrammable ? Th.fa(0.04) : "transparent")
            border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.38) : "transparent"
            Rectangle { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 22; height: 22; radius: 6; color: row.on ? pg.tone : "transparent"; border.width: 1; border.color: row.on ? pg.tone : Th.fa(0.14)
              PText { anchors.centerIn: parent; text: String(row.index + 1); mono: true; px: 11; color: row.on ? Th.on : Th.mu } }
            PText { x: 42; anchors.verticalCenter: parent.verticalCenter; width: 200; text: Th.t(row.modelData.name); px: 14 }
            Chip { id: rowChip; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; h: 24; px: 11.5
              // the control id is for developers: say what the button does, or whether it can be changed
              text: row.act ? pg.actionText(row.act) : (row.modelData.reprogrammable ? Th.t("Can be remapped") : Th.t("Fixed")); tone: row.act || row.on ? pg.tone : Th.mu; tinted: !!row.act; maxWidth: 250 }
            Btn { visible: !!row.act; anchors.right: rowChip.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; h: 24; text: Th.t("Restore"); icon: "undo"
              enabledState: !ctl.busy; onClicked: pg.remapRestore(row.index) }
            ApplyMark { state: ap.state("remap:" + row.modelData.cid); message: ap.msg("remap:" + row.modelData.cid); tone: pg.tone; pad: 0; onRetry: ap.retry("remap:" + row.modelData.cid) }
            Hit { name: Th.t(row.modelData.name); role: Accessible.RadioButton; checked: row.on; id: rm; anchors.fill: parent; z: -1; hoverEnabled: true; cursorShape: row.modelData.reprogrammable ? Qt.PointingHandCursor : Qt.ArrowCursor
              onContainsMouseChanged: pg.hot = containsMouse ? row.index : -1
              onClicked: if (row.modelData.reprogrammable) pg.sel = row.index }
          }
        }
      }
      ActionPicker {
        id: mxPicker
        y: FrameMetrics.listRow(0) + pg.controls.length * 32 + 8; visible: pg.sel >= 0 && pg.sel < pg.controls.length
        c: pg.tone
        tag: pg.sel >= 0 && pg.sel < pg.controls.length ? pg.controls[pg.sel].name : ""
        mouseItems: pg.mouseNames
        current: pg.sel >= 0 && pg.sel < pg.controls.length ? pg.actionOf(pg.controls[pg.sel]) : null
        keyNote: Th.t("Works on this PC only: the mouse does not store it.")
        onAssigned: function(act) { pg.remapTo(act) }
      }
    }

    // ---- Wheels
    Item {
      visible: pg.tab === 2; width: 600; height: FrameMetrics.row(2) + 34 + 40 + 70
      Repeater {
        model: [
          { i: 0, n: "Smooth scroll", on: pg.wh ? pg.wh.hires : false, ok: pg.wh !== null, h: "High-resolution wheel events", w: "hires", l: "Smooth scroll" },
          { i: 1, n: "Invert scroll", on: pg.wh ? pg.wh.invert : false, ok: pg.wh !== null, h: "Reverses the main wheel", w: "wheel-invert", l: "Invert scroll" },
          { i: 2, n: "Invert thumb", on: pg.th ? pg.th.invert : false, ok: pg.th !== null, h: "Reverses horizontal scroll", w: "thumb-invert", l: "Thumb wheel invert" }
        ]
        Item {
          required property var modelData
          y: FrameMetrics.row(modelData.i); width: 600; height: FrameMetrics.rowH
          opacity: modelData.ok ? 1 : 0.4
          PText { y: 8; width: FrameMetrics.labelW; text: Th.t(modelData.n); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
          Tog { accName: Th.t(modelData.n); x: FrameMetrics.ctlX; y: 6; on: modelData.on; tone: pg.tone; applyState: ap.state(modelData.w); applyMsg: ap.msg(modelData.w); onRetry: ap.retry(modelData.w); onToggled: { if (modelData.ok) pg.setBool(modelData.w, !modelData.on, Th.t(modelData.l)); } }
          PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Th.t(modelData.h); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
        }
      }
      Rectangle {
        y: FrameMetrics.row(2) + 34 + 40; width: 600; height: 70; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        PText { x: 16; y: 14; text: Th.t("Wheel mode"); color: Th.dim; px: 12; font.weight: Font.Normal }
        PText { x: 16; y: 36; width: 568; text: pg.ss ? (pg.ss.mode === "free" ? Th.t("Free-spin") : Th.t("Ratchet") + " · " + Th.t("threshold %1").arg(pg.ss.threshold)) + " · " + Th.t("change in Performance") : "–"; px: 13.5 }
      }
    }

    // ---- Device
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.l(512) + 92
      Column {
        y: FrameMetrics.listRow(0); width: 600
        Repeater {
          model: [
            [Th.t("Model"), pg.d.name || "MX Master 3"],
            [Th.t("Sensor"), pg.dpi ? Th.t("%1 to %2 DPI, step %3").arg(pg.dpi.min).arg(pg.dpi.max).arg(pg.dpi.step) : "–"],
            [Th.t("Connection"), Th.t("Bluetooth LE") + " · " + Th.t("this PC")],
            [Th.t("Battery"), pg.bat ? Th.t(pg.bat.level) + (pg.bat.charging ? " · " + Th.t("charging") : "") + " · " + Th.t("step") + " " + pg.bat.pct + " %" : "–"],
            [Th.t("Easy-Switch"), pg.hosts ? Th.t("%1 hosts · now on %2").arg(pg.hosts.count).arg(pg.cur + 1) : "–"],
            [Th.t("Buttons"), Th.t("%1 controls").arg(pg.controls.length)],
            [Th.t("Firmware"), pg.d.fw || "–"]
          ]
          Item {
            required property var modelData
            width: 600; height: FrameMetrics.listRowH
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
            PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
            PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 440; text: modelData[1]; px: 13.5 }
          }
        }
      }
      // Easy-Switch slots (this mouse has no host names)
      Item {
        y: FrameMetrics.l(404); width: 600; height: 40
        PText { y: 10; width: FrameMetrics.listLabelW; text: Th.t("Hosts"); color: Th.mu; px: 13; font.weight: Font.Normal }
        Row {
          x: FrameMetrics.listValueX; y: 6; spacing: 8
          Repeater {
            model: pg.hosts ? pg.hosts.count : 0
            Chip { required property int index; h: 28; icon: index === pg.cur ? "monitor" : ""; text: (index + 1) + (index === pg.cur ? "  " + Th.t("this PC") : ""); tone: index === pg.cur ? pg.tone : Th.mu; tinted: index === pg.cur }
          }
        }
      }
      PText { y: FrameMetrics.l(470); text: [Th.t("Offline"), Th.t("No account"), Th.t("No telemetry"), Th.t("Follows the Omarchy theme")].join("  ·  "); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Rectangle {
        y: FrameMetrics.l(512); width: 600; height: 92; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        PText { x: 14; y: 14; text: Th.t("Original settings saved before the first change"); color: Th.dim; px: 12; font.weight: Font.Normal }
        Btn {
          text: restoreArm.armed ? Th.t("Click again to confirm") : Th.t("Restore original"); icon: "undo"; enabledState: !ctl.busy
          anchors.right: parent.right; anchors.rightMargin: 14; y: 8; h: 26
          applyState: ap.state("restore"); applyMsg: ap.msg("restore"); onRetry: ap.retry("restore")
          onClicked: restoreArm.press()
        }
        ConfirmArm { id: restoreArm; onConfirmed: ctl.restore("restore") }
        PText { x: 14; y: 50; text: pg.backupPath; mono: true; px: 12; color: Th.fg2; font.weight: Font.Normal }
      }
    }

    // ---- Apps (per-app settings, rigset-appwatch)
    Item {
      visible: pg.tab === 4; width: 600; height: appsTab.height + 24
      MxApps { id: appsTab; y: FrameMetrics.listRow(0); devKey: "mx-master"; tone: pg.tone; devInfo: pg.d; active: pg.active && pg.tab === 4 }
    }

    // photo markers: numbers match the Buttons list; positions are fractions of the photo (mx-art.png).
    stage: Repeater {
      model: pg.tab === 1 ? pg.markerPos.slice(0, pg.controls.length) : []
      Rectangle {
        required property int index
        required property var modelData
        readonly property bool on: pg.markerOn(index)
        x: fr.photoRect.x + modelData[0] * fr.photoRect.width - 11; y: fr.photoRect.y + modelData[1] * fr.photoRect.height - 11; width: 22; height: 22; radius: 11
        color: on ? pg.tone : Qt.alpha(Th.bg1, 0.85); border.width: 1; border.color: on ? pg.tone : Th.fa(0.25)
        PText { anchors.centerIn: parent; text: String(index + 1); mono: true; px: 11; color: on ? Th.on : Th.fg2 }
      }
    }
  }
}
