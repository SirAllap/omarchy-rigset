import QtQuick

// The switch ring: a wavefront of strokes plus sparks, travelling out from
// (cx, cy). Drawn under the UI text.
Item {
  id: ring
  property real radius: 0
  property real cx: 242
  property real cy: 380
  property color color: Th.pc
  property real fade: 1
  anchors.fill: parent
  visible: radius > 0 && fade > 0
  Repeater {
    model: [ { w: 28, o: 0.07 }, { w: 1.6, o: 0.38 } ]
    Rectangle {
      required property var modelData
      x: ring.cx - ring.radius
      y: ring.cy - ring.radius
      width: ring.radius * 2
      height: width
      radius: width / 2
      color: "transparent"
      border.width: modelData.w
      border.color: Qt.alpha(ring.color, modelData.o * ring.fade)
    }
  }
  Repeater {
    model: 0
    Rectangle {
      required property int index
      readonly property real ang: (index * 2.399963) % (Math.PI * 2)
      readonly property real off: ((index * 7919) % 100 - 40) * 0.9
      readonly property real rr: ring.radius + off
      readonly property real sx: ring.cx + Math.cos(ang) * rr
      readonly property real sy: ring.cy + Math.sin(ang) * rr
      x: sx - width / 2
      y: sy - height / 2
      width: index % 2 ? 2 : 3
      height: width
      radius: width / 2
      visible: sx > 0 && sx < 1128 && sy > 0 && sy < 748
      color: Qt.rgba(1, 0.74 + (index % 5) * 0.04, 0.35, 0.85 * ring.fade)
    }
  }
}
