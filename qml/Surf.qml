import QtQuick

// Raised surface for pickers and message cards: translucent card colour,
// 1 px accent-tinted border, soft double shadow.
Item {
  id: s
  property color tone: Th.c
  property real fillAlpha: 0.9
  default property alias content: inner.data
  Rectangle { x: 0; y: 6; width: parent.width; height: parent.height; radius: 16; color: Qt.rgba(0, 0, 0, Th.light ? 0.06 : 0.22); opacity: 0.6 }
  Rectangle {
    id: inner
    anchors.fill: parent
    radius: 16
    color: Qt.alpha(Th.bg2, s.fillAlpha)
    border.width: 1
    border.color: Th.mix(Th.border, s.tone, 0.28)
  }
}
