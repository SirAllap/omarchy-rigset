import QtQuick
import qs.Commons
import "../js/keys.js" as K

// Buttons: the per-profile map of the five buttons with the action picker.
// Edits go to the onboard slot of the shown profile (read back by the helper).
Item {
  id: pg
  required property var st
  property bool active: false
  property int sel: -1
  property bool copyMenu: false
  readonly property color c: Th.pc
  readonly property int slot: st.cur >= 0 ? st.cur : 1
  readonly property var slotData: st.slots[slot]
  readonly property var rowNames: ["Left click", "Right click", "Middle click", "Back", "Forward"]
  readonly property var mouseNames: ["left", "right", "middle", "back", "forward"]
  readonly property var mouseLabels: ["Left click", "Right click", "Middle click", "Back", "Forward"]
  property alias searching: picker.searching
  readonly property bool capturing: picker.capturing

  function chipText(i) {
    const b = slotData ? slotData.buttons[i] : null
    if (!b) return "..."
    if (b.kind === "mouse") return Th.t(mouseLabels[mouseNames.indexOf(b.name)] || b.name)
    if (b.kind === "key") return Th.t("Keyboard") + " \u00b7 " + K.labelFor(b.mod, b.key)
    if (b.kind === "media") return Th.t("Media") + " \u00b7 " + Th.t(K.mediaLabel(b.code))
    return b.raw === "ffffffff" ? Th.t("Unassigned") : Th.t("Custom")
  }
  onActiveChanged: {
    // the picker is always shown: button 1 (or the last one edited) is selected; selecting writes nothing
    if (active) { if (sel < 0) sel = 0 }
    else { copyMenu = false; restoreArm.reset(); picker.reset() }
  }
  function open(i) { sel = i; copyMenu = false; picker.reset() }
  function assign(b) { st.writeButton(slot, sel, b) }
  function move(dy) { if (dy !== 0) { sel = Math.max(0, Math.min(4, (sel < 0 ? (dy > 0 ? -1 : 5) : sel) + dy)) } }
  function activate() { if (sel >= 0) open(sel) }
  function leave() { if (copyMenu) { copyMenu = false; return true } if (picker.capturing) { picker.stopCapture(); return true } return false }

  // header
  Row {
    x: 2; y: FrameMetrics.eyebrowY; spacing: 10
    PText { text: Th.names[slot].toUpperCase(); color: pg.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
    PText { text: Th.t("Onboard slot %1. Stored in the mouse").arg(pg.slot + 1); color: Th.dim; px: 12; font.letterSpacing: 0.72
      width: Math.max(60, 600 - btnRow.width - 16 - 2 * 10 - Th.names[pg.slot].length * 9); elide: Text.ElideRight }
  }
  Row {
    id: btnRow
    x: 600 - width; y: 78; spacing: 8
    Btn { text: Th.t("Copy from"); icon: "copy"; onClicked: pg.copyMenu = !pg.copyMenu }
    Btn {
      text: restoreArm.armed ? Th.t("Click again to confirm") : Th.t("Restore original"); icon: "undo"
      applyState: pg.st.ap.state("restore"); applyMsg: pg.st.ap.msg("restore"); onRetry: pg.st.ap.retry("restore")
      onClicked: restoreArm.press()
    }
    ConfirmArm { id: restoreArm; onConfirmed: pg.st.restoreOriginal() }
  }

  // the five rows
  Column {
    y: 124; width: 600; spacing: 2
    Repeater {
      model: 5
      Rectangle {
        id: row
        required property int index
        readonly property bool on: index === pg.sel
        width: 600; height: 46; radius: 12
        color: on ? Qt.alpha(pg.c, 0.11) : (rm.containsMouse ? Th.fa(0.04) : "transparent")
        border.width: 1; border.color: on ? Qt.alpha(pg.c, 0.38) : "transparent"
        Behavior on color { ColorAnimation { duration: Style.duration(120) } }
        ApplyMark { state: pg.st.ap.state("button:" + row.index); message: pg.st.ap.msg("button:" + row.index); tone: pg.c; pad: 0; onRetry: pg.st.ap.retry("button:" + row.index) }
        Rectangle {
          x: 10; y: 9; width: 26; height: 26; radius: 8
          color: row.on ? pg.c : Th.fa(0.06)
          PText { anchors.centerIn: parent; text: String(row.index + 1); px: 12; font.weight: Font.DemiBold; color: row.on ? Th.on : Th.mu }
        }
        PText { x: 50; anchors.verticalCenter: parent.verticalCenter; text: Th.t(pg.rowNames[row.index]); px: 14; font.weight: 550 }
        Chip {
          anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
          text: pg.chipText(row.index); tone: row.on ? pg.c : Th.fg2; tinted: row.on; maxWidth: 380
        }
        Hit { name: Th.t(pg.rowNames[row.index]); description: pg.chipText(row.index); role: Accessible.RadioButton; checked: row.on; id: rm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.open(row.index) }
      }
    }
  }

  // copy-from menu: a click anywhere else closes it
  MouseArea { /* a11y: closes the open copy menu by a click outside it; Esc closes it from the keyboard */ anchors.fill: parent; visible: pg.copyMenu; onClicked: pg.copyMenu = false }
  Surf {
    visible: pg.copyMenu; fillAlpha: 1
    x: 330; y: 112; width: 262; height: 3 * 34 + 12
    Column {
      x: 6; y: 6; width: 250
      Repeater {
        model: [0, 1, 2, 3].filter(function(i) { return i !== pg.slot })
        Rectangle {
          required property int modelData
          width: 250; height: 34; radius: 8
          color: cm.containsMouse ? Th.fa(0.06) : "transparent"
          Row { x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 10
            Icon { name: Th.icons[parent.parent.modelData]; color: Th.acc(parent.parent.modelData); size: 15; anchors.verticalCenter: parent.verticalCenter }
            PText { text: Th.names[parent.parent.modelData]; px: 13; anchors.verticalCenter: parent.verticalCenter } }
          Hit { name: Th.t("Copy from") + " " + Th.names[parent.modelData]; id: cm; anchors.fill: parent; hoverEnabled: true; onClicked: { pg.st.copyButtonsFrom(parent.modelData, pg.slot); pg.copyMenu = false } }
        }
      }
    }
  }

  // action picker (shared with the other remap pages)
  ActionPicker {
    id: picker
    y: 384; visible: pg.sel >= 0
    c: pg.c
    tag: pg.rowNames[Math.max(0, pg.sel)] + " \u00b7 " + Th.names[pg.slot]
    mouseItems: pg.mouseNames.map(function(n, i) { return { label: pg.mouseLabels[i], name: n } })
    current: pg.slotData && pg.sel >= 0 ? pg.slotData.buttons[pg.sel] : null
    keyNote: Th.t("Stored in the mouse, works in any app on any PC.")
    onAssigned: function(act) { pg.assign(act) }
  }
}
