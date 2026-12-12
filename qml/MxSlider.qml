import QtQuick

// Slider with soft glow like the PRO X ruler. Dragging previews (previewed),
// release commits once (committed). Optional tick labels; compact = plain track.
Item {
  id: s
  property real from: 0
  property real to: 100
  property real step: 1
  property real value: 0
  property bool log: false
  property bool compact: false
  property bool enabledState: true
  property string applyState: ""
  property string applyMsg: ""
  property string accName: ""   // spoken name
  signal retry()
  property color tone: Th.c
  property var ticks: []   // [{ v: 400, t: "400" }]
  property real drag: -1
  readonly property real shown: drag >= 0 ? drag : (keyV >= 0 ? keyV : value)
  readonly property real trackX: 10
  readonly property real trackW: width - 20
  readonly property real ty: compact ? 15 : 8
  signal previewed(real v)
  signal committed(real v)
  signal keyStep(real v)            // an arrow key moved the value by one step (focus the slider first)
  property real keyV: -1            // the value of the last key press, until the page shows the new value
  onValueChanged: keyV = -1
  activeFocusOnTab: enabledState
  Accessible.role: Accessible.Slider
  Accessible.name: accName
  Accessible.description: String(shown)
  Accessible.focusable: enabledState
  Accessible.onIncreaseAction: nudge(1)
  Accessible.onDecreaseAction: nudge(-1)
  Keys.onEscapePressed: function(e) { Th.releaseFocus(s); e.accepted = true }
  function nudge(d) {
    const base = keyV >= 0 ? keyV : value
    const v = Math.max(from, Math.min(to, base + d * step))
    if (v === base) return
    keyV = v
    keyStep(v)
  }
  Keys.onLeftPressed: nudge(-1)
  Keys.onDownPressed: nudge(-1)
  Keys.onRightPressed: nudge(1)
  Keys.onUpPressed: nudge(1)
  implicitHeight: compact ? 34 : 70
  opacity: enabledState ? 1 : 0.4

  function frac(v) {
    const k = Math.max(from, Math.min(to, v))
    return log ? Math.log(k / from) / Math.log(to / from) : (k - from) / (to - from)
  }
  function posx(v) { return trackX + frac(v) * trackW }
  function valAt(x) {
    const f = Math.max(0, Math.min(1, (x - trackX) / trackW))
    const raw = log ? from * Math.pow(to / from, f) : from + f * (to - from)
    return Math.max(from, Math.min(to, from + Math.round((raw - from) / step) * step))
  }

  Rectangle { x: s.trackX; y: s.ty; width: s.trackW; height: 4; radius: 2; color: Th.fa(0.1) }
  Rectangle {
    x: s.trackX; y: s.ty; width: Math.max(0, s.posx(s.shown) - s.trackX); height: 4; radius: 2
    gradient: Gradient {
      orientation: Gradient.Horizontal
      GradientStop { position: 0; color: Qt.alpha(s.tone, 0.15) }
      GradientStop { position: 1; color: s.tone }
    }
  }
  Glow { x: s.posx(s.shown) - 70; y: s.ty + 2 - 16; width: 140; height: 32; color: s.tone; strength: Th.light ? 0.3 : 0.55 }
  Repeater {
    model: s.compact ? [] : s.ticks
    Item {
      required property var modelData
      Rectangle { x: s.posx(modelData.v) - 0.5; y: s.ty + 13; width: 1; height: 7; color: Th.fa(0.3) }
      PText { x: s.posx(modelData.v) - 30; y: s.ty + 26; width: 60; horizontalAlignment: Text.AlignHCenter
        text: modelData.t; mono: true; px: 12; color: Th.mu; font.weight: Font.Normal }
    }
  }
  property real grab: 0   // a press on the knob keeps its offset to the knob centre: a tap with no movement changes nothing
  function pressAt(x) {
    forceActiveFocus()
    const off = x - posx(value)
    grab = Math.abs(off) <= handle.d / 2 ? off : 0
    drag = valAt(x - grab)
    if (drag !== value) previewed(drag)
  }
  function moveTo(x) { drag = valAt(x - grab); previewed(drag) }
  function releaseNow() { const v = drag; drag = -1; if (v >= 0 && v !== value) committed(v) }
  Rectangle {
    id: handle
    readonly property real d: s.compact ? 18 : 20
    x: s.posx(s.shown) - d / 2; y: s.ty + 2 - d / 2; width: d; height: d; radius: d / 2; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
    ApplyMark { state: s.applyState; message: s.applyMsg; tone: s.tone; onRetry: s.retry() }
    Rectangle { anchors.centerIn: parent; width: parent.width + 6; height: width; radius: width / 2; color: "transparent"; border.width: s.activeFocus ? 2 : 1; border.color: Qt.alpha(s.tone, s.activeFocus ? 0.9 : 0.4) }
  }
  MouseArea {   // a11y: the slider item itself carries the role, name and keys
    anchors.fill: parent
    enabled: s.enabledState
    cursorShape: Qt.PointingHandCursor
    onPressed: function(m) { s.pressAt(m.x) }
    onPositionChanged: function(m) { if (pressed) s.moveTo(m.x) }
    onReleased: s.releaseNow()
    onCanceled: s.drag = -1
  }
}
