import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: vsl
  required property var pg
  property real from: 0
  property real to: 100
  property real step: 1
  property real value: 0
  property bool dim: false
  property string applyState: ""
  property string applyMsg: ""
  property string accName: ""   // spoken name
  signal retry()
  property real dragV: 0
  property bool dragging: false
  readonly property real shown: dragging ? dragV : value
  readonly property real frac: to > from ? Math.max(0, Math.min(1, (shown - from) / (to - from))) : 0
  signal previewed(real v)
  signal committed(real v)
  height: 20
  opacity: dim ? 0.45 : 1
  // keyboard: click or Tab focuses the knob; a focused slider eats the arrows (one step each), Escape gives focus back
  activeFocusOnTab: true
  Accessible.role: Accessible.Slider
  Accessible.name: accName
  Accessible.description: String(shown)
  Accessible.focusable: true
  Accessible.onIncreaseAction: nudge(1)
  Accessible.onDecreaseAction: nudge(-1)
  function nudge(d) {
    const v = Math.max(from, Math.min(to, Math.round((value + d * step) / step) * step))
    if (v === value) return
    previewed(v); committed(v)
  }
  Keys.onLeftPressed: function(e) { nudge(-1); e.accepted = true }
  Keys.onDownPressed: function(e) { nudge(-1); e.accepted = true }
  Keys.onRightPressed: function(e) { nudge(1); e.accepted = true }
  Keys.onUpPressed: function(e) { nudge(1); e.accepted = true }
  Keys.onEscapePressed: function(e) { Th.releaseFocus(vsl); e.accepted = true }
  Rectangle { y: 8; width: vsl.width; height: 4; radius: 2; color: Th.fa(0.1) }
  Rectangle { y: 8; width: vsl.width * vsl.frac; height: 4; radius: 2
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(vsl.pg.tone, 0.15) } GradientStop { position: 1; color: vsl.pg.tone } } }
  Rectangle { x: vsl.width * vsl.frac - 7; y: 3; width: 14; height: 14; radius: 7; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
    scale: vsl.dragging ? 1.25 : 1
    Behavior on scale { NumberAnimation { duration: Style.duration(80) } }
    Rectangle { visible: vsl.activeFocus; anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: "transparent"; border.width: 2; border.color: Qt.alpha(vsl.pg.tone, 0.9) }
    ApplyMark { state: vsl.applyState; message: vsl.applyMsg; tone: vsl.pg.tone; radius: 7; onRetry: vsl.retry() } }
  MouseArea {   // a11y: the slider item itself carries the role, name and keys
    x: -9; width: vsl.width + 18; height: parent.height; cursorShape: Qt.PointingHandCursor  // the handle overhangs the track
    function at(mx) {
      const x = mx - 9, w = vsl.width
      const raw = x <= 4 ? vsl.from : (x >= w - 4 ? vsl.to : vsl.from + x / w * (vsl.to - vsl.from))
      return Math.max(vsl.from, Math.min(vsl.to, vsl.from + Math.round((raw - vsl.from) / vsl.step) * vsl.step))
    }
    onPressed: function(m) { vsl.forceActiveFocus(); vsl.dragV = at(m.x); vsl.dragging = true; vsl.previewed(vsl.dragV) }
    onPositionChanged: function(m) { if (pressed) { vsl.dragV = at(m.x); vsl.previewed(vsl.dragV) } }
    onReleased: { vsl.dragging = false; vsl.committed(vsl.dragV) }
    onCanceled: vsl.dragging = false
  }
}
