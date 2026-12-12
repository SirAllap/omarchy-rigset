import QtQuick
import qs.Commons

// The big ruler of a hero page (a log or linear scale with tick labels). One write on release.
KitRow {
  id: r
  property real from: 0
  property real to: 100
  property real step: 1
  property bool log: false
  property var ticks: []                 // [{ v, t }]
  property var value
  property color tone: Th.neutral
  wide: true; rowHeight: 70
  MxSlider {
    accName: r.label
    width: 600; tone: r.tone; from: r.from; to: r.to; step: r.step; log: r.log; ticks: r.ticks; enabledState: !r.disabled
    value: r.value !== undefined ? r.value : r.from
    applyState: r.mark; applyMsg: r.markMsg; onRetry: r.retry()
    onCommitted: function(x) { r.send(Math.round(x)) }
  }
}
