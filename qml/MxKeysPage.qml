import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/mxkeys.js" as MK
import "../js/modetone.js" as MT
import "../js/keys.js" as K
import "../js/binds.js" as HB

// MX Keys Mini over Bluetooth, through logi-ctl (HID++ 2.0): Keys, Backlight,
// Easy-Switch (read only), Device. Read when the page becomes active (no polling);
// every write is read back by the helper and shown on the control that was clicked.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  readonly property int modeIdx: MT.hostIdx(d)   // the Easy-Switch host in use
  readonly property color tone: Th.modeTone(modeIdx)   // one colour per host
  readonly property var tabs: [ { ic: "kbd", n: "Keys" }, { ic: "bolt", n: "Backlight" }, { ic: "bt", n: "Easy-Switch" }, { ic: "chip", n: "Device" }, { ic: "layers", n: "Apps" } ]
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  function esc() { return tab === 4 && appsTab.esc() }
  function key(k) { if (tab === 0 && (k === "[" || k === "]")) { selId = MK.step(selId, k === "]" ? 1 : -1); hovId = "" } }
  property alias logi: ctl
  property string logiHelper: Th.helper("logi-ctl")
  property string remapHelper: Th.helper("rigset-remap")
  onActiveChanged: if (active) { ctl.read(); bindsProc.running = true }
  // what this system binds (read only): the combo a key sends is named by its bind, and the picker lists the binds
  property var hyprCmd: ["hyprctl", "-j", "binds"]
  property var binds: []
  readonly property var sysItems: HB.items(binds)
  Process {
    id: bindsProc
    command: pg.hyprCmd
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { try { const l = JSON.parse(text); pg.binds = Array.isArray(l) ? l : [] } catch (e) { pg.binds = [] } } }
  }
  // "Sends Ctrl+Super+Space · here: Background switcher" for a key whose combo is known, else ""
  function sendsText(k) {
    if (!k || !k.sends) return ""
    const h = HB.hereOf(binds, k.sends.mod, k.sends.usage)
    return Th.t("Sends %1").arg(K.labelFor(k.sends.mod, k.sends.usage)) + " \u00b7 " + Th.t("here: %1").arg(h !== "" ? h : Th.t("nothing bound"))
  }

  readonly property var d: ctl.info
  readonly property var bat: d.battery || null
  readonly property var bl: d.backlight || null
  readonly property var hs: d.hosts || null
  readonly property var hostList: hs && hs.hosts ? hs.hosts : []
  readonly property var fn: d.fn || null
  readonly property var plat: d.platform || null   // MultiPlatform 0x4531 read: { os: "mac"|"windows", ... }; null on a firmware without it
  readonly property string osMode: plat && plat.os ? plat.os : "mac"
  readonly property var controls: d.controls || []
  readonly property int cur: hs ? hs.current : 0
  readonly property bool manual: bl !== null && bl.mode === "manual"
  // Keys tab: key map selection (click pins, hover previews); nothing here writes to the keyboard
  property string selId: ""
  property string hovId: ""
  readonly property string showId: hovId !== "" ? hovId : selId
  readonly property var showKey: showId !== "" ? MK.byId(showId) : null
  function ctlOf(cid) { for (const c of controls) if (c.cid === cid) return c; return null }
  // Remap (Keys tab): a programmable key takes a keyboard key or a media key, with the shared ActionPicker.
  // Easy-Switch (0x00D1-0x00D3, the F1-F3 keys), 0x00C2 and 0x00C3 are never offered; the helper refuses them too.
  readonly property var neverCids: ["0x00C2", "0x00C3", "0x00D1", "0x00D2", "0x00D3"]
  function editable(c) { return !!c && c.reprogrammable === true && neverCids.indexOf(c.cid) < 0 }
  readonly property var rules: d.remap_rules || ({})
  readonly property var selKey: selId !== "" ? MK.byId(selId) : null
  readonly property var selCtl: selKey && selKey.cid !== "" ? ctlOf(selKey.cid) : null
  readonly property bool editing: editable(selCtl)
  property alias remapPicker: keyPicker
  // what a control does now: null = its own function
  function actionOf(c) { return c && rules[c.cid] ? rules[c.cid] : null }
  function actionText(a) {
    if (!a) return ""
    if (a.kind === "key") return Th.t("Keyboard") + " \u00b7 " + K.labelFor(a.mod, a.key)
    if (a.kind === "media") return Th.t("Media") + " \u00b7 " + Th.t(K.mediaLabel(a.code))
    return ""
  }
  // the result shows on the picker itself (shared kit states)
  function remapRun(cid, arg, label) { ctl.remap(cid, arg, label, "remap") }
  function remapTo(a) {
    const c = selCtl
    if (!editable(c)) return
    remapRun(c.cid, a.kind === "key" ? "key:" + a.mod + ":" + a.key : "media:" + a.code, Th.t(c.name) + ": " + actionText(a))
  }
  function remapRestore() { const c = selCtl; if (editable(c)) remapRun(c.cid, "restore", Th.t(c.name) + ": " + Th.t("original")) }
  readonly property string backupPath: "~/.local/state/io.github.sirallap.rigset/mx-keys-mini-backup.json"
  readonly property color batTone: !bat ? Th.good : (bat.charging || bat.full ? Th.good : (bat.pct <= 5 ? Th.urgent : (bat.pct <= 15 ? Th.warn : Th.fg)))
  function hostIcon(i) { const n = String(i < hostList.length && hostList[i].name ? hostList[i].name : "").toLowerCase(); return /pixel|phone|android|galaxy|mobile|tablet|ipad/.test(n) ? "phone" : (/laptop|book|thinkpad|xps|notebook|portatil/.test(n) ? "laptop" : "monitor") }
  function hostName(i) { return i < hostList.length && hostList[i].name ? hostList[i].name : Th.t("Host %1").arg(i + 1) }

  // one ApplyState for the page: the clicked control shows applying at the click, then saved, or failed + Retry
  ApplyState { id: ap }
  property alias applyStore: ap
  LogiCtl { id: ctl; kind: "keys"; helperPath: pg.logiHelper; ap: ap }
  function setLevel(v) { ctl.set(["backlight-level", String(Math.round(v))], Th.t("Backlight %1").arg(Math.round(v)), pg.bl ? { backlight: Object.assign({}, pg.bl, { level: Math.round(v) }) } : null, "level") }
  readonly property var staySecs: [5, 10, 30, 60, 300]
  readonly property var stayLabels: ["5 s", "10 s", "30 s", "1 min", "5 min"]
  readonly property int stayIndex: {
    if (!pg.bl || pg.bl.dho === undefined) return -1
    var s = pg.bl.dho * 5, best = 0
    for (var i = 1; i < staySecs.length; i++) if (Math.abs(staySecs[i] - s) < Math.abs(staySecs[best] - s)) best = i
    return best
  }
  function setStay(s) { ctl.set(["backlight-timeout", String(s)], Th.t("Backlight stays on %1").arg(stayLabels[staySecs.indexOf(s)]), pg.bl ? { backlight: Object.assign({}, pg.bl, { dho: Math.ceil(s / 5), dhi: Math.ceil(s / 5) }) } : null, "stay") }
  // last level seen in manual mode: auto reports 0, and Manual must come back to this level, not to 0
  property int lastManual: -1
  onBlChanged: if (bl && bl.mode === "manual" && bl.level !== undefined) lastManual = bl.level
  function setMode(m) {
    const lv = m === "manual" && lastManual >= 0 && pg.bl && lastManual < pg.bl.levels ? lastManual : -1
    ctl.set(lv >= 0 ? ["backlight-mode", m, String(lv)] : ["backlight-mode", m], m === "auto" ? Th.t("Backlight: auto") : Th.t("Backlight: manual"),
      pg.bl ? { backlight: Object.assign({}, pg.bl, lv >= 0 ? { mode: m, level: lv } : { mode: m }) } : null, "mode")
  }
  // no optimistic patch: the switch and the legends show the mode READ back from the keyboard; a refusal shows as an error on the switch
  function setOs(os) { ctl.set(["os", os], os === "mac" ? Th.t("Layout: Mac") : Th.t("Layout: Linux"), null, "os") }
  function setFn(on) { ctl.set(["fn-invert", on ? "on" : "off"], on ? Th.t("Media keys first") : Th.t("F1-F12 first"), pg.fn ? { fn: Object.assign({}, pg.fn, { on: on }) } : null, "fn") }

  DeviceFrame {
    id: fr
    e: pg.e; tone: pg.tone; modeIdx: pg.modeIdx; tabs: pg.tabs; tab: pg.tab; keysMode: pg.tab === 0; keysBoxH: pg.editing ? 330 : 410; error: ctl.loaded && !ctl.failed ? "" : ctl.error
    // backdrop breathes with the backlight: level sets the glow, auto swells slower and wider
    fxKind: "breathe"
    fxLevel: pg.bl ? pg.bl.level / Math.max(1, pg.bl.levels - 1) : 0.5
    fxAuto: !pg.bl || !pg.manual
    fxSpeed: 0.4
    cap1: "MX KEYS MINI"
    cap2: "BLUETOOTH LE · BACKLIT" + (pg.d.fw ? " · " + pg.d.fw : "")
    glance: !ctl.loaded ? [] : [
      { k: Th.t("Battery"), v: pg.bat ? pg.bat.pct + " %" + (pg.bat.charging ? " · " + Th.t("charging") : "") : "–", tone: pg.batTone },
      { k: Th.t("Backlight"), v: pg.bl ? (pg.bl.mode === "manual" ? Th.t("Manual") : Th.t("Auto")) + " · " + Th.t("level") + " " + pg.bl.level + " / " + (pg.bl.levels - 1) : "–" },
      { k: Th.t("Connected to"), v: pg.hostList.length > pg.cur ? pg.hostList[pg.cur].name + " · " + (pg.cur + 1) + " / " + (pg.hs ? pg.hs.count : 3) : "–" },
      { k: Th.t("Top row"), v: pg.fn ? (pg.fn.on ? Th.t("Media keys first") : Th.t("F1-F12 first")) : "–" }
    ]
    statusKind: pg.bat ? "battery" : "none"
    batteryPct: pg.bat ? pg.bat.pct : -1
    batteryCharging: pg.bat ? pg.bat.charging : false
    switchReadOnly: true
    // the effect sits behind the big number (Backlight, Easy-Switch): on the other tabs it would draw under the rows
    fxShown: pg.tab === 1 || pg.tab === 2
    switcher: pg.hs ? Array.from({ length: pg.hs.count }, (_, i) => ({ ic: pg.hostIcon(i), tc: Th.mode(i), n: pg.hostName(i), num: 0, on: i === pg.cur })) : []
    onTabPick: function(i) { pg.tab = i }
    onRetry: ctl.read()

    // Keys tab: the photo is big (DeviceFrame keysMode) with a hit-box on every key; hover shows what a key does, click pins it (programmable keys only)
    stage: Item {
      id: keysArea
      anchors.fill: parent
      visible: pg.tab === 0
      readonly property real topY: fr.keysRect.y + fr.keysRect.height + 22

      KeyOverlay {
        art: "mxkeys"
        box: fr.keysRect
        ids: MK.KEYS.map(k => k.id)
        legend: function(id) { return MK.legendFor(id, pg.osMode, pg.fn ? pg.fn.on : null) }   // the Spanish ISO legends of mxkeys.js (Mac caps; Windows caps when the keyboard is in Windows mode)
        focusable: true
        selColor: pg.tone
        selId: pg.selId
        hovId: pg.hovId
        onHovered: function(id) { pg.hovId = id }
        onPicked: function(id) { pg.selId = id }
        describe: function(id) {
          const k = MK.byId(id)
          const c = k && k.cid !== "" ? pg.ctlOf(k.cid) : null
          const a = pg.actionOf(c)
          return ({ active: pg.editable(c), changed: !!a, chip: k ? (k.fkey !== "" ? k.fkey + " · " : "") + Th.t(k.n) + (a ? " → " + pg.actionText(a) : "") : "" })
        }
      }

      // under the photo, one row (as the Q3 Keys tab): key card left (300), action picker filling the rest, same height;
      // no key pinned: key card and Fn inversion card side by side. Everything stays inside the page.
      Item {
        id: under
        x: 0; y: keysArea.topY; width: keysArea.width; height: FrameMetrics.bodyBottom - keysArea.topY - 6   // ends at bodyBottom: the footer hints own the strip below
        readonly property real fnH: 44
        Item {
          width: parent.width; height: parent.height
        // details of the key under the pointer, else the selected one
        Rectangle {
          id: det
          readonly property var k: pg.showKey
          readonly property var c: k && k.cid !== "" ? pg.ctlOf(k.cid) : null
          x: 34; y: 0; width: pg.editing ? 300 : 620; height: pg.editing ? under.height - under.fnH - 8 : 118; radius: 14
          color: Th.fa(0.045); border.width: 1; border.color: det.k && pg.showId === pg.selId ? Qt.alpha(pg.tone, 0.45) : Th.fa(0.08)
          PText { visible: !det.k; x: 16; y: 16; width: det.width - 32; text: Th.t("Click a key on the map to see what it does."); color: Th.dim; px: 13; font.weight: Font.Normal }
          PText { visible: !!det.k; x: 16; y: 14; width: det.width - (pg.editing ? 110 : 130); text: det.k ? Th.t(det.k.n) : ""; px: 17 }
          PText { visible: !!det.k && !!det.c; anchors.right: parent.right; anchors.rightMargin: 16; y: 20; text: det.c ? det.c.cid : ""; mono: true; px: 10.5; color: Th.dim; font.weight: Font.Normal }
          PText { visible: !!det.k; x: 16; y: 44; width: det.width - 32; text: det.k ? (pg.sendsText(det.k) !== "" ? pg.sendsText(det.k) : det.k.d !== "" ? Th.t("Default: ") + Th.t(det.k.d) : Th.t("Default: types this key")) : ""; color: Th.fg2; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; maximumLineCount: 2 }
          Flow {
            visible: !!det.k; x: 16; y: pg.editing ? 88 : 82; width: det.width - 32; spacing: 8
            Chip { h: 24; px: 11; text: pg.editable(det.c) ? Th.t("Programmable") : (det.c ? Th.t("Fixed") : (det.k && det.k.cid !== "" ? Th.t("Not read") : Th.t("Plain key"))); tone: pg.editable(det.c) ? pg.tone : Th.mu; tinted: pg.editable(det.c) }
            // what it does now (a remap), and the way back to the key's own function
            Chip { visible: !!pg.actionOf(det.c); h: 24; px: 11; text: pg.actionText(pg.actionOf(det.c)); tone: pg.tone; tinted: true; maxWidth: 190 }
            Btn { visible: !!pg.actionOf(det.c) && pg.editing && det.k && pg.showId === pg.selId; h: 24; text: Th.t("Restore"); icon: "undo"; enabledState: !ctl.busy; onClicked: pg.remapRestore() }
          }
        }
        PText { visible: !!det.k && !!det.c && !pg.editable(det.c) && det.c.cid.match(/^0x00D[123]$/) !== null; x: 54; y: 94; width: 400; text: Th.t("Easy-Switch keys are never remapped here."); color: Th.dim; px: 11; font.weight: Font.Normal }

        // the shared action picker for the pinned programmable key
        Item {
          visible: pg.editing; x: 348; y: 0; width: 1094 - 348; height: under.height
          ActionPicker {
            anchors.fill: parent
            id: keyPicker
            c: pg.tone; tone: pg.tone
            tag: pg.selCtl ? pg.selCtl.name : ""
            mouseItems: []
            sysItems: pg.sysItems
            current: pg.actionOf(pg.selCtl)
            keyNote: Th.t("Works on this PC only: the keyboard does not store it.")
            onAssigned: function(act) { pg.remapTo(act) }
          }
          ApplyMark { state: ap.state("remap"); message: ap.msg("remap"); tone: pg.tone; radius: 14; badge: false; onRetry: ap.retry("remap") }
        }

        // top row mode, next to it
        Rectangle {
          x: pg.editing ? 34 : 670; y: pg.editing ? under.height - under.fnH : 0; width: pg.editing ? 300 : 424; height: pg.editing ? under.fnH : 118; radius: 14
          color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
          PText { x: 16; y: pg.editing ? 0 : 14; height: pg.editing ? parent.height : implicitHeight; verticalAlignment: Text.AlignVCenter; text: Th.t("Fn inversion"); px: pg.editing ? 14 : 17 }
          Tog { accName: Th.t("Fn inversion"); x: pg.editing ? parent.width - width - 14 : 16; y: pg.editing ? (parent.height - height) / 2 : 50; on: pg.fn ? pg.fn.on : false; tone: pg.tone; opacity: pg.fn ? 1 : 0.4; applyState: ap.state("fn"); applyMsg: ap.msg("fn"); onRetry: ap.retry("fn"); onToggled: { if (pg.fn) pg.setFn(!pg.fn.on) } }
          PText { visible: !pg.editing; x: 74; y: 54; width: parent.width - 90; text: pg.fn ? (pg.fn.on ? Th.t("Media keys first · hold Fn for F1-F12") : Th.t("F1-F12 first · hold Fn for media keys")) : "–"; color: Th.fg2; px: 13; font.weight: Font.Normal }
          PText { visible: !pg.editing; x: 16; y: 88; width: parent.width - 32; text: Th.t("Fn + Esc also toggles it on the keyboard"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
        }
        Item {
          visible: !pg.editing; x: 700; y: 118 + 4; width: 394; height: 34
          PText { visible: !pg.plat; width: parent.width; height: parent.height; verticalAlignment: Text.AlignVCenter; text: Th.t("Fn+P for Windows, Fn+O for Mac on the keyboard"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap }
          PText { visible: !!pg.plat; height: parent.height; verticalAlignment: Text.AlignVCenter; text: Th.t("Layout:"); color: Th.mu; px: 13; font.weight: Font.Normal }
          Seg { accName: Th.t("Layout:");
            visible: !!pg.plat; x: 66
            model: [Th.t("Mac"), Th.t("Linux")]   // Linux = the keyboard's Windows-family mode
            index: pg.osMode === "windows" ? 1 : 0
            tone: Th.fg
            applyState: ap.state("os"); applyMsg: ap.msg("os"); onRetry: ap.retry("os")
            onPicked: function(i) { pg.setOs(i === 1 ? "windows" : "mac") }
          }
        }
        PText { visible: !pg.editing; x: 34; y: 118 + 12; width: 640; text: Th.t("Hover a key on the photo to see what it does, click a programmable one to pin it; [ and ] step through the special ones."); color: Th.dim; px: 11.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        }
      }
    }

    // headline: eyebrow, numeral and unit per tab
    listMode: pg.tab === 3 || pg.tab === 4
    eyebrow: [ Th.t("TOP ROW"), Th.t("BACKLIGHT"), "EASY-SWITCH", Th.t("DEVICE"), Th.t("APPS") ][pg.tab]
    eyebrowMeta: pg.tab === 0 ? (pg.fn ? (pg.fn.on ? Th.t("Media keys first · hold Fn for F1-F12") : Th.t("F1-F12 first · hold Fn for media keys")) : Th.t("Fn inversion"))
      : (pg.tab === 1 ? (pg.bl ? (pg.manual ? Th.t("Manual · level set here") : Th.t("Auto · the keyboard adapts to the room")) : "")
      : (pg.tab === 2 ? (pg.hs ? Th.t("%1 hosts · switch with the keys on the keyboard").arg(pg.hs.count) : "") : (pg.tab === 4 ? Th.t("Settings that follow the focused window") : Th.t("Read from the keyboard over HID++ 4.5"))))
    numValue: pg.tab === 1 ? (pg.bl !== null ? Math.round(lsl.shown) : -1) : (pg.tab === 2 && pg.hs !== null ? pg.cur + 1 : -1)
    numText: pg.tab === 0 ? ""
      : (pg.tab === 1 ? (pg.bl !== null ? "" : "–") : (pg.hs !== null ? "" : "–"))
    numColor: (pg.tab === 1 && pg.bl !== null) || (pg.tab === 2 && pg.hs !== null) ? Th.fg : Th.mu
    unit: pg.tab === 0 ? ""
      : (pg.tab === 1 ? (pg.bl ? "/ " + (pg.bl.levels - 1) : "") : (pg.hs ? pg.hostName(pg.cur).toUpperCase() : ""))

    // ---- Backlight
    Item {
      visible: pg.tab === 1; width: 600; height: FrameMetrics.b(608) + 88
      MxSlider { accName: Th.t("Backlight level");
        id: lsl
        y: FrameMetrics.row(0) + 29; width: 600; tone: pg.tone   // track on the PRO X ruler line (y 389)
        from: 0; to: pg.bl ? pg.bl.levels - 1 : 7; step: 1
        enabledState: pg.manual
        value: pg.bl ? pg.bl.level : 0
        ticks: Array.from({ length: pg.bl ? pg.bl.levels : 8 }, (_, i) => ({ v: i, t: String(i) }))
        applyState: ap.state("level"); applyMsg: ap.msg("level"); onRetry: ap.retry("level")
        onCommitted: function(v) { pg.setLevel(v) }
      }
      Item {
        y: FrameMetrics.b(480); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Mode"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Seg { accName: Th.t("Mode");
          x: FrameMetrics.ctlX; opacity: pg.bl ? 1 : 0.4; locked: !pg.bl
          model: [Th.t("Auto"), Th.t("Manual")]
          index: pg.manual ? 1 : 0
          tone: Th.fg
          applyState: ap.state("mode"); applyMsg: ap.msg("mode"); onRetry: ap.retry("mode")
          onPicked: function(i) { pg.setMode(i === 1 ? "manual" : "auto") }
        }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: pg.manual ? Th.t("Slider sets the level") : Th.t("Slider unlocks in manual"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
      }
      Item {
        y: FrameMetrics.b(544); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Stays on"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Seg { accName: Th.t("Stays on");
          x: FrameMetrics.ctlX; opacity: pg.bl ? 1 : 0.4; locked: !pg.bl
          model: pg.stayLabels
          index: pg.stayIndex
          tone: Th.fg
          applyState: ap.state("stay"); applyMsg: ap.msg("stay"); onRetry: ap.retry("stay")
          onPicked: function(i) { pg.setStay(pg.staySecs[i]) }
        }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Th.t("after your hands leave"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
      }
      Rectangle {
        y: FrameMetrics.b(608); width: 600; height: 88; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        PText { x: 16; y: 16; text: Th.t("HOW IT WORKS"); color: Th.dim; px: 11.5; font.weight: Font.DemiBold; font.letterSpacing: 1.2 }
        PText { x: 16; y: 40; width: 568; text: Th.t("Auto lets the ambient light sensor pick the level, the number above is what it chose. Manual keeps the level you set. Level 0 is off."); color: Th.fg2; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      }
    }

    // ---- Easy-Switch (read only)
    Item {
      visible: pg.tab === 2; width: 600; height: FrameMetrics.b(530) + 104
      Row {
        y: FrameMetrics.row(0); spacing: 12
        Repeater {
          model: pg.hs ? pg.hs.count : 0
          Rectangle {
            id: card
            required property int index
            readonly property bool on: index === pg.cur
            width: 192; height: 150; radius: 16
            color: on ? Qt.alpha(pg.tone, 0.13) : Th.fa(0.04)
            border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.5) : Th.fa(0.08)
            PText { x: 18; y: 12; text: String(card.index + 1); px: 28; font.weight: Font.Light; color: card.on ? pg.tone : Th.mu }
            Icon { anchors.right: parent.right; anchors.rightMargin: 18; y: 20; name: "monitor"; size: 18; color: card.on ? pg.tone : Th.mu }
            PText { x: 18; y: 70; width: 156; text: pg.hostName(card.index); px: 15 }
            PText { x: 18; y: 94; width: 156; text: card.on ? Th.t("Now · this PC") : (card.index < pg.hostList.length && pg.hostList[card.index].paired ? Th.t("Paired") : Th.t("Empty slot")); px: 12; color: Th.dim; font.weight: Font.Normal }
            Chip { x: 14; y: 112; h: 24; px: 11; visible: card.on; text: Th.t("Connected"); tone: pg.tone; tinted: true }
          }
        }
      }
      Rectangle {
        y: FrameMetrics.b(530); width: 600; height: 104; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        Row { x: 16; y: 16; spacing: 8
          Icon { name: "shield"; size: 16; color: pg.tone; anchors.verticalCenter: parent.verticalCenter }
          PText { text: Th.t("Read only"); px: 13.5; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
        PText { x: 16; y: 44; width: 568; text: Th.t("Switch host with the Easy-Switch keys 1, 2 and 3 on the keyboard. This panel never sends a host change: the keyboard would leave this PC and nothing here could bring it back."); color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      }
    }

    // ---- Device
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.l(484) + 46 + 92
      Column {
        y: FrameMetrics.listRow(0); width: 600
        Repeater {
          model: [
            [Th.t("Model"), pg.d.name || "MX Keys Mini"],
            [Th.t("Connection"), Th.t("Bluetooth LE") + " · " + Th.t("this PC")],
            [Th.t("Battery"), pg.bat ? pg.bat.pct + " %" + " · " + Th.t(pg.bat.level) : "–"],
            [Th.t("Charging"), pg.bat ? (pg.bat.charging ? Th.t("Charging") : (pg.bat.full ? Th.t("Full") : Th.t("On battery"))) + (pg.bat.external_power ? " · " + Th.t("USB-C connected") : "") : "–"],
            [Th.t("Backlight"), pg.bl ? Th.t("%1 levels · %2").arg(pg.bl.levels).arg(pg.manual ? Th.t("manual") : Th.t("auto")) : "–"],
            [Th.t("Easy-Switch"), pg.hs ? Th.t("%1 hosts · now on %2").arg(pg.hs.count).arg(pg.cur + 1) : "–"],
            [Th.t("Fn keys"), pg.fn ? (pg.fn.on ? Th.t("Media keys first") : Th.t("F1-F12 first")) : "–"],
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
        KbLayoutRow { match: "mx-keys"; tone: pg.tone }
      }
      PText { y: FrameMetrics.l(440) + 46; text: [Th.t("Offline"), Th.t("No account"), Th.t("No telemetry"), Th.t("Follows the Omarchy theme")].join("  ·  "); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Rectangle {
        y: FrameMetrics.l(484) + 46; width: 600; height: 92; radius: 14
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
      MxApps { id: appsTab; y: FrameMetrics.listRow(0); devKey: "mx-keys"; tone: pg.tone; devInfo: pg.d; active: pg.active && pg.tab === 4 }
    }
  }
}
