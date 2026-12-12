import QtQuick
import QtQuick.Effects
import qs.Commons

// A slow, moving hue gradient painted through an alpha mask: the Gaming look of the BCORNE (stipple art, frosted body, tile, tip thumbnail).
// Two hue cycles on a band twice as wide as the item, slid by one band width per loop, so the loop has no seam. No motion: a still gradient.
Item {
  id: r
  property Item mask: null              // the art (Image) or silhouette whose alpha shapes the rainbow, same frame as this item
  property real alt: 0.62               // lightness of the colours
  property bool running: true
  Item {
    id: src
    anchors.fill: parent
    visible: false
    layer.enabled: true
    clip: true
    Rectangle {
      id: band
      width: r.width * 2; height: r.height
      gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0 / 12; color: Qt.hsla(0 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 1 / 12; color: Qt.hsla(1 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 2 / 12; color: Qt.hsla(2 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 3 / 12; color: Qt.hsla(3 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 4 / 12; color: Qt.hsla(4 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 5 / 12; color: Qt.hsla(5 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 6 / 12; color: Qt.hsla(0 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 7 / 12; color: Qt.hsla(1 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 8 / 12; color: Qt.hsla(2 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 9 / 12; color: Qt.hsla(3 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 10 / 12; color: Qt.hsla(4 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 11 / 12; color: Qt.hsla(5 / 6, 0.9, r.alt, 1) }
        GradientStop { position: 12 / 12; color: Qt.hsla(0 / 6, 0.9, r.alt, 1) }
      }
      NumberAnimation on x { from: 0; to: -r.width; duration: 16000; loops: Animation.Infinite; running: r.running && r.visible && Th.rainbowMotion }
    }
  }
  MultiEffect {
    anchors.fill: parent
    source: src
    maskEnabled: r.mask !== null
    maskSource: r.mask
  }
}
