import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/kitflow.js" as KF

// MSI MPG 321UX OLED page, same 1128 x 748 card as the other device pages (Xm4Page.qml is the template).
// Talks DDC/CI through helpers/monitor-ctl: read on open and after every write; a write is read, sent, read back.
// Only brightness, contrast and colour preset are ever written. A control shows only when the monitor accepts a write
// for it on this connection (monitor-ctl "writable"): the display mode (0xDC) is read only over the display cable, so
// it has no switcher and no pills, only a read-only line in Device. The monitor's own USB controls (crosshair, game
// extras) need its USB-B upstream cable: they are never shown, Device carries one line about the cable.
// Layout: photo + white point + "At a glance" on the left; on the right the hero
// value with the warm-to-cool bar, colour temperature, sliders and Advanced colour (R/G/B tracks). Device = identity/signal/link.
// ONE live model: every view (hero, chips, sliders, glance, Device) reads st/want through val(). A write merges its read-back;
// a failed write, or a read asked while a DDC call ran, re-reads the whole monitor; opening paints the cache, then reads live.
// Slider drags are coalesced here (latest value wins, one DDC write per 150 ms); monitor-ctl also spaces writes.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  readonly property string helper: Th.helper("monitor-ctl")
  readonly property var tabs: [ { ic: "eye", n: "Picture" }, { ic: "chip", n: "Device" } ]
  readonly property int infoTab: 1
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }

  // Value tables = this monitor's own capabilities string (ddcutil --bus 8 capabilities), same as helpers/monitor-ctl.
  // Display modes (0xDC), pills 1-5 in this order: Standard 0, Productivity 1, Mixed 2, Movie 3, User defined 4.
  readonly property var modes: [ { v: 0, n: "Standard", ic: "monitor" }, { v: 1, n: "Productivity", ic: "laptop" }, { v: 2, n: "Mixed", ic: "layers" },
                                 { v: 3, n: "Movie", ic: "film" }, { v: 4, n: "User defined", ic: "gear" } ]
  // Colour temperature (0x14, READ values). The OSD has exactly 4: Cool 4, Normal 5, Warm 6, Customization 7 (measured live).
  // Any other read value is "Other (OSD)": shown on the title, read only, never a fake temperature.
  // c = what white looks like, d = what it means, pos = place on the warm-to-cool bar (none for Customization)
  readonly property var presetNames: [
    { v: 6, n: "Warm", c: "#ffe4ce", pos: 0.0, d: "Warm white. Less blue light: easier on the eyes at night." },
    { v: 5, n: "Normal", c: "#fff9fd", pos: 0.5, d: "Neutral white. The reference for video and the web." },
    { v: 4, n: "Cool", c: "#c8d6ff", pos: 1.0, d: "Cool white. Whites lean blue." },
    { v: 7, n: "Customization", c: "#e8e8e8", pos: -1, d: "Your own mix, set with the colour gains in Advanced colour." } ]
  readonly property var presets: presetNames.filter(p => shown && !!st.preset_values && st.preset_values.indexOf(p.v) >= 0)
  readonly property bool custom: presetV === 7

  // ---- state: the last answer of monitor-ctl; "want" holds what was just asked until the monitor confirms it
  property var st: null
  property var want: ({})
  readonly property bool shown: !!st && st.ok === true
  function can(k) { return shown && st.supported.indexOf(k) >= 0 }
  readonly property var colourKeys: ["gain_r", "gain_g", "gain_b", "black_r", "black_g", "black_b"]
  function canWrite(k) {
    if (k === "reset50") return colourKeys.every(c => canWrite(c))   // "Reset to 50": only these six codes, never the factory reset
    return shown && !!st.writable && st.writable.indexOf(k) >= 0
  }
  readonly property bool anyColour: colourKeys.some(c => canWrite(c))
  property bool advOpen: true
  readonly property var info: shown && st.info ? st.info : ({})
  readonly property bool muted: val("mute") === 1
  function val(k) { return want[k] !== undefined ? want[k] : (shown && st[k] !== undefined ? st[k] : -1) }
  readonly property int brightness: val("brightness")
  readonly property int contrast: val("contrast")
  readonly property int presetV: val("preset")
  readonly property int modeV: val("mode")
  readonly property bool usb: !!st && !!st.usb
  readonly property var curPreset: presetNames.find(p => p.v === presetV) || null
  readonly property int modeIdx: modes.findIndex(m => m.v === modeV)
  readonly property color tone: modeIdx < 0 ? Th.c : Th.mode(modeIdx)
  readonly property real labelW: 132                    // one label column for every control row: the longest label ("Colour temperature") fits on one line
  property string failText: ""

  // A page never writes on its own: opening, loading or restoring remembered state only reads. Every write goes
  // through ask(), and ask() is called only from a click, a slider press/drag or a key press (user = true).
  // Right after the page opens, user input is ignored for 500 ms (a click that opened it must not land on a control).
  property double openedAt: 0
  function ask(name, v) {
    if (!active || Date.now() - openedAt < 500) return
    setValue(name, v)
  }
  function key(k) {
    if (k >= "1" && k <= "5" && canWrite("mode")) ask("mode", modes[parseInt(k) - 1].v)
    else if (k === "[" && canWrite("brightness")) ask("brightness", Math.max(0, brightness - 5))
    else if (k === "]" && canWrite("brightness")) ask("brightness", Math.min(100, brightness + 5))
  }

  // ---- reads
  property bool needRead: false                                        // a read was asked while a DDC call ran: do it when that call ends
  function refresh() {
    if (!active) return
    if (reading || saving) { needRead = true; return }
    needRead = false
    if (st === null && !cacheProc.running) cacheProc.running = true   // paint the last known values at once
    reading = true
    hq.run(["read"], function(r) {
      pg.reading = false
      if (r && r.ok) { pg.st = r; pg.failText = "" }
      else if (pg.cached) pg.failText = Th.t("The monitor did not answer over DDC/CI.")
      else pg.failText = r && r.error ? r.error : "no answer"
      pg.afterCall()
    })
  }
  property bool reading: false
  // one lane for monitor-ctl (HelperLanes): the helper runs as ONE warm process, so a click does not pay Python's start
  HelperQueue { id: hq; helper: pg.helper }
  readonly property bool cached: !!st && st.cached === true           // true until the live read lands
  function parse(text) { try { return JSON.parse(String(text).trim().split("\n").pop()) } catch (x) { return null } }
  Process {
    id: cacheProc
    command: [pg.helper, "read", "--cached"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      const r = pg.parse(text)
      if (r && r.ok && pg.st === null) pg.st = r                       // never over a live answer
    } }
  }
  function afterCall() { if (Object.keys(pend).length) pump(); else if (needRead) refresh() }
  onActiveChanged: if (active) { openedAt = Date.now(); refresh() } else { pend = ({}); want = ({}) }
  Component.onCompleted: { openedAt = Date.now(); refresh() }

  // ---- writes: latest value per setting, one write per 150 ms, never two at once
  property var pend: ({})
  function setValue(name, v, force) {
    v = Math.round(v)
    if (!canWrite(name) || (v === val(name) && !force)) return
    want = Object.assign({}, want, { [name]: v })
    pend[name] = v
    ap.begin(name, function() { pg.setValue(name, v) })   // the control shows "applying" in this frame
    pump()                                              // no wait for the timer: the first write goes out at once
    if (!pumpT.running) pumpT.start()
  }
  Timer { id: pumpT; interval: 150; repeat: true; onTriggered: pg.pump() }
  readonly property ApplyState ap: ApplyState { }
  readonly property ApplyState applier: ap
  // a write that gets no answer ends as failed (never silence): stopping the helper runs the same failure path as a bad answer
  Timer { interval: 12000; running: pg.saving; onTriggered: setProc.running = false }
  // changes made outside the page (OSD buttons, the helper): re-read on an interval while the page is open. Reads only, never a write.
  property int pollMs: 8000
  Timer { interval: pg.pollMs; repeat: true; running: pg.active && pg.shown && !pg.cached; onTriggered: if (!pg.saving && !Object.keys(pg.pend).length && !Object.keys(pg.want).length) pg.refresh() }
  property string inFlight: ""
  property var doneFns: ({})                             // kit write callbacks, per control key, called when the read-back lands
  function kitWrite(name, v, done) {
    if (!active || Date.now() - openedAt < 500 || !canWrite(name)) return false   // same guard as ask(); a refused write clears the mark
    // a click always writes, even to the value shown: the screen can be stale (the OSD may have changed it) and the read-back tells the truth
    doneFns[name] = done
    setValue(name, v, true)
    return true
  }
  // a key step or a typed number: the kit flow (applying -> saved | failed on the slider's handle), same write path as the chips
  function kitSend(name, v) { return KF.send(ap, name, function (val, done) { return pg.kitWrite(name, val, done) }, v) }
  property bool saving: false                           // true from the write until its read-back lands: read-back gate; the touched control shows the state (ApplyState)
  function pump() {
    if (saving || reading) return                       // never two DDC calls at once
    const ks = Object.keys(pend)
    if (!ks.length) { pumpT.stop(); return }
    inFlight = ks[0]
    const v = pend[inFlight]
    delete pend[inFlight]
    saving = true
    const name = inFlight
    hq.run(["set", name, String(v)], function(r) {
      pg.saving = false                                 // the answer is in: the spinner ends here, whatever it says
      if (r && r.ok) {
        pg.st = Object.assign({}, pg.st, r)             // a set answers for its own code only: merge, no full re-read
        pg.failText = ""
        if (pg.doneFns[name]) { const f = pg.doneFns[name]; delete pg.doneFns[name]; f(true, "") }
        if (pg.pend[name] === undefined) { const w = Object.assign({}, pg.want); delete w[name]; pg.want = w; ap.ok(name) }
      } else {
        // the monitor did not take it: drop the wish and read the real state back
        const w = Object.assign({}, pg.want); delete w[name]; pg.want = w
        delete pg.pend[name]
        pg.failText = r && r.error ? r.error : "no answer"
        ap.fail(name, pg.failText)
        if (pg.doneFns[name]) { const f = pg.doneFns[name]; delete pg.doneFns[name]; f(false, Th.t("The monitor did not take that setting")) }
        pg.needRead = true                              // the monitor may have taken it late: read the whole truth back
      }
      pg.afterCall()
    }, { write: true })                                 // a write is never killed half way by the watchdog
  }

  // ---- small parts of the page
  // card of the house look (the keyboards' "At a glance"): radius 16, bg2 at 55 %, hairline border, title, content slot
  component Card: Rectangle {
    id: cd
    property string title: ""
    property int pad: 18
    default property alias content: cslot.data
    radius: 16
    color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
    PText { x: cd.pad; y: cd.pad - 2; width: cd.width - 2 * cd.pad; text: cd.title; px: 13.5; font.weight: Font.DemiBold }
    Item { id: cslot; x: cd.pad; y: cd.pad + 26; width: cd.width - 2 * cd.pad; height: cd.height - cd.pad - 26 - cd.pad }
  }
  // read-only facts, label left and value right, hairlines between: rows = [ { k, v, note } ]
  component Facts: Column {
    id: fc
    property var rows: []
    property real rowH: 36
    Repeater {
      model: fc.rows
      Item {
        required property var modelData
        required property int index
        width: fc.width; height: fc.rowH
        Rectangle { visible: index > 0; width: parent.width; height: 1; color: Th.fa(0.06) }
        PText { anchors.verticalCenter: parent.verticalCenter; text: modelData.k; color: Th.mu; px: 13; font.weight: Font.Normal }
        Row {
          anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
          Rectangle { visible: !!modelData.dot; width: 12; height: 12; radius: 6; color: modelData.dot || "transparent"; border.width: 1; border.color: Th.fa(0.25); anchors.verticalCenter: parent.verticalCenter }
          PText { text: modelData.v; px: 13.5; anchors.verticalCenter: parent.verticalCenter }
          PText { visible: !!modelData.note; text: modelData.note || ""; color: Th.dim; px: 11; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter }
        }
      }
    }
  }
  // group title in the app kicker style (accent, 12 px, spaced capitals), air above and below
  component Group: PText { height: 44; topPadding: 18; bottomPadding: 8; color: pg.tone; px: FrameMetrics.eyebrowPx; font.weight: Font.DemiBold; font.letterSpacing: FrameMetrics.eyebrowLs }
  // one slider row: label, track, value, one-line hint
  component SL: Item {
    id: sl
    property string label: ""
    property string key: ""
    property string hint: ""
    property string unit: ""
    property real vw: 50
    height: 58
    PText { width: pg.labelW - 8; y: 9; text: sl.label; color: Th.mu; px: 13; font.weight: Font.Normal }
    MxSlider { accName: sl.label; objectName: "slider:" + sl.key; x: pg.labelW; width: sl.width - pg.labelW - sl.vw; height: 34; compact: true; from: 0; to: 100; step: 1; value: Math.max(0, pg.val(sl.key)); tone: pg.tone
      applyState: pg.ap.state(sl.key); applyMsg: pg.ap.msg(sl.key); onRetry: pg.ap.retry(sl.key)
      onPreviewed: function(v) { pg.ask(sl.key, v) } onCommitted: function(v) { pg.ask(sl.key, v) } onKeyStep: function(v) { pg.kitSend(sl.key, v) } }
    KitValueEdit { objectName: "value:" + sl.key; anchors.right: parent.right; y: 8; width: sl.vw; value: pg.val(sl.key); unit: sl.unit; tone: pg.tone
      onEntered: function(v) { pg.kitSend(sl.key, v) } }
    PText { x: pg.labelW + 10; y: 32; width: sl.width - pg.labelW - 10; text: sl.hint; color: Th.dim; px: 11.5; font.weight: Font.Normal }
  }
  // Advanced colour: "Gain" / "Black", then R, G, B sliders on tracks of their own colour
  component RGB: Row {
    id: rgb
    property string label: ""
    property string pre: "gain"
    height: 40
    PText { width: pg.labelW; y: 12; text: rgb.label; color: Th.mu; px: 12.5; font.weight: Font.Normal }
    Repeater {
      model: [ { l: "R", c: "#ff6b6b" }, { l: "G", c: "#7bd88f" }, { l: "B", c: "#6ba8ff" } ]
      Row {
        required property var modelData
        readonly property string key: rgb.pre + "_" + modelData.l.toLowerCase()
        visible: pg.canWrite(key)
        width: 156   // one column per channel: letter, track, value, then a gap before the next letter
        PText { width: 16; y: 12; text: modelData.l; color: Th.dim; px: 12; font.weight: Font.Normal }
        MxSlider { accName: rgb.label + " " + modelData.l; objectName: "slider:" + parent.key; y: 3; width: 96; height: 34; compact: true; from: 0; to: 100; step: 1; value: Math.max(0, pg.val(parent.key)); tone: modelData.c
          applyState: pg.ap.state(parent.key); applyMsg: pg.ap.msg(parent.key); onRetry: pg.ap.retry(parent.key)
          onPreviewed: function(v) { pg.ask(parent.key, v) } onCommitted: function(v) { pg.ask(parent.key, v) } onKeyStep: function(v) { pg.kitSend(parent.key, v) } }
        KitValueEdit { objectName: "value:" + parent.key; y: 9; width: 30; value: pg.val(parent.key); tone: modelData.c
          onEntered: function(v) { pg.kitSend(parent.key, v) } }
      }
    }
  }
  // a pick pill (colour preset, Mute)
  component Pick: Rectangle {
    id: pk
    property string label: ""
    property bool on: false
    property string mark: ""            // ApplyState key of this pill
    signal clicked()
    width: pt.implicitWidth + 20 + 22; height: 26; radius: 10
    color: on ? Qt.alpha(pg.tone, 0.17) : (pm.containsMouse ? Th.fa(0.06) : "transparent")
    border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.6) : Th.fa(0.1)
    PText { id: pt; x: 10; anchors.verticalCenter: parent.verticalCenter; text: pk.label; px: 12.5; color: pk.on ? pg.tone : Th.mu; font.weight: pk.on ? Font.DemiBold : Font.Medium }
    ApplyMark { glyph: true; state: pk.mark !== "" ? pg.applier.state(pk.mark) : ""; message: pg.applier.msg(pk.mark); onRetry: pg.applier.retry(pk.mark) }
    Hit { name: pk.label; role: Accessible.RadioButton; checked: pk.on; id: pm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pk.clicked() }
  }
  readonly property string howText: Th.t("Changes travel over the display cable (DDC/CI) and apply in about a second. The crosshair and game extras need the USB-B cable as well.")
  readonly property string usbText: Th.t("Connect the USB-B cable for crosshair and game extras")
  function fact(k, v, note) { return { k: Th.t(k), v: String(v), note: note ? Th.t(note) : "" } }
  // the read-only facts, from the same model as everything else
  readonly property var glanceRows: {
    const r = []
    if (curPreset) r.push({ k: Th.t("White point"), v: Th.t(curPreset.n), note: "", dot: curPreset.c })
    else if (presetV >= 0) r.push({ k: Th.t("White point"), v: Th.t("Other (OSD)"), note: Th.t("read only"), dot: "" })
    if (info.refresh !== undefined) r.push(fact("Refresh rate", info.refresh))
    if (info.usage !== undefined) r.push(fact("Usage", info.usage))
    if (shown && st.input_name) r.push(fact("Input", st.input_name, "read only"))
    return r
  }
  readonly property var identityRows: {
    const r = [fact("Model", "MSI MPG 321UX OLED")]
    if (info.firmware !== undefined) r.push(fact("Firmware", info.firmware))
    if (info.controller !== undefined) r.push(fact("Controller", info.controller))
    if (info.panel !== undefined) r.push(fact("Panel", info.panel))
    if (info.vcp_version !== undefined) r.push(fact("VCP version", info.vcp_version))
    return r
  }
  readonly property var signalRows: {
    const r = []
    if (shown && st.input_name) r.push(fact("Input", st.input_name, "read only"))
    if (info.refresh !== undefined) r.push(fact("Refresh rate", info.refresh))
    if (info.usage !== undefined) r.push(fact("Usage", info.usage))
    return r
  }
  readonly property var linkRows: [ fact("DDC bus", shown ? "/dev/i2c-" + st.bus : "–"), fact("Monitor USB", usb ? "Connected" : "Not connected") ]
  readonly property string readingText: failText !== "" ? Th.t("The monitor did not answer over DDC/CI.") : Th.t("Reading the monitor…")

  DeviceFrame {
    id: fr
    modeName: pg.modeIdx >= 0 ? pg.modes[pg.modeIdx].n : ""
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab
    artBack: false
    fxKind: "pixels"
    fxLevel: pg.brightness >= 0 ? pg.brightness / 100 : -1
    fxSpeed: 0.25
    photoVisible: false
    cap1: "MPG 321UX"
    cap2: "OLED · DDC/CI"
    // the display mode is read only over the display cable: no switcher then (pg.canWrite("mode") is false)
    switcher: pg.canWrite("mode") ? pg.modes.map((m, i) => ({ ic: m.ic, n: Th.t(m.n), tc: Th.mode(i), num: i + 1, on: pg.modeV === m.v, enabled: true })) : []
    onSwitchPick: function(i) { pg.ask("mode", pg.modes[i].v) }
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: "chip"
    statusIcon: "monitor"
    statusText: pg.shown ? (pg.cached ? Th.t("Last read") : Th.t("Display cable")) : Th.t("Reading…")
    statusTone: pg.shown && !pg.cached ? Th.good : Th.fg2
    hints: pg.canWrite("brightness") ? [ { k: "[ ]", t: "brightness" }, { k: "Tab", t: "focus" } ] : [ { k: "Tab", t: "focus" } ]

    listMode: true
    eyebrow: "MPG 321UX OLED"
    eyebrowMeta: pg.tab === 0 ? Th.t("Picture") : Th.t("Read from the monitor")

    stage: [
      DevArt { hero: true; backdrop: fr.backdrop; e: pg.e; tone: pg.tone; x: 34; y: 52; width: 416; height: 330 },

      // ===== Picture =====
      Item {
        visible: pg.tab === 0
        Card { x: 34; y: 428; width: 416; height: 44 + pg.glanceRows.length * 34 + 14; visible: pg.shown && pg.glanceRows.length > 0; title: Th.t("At a glance"); pad: 18
          Facts { width: parent.width; rows: pg.glanceRows; rowH: 34 } }
        PText { visible: !pg.shown; x: 484; y: 112; width: 600; text: pg.readingText; color: Th.mu; px: 14; font.weight: Font.Normal; elide: Text.ElideNone }
        Column {
          id: picRight
          visible: pg.shown
          x: 484; y: 104; width: 600
          // hero value with the warm-to-cool bar and its marker under it
          PText { width: parent.width; height: 70; text: pg.curPreset ? Th.t(pg.curPreset.n) : (pg.presetV >= 0 ? Th.t("Other (OSD)") : "–"); px: 56; font.weight: Font.DemiBold; elide: Text.ElideRight }
          Item {
            visible: pg.curPreset !== null; width: parent.width; height: 46; opacity: pg.custom ? 0.45 : 1   // Customization keeps the bar's space, disabled: every row below keeps its y in every preset
            Rectangle { y: 8; width: parent.width; height: 8; radius: 4
              gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#ffb36b" } GradientStop { position: 0.4; color: "#fff4ea" } GradientStop { position: 1; color: "#8fb2ff" } } }
            Rectangle { visible: !pg.custom; x: (pg.curPreset ? Math.max(0, pg.curPreset.pos) : 0) * (parent.width - 14); y: 3; width: 14; height: 18; radius: 7; color: Th.bg1; border.width: 2; border.color: pg.tone }
            PText { visible: !pg.custom; y: 28; text: Th.t("Warmer"); color: Th.dim; px: 11; font.weight: Font.Normal }
            PText { visible: !pg.custom; y: 28; anchors.right: parent.right; text: Th.t("Cooler"); color: Th.dim; px: 11; font.weight: Font.Normal }
          }
          PText { visible: pg.curPreset !== null; width: parent.width; height: 30; topPadding: 6; text: pg.curPreset ? Th.t(pg.curPreset.d) : ""; color: Th.mu; px: 13; font.weight: Font.Normal; elide: Text.ElideRight }
          // same row rhythm as Brightness / Contrast: one label column (labelW) for every row; chips start at the slider track x (labelW + 10)
          Item {
            visible: pg.canWrite("preset"); width: parent.width; height: 66
            PText { width: pg.labelW - 8; y: 13; text: Th.t("Colour temperature"); color: Th.mu; px: 13; font.weight: Font.Normal; elide: Text.ElideNone }
            KitPills {
              x: pg.labelW + 10; y: 1; width: parent.width - pg.labelW - 10; key: "preset"; ap: pg.ap; write: pg.kitWrite
              model: pg.presets.map(p => Th.t(p.n)); values: pg.presets.map(p => p.v); value: pg.presetV
            }
          }
          SL { visible: pg.canWrite("brightness"); width: parent.width - 96; label: Th.t("Brightness"); key: "brightness"; unit: "%"; hint: Th.t("Light output. Lower = less glare, longer panel life.") }
          SL { visible: pg.canWrite("contrast"); width: parent.width - 96; label: Th.t("Contrast"); key: "contrast"; unit: "%"; hint: Th.t("OLED black is off: high contrast adds punch, can clip shadows.") }
          Item {
            visible: pg.canWrite("volume") || pg.canWrite("mute"); width: parent.width; height: 58
            SL { visible: pg.canWrite("volume"); width: parent.width - 96; label: Th.t("Sound"); key: "volume"; hint: Th.t("Monitor speakers, over the display cable.") }
            PText { visible: !pg.canWrite("volume"); y: 9; width: pg.labelW - 8; text: Th.t("Sound"); color: Th.mu; px: 13; font.weight: Font.Normal }
            Pick { visible: pg.canWrite("mute"); x: parent.width - width; y: 4; label: pg.muted ? Th.t("Unmute") : Th.t("Mute"); on: pg.muted; onClicked: pg.ask("mute", pg.muted ? 2 : 1) }
          }
          // Advanced colour: RGB gain and black level
          Item {
            visible: pg.anyColour && pg.custom; width: parent.width; height: 34
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: Th.fa(0.06) }
            PText { id: advT; x: 0; anchors.verticalCenter: parent.verticalCenter; text: (pg.advOpen ? "▾  " : "▸  ") + Th.t("Advanced colour"); color: pg.advOpen ? pg.tone : Th.mu; px: 13; font.weight: Font.Normal }
            PText { visible: pg.advOpen; x: 156; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 156 - (rst.visible ? rst.width + 12 : 12); text: Th.t("The colour gains apply in Customization."); color: Th.dim; px: 11.5; font.weight: Font.Normal; elide: Text.ElideRight }
            Hit { name: Th.t("Advanced colour"); role: Accessible.CheckBox; checked: pg.advOpen; x: 0; width: 150; height: parent.height; cursorShape: Qt.PointingHandCursor; onClicked: pg.advOpen = !pg.advOpen }
            Pick { id: rst; visible: pg.advOpen && pg.canWrite("reset50"); x: parent.width - width; anchors.verticalCenter: parent.verticalCenter; label: Th.t("Reset to 50"); mark: "reset50"; onClicked: pg.ask("reset50", 50) }
          }
          RGB { visible: pg.anyColour && pg.custom && pg.advOpen; label: Th.t("Gain"); pre: "gain" }
          RGB { visible: pg.anyColour && pg.custom && pg.advOpen; label: Th.t("Black"); pre: "black" }
          PText { visible: pg.failText !== ""; width: 480; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2; color: Th.warn; px: 12; font.weight: Font.Normal; text: pg.failText }
        }
      },

      // ===== Device =====
      Item {
        visible: pg.tab === pg.infoTab
        Card { x: 34; y: 428; width: 416; height: 168; title: Th.t("How it works")
          PText { width: parent.width; text: pg.howText; color: Th.mu; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
          PText { visible: pg.shown && !pg.usb; y: 70; width: parent.width; text: pg.usbText; color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone } }
        Column {
          x: 484; y: 110; width: 600
          Group { width: parent.width; text: Th.t("Identity").toUpperCase() }
          Facts { width: parent.width; rows: pg.identityRows; rowH: 38 }
          Group { visible: pg.signalRows.length > 0; width: parent.width; text: Th.t("Signal").toUpperCase() }
          Facts { width: parent.width; rows: pg.signalRows; rowH: 38 }
          Group { width: parent.width; text: Th.t("Link").toUpperCase() }
          Facts { width: parent.width; rows: pg.linkRows; rowH: 38 }
        }
      }
    ]
  }
}
