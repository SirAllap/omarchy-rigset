import QtQuick
import qs.Commons

// Slider with a drag value: commits on release; previewed() while dragging. Shared by System audio and the headphone pages.
Item {
  id: vsl
  property color tone: Th.c
  property real from: 0
  property real to: 100
  property real step: 1
  property real value: 0
  property bool dim: false
  property string applyState: ""     // from an ApplyState: the handle shows applying / saved / failed
  property string applyMsg: ""
  property string accName: ""   // spoken name
  signal retry()
  property real dragV: 0
  property real holdV: -1        // the committed value, shown until the card answers
  property bool dragging: false
  readonly property real shown: dragging ? dragV : (holdV >= 0 ? holdV : value)
  readonly property real frac: to > from ? Math.max(0, Math.min(1, (shown - from) / (to - from))) : 0
  signal previewed(real v)
  signal committed(real v)
  onValueChanged: holdV = -1
  function nudge(d) {
    const v = Math.max(from, Math.min(to, shown + d * step))
    if (v === shown) return
    holdV = v; previewed(v); committed(v)
  }
  height: 20
  opacity: dim ? 0.45 : 1
  Rectangle { y: 8; width: vsl.width; height: 4; radius: 2; color: Th.fa(0.1) }
  Rectangle { y: 8; width: vsl.width * vsl.frac; height: 4; radius: 2
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(vsl.tone, 0.15) } GradientStop { position: 1; color: vsl.tone } } }
  Rectangle { x: vsl.width * vsl.frac - 7; y: 3; width: 14; height: 14; radius: 7; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
    scale: vsl.dragging ? 1.25 : 1
    Behavior on scale { NumberAnimation { duration: Style.duration(80) } }
    ApplyMark { state: vsl.applyState; message: vsl.applyMsg; tone: vsl.tone; radius: 7; onRetry: vsl.retry() } }
  Hit {
    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
    name: vsl.accName; description: String(vsl.shown); role: Accessible.Slider; ringRadius: 6
    onStepped: function(d) { vsl.nudge(d) }
    function at(mx) {
      const raw = vsl.from + Math.max(0, Math.min(1, mx / width)) * (vsl.to - vsl.from)
      return Math.max(vsl.from, Math.min(vsl.to, vsl.from + Math.round((raw - vsl.from) / vsl.step) * vsl.step))
    }
    onPressed: function(m) { vsl.dragV = at(m.x); vsl.dragging = true; vsl.previewed(vsl.dragV) }
    onPositionChanged: function(m) { if (pressed) { vsl.dragV = at(m.x); vsl.previewed(vsl.dragV) } }
    onReleased: { vsl.dragging = false; vsl.holdV = vsl.dragV; vsl.committed(vsl.dragV) }
    onCanceled: vsl.dragging = false
  }
}
