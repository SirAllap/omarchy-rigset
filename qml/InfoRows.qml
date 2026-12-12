import QtQuick
import qs.Commons

// The "Device" list of a page: [[label, value], ...], one hairline row each (FrameMetrics.listRowH).
Column {
  id: ir
  property var rows: []
  width: 600
  Repeater {
    model: ir.rows
    Item {
      required property var modelData
      width: 600; height: FrameMetrics.listRowH
      Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
      PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
      PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 440; text: modelData[1]; px: 13.5 }
    }
  }
}
