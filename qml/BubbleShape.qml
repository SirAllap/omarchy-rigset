import QtQuick
import QtQuick.Shapes

// One copy of the toast bubble outline (the metaball path built in
// ToastBadge.qml as an SVG path string). The same geometry is drawn several
// times (fill, accent stroke, masks, rim, gloss), so this wraps the Shape and
// squashes it about the disc centre. CurveRenderer gives anti-aliased edges.
Shape {
  id: sh
  property string d: ""
  property real ox: 0          // where the bubble's top-left sits in the parent
  property real oy: 0
  property real sx: 1          // squash/stretch about the disc centre (32, 32)
  property real sy: 1
  property alias fillColor: sp.fillColor
  property alias strokeColor: sp.strokeColor
  property alias strokeWidth: sp.strokeWidth
  property alias fillGradient: sp.fillGradient
  x: ox
  y: oy
  preferredRendererType: Shape.CurveRenderer
  transform: Scale { origin.x: 32; origin.y: 32; xScale: sh.sx; yScale: sh.sy }
  ShapePath {
    id: sp
    fillColor: "transparent"
    strokeColor: "transparent"
    strokeWidth: -1
    joinStyle: ShapePath.RoundJoin
    PathSvg { path: sh.d }
  }
}
