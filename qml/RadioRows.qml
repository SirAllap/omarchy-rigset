import QtQuick
import qs.Commons

// A column of radio rows (PRO X "After the game", the keyboards' too): title, one dim line, the chosen one filled.
//   model: [{ id, t, d }] (already English keys for Th.t)   value: the chosen id    picked(id): a click
Column {
  id: rr
  property var model: []
  property string value: ""
  property color tone: Th.c
  signal picked(string id)
  width: 600; spacing: 6
  Repeater {
    model: rr.model
    Rectangle {
      required property var modelData
      readonly property bool on: rr.value === modelData.id
      width: 600; height: 58; radius: 14
      color: on ? Qt.alpha(rr.tone, 0.11) : Th.fa(0.03)
      border.width: 1; border.color: on ? Qt.alpha(rr.tone, 0.4) : Th.fa(0.06)
      Behavior on color { ColorAnimation { duration: Style.duration(160) } }
      Rectangle { x: 16; y: 20; width: 18; height: 18; radius: 9; color: "transparent"; border.width: 2; border.color: parent.on ? rr.tone : Th.dim
        Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: rr.tone; visible: parent.parent.on } }
      Column { x: 48; anchors.verticalCenter: parent.verticalCenter; spacing: 1
        PText { text: Th.t(modelData.t); px: 14; font.weight: Font.DemiBold }
        PText { text: Th.t(modelData.d); color: Th.dim; px: 12; font.weight: Font.Normal } }
      Hit { name: Th.t(modelData.t); description: Th.t(modelData.d); role: Accessible.RadioButton; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: rr.picked(modelData.id) }
    }
  }
}
