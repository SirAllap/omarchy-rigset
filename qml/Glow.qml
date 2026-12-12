import QtQuick
import QtQuick.Effects

// Soft radial light: the shipped sprite tinted to `color`. Static; costs one
// texture while nothing changes.
Item {
  id: g
  property color color: Th.c
  property real strength: 0.5
  Image { id: sprite; source: Th.asset("glow.png"); visible: false; smooth: true; sourceSize: Qt.size(256, 256) }
  MultiEffect {
    anchors.fill: parent
    source: sprite
    colorization: 1
    colorizationColor: g.color
    opacity: g.strength
  }
}
