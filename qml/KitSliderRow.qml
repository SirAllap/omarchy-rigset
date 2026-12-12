import QtQuick
import qs.Commons

// Labelled slider. The write happens once, on release (ASlider.committed).
// readout: the layout of the headphone pages: label on the left, the value with its unit on the right, a wide track between (unit is the text after the number).
KitRow {
  id: r
  property real from: 0
  property real to: 100
  property real step: 1
  property var value
  property color tone: Th.neutral
  property bool readout: false
  property string unit: ""
  wide: readout
  rowHeight: readout ? 40 : FrameMetrics.rowH
  PText { visible: r.readout; y: 3; width: 150; text: r.label; color: Th.fg; px: 12.5; font.weight: Font.Normal }
  PText { visible: r.readout; anchors.right: parent.right; y: 3; text: sl.shown.toFixed(r.step < 1 ? 1 : 0) + (r.unit !== "" ? " " + r.unit : ""); color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
  ASlider {
    id: sl
    accName: r.label
    x: r.readout ? 160 : 0; y: r.readout ? 17 : 7; width: r.readout ? 430 : 300
    from: r.from; to: r.to; step: r.step; value: r.value !== undefined ? r.value : r.from; tone: r.tone; dim: r.disabled
    applyState: r.mark; applyMsg: r.markMsg; onRetry: r.retry()
    onCommitted: function(x) { r.send(r.step < 1 ? Number(x.toFixed(1)) : Math.round(x)) }
  }
}
