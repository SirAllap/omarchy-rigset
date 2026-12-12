import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: sl
  required property var pg
  property int from: 0
  property int to: 100
  property int value: 0
  property bool dim: false
  property string applyState: ""
  property string applyMsg: ""
  property string accName: ""   // spoken name
  signal retry()
  property int drag: -1
  readonly property int shown: drag >= 0 ? drag : value
  readonly property real frac: to > from ? Math.max(0, Math.min(1, (shown - from) / (to - from))) : 0
  signal committed(int v)
  function nudge(d) {
    const v = Math.max(from, Math.min(to, value + d))
    if (v !== value) committed(v)
  }
  height: 34
  opacity: dim ? 0.45 : 1
  Rectangle { y: 15; width: sl.width; height: 4; radius: 2; color: Th.fa(0.1) }
  Rectangle { y: 15; width: sl.width * sl.frac; height: 4; radius: 2
    gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(sl.pg.tone, 0.15) } GradientStop { position: 1; color: sl.pg.tone } } }
  Rectangle { x: sl.width * sl.frac - 9; y: 8; width: 18; height: 18; radius: 9; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
    scale: sl.drag >= 0 ? 1.2 : 1
    Behavior on scale { NumberAnimation { duration: Style.duration(80) } }
    ApplyMark { state: sl.applyState; message: sl.applyMsg; tone: sl.pg.tone; radius: 9; onRetry: sl.retry() } }
  Hit {
    x: -9; width: sl.width + 18; height: parent.height; cursorShape: Qt.PointingHandCursor  // the handle overhangs the track
    name: sl.accName; description: String(sl.shown); role: Accessible.Slider; ringRadius: 9
    onStepped: function(d) { sl.nudge(d) }
    function at(mx) { const x = mx - 9, w = sl.width; return x <= 4 ? sl.from : (x >= w - 4 ? sl.to : sl.from + Math.round(x / w * (sl.to - sl.from))) }
    onPressed: function(m) { sl.drag = at(m.x) }
    onPositionChanged: function(m) { if (pressed) sl.drag = at(m.x) }
    onReleased: { const v = sl.drag; sl.drag = -1; if (v >= 0) sl.committed(v) }
    onCanceled: sl.drag = -1
  }
}
