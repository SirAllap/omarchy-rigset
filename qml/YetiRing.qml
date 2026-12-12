import QtQuick
import QtQuick.Shapes
import qs.Commons

// Red mute ring of the Yeti Nano, over the front knob. Fills the box of yeti-art.png (578x1300); the numbers are the OUTER ring of the knob
// measured in that file, so the ring sits exactly on it at any size.
Item {
  id: r
  property bool on: false
  readonly property real sx: width / 578
  readonly property real sy: height / 1300
  opacity: on ? 1 : 0
  Behavior on opacity { NumberAnimation { duration: Style.duration(220) } }
  Shape {
    anchors.fill: parent
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
      strokeColor: "#e5484d"; fillColor: "transparent"; strokeWidth: Math.max(2, 3 * r.sx)
      PathAngleArc { centerX: 279.5 * r.sx; centerY: 541.5 * r.sy; radiusX: 52.0 * r.sx; radiusY: 50.0 * r.sy; startAngle: 0; sweepAngle: 360 }
    }
  }
}
