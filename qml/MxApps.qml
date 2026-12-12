import QtQuick
import QtQuick.Effects
import Quickshell.Io
import qs.Commons

// "Apps" tab of the MX pages: Logi Options+ style per-app settings. A master switch starts
// the transient user unit rigset-appwatch (logi-ctl apps on|off), the list holds the rules
// (stored in ~/.local/state/io.github.sirallap.rigset/apps.json), a picker adds one from the open windows.
// Only the setters the page already has are offered; nothing here talks to the device.
Item {
  id: ap
  property string devKey: "mx-master"      // "mx-master" | "mx-keys"
  property color tone: Th.c
  property bool active: false
  property var devInfo: ({})                // logi-ctl read of the device (limits, current values)
  width: 600
  height: col.height

  // ---------------------------------------------------------------- model
  property var rules: []
  property bool running: false
  property bool unitBusy: false
  property var wstatus: null                // appwatch-status.json
  property var fallbackWin: null            // hyprctl activewindow while the unit is off
  property int openRule: -1
  property int pickSel: 0
  property bool pickOpen: false             // the window picker shows after the add hint is clicked and closes after Add rule
  property var windows: []
  property var winIcons: ({})
  property string rulesJson: "[]"
  readonly property bool isMaster: devKey === "mx-master"
  readonly property var dpiInfo: devInfo.dpi || null
  readonly property var blInfo: devInfo.backlight || null
  readonly property var fields: isMaster ? [
    { k: "dpi", label: "DPI", type: "num", from: dpiInfo ? dpiInfo.min : 200, to: dpiInfo ? dpiInfo.max : 4000, step: dpiInfo ? dpiInfo.step : 50, log: true },
    { k: "smartshift.mode", label: "Wheel mode", type: "opt", opts: [ { t: "Ratchet", v: "ratchet" }, { t: "Free-spin", v: "free" } ] },
    { k: "smartshift.threshold", label: "Threshold", type: "num", from: 1, to: 50, step: 1, log: false },
    { k: "hires", label: "Smooth scroll", type: "opt", opts: [ { t: "On", v: true }, { t: "Off", v: false } ] },
    { k: "scroll_invert", label: "Invert scroll", type: "opt", opts: [ { t: "On", v: true }, { t: "Off", v: false } ] },
    { k: "thumb_invert", label: "Thumb wheel", type: "opt", opts: [ { t: "Inverted", v: true }, { t: "Normal", v: false } ] }
  ] : [
    { k: "backlight.mode", label: "Backlight", type: "opt", opts: [ { t: "Auto", v: "auto" }, { t: "Manual", v: "manual" } ] },
    { k: "backlight.level", label: "Level", type: "num", from: 0, to: blInfo ? blInfo.levels - 1 : 7, step: 1, log: false },
    { k: "fn_invert", label: "Fn keys", type: "opt", opts: [ { t: "Media keys", v: true }, { t: "F1-F12", v: false } ] }
  ]
  readonly property int openExtra: fields.length * 40 + 24
  readonly property string helper: Th.helper("logi-ctl")
  readonly property string iconHelper: Th.helper("rigset-ctl")
  readonly property var curWin: wstatus && wstatus.window ? wstatus.window : (fallbackWin ? { "class": String(fallbackWin["class"] || ""), title: String(fallbackWin.title || "") } : null)
  readonly property var devState: wstatus && wstatus.devices ? (wstatus.devices[devKey] || null) : null
  readonly property var last: devState && devState.last ? devState.last : null

  onActiveChanged: { pickOpen = false; if (active) { refresh(); loadWindows() } else openRule = -1 }
  function refresh() { run(["status"], "status") }
  ApplyState { id: aps }

  // ---------------------------------------------------------------- rule helpers
  function getv(r, k) {
    const p = k.split("."); let o = r
    for (let i = 0; i < p.length; i++) { if (o === undefined || o === null) return undefined; o = o[p[i]] }
    return o
  }
  function setv(r, k, v) {
    const c = JSON.parse(JSON.stringify(r)); const p = k.split("."); let o = c
    for (let i = 0; i < p.length - 1; i++) { if (typeof o[p[i]] !== "object" || o[p[i]] === null) o[p[i]] = {}; o = o[p[i]] }
    if (v === undefined) delete o[p[p.length - 1]]; else o[p[p.length - 1]] = v
    const gs = ["smartshift", "backlight"]
    for (let i = 0; i < gs.length; i++) if (c[gs[i]] && Object.keys(c[gs[i]]).length === 0) delete c[gs[i]]
    return c
  }
  function fixup(r, k) {
    if (k === "backlight.level" && getv(r, "backlight.level") !== undefined && getv(r, "backlight.mode") !== "manual") r = setv(r, "backlight.mode", "manual")
    if (k === "backlight.mode" && getv(r, "backlight.mode") === "auto") r = setv(r, "backlight.level", undefined)
    return r
  }
  function snap(f, v) { return Math.max(f.from, Math.min(f.to, f.from + Math.round((v - f.from) / f.step) * f.step)) }
  function defFor(f) {
    if (f.k === "dpi") return snap(f, devInfo.dpi ? devInfo.dpi.cur : 800)
    if (f.k === "smartshift.threshold") return devInfo.smartshift && devInfo.smartshift.threshold >= 1 && devInfo.smartshift.threshold <= 50 ? devInfo.smartshift.threshold : 10
    return Math.min(f.to, 3)
  }
  function optIndex(f, v) { for (let i = 0; i < f.opts.length; i++) if (f.opts[i].v === v) return i; return 0 }
  function describe(r) {
    const o = []
    if (r.dpi) o.push(r.dpi + " DPI")
    const ss = r.smartshift
    if (ss) { if (ss.mode) o.push(ss.mode === "free" ? Th.t("Free-spin") : Th.t("Ratchet")); if (ss.threshold) o.push(Th.t("threshold %1").arg(ss.threshold)) }
    if (r.hires !== undefined) o.push(r.hires ? Th.t("Smooth") : Th.t("Stepped"))
    if (r.scroll_invert !== undefined) o.push(r.scroll_invert ? Th.t("Scroll inverted") : Th.t("Scroll normal"))
    if (r.thumb_invert !== undefined) o.push(r.thumb_invert ? Th.t("Thumb inverted") : Th.t("Thumb normal"))
    const bl = r.backlight
    if (bl) { if (bl.mode === "auto") o.push(Th.t("Backlight auto")); else if (bl.level !== undefined) o.push(Th.t("Backlight %1").arg(bl.level)); else if (bl.mode) o.push(Th.t("Backlight manual")) }
    if (r.fn_invert !== undefined) o.push(r.fn_invert ? Th.t("Media keys first") : Th.t("F1-F12 first"))
    return o.length ? o.join(" · ") : Th.t("No changes")
  }
  function pretty(cls) {
    let s = String(cls).replace(/^(org|com|io|net|dev)\.[^.]+\./i, "").replace(/[-_.]+/g, " ").trim()
    return s ? s.charAt(0).toUpperCase() + s.slice(1) : String(cls)
  }
  function rx(cls) { return "^" + String(cls).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "$" }

  // ---------------------------------------------------------------- edits
  function commit(list) { rules = list; rulesJson = JSON.stringify(list); aps.begin("save", function() { ap.commit(list) }); run(["set-rules", devKey, rulesJson], "save") }
  function edit(i, r) { const a = rules.slice(); a[i] = r; commit(a) }
  function pick(ri, f, i) {
    let r = rules[ri]
    if (f.type === "num") r = setv(r, f.k, i === 0 ? undefined : defFor(f))
    else r = setv(r, f.k, i === 0 ? undefined : f.opts[i - 1].v)
    edit(ri, fixup(r, f.k))
  }
  function setNum(ri, f, v) { edit(ri, fixup(setv(rules[ri], f.k, Math.round(v)), f.k)) }
  // true when it consumed Esc: the picker first, then an open rule
  function esc() { if (pickOpen) { pickOpen = false; return true } if (openRule >= 0) { openRule = -1; return true } return false }
  function toggleOpen(i) { openRule = openRule === i ? -1 : i }
  function removeRule(i) { openRule = -1; const a = rules.slice(); a.splice(i, 1); commit(a) }
  function addPicked() {
    const w = windows[pickSel]
    if (!w) { pickOpen = false; return }
    const m = rx(w.cls)
    for (let i = 0; i < rules.length; i++) if (rules[i].match === m) { openRule = i; pickOpen = false; return }
    commit(rules.concat([{ name: w.name, match: m, by: "class", enabled: true, icon: winIcons[w.cls] || "" }]))
    openRule = rules.length - 1
    pickOpen = false
  }
  function setMaster(on) {
    if (unitBusy) return
    unitBusy = true
    aps.begin("master", function() { ap.setMaster(on) })
    run([on ? "on" : "off"], "unit")
  }

  // ---------------------------------------------------------------- helper runs (HelperQueue: one at a time, shared with the keys/master pages)
  HelperQueue { id: hq; helper: ap.helper; prefix: ["apps"] }
  // per-instance lane tag: the master and keys pages each run their own MxApps on one lane
  readonly property string laneTag: String(ap) + ":"
  function run(args, tag) {
    hq.run(args, function(r) { ap.done(tag, r) }, { tag: ap.laneTag + tag, unique: tag === "status" })
  }
  // whole text first (hyprctl -j prints multi-line JSON); else the last line (logi-ctl prints one JSON line after its log)
  function parse(t) { const s = String(t).trim(); try { return JSON.parse(s) } catch (e) { try { const l = s.split("\n"); return JSON.parse(l[l.length - 1]) } catch (e2) { return null } } }
  function takeStatus(r) {
    running = !!r.running
    wstatus = r.status || null
    if (r.fallback !== undefined) fallbackWin = r.fallback
    const list = r.rules && Array.isArray(r.rules[devKey]) ? r.rules[devKey] : []
    const js = JSON.stringify(list)
    if (!hq.busy && js !== rulesJson) { rules = list; rulesJson = js }
  }
  function done(tag, r) {
    if (tag === "status") {
      if (r.ok) takeStatus(r)
    } else if (tag === "unit") {
      unitBusy = false
      if (r.ok) { running = !!r.running; aps.ok("master"); statusSoon.restart() }
      else aps.fail("master", Th.err(r))
    } else if (tag === "save") {
      if (r.ok) aps.ok("save"); else aps.fail("save", Th.err(r))
    }
  }
  Timer { id: statusSoon; interval: 600; onTriggered: ap.refresh() }
  // live: one long-running `logi-ctl apps watch` (streams the status when it changes), only while the tab is on screen
  // when it exits while the tab is open it is started again, with a growing pause (1 s .. 30 s)
  property int watchBackoff: 1000
  Process {
    id: watchProc
    running: ap.active && ap.visible
    command: [ap.helper, "apps", "watch"]
    stdout: SplitParser { onRead: function(line) { const r = ap.parse(line); if (r && r.ok) { ap.watchBackoff = 1000; ap.takeStatus(r) } } }
    onExited: { if (ap.active && ap.visible) { respawn.interval = ap.watchBackoff; ap.watchBackoff = Math.min(30000, ap.watchBackoff * 2); respawn.restart() } }
  }
  Timer { id: respawn; onTriggered: { if (ap.active && ap.visible && !watchProc.running) watchProc.running = true } }

  // running windows, for the picker (the shell and Omarchy's own windows are not offered)
  function loadWindows() { clientsProc.running = true }
  // the empty-list hint rescans and flashes the picker so the click visibly lands
  property real pickFlash: 0
  function rescan() { pickOpen = true; loadWindows(); pickSel = 0; flashAnim.restart() }
  SequentialAnimation { id: flashAnim
    NumberAnimation { target: ap; property: "pickFlash"; from: 0; to: 1; duration: Style.duration(140); easing.type: Easing.OutCubic }
    NumberAnimation { target: ap; property: "pickFlash"; to: 0; duration: Style.duration(700); easing.type: Easing.InOutQuad } }
  Process {
    id: clientsProc
    command: ["hyprctl", "-j", "clients"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        const list = ap.parse(text)
        if (!Array.isArray(list)) return
        const seen = {}, out = []
        for (let i = 0; i < list.length && out.length < 12; i++) {
          const c = list[i]
          const cls = String(c["class"] || "").slice(0, 80)
          if (!cls || seen[cls] || !c.mapped) continue
          if (cls.toLowerCase().indexOf("omarchy") === 0 || cls.toLowerCase() === "quickshell") continue
          seen[cls] = true
          out.push({ pid: Number(c.pid) || 0, cls: cls, sub: cls, name: ap.pretty(cls), title: String(c.title || "").slice(0, 60), ws: c.workspace ? (Number(c.workspace.id) || 0) : 0 })
        }
        ap.windows = out
        ap.pickSel = Math.min(ap.pickSel, Math.max(0, out.length - 1))
        for (let k = 0; k < out.length; k++) if (!ap.winIcons[out[k].cls]) ap.iconQ = ap.iconQ.concat([out[k]])
        ap.nextIcon()
      }
    }
  }
  // icons come from rigset-ctl icon (no HID), one run at a time, cached on disk by the helper
  property var iconQ: []
  property var iconJob: null
  function nextIcon() {
    if (iconProc.running || iconQ.length === 0) return
    iconJob = iconQ[0]; iconQ = iconQ.slice(1)
    iconProc.command = [iconHelper, "icon", iconJob.cls, String(iconJob.pid), iconJob.title]
    iconProc.running = true
  }
  function iconDone(text) {
    const r = parse(text), j = iconJob
    iconJob = null
    if (r && r.ok && r.path && j) {
      const w = Object.assign({}, winIcons); w[j.cls] = r.path; winIcons = w
      const m = rx(j.cls)
      let changed = false
      const a = rules.map(function(x) { if (x.match === m && !x.icon) { changed = true; return Object.assign({}, x, { icon: r.path }) } return x })
      if (changed) commit(a)
    }
    nextIcon()
  }
  Process {
    id: iconProc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: ap.iconDone(text) }
  }

  // ---------------------------------------------------------------- view
  Column {
    id: col
    width: 600
    spacing: 10

    // master switch
    Rectangle {
      width: 600; height: 64; radius: 14
      color: Th.fa(0.045); border.width: 1; border.color: ap.running ? Qt.alpha(ap.tone, 0.45) : Th.fa(0.08)
      Behavior on border.color { ColorAnimation { duration: Style.duration(160) } }
      Icon { x: 16; y: 22; name: "layers"; size: 20; color: ap.running ? ap.tone : Th.mu }
      PText { x: 50; y: 12; text: Th.t("Apply per app"); px: 14; font.weight: Font.DemiBold }
      PText { x: 50; y: 35; width: 440; text: ap.running ? Th.t("Running") + " · rigset-appwatch" : Th.t("Off") + " · " + Th.t("rules apply only while it runs"); color: Th.dim; px: 12; font.weight: Font.Normal }
      Tog { accName: Th.t("Apply per app"); anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; on: ap.running; tone: ap.tone; opacity: ap.unitBusy ? 0.5 : 1; applyState: aps.state("master"); applyMsg: aps.msg("master"); onRetry: aps.retry("master"); onToggled: ap.setMaster(!ap.running) }
    }

    // focused window and last applied change
    Rectangle {
      width: 600; height: 66; radius: 14
      color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
      PText { x: 16; y: 12; text: Th.t("FOCUSED"); mono: true; px: 11; color: Th.dim; font.weight: Font.DemiBold; font.letterSpacing: 0.6 }
      PText { x: 100; y: 10; width: 484; text: ap.curWin && ap.curWin["class"] ? ap.curWin["class"] + (ap.curWin.title ? "  ·  " + ap.curWin.title : "") : "–"; mono: true; px: 12.5; font.weight: Font.Normal }
      PText { x: 16; y: 38; text: Th.t("LAST"); mono: true; px: 11; color: Th.dim; font.weight: Font.DemiBold; font.letterSpacing: 0.6 }
      PText {
        x: 100; y: 36; width: 484; px: 12.5; font.weight: Font.Normal
        color: ap.last ? (ap.last.ok ? Th.fg : Th.warn) : Th.mu
        text: !ap.running ? Th.t("Turn the switch on to apply the rules")
          : (ap.devState && ap.devState.present === false ? Th.t("Device asleep, waiting for it")
          : (ap.last ? ap.last.t + "  ·  " + ap.last.text : Th.t("Nothing applied yet")))
      }
    }

    // rules
    Row {
      spacing: 12
      PText { text: Th.t("RULES"); color: ap.tone; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
      PText { text: Th.t("First match wins · Keep leaves a setting as it is"); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
    }
    Column {
      id: ruleCol
      width: 600; spacing: 4
      Repeater {
        model: ap.rules
        Rectangle {
          id: ar
          required property int index
          required property var modelData
          readonly property bool open: ap.openRule === index
          readonly property bool on: modelData.enabled !== false
          width: 600; height: open ? hdr.height + ap.openExtra : hdr.height; radius: 14; clip: true
          Behavior on height { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
          color: hdrMa.containsMouse ? Th.fa(0.05) : Th.fa(0.035)
          border.width: 1; border.color: open ? Qt.alpha(ap.tone, 0.55) : Th.fa(0.06)
          opacity: on ? 1 : 0.6
          Item {
            id: hdr
            width: 600; height: Math.max(56, nameCol.implicitHeight + 20)
            Hit { name: ar.modelData.name || ar.modelData.match; description: ap.describe(ar.modelData); checkable: true; checked: ar.open; id: hdrMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ap.toggleOpen(ar.index) }
            Item {
              visible: ico.status === Image.Ready
              x: 9; y: 9; width: 36; height: 36
              Image {
                id: ico
                anchors.fill: parent; visible: false
                source: ar.modelData.icon ? "file://" + ar.modelData.icon : ""
                asynchronous: true; fillMode: Image.PreserveAspectCrop; mipmap: true; smooth: true
                sourceSize.width: 108; sourceSize.height: 108
              }
              Rectangle { id: icoMask; anchors.fill: parent; radius: 10; visible: false; layer.enabled: true; layer.smooth: true }
              MultiEffect { anchors.fill: parent; source: ico; maskEnabled: true; maskSource: icoMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
              Rectangle { anchors.fill: parent; radius: 10; color: "transparent"; border.width: 1; border.color: Th.fa(0.12) }
            }
            Rectangle {
              visible: ico.status !== Image.Ready
              x: 9; y: 9; width: 36; height: 36; radius: 10
              gradient: Gradient { orientation: Gradient.Vertical
                GradientStop { position: 0; color: ap.tone }
                GradientStop { position: 1; color: Qt.alpha(ap.tone, 0.55) } }
              PText { anchors.centerIn: parent; text: String(ar.modelData.name || "?").charAt(0).toUpperCase(); color: Th.on; px: 16; font.weight: Font.Bold }
            }
            // the name wraps (never elides); the row grows with it
            Column {
              id: nameCol
              x: 59; y: Math.max(10, (hdr.height - height) / 2); width: 200; spacing: 3
              PText { width: 200; text: ar.modelData.name || ar.modelData.match; px: 14; font.weight: Font.DemiBold; elide: Text.ElideNone; wrapMode: Text.WordWrap }
              PText { width: 200; text: (ar.modelData.by === "title" ? Th.t("window title") + " · " : "") + ar.modelData.match; mono: true; px: 11; color: Th.dim; font.weight: Font.Normal }
            }
            Tog { accName: ar.modelData.name || ar.modelData.match; id: rtog; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; on: ar.on; tone: ap.tone; applyState: aps.state("save"); applyMsg: aps.msg("save"); onRetry: aps.retry("save")
              onToggled: ap.edit(ar.index, ap.setv(ar.modelData, "enabled", !ar.on)) }
            PText {
              id: sum
              anchors.right: rtog.left; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
              width: 250; horizontalAlignment: Text.AlignRight
              text: ap.describe(ar.modelData); px: 12; color: Th.fg2; font.weight: Font.Medium
            }
            Icon {
              visible: rowHover.hovered
              anchors.right: sum.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
              name: "x"; size: 14; color: Th.dim
              Hit { name: Th.t("Remove rule"); anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: ap.removeRule(ar.index) }
            }
          }
          HoverHandler { id: rowHover }

          // expanded: the same controls as the page, each one "Keep" or a value
          Item {
            y: hdr.height; width: 600; height: ap.openExtra
            opacity: ar.open ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Style.duration(160); easing.type: Easing.OutCubic } }
            Rectangle { x: 14; y: 0; width: 572; height: 1; color: Th.fa(0.06) }
            Repeater {
              model: ap.fields
              Item {
                id: fld
                required property int index
                required property var modelData
                readonly property var val: ap.getv(ar.modelData, modelData.k)
                readonly property bool has: val !== undefined
                readonly property bool isNum: modelData.type === "num"
                y: 12 + index * 40; width: 600; height: 36
                PText { x: 16; y: 10; width: 90; text: Th.t(fld.modelData.label); color: Th.mu; px: 12.5; font.weight: Font.Normal }
                Seg { accName: Th.t(fld.modelData.label);
                  x: 106; y: 1
                  tone: fld.has ? ap.tone : Th.fg
                  model: fld.isNum ? [Th.t("Keep"), Th.t("Set")] : [Th.t("Keep")].concat(fld.modelData.opts.map(o => Th.t(o.t)))
                  index: fld.isNum ? (fld.has ? 1 : 0) : (fld.has ? 1 + ap.optIndex(fld.modelData, fld.val) : 0)
                  onPicked: function(i) { ap.pick(ar.index, fld.modelData, i) }
                }
                MxSlider { accName: Th.t(fld.modelData.label);
                  visible: fld.isNum && fld.has
                  x: 230; y: 1; width: 280; compact: true; tone: ap.tone
                  from: fld.isNum ? fld.modelData.from : 0; to: fld.isNum ? fld.modelData.to : 1; step: fld.isNum ? fld.modelData.step : 1; log: fld.isNum && !!fld.modelData.log
                  value: fld.isNum && fld.has ? fld.val : from
                  onCommitted: function(v) { ap.setNum(ar.index, fld.modelData, v) }
                  id: nsl
                }
                PText {
                  visible: fld.isNum && fld.has
                  anchors.right: parent.right; anchors.rightMargin: 14; y: 10
                  text: Math.round(nsl.shown) + (fld.modelData.k === "dpi" ? " DPI" : ""); mono: true; px: 12; color: ap.tone; font.weight: Font.DemiBold
                }
              }
            }
          }
        }
      }
      Rectangle {
        visible: !ap.pickOpen
        width: 600; height: 40; radius: 12; color: hintMa.containsMouse ? Th.fa(0.05) : "transparent"
        border.width: 1; border.color: Th.fa(0.08)
        Row { anchors.centerIn: parent; spacing: 8
          Icon { name: "plus"; size: 14; color: Th.mu; anchors.verticalCenter: parent.verticalCenter }
          PText { text: Th.t("Add an app from a running window"); color: Th.mu; px: 13; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
        Hit { name: Th.t("Add an app from a running window"); id: hintMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ap.rescan() }
      }
    }

    // running windows (the one shared picker; a tap outside it, Esc, Add rule or a pick closes it)
    WinPicker {
      id: pickBox
      open: ap.pickOpen
      tone: ap.tone
      scope: ap
      windows: ap.windows
      icons: ap.winIcons
      sel: ap.pickSel
      flash: ap.pickFlash
      maxRows: 4
      addIcon: "plus"
      addText: Th.t("Add rule")
      footText: Th.t("Then set what changes in that app")
      onSelected: function(i) { ap.pickSel = i }
      onAddRequested: ap.addPicked()
      onDismissed: ap.pickOpen = false
    }
  }
}
