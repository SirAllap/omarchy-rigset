import QtQuick
import qs.Commons
import "../js/keys.js" as K

// One app's own profile (PRO X > Profiles & Games > a rule): the same parts as the main pages. It inherits nothing:
// its own DPI (stages with a default, or one DPI), report rate and five buttons with the shared action picker,
// stored in the mouse's fifth slot. The header sits below the tabs; the body scrolls above the footer hints.
// One source for every number here: Store.ruleView. Delete lives here only, with an inline confirm.
Item {
  id: ed
  required property var st
  property color c: Th.pc
  property int idx: -1
  property int sel: 3             // the button being remapped (the picker below always edits it); 4 = Back, the side button games change
  property int editStage: -1      // the stage the +/- and the field change (the default one until another is clicked)
  property int mode: -1           // -1 = from the data, 0 = stages, 1 = one DPI
  property bool confirmDel: false
  readonly property real bodyTop: 104 + (confirmDel ? 46 : 0)
  readonly property real bodyBottom: 694
  signal close()
  readonly property var a: st.apps[idx]
  readonly property var v: idx >= 0 ? st.ruleView(idx) : null
  readonly property bool allSame: v ? v.dpis.every(function(d) { return d === v.dpis[0] }) : false
  readonly property bool fixed: mode >= 0 ? mode === 1 : allSame
  readonly property int stage: editStage >= 0 ? editStage : (v ? v.stage : 0)
  readonly property var rateMs: [8, 4, 2, 1]
  readonly property var rowNames: ["Left click", "Right click", "Middle click", "Back (side button 4)", "Forward (side button 5)"]
  readonly property var mouseNames: ["left", "right", "middle", "back", "forward"]
  readonly property var mouseLabels: ["Left click", "Right click", "Middle click", "Back", "Forward"]
  readonly property bool capturing: picker.capturing
  readonly property bool searching: picker.searching
  readonly property bool refused: st.ruleNote.idx === idx && st.ruleNote.text !== ""
  onIdxChanged: { sel = 3; editStage = -1; mode = -1; confirmDel = false; flick.contentY = 0; picker.reset(); Qt.callLater(ed.showPicker) }
  onVisibleChanged: if (visible) Qt.callLater(ed.showPicker)
  // another button: the picker stays where it is (same category), only the target and the captured key change
  onSelChanged: picker.retarget()
  function leave() {
    if (confirmDel) { confirmDel = false; return true }
    if (picker.capturing) { picker.stopCapture(); return true }
    return false
  }
  function actText(b) {
    if (!b) return "..."
    if (b.kind === "mouse") return Th.t(mouseLabels[mouseNames.indexOf(b.name)] || b.name)
    if (b.kind === "key") return Th.t("Keyboard") + " · " + K.labelFor(b.mod, b.key)
    if (b.kind === "media") return Th.t("Media") + " · " + Th.t(K.mediaLabel(b.code))
    return b.raw === "ffffffff" ? Th.t("Unassigned") : Th.t("Custom")
  }
  function setDpi(i, value) {
    const d = v.dpis.slice()
    if (fixed) { for (let k = 0; k < 5; k++) d[k] = value } else d[i] = value
    st.ruleEdit(idx, { dpi: d.map(function(x) { return st.clampDpi(x) }) })
  }

  // header: below the tabs, in the layout flow
  Btn { id: back; y: 64; text: Th.t("Back"); onClicked: ed.close() }
  PText { x: back.width + 12; y: 64 + 6; width: 600 - back.width - 12 - delBtn.width - 12; text: ed.a ? ed.a.name : ""; elide: Text.ElideRight; px: 16; font.weight: Font.DemiBold }
  Btn { id: delBtn; objectName: "deletebtn"; anchors.right: parent.right; y: 64; visible: !ed.confirmDel; text: Th.t("Delete"); onClicked: ed.confirmDel = true }
  // delete confirms in place, with no popup
  Rectangle {
    objectName: "confirmbar"
    visible: ed.confirmDel
    y: 104; width: 600; height: 38; radius: 10; color: Qt.alpha(Th.urgent, 0.10); border.width: 1; border.color: Qt.alpha(Th.urgent, 0.4)
    PText { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 600 - 12 - 150; elide: Text.ElideRight; px: 12; color: Th.fg; font.weight: Font.Normal
      text: Th.t("Delete the %1 profile? Its DPI and buttons are lost.").arg(ed.a ? ed.a.name : "") }
    Row { anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; spacing: 6
      Btn { objectName: "deleteyes"; h: 26; text: Th.t("Delete"); onClicked: { ed.confirmDel = false; ed.st.removeApp(ed.idx); ed.close() } }
      Btn { objectName: "deleteno"; h: 26; text: Th.t("Cancel"); onClicked: ed.confirmDel = false }
    }
  }

  // scroll the body so the whole picker is in view
  function showPicker() {
    const bottom = stack.y + picker.y + picker.height + 12
    if (bottom > flick.contentY + flick.height) flick.contentY = Math.min(bottom - flick.height, Math.max(0, flick.contentHeight - flick.height))
  }

  // body: scrolls inside the page area and stops above the footer hints
  Flickable {
    id: flick
    y: ed.bodyTop; width: 600; height: ed.bodyBottom - ed.bodyTop
    clip: true
    contentWidth: 600; contentHeight: stack.y + stack.height + 12
    boundsBehavior: Flickable.StopAtBounds

    // why a change was refused, in the flow (never over a control)
    PText {
      objectName: "refusal"
      y: 0; width: 600; height: 34; wrapMode: Text.WordWrap; lineHeight: 1.2; px: 12; color: Th.urgent; font.weight: Font.Normal
      visible: ed.refused
      text: ed.st.ruleNote.text
    }
    Item {
      id: stack
      y: ed.refused ? 40 : 0
      width: 600; height: picker.y + picker.height

      // DPI
      PText { x: 0; y: 6; width: 86; text: Th.t("DPI"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Seg { accName: Th.t("DPI");
        x: 100; y: 0
        model: [Th.t("Stages"), Th.t("One DPI")]
        index: ed.fixed ? 1 : 0
        tone: Th.fg
        onPicked: function(i) {
          ed.mode = i
          if (i === 1 && ed.v) ed.st.ruleEdit(ed.idx, { dpi: [ed.v.dpi, ed.v.dpi, ed.v.dpi, ed.v.dpi, ed.v.dpi], stage: 0 })
        }
      }
      Rectangle {
        y: 40; width: 600; height: 54; radius: 14
        color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        Row {
          x: 4; y: 4; spacing: 2
          Repeater {
            model: ed.fixed ? 1 : 5
            Rectangle {
              id: cell
              required property int index
              readonly property bool isDef: ed.v ? index === ed.v.stage : false
              readonly property bool on: ed.fixed || index === ed.stage
              width: ed.fixed ? 592 : (592 - 8) / 5; height: 44; radius: 10
              color: on ? Qt.alpha(ed.c, 0.17) : (cm.containsMouse ? Th.fa(0.04) : "transparent")
              Row {
                anchors.centerIn: parent; spacing: 9
                PText { visible: !ed.fixed; text: String(cell.index + 1); mono: true; px: 11; opacity: 0.65; color: cell.on ? ed.c : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
                PText { objectName: "stagedpi"; text: ed.v ? String(ed.v.dpis[cell.index]) : ""; px: 16; font.weight: cell.on ? Font.DemiBold : Font.Medium; font.features: ({ "tnum": 1 }); color: cell.on ? ed.c : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
                Icon { visible: cell.isDef && !ed.fixed; name: "star"; size: 12; color: ed.c; anchors.verticalCenter: parent.verticalCenter }
              }
              // a click picks the stage (the mouse starts on it) and selects it for the +/- below
              Hit { name: Th.t("Stage %1").arg(cell.index + 1); role: Accessible.RadioButton; checked: cell.on; id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: { ed.editStage = cell.index; if (!ed.fixed) ed.st.ruleEdit(ed.idx, { stage: cell.index }) } }
            }
          }
        }
      }
      Item {
        y: 100; width: 600; height: 30
        PText { y: 7; text: ed.fixed ? Th.t("The mouse always runs this DPI") : Th.t("Stage %1 is the default (star). Click a stage to change it.").arg((ed.v ? ed.v.stage : 0) + 1)
          color: Th.dim; px: 12; font.weight: Font.Normal; width: 380; elide: Text.ElideRight }
        Row {
          anchors.right: parent.right; spacing: 6
          Btn { accName: Th.t("Lower DPI"); icon: "minus"; onClicked: ed.setDpi(ed.fixed ? 0 : ed.stage, (ed.v ? ed.v.dpis[ed.fixed ? 0 : ed.stage] : 800) - 50) }
          Rectangle {
            width: 84; height: 30; radius: 8; color: Th.fa(0.06); border.width: 1; border.color: dpiIn.activeFocus ? Qt.alpha(ed.c, 0.8) : Th.fa(0.08)
            TextInput {
              id: dpiIn
              objectName: "dpifield"
              anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8
              verticalAlignment: TextInput.AlignVCenter; horizontalAlignment: TextInput.AlignHCenter
              color: Th.fg; font.pixelSize: 13; maximumLength: 5; selectByMouse: true
              validator: IntValidator { bottom: 100; top: 25600 }
              text: ed.v ? String(ed.v.dpis[ed.fixed ? 0 : ed.stage]) : ""
              onAccepted: { const n = parseInt(text); if (!isNaN(n)) ed.setDpi(ed.fixed ? 0 : ed.stage, n); focus = false }
              Keys.onEscapePressed: { text = ed.v ? String(ed.v.dpis[ed.fixed ? 0 : ed.stage]) : ""; focus = false }
            }
          }
          Btn { accName: Th.t("Raise DPI"); icon: "plus"; onClicked: ed.setDpi(ed.fixed ? 0 : ed.stage, (ed.v ? ed.v.dpis[ed.fixed ? 0 : ed.stage] : 800) + 50) }
        }
      }

      // report rate
      PText { x: 0; y: 148; width: 96; text: Th.t("Report rate"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Seg { accName: Th.t("Report rate");
        x: 100; y: 142
        model: ["125", "250", "500", "1000 Hz"]
        index: ed.v ? Math.max(0, ed.rateMs.indexOf(ed.v.rate)) : 3
        tone: Th.fg
        onPicked: function(i) { ed.st.ruleEdit(ed.idx, { rate: ed.rateMs[i] }) }
      }

      // buttons
      PText { x: 0; y: 190; text: Th.t("BUTTONS"); color: ed.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
      Column {
        y: 210; width: 600; spacing: 2
        Repeater {
          model: 5
          Rectangle {
            id: row
            required property int index
            readonly property bool on: index === ed.sel
            width: 600; height: 34; radius: 10
            color: on ? Qt.alpha(ed.c, 0.11) : (rm.containsMouse ? Th.fa(0.04) : "transparent")
            border.width: 1; border.color: on ? Qt.alpha(ed.c, 0.38) : "transparent"
            Rectangle {
              x: 8; y: 5; width: 24; height: 24; radius: 7
              color: row.on ? ed.c : Th.fa(0.06)
              PText { anchors.centerIn: parent; text: String(row.index + 1); px: 12; font.weight: Font.DemiBold; color: row.on ? Th.on : Th.mu }
            }
            PText { x: 42; anchors.verticalCenter: parent.verticalCenter; text: Th.t(ed.rowNames[row.index]); px: 13.5; font.weight: 550; width: 190; elide: Text.ElideRight }
            Chip {
              anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
              h: 26; text: ed.actText(ed.v ? ed.v.buttons[row.index] : null); tone: row.on ? ed.c : Th.fg2; tinted: row.on; maxWidth: 230
            }
            Hit { name: Th.t(ed.rowNames[row.index]); role: Accessible.RadioButton; checked: row.on; id: rm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ed.sel = row.index }
          }
        }
      }
      ActionPicker {
        id: picker
        y: 392; height: Math.max(250, keyNeed); autoCapture: true
        c: ed.c
        tag: ed.sel >= 0 ? ed.rowNames[ed.sel] : ""
        mouseItems: ed.mouseNames.map(function(n, i) { return { label: ed.mouseLabels[i], name: n } })
        current: ed.v && ed.sel >= 0 ? ed.v.buttons[ed.sel] : null
        keyNote: Th.t("Stored in the mouse, works in any app on any PC.")
        onAssigned: function(act) { ed.st.ruleEdit(ed.idx, { button: { index: ed.sel, act: act } }) }
      }
    }
  }
}
