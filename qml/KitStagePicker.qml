import QtQuick
import qs.Commons

// A row of stages (numbers or short texts): one is picked at a time. The page passes values and value.
KitRow {
  id: r
  property var values: []
  property var value
  property color tone: Th.neutral
  property int pick: -1
  onMarkChanged: if (mark === "" || mark === "failed") pick = -1
  wide: true; rowHeight: 54
  Rectangle {
    width: 600; height: 54; radius: 14; color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
    Row {
      x: 4; y: 4; spacing: 2
      Repeater {
        model: r.values
        Rectangle {
          id: cell
          required property int index
          required property var modelData
          readonly property bool on: r.pick >= 0 ? r.pick === index : r.value === modelData
          width: (592 - 8) / Math.max(1, r.values.length); height: 44; radius: 10
          color: on ? Qt.alpha(r.tone === Th.neutral ? Th.c : r.tone, r.mark === "applying" ? 0.5 : 0.17) : (cm.containsMouse ? Th.fa(0.04) : "transparent")
          PText { anchors.centerIn: parent; text: String(cell.modelData); px: 16; font.weight: cell.on ? Font.DemiBold : Font.Medium; font.features: ({ "tnum": 1 }); color: cell.on ? Th.fg : Th.fg2 }
          Hit { name: String(cell.modelData); role: Accessible.RadioButton; checked: cell.on; id: cm; anchors.fill: parent; hoverEnabled: true; enabled: !r.disabled; cursorShape: Qt.PointingHandCursor; onClicked: { if (r.send(cell.modelData)) r.pick = cell.index } }
        }
      }
    }
    ApplyMark { state: r.mark; message: r.markMsg; radius: 14; onRetry: r.retry() }
  }
}
