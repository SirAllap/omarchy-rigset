import QtQuick
import QtQuick.Effects
import qs.Commons

// Frosted glass body shared by every device art (Hero, DevArt on pages and All cards): the backdrop layer blurred inside the
// silhouette `mask`, under a mostly solid profile-tint fill, so rings and glow of the page come through faint and soft.
// No backdrop: the same fill, opaque. The art (grain / line drawing) goes on top, in the same box.
Item {
  id: f
  property Item backdrop: null          // the page layer to blur (a sibling of this item's tree, never an ancestor)
  property Item mask: null              // an Image: the filled silhouette of the art, same frame as this item
  property color tone: Th.pc
  property bool live: true              // false: the blurred copy stops updating
  property point origin: Qt.point(0, 0) // where this item sits in the backdrop's coordinates
  property bool track: false            // true: re-read `origin` now and then (the art moves with its page)
  property real fillOpacity: 0.75       // of the tint fill over the blur
  readonly property real dpr: Math.max(1, Screen.devicePixelRatio)
  readonly property bool ready: f.mask !== null && f.mask.status === Image.Ready
  readonly property bool glass: f.backdrop !== null && f.ready

  Timer {
    interval: 250; repeat: true; triggeredOnStart: true
    running: f.track && f.glass && f.visible && f.live
    onTriggered: f.origin = f.mapToItem(f.backdrop, 0, 0)
  }
  // The blurred copy is a cached texture: redrawn (backdrop + 64 px blur) 4 times a second while the art is on screen and
  // `live`, not on every frame the animated backdrop produces (a live source redid both at the monitor rate).
  Timer {
    interval: 250; repeat: true; triggeredOnStart: true
    running: f.glass && f.visible && f.live
    onTriggered: bdSrc.scheduleUpdate()
  }
  // blurred page first (opaque, so nothing behind shows sharp), then the tint over it
  ShaderEffectSource {
    id: bdSrc
    visible: false
    sourceItem: f.backdrop
    sourceRect: Qt.rect(f.origin.x, f.origin.y, f.width, f.height)
    textureSize: Qt.size(Math.max(1, Math.ceil(f.width * f.dpr)), Math.max(1, Math.ceil(f.height * f.dpr)))
    live: false
  }
  MultiEffect {
    anchors.fill: parent
    visible: f.glass
    source: bdSrc
    autoPaddingEnabled: false
    blurEnabled: true
    blurMax: 32
    blur: 1.0
    saturation: 0.1
    maskEnabled: true
    maskSource: f.mask
    maskThresholdMin: 0.3
    maskSpreadAtMin: 0.4
  }
  Rectangle {
    id: bodyFill
    anchors.fill: parent
    visible: false
    layer.enabled: f.ready
    gradient: Gradient {
      GradientStop { position: 0; color: Th.mix(Th.mix(Th.bg1, f.tone, Th.light ? 0.12 : 0.16), "#ffffff", 0.12) }
      GradientStop { position: 1; color: Th.mix(Th.bg1, f.tone, Th.light ? 0.12 : 0.16) }
    }
  }
  MultiEffect {
    anchors.fill: parent
    visible: f.ready
    source: bodyFill
    maskEnabled: true
    maskSource: f.mask
    maskThresholdMin: 0.3
    maskSpreadAtMin: 0.4
    opacity: f.glass ? f.fillOpacity : 1
  }
}
