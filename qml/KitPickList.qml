import QtQuick
import qs.Commons

// A labelled list of named choices, laid out in columns (effects, modes: more than a segmented control holds).
// The page passes model (labels), values (what it writes), value (what the device has now). Same states as every kit row.
// It scrolls inside its own box when the list is longer than boxH; the picked cell carries the applying / saved / failed mark.
KitRow {
  id: r
  property var model: []
  property var values: []
  property var value
  property int pick: -1
  property int columns: 3
  property real cellH: 32
  property real boxH: 4 * (cellH + 6)
  wide: label === ""
  rowHeight: boxH
  onMarkChanged: if (mark === "" || mark === "failed") pick = -1
  readonly property int cur: pick >= 0 ? pick : values.indexOf(value)
  Flickable {
    id: fl
    width: parent.width; height: r.boxH
    contentHeight: grid.height; clip: true
    boundsBehavior: Flickable.StopAtBounds
    interactive: contentHeight > height
    Grid {
      id: grid
      width: fl.width - (fl.interactive ? 10 : 0)
      columns: r.columns; spacing: 6
      Repeater {
        model: r.model
        Rectangle {
          required property var modelData
          required property int index
          readonly property bool on: r.cur === index
          width: (grid.width - (r.columns - 1) * grid.spacing) / r.columns; height: r.cellH
          radius: 8
          color: on ? Th.fa(0.11) : (ma.containsMouse && !r.disabled ? Th.fa(0.07) : Th.fa(0.035))
          border.width: on ? 1 : 0; border.color: Th.fa(0.16)
          PText { anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 22; verticalAlignment: Text.AlignVCenter
            text: parent.modelData; px: 12.5; color: parent.on ? Th.fg : Th.fg2; font.weight: parent.on ? Font.DemiBold : Font.Normal; elide: Text.ElideRight }
          ApplyMark { visible: parent.on; state: r.mark; message: r.markMsg; tone: Th.c; radius: 8; onRetry: r.retry() }
          Hit { name: parent.modelData; role: Accessible.RadioButton; checked: parent.on; id: ma; anchors.fill: parent; hoverEnabled: true; enabled: !r.disabled; cursorShape: Qt.PointingHandCursor
            onClicked: if (r.send(r.values[parent.index])) r.pick = parent.index }
        }
      }
    }
  }
  // a quiet scroll hint when the list goes on below
  Rectangle { visible: fl.interactive; x: parent.width - 4; y: fl.visibleArea.yPosition * r.boxH; width: 3; height: fl.visibleArea.heightRatio * r.boxH; radius: 2; color: Th.fa(0.18) }
}
