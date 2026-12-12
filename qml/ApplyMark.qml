import QtQuick
import QtQuick.Shapes
import qs.Commons

// The applying state drawn ON a control (put it as a child of the control, it fills the parent). Everything it draws stays INSIDE the control's own box: no ring, badge or glyph ever crosses the edge (test_no_overflow checks it).
//   default (rows, buttons, switches, sliders): a 2 px ring inside the edge, accent pulsing while applying, green when saved, red when failed
//   glyph: true (chips / pills): no extra border colour; a small spinner / check inline at the right inside the chip
//                                (the chip leaves glyphRoom px free there); saved fades after savedMs; failed = red ring + "!"
//   failed:   red ring + "!" inside the control only; the message and Retry are an ApplyNote in the layout flow, never over anything
// state: "" | applying | saved | failed. Cheap when state is "".
Item {
  id: m
  property string state: ""
  property string message: ""
  property color tone: Th.c
  property real radius: parent && parent.radius !== undefined ? parent.radius : 8
  property real pad: 0               // kept for old callers: the mark never leaves the control
  property bool badge: true          // false: ring only (tiny controls), no progress bar, no failed pill
  property bool glyph: false         // chips: small inline spinner / check instead of the ring
  readonly property real glyphRoom: 22
  readonly property real pillH: 0    // kept for old callers: nothing sticks out of a row any more
  signal retry()
  anchors.fill: parent
  z: 50
  visible: state !== "" || fade.running
  readonly property color ink: state === "failed" ? Th.urgent : (state === "saved" ? Th.good : tone)

  Rectangle {
    id: ring
    anchors.fill: parent
    radius: m.radius; color: "transparent"
    border.width: 2; border.color: m.ink
    visible: !m.glyph || m.state === "failed"
    opacity: m.state === "" ? 0 : 1
    Behavior on opacity { NumberAnimation { id: fade; duration: Style.duration(220) } }
    SequentialAnimation on opacity {
      running: m.state === "applying" && parent.visible; loops: Animation.Infinite
      NumberAnimation { to: 0.45; duration: Style.duration(380); easing.type: Easing.InOutSine }
      NumberAnimation { to: 1; duration: Style.duration(380); easing.type: Easing.InOutSine }
    }
  }
  // inline progress on the control itself: a bar sliding along its bottom edge while applying
  Item {
    visible: m.badge && !m.glyph && m.state === "applying"
    x: m.radius * 0.7; width: parent.width - m.radius * 1.4; y: parent.height - 5; height: 3; clip: true
    Rectangle {
      id: bar; width: parent.width * 0.4; height: 3; radius: 1.5; color: m.tone === Th.c || m.state === "applying" ? Th.on : m.tone; opacity: 0.9
      SequentialAnimation on x { running: m.state === "applying" && bar.visible && Style.duration(100) > 0; loops: Animation.Infinite
        NumberAnimation { from: -bar.width; to: bar.parent.width; duration: 700; easing.type: Easing.InOutSine } }
    }
  }
  // chip glyph: ring spinner / check / "!", 12 px, inside the chip after the label
  Item {
    id: gl
    objectName: "glyph"
    visible: m.glyph && m.state !== ""
    width: 12; height: 12
    x: parent.width - width - 8; y: (parent.height - height) / 2
    Shape {
      anchors.fill: parent
      visible: m.state === "applying"
      ShapePath {
        strokeColor: Qt.alpha(Th.fg, 0.25); strokeWidth: 2; fillColor: "transparent"
        PathAngleArc { centerX: 6; centerY: 6; radiusX: 5; radiusY: 5; startAngle: 0; sweepAngle: 359.9 }
      }
      ShapePath {
        strokeColor: Th.fg; strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap
        PathAngleArc { centerX: 6; centerY: 6; radiusX: 5; radiusY: 5; startAngle: -90; sweepAngle: 100 }
      }
      RotationAnimation on rotation { running: m.state === "applying" && parent.visible; from: 0; to: 360; duration: 700; loops: Animation.Infinite }
    }
    Icon { anchors.centerIn: parent; visible: m.state === "saved"; name: "check"; size: 12; color: Th.good }
    PText { anchors.centerIn: parent; visible: m.state === "failed"; text: "!"; px: 13; color: Th.urgent; font.weight: Font.Bold }
  }
  // failed: the mark draws only the red ring and "!" inside its control. The error text is NOT drawn here: it lives in the layout
  // flow (ApplyNote, one line under the row, pushes content down). Tap on the "!" retries too.
  Hit { name: Th.t("Retry"); anchors.fill: parent; enabled: m.state === "failed"; cursorShape: Qt.PointingHandCursor; onClicked: m.retry() }
}
