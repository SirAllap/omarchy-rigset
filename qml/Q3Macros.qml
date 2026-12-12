import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/q3keys.js" as QK

// Macros tab of the Q3 page: 16 slots in the keyboard, a readable preview of
// each, an editor (type text, tap a key, delay, record) and Save with read back.
// Self-contained: fills a 700x560 body and talks to q3-ctl itself. The buffer
// is encoded by q3-ctl (VIA protocol 9: text bytes, 0x01 tap/down/up + HID key).
Item {
  id: pg
  width: 700; height: 560
  property bool active: false
  property color tone: Th.warn
  // true while a text field or the record sink holds the keyboard (the panel must not take 1-4, Tab, Esc)
  readonly property bool typing: active && (textIn.activeFocus || keySearch.activeFocus || recording)

  readonly property string helper: Th.helper("q3-ctl")

  // ---- state
  property var macros: []
  property var info: ({ count: 16, size: 1241, used: 0, delay_supported: false, protocol: 0 })
  property var drafts: ({})
  property int sel: 0
  property string err: ""
  property bool loaded: false
  property bool picking: false
  property bool recording: false
  property string keyQuery: ""
  readonly property var shown: drafts[sel] !== undefined ? drafts[sel] : (macros[sel] && macros[sel].actions ? macros[sel].actions : [])
  readonly property bool broken: macros[sel] ? !!macros[sel].error : false
  readonly property bool dirty: drafts[sel] !== undefined
  readonly property int draftBytes: QK.macroBytes(shown)
  readonly property var keyItems: QK.macroKeyItems(keyQuery)

  onActiveChanged: { if (active) refresh(); else { recording = false; picking = false } }
  function refresh() { run(["macros", "read"], function(r) {
    if (!r.ok) { pg.err = Th.err(r); pg.loaded = true; return }
    const m = r.macros.slice()
    for (const i in savePend) if (savePend[i].n > 0 && m[i]) m[i] = Object.assign({}, m[i], { actions: savePend[i].v, error: undefined })   // a save still running stays as asked
    pg.err = ""; pg.macros = m; pg.info = r; pg.loaded = true
  }) }

  // ---- helper: one lane per helper file (HelperLanes), one request in flight
  HelperQueue { id: hq; helper: pg.helper }
  function run(args, done, opts) { hq.run(args, done, opts) }

  // the clicked button shows applying at once, then saved, or failed + Retry
  ApplyState { id: ap }
  property alias applyStore: ap
  property var savePend: ({})   // slot -> { n: saves waiting or running, v: the actions asked last }
  property var seqOf: ({})
  function begin(key, retryFn) { seqOf[key] = (seqOf[key] || 0) + 1; ap.begin(key, retryFn); return seqOf[key] }


  // ---- editing
  function setDraft(arr) {
    const d = Object.assign({}, drafts)
    d[sel] = arr
    drafts = d
    revertArm.reset()
  }
  function dropDraft() {
    const d = Object.assign({}, drafts)
    delete d[sel]
    drafts = d
  }
  function addAction(a) {
    const arr = shown.slice()
    const last = arr[arr.length - 1]
    if (a.t === "text" && last && last.t === "text") arr[arr.length - 1] = { t: "text", v: last.v + a.v }
    else arr.push(a)
    setDraft(arr)
  }
  function removeAt(i) { const arr = shown.slice(); arr.splice(i, 1); setDraft(arr) }
  function addText() {
    const s = textIn.text
    if (s === "") return
    if (!QK.typeable(s)) { ap.begin("text", function() { pg.addText() }); ap.fail("text", Th.t("Printable ASCII only")); return }
    addAction({ t: "text", v: s })
    textIn.text = ""
    ap.clear("text")
  }
  function select(i) { sel = i; picking = false; recording = false; revertArm.reset() }

  function save() { if (dirty) saveSlot(sel, shown) }
  // the slot shows the new sequence and loses its "edited" mark at the click; a failed save brings the draft back
  function saveSlot(i, acts) {
    const was = macros[i]
    const p = savePend[i] || (savePend[i] = { n: 0, v: acts })
    p.n++; p.v = acts
    const m = macros.slice()
    m[i] = Object.assign({}, was, { actions: acts, error: undefined })
    macros = m
    if (drafts[i] !== undefined) { const d = Object.assign({}, drafts); delete d[i]; drafts = d }
    const mine = begin("save", function() { pg.saveSlot(i, acts) })
    run(["macros", "set", i, JSON.stringify(acts)], function(r) {
      p.n--
      if (p.n <= 0) delete savePend[i]
      if (!r.ok) {
        if (p.n <= 0) { const m2 = pg.macros.slice(); m2[i] = was; pg.macros = m2 }
        if (pg.drafts[i] === undefined) { const d = Object.assign({}, pg.drafts); d[i] = acts; pg.drafts = d }
        if (pg.seqOf.save === mine) ap.fail("save", Th.err(r))
        return
      }
      if (pg.seqOf.save === mine) ap.ok("save")
      pg.refresh()
    }, { write: true })
  }
  function revertBackup() { revertArm.press() }
  function doRevert() {
    const mine = begin("revert", function() { pg.doRevert() })
    run(["macros", "restore", "latest"], function(r) {
      if (!r.ok) { if (pg.seqOf.revert === mine) ap.fail("revert", Th.err(r)); return }
      pg.drafts = ({})
      if (pg.seqOf.revert === mine) ap.ok("revert")
      pg.refresh()
    }, { write: true })
  }
  ConfirmArm { id: revertArm; ms: 6000; onConfirmed: pg.doRevert() }

  // ---- record mode: keys pressed while this sink has focus
  function record(ev) {
    if (ev.isAutoRepeat) return
    const k = ev.key
    // Esc on its own ends the recording instead of becoming a macro key
    if (k === Qt.Key_Escape && !(ev.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))) { recording = false; ev.accepted = true; return }
    if (k === Qt.Key_Shift || k === Qt.Key_Control || k === Qt.Key_Alt || k === Qt.Key_Meta || k === Qt.Key_AltGr) return
    const hid = QK.qtToHid(k)
    const mods = []
    if (ev.modifiers & Qt.ControlModifier) mods.push(0xE0)
    if (ev.modifiers & Qt.AltModifier) mods.push(0xE2)
    if (ev.modifiers & Qt.MetaModifier) mods.push(0xE3)
    if (hid && mods.length) {
      for (const m of mods) addAction({ t: "down", k: m })
      addAction({ t: "tap", k: hid })
      for (const m of mods.reverse()) addAction({ t: "up", k: m })
    } else if (ev.text.length === 1 && QK.typeable(ev.text) && ev.text !== "\n") {
      addAction({ t: "text", v: ev.text })
    } else if (hid) {
      addAction({ t: "tap", k: hid })
    }
    ev.accepted = true
  }
  FocusScope {
    id: sink
    focus: pg.recording
    Keys.onPressed: function(ev) { if (pg.recording) pg.record(ev) }
  }
  onRecordingChanged: if (recording) sink.forceActiveFocus()

  // ================= macro list =================
  Item {
    id: listCol
    x: 0; y: 0; width: 226; height: 560
    PText { y: 0; text: Th.t("MACROS"); color: pg.tone; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
    PText { x: 80; y: 0; text: pg.info.used + " / " + pg.info.size + " B"; color: Th.dim; px: 12; font.letterSpacing: 0.72 }
    ListView {
      id: mlist
      y: 26; width: parent.width; height: 530
      clip: true; spacing: 2; boundsBehavior: Flickable.StopAtBounds
      model: pg.info.count
      delegate: Rectangle {
        id: row
        required property int index
        readonly property var m: pg.macros[index]
        readonly property var acts: pg.drafts[index] !== undefined ? pg.drafts[index] : (m && m.actions ? m.actions : [])
        readonly property bool on: index === pg.sel
        width: 226; height: 31; radius: 8
        color: on ? Qt.alpha(pg.tone, 0.15) : (rm.containsMouse ? Th.fa(0.04) : "transparent")
        PText { x: 10; anchors.verticalCenter: parent.verticalCenter; text: "M" + row.index; mono: true; px: 12; color: row.on ? pg.tone : Th.mu; width: 28 }
        PText {
          x: 40; anchors.verticalCenter: parent.verticalCenter; width: 150
          text: row.m && row.m.error ? Th.t("unreadable") : (row.acts.length ? QK.macroText(row.acts) : Th.t("empty"))
          px: 12.5; font.weight: Font.Normal
          color: row.m && row.m.error ? Th.urgent : (row.acts.length ? (row.on ? Th.fg : Th.fg2) : Th.dim)
        }
        Rectangle { visible: pg.drafts[row.index] !== undefined; x: 200; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: pg.tone }
        Hit { name: "M" + row.index; role: Accessible.RadioButton; checked: row.on; id: rm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.select(row.index) }
      }
    }
    ScrollCue { target: mlist }
  }

  // ================= editor =================
  Item {
    id: ed
    x: 246; y: 0; width: 454; height: 560

    Row {
      y: 0; spacing: 10
      PText { text: "M" + pg.sel; px: 26; font.weight: Font.Light; anchors.verticalCenter: parent.verticalCenter }
      PText { text: pg.draftBytes + " B"; mono: true; color: Th.dim; px: 12; anchors.verticalCenter: parent.verticalCenter; font.weight: Font.Normal }
      Chip { visible: pg.dirty; text: Th.t("edited"); tone: pg.tone; tinted: true; h: 24; px: 11.5; anchors.verticalCenter: parent.verticalCenter }
      Chip { visible: pg.err !== ""; icon: "warn"; text: Th.t("Not reachable"); tone: Th.urgent; tinted: true; h: 24; px: 11.5; anchors.verticalCenter: parent.verticalCenter }
    }
    PText { anchors.right: parent.right; y: 12; text: Th.t("Assign it: Keys tab, Macros"); color: Th.dim; px: 11.5; font.weight: Font.Normal }

    // sequence
    Surf {
      id: seqBox
      y: 48; width: 454; height: 150
      tone: pg.tone
      Flickable {
        id: seqFlick
        x: 12; y: 12; width: 430; height: 126
        contentHeight: flow.height; clip: true; boundsBehavior: Flickable.StopAtBounds
        Flow {
          id: flow
          width: 430; spacing: 6
          Repeater {
            model: QK.macroSegs(pg.shown)
            Rectangle {
              id: seg
              required property int index
              required property var modelData
              readonly property bool isText: modelData.k === "text"
              height: 28; radius: 8
              width: Math.min(440, lab.x + lab.width + 28)
              color: isText ? Th.fa(0.06) : Qt.alpha(modelData.k === "delay" ? Th.warn : pg.tone, 0.15)
              Icon { visible: !seg.isText; x: 8; anchors.verticalCenter: parent.verticalCenter; size: 13
                name: seg.modelData.k === "delay" ? "bolt" : (seg.modelData.k === "down" ? "down" : (seg.modelData.k === "up" ? "up" : "kbd"))
                color: seg.modelData.k === "delay" ? Th.warn : pg.tone }
              PText { id: lab; x: seg.isText ? 10 : 26; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 370)
                text: seg.isText ? "“" + seg.modelData.s + "”" : seg.modelData.s; mono: !seg.isText; px: 12.5
                color: seg.isText ? Th.fg : Th.fg2; font.weight: Font.Normal }
              Icon { name: "x"; size: 11; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; color: xm.containsMouse ? Th.urgent : Th.dim }
              Hit { name: Th.t("Remove step"); id: xm; x: parent.width - 26; width: 26; height: parent.height; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.removeAt(seg.index) }
            }
          }
        }
      }
      ScrollCue { target: seqFlick }
      PText { visible: pg.shown.length === 0; x: 16; y: 16; width: 420; wrapMode: Text.WordWrap
        text: pg.broken ? Th.t("This slot holds data the page cannot read. Saving overwrites it.") : Th.t("Empty. Type text, add a key, or record."); color: Th.dim; px: 12.5; font.weight: Font.Normal }
    }

    // text
    Rectangle {
      y: 212; width: 454 - 96; height: 38; radius: 10; color: Th.fa(0.05)
      border.width: textIn.activeFocus ? 1 : 0; border.color: Qt.alpha(pg.tone, 0.6)
      TextInput {
        id: textIn
        x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 24
        color: Th.fg; font.family: Th.sans; font.pixelSize: 13; clip: true; selectByMouse: true
        onAccepted: pg.addText()
        Keys.onEscapePressed: function(e) { focus = false; e.accepted = true }
        PText { visible: textIn.text === "" && !textIn.activeFocus; text: Th.t("Text to type"); color: Th.mu; font.weight: Font.Normal }
      }
    }
    Btn { x: 454 - 88; y: 212; width: 88; h: 38; text: Th.t("Add text"); icon: "plus"; enabledState: textIn.text !== ""; applyState: ap.state("text"); applyMsg: ap.msg("text"); onRetry: ap.retry("text"); onClicked: pg.addText() }
    PText { y: 254; width: 454; elide: Text.ElideNone; wrapMode: Text.WordWrap
      text: Th.t("Text is typed as US-layout keys: on another host layout some symbols come out different."); color: Th.dim; px: 11.5; font.weight: Font.Normal }

    // key / delay / record
    Row {
      y: 290; spacing: 8
      Btn { text: Th.t("Add key"); icon: "kbd"; primary: pg.picking; onClicked: { pg.picking = !pg.picking; pg.recording = false } }
      Btn { text: pg.recording ? Th.t("Stop recording") : Th.t("Record"); icon: "rec"; primary: pg.recording
        onClicked: { pg.recording = !pg.recording; if (pg.recording) pg.picking = false } }
      Seg { accName: Th.t("Add a delay");
        visible: pg.info.delay_supported
        model: ["+50 ms", "+100 ms", "+250 ms", "+500 ms"]; index: -1; tone: Th.fg
        onPicked: function(i) { pg.addAction({ t: "delay", ms: [50, 100, 250, 500][i] }) }
      }
      PText { visible: !pg.info.delay_supported && pg.info.protocol > 0; anchors.verticalCenter: parent.verticalCenter
        text: Th.t("No delay in VIA") + " " + pg.info.protocol; color: Th.dim; px: 11.5; font.weight: Font.Normal }
    }
    Btn { x: 454 - width; y: 290; text: Th.t("Clear"); icon: "x"; enabledState: pg.shown.length > 0; onClicked: pg.setDraft([]) }

    // key picker
    Surf {
      visible: pg.picking
      y: 332; width: 454; height: 152
      tone: pg.tone
      Rectangle {
        x: 8; y: 8; width: 438; height: 32; radius: 8; color: Th.fa(0.05)
        Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 14; color: Th.mu }
        TextInput {
          id: keySearch
          x: 34; anchors.verticalCenter: parent.verticalCenter; width: 390
          color: Th.fg; font.family: Th.sans; font.pixelSize: 13; clip: true; selectByMouse: true
          onTextEdited: pg.keyQuery = text
          Keys.onEscapePressed: function(e) { focus = false; e.accepted = true }
          PText { visible: keySearch.text === "" && !keySearch.activeFocus; text: Th.t("Search keys"); color: Th.mu; font.weight: Font.Normal }
        }
      }
      GridView {
        id: keyGrid
        x: 8; y: 46; width: 438; height: 98
        cellWidth: 54; cellHeight: 32; clip: true; boundsBehavior: Flickable.StopAtBounds
        model: pg.keyItems
        delegate: Item {
          id: kc
          required property var modelData
          width: 54; height: 32
          Rectangle {
            anchors.fill: parent; anchors.margins: 2; radius: 7
            color: km.containsMouse ? Qt.alpha(pg.tone, 0.18) : Th.fa(0.05)
            PText { anchors.centerIn: parent; width: parent.width - 6; horizontalAlignment: Text.AlignHCenter; text: kc.modelData.short; mono: true; px: 11.5; font.weight: Font.Normal }
          }
          Hit { name: kc.modelData.short; id: km; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.addAction({ t: "tap", k: kc.modelData.code }) }
        }
      }
      ScrollCue { target: keyGrid }
    }

    // recording banner
    Rectangle {
      visible: pg.recording
      y: 332; width: 454; height: 152; radius: 16
      color: Qt.alpha(Th.urgent, 0.08); border.width: 1; border.color: Qt.alpha(Th.urgent, 0.4)
      Column {
        anchors.centerIn: parent; spacing: 8
        Rectangle { id: recDot; anchors.horizontalCenter: parent.horizontalCenter; width: 10; height: 10; radius: 5; color: Th.urgent
          SequentialAnimation on opacity { running: pg.recording && recDot.visible; loops: Animation.Infinite
            NumberAnimation { to: 0.25; duration: 600 } NumberAnimation { to: 1; duration: 600 } } }
        PText { anchors.horizontalCenter: parent.horizontalCenter; text: Th.t("Recording: press keys now"); px: 14 }
        PText { anchors.horizontalCenter: parent.horizontalCenter; text: Th.t("Letters become text. Ctrl, Alt or Super with a key records a chord."); color: Th.dim; px: 11.5; font.weight: Font.Normal }
      }
    }

    // actions
    Row {
      y: 504; spacing: 8
      Btn { text: Th.t("Save to keyboard"); icon: "check"; primary: true; enabledState: pg.dirty && pg.err === ""
        applyState: ap.state("save"); applyMsg: ap.msg("save"); onRetry: ap.retry("save"); onClicked: pg.save() }
      Btn { text: Th.t("Discard"); icon: "undo"; enabledState: pg.dirty; onClicked: pg.dropDraft() }
      Btn { text: revertArm.armed ? Th.t("Click again to confirm") : Th.t("Revert from backup"); icon: "undo"
        enabledState: pg.info.backups !== undefined && pg.info.backups.length > 0
        applyState: ap.state("revert"); applyMsg: ap.msg("revert"); onRetry: ap.retry("revert"); onClicked: pg.revertBackup() }
    }
    PText { y: 542; width: 454; text: Th.t("Each save backs up the buffer first") + "\n~/.local/state/io.github.sirallap.rigset"; mono: true; color: Th.dim; px: 10.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
  }

}
