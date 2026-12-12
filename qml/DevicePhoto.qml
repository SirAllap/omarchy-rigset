import QtQuick
import QtQuick.Effects
import qs.Commons
import "../js/photobox.js" as PB

// The one place a device photo is drawn (every page, every All tile). A cut-out PNG on a dark page looks like a
// sticker: hard bright edge, too bright. The shader (shaders/photoblend.frag) erodes + softens the alpha by about
// 1 px, pulls the white halo of the old background out of the edge pixels, lowers brightness, adds a touch of
// saturation, tints toward the panel and adds a faint accent rim. Strength comes from Th (dark vs light).
// Children go on top of the photo, in the photo's own box (Yeti ring, pattern lights).
Item {
  id: p
  property url source
  property real tone: 0                 // per photo brightness offset, on top of the theme (-0.2 = 20 % darker)
  // the approved stipple drawings (assets/art, white on alpha): when set they are drawn in this colour INSTEAD of
  // the photoblend path (no feather, gain, tone, sat, mult or rim). transparent = a photo, drawn as before
  property color tint: "transparent"
  readonly property bool art: tint.a > 0
  property bool rainbow: false          // a stipple drawing painted with the moving hue gradient instead of one colour (BCORNE Gaming)
  property bool blend: true             // false: raw photo (thumbnails that must not be tinted)
  property int fillMode: Image.PreserveAspectFit
  property bool asynchronous: false
  property int sourceWidth: 0           // 0 = file size
  property int sourceHeight: 0
  // opaque box of the file (fractions, js/photobox.js): the size of the visible object inside its file, the
  // measure every page sizes a photo by, so a padded and a tight cut-out of the same box read the same
  readonly property var opBox: PB.BOX[String(source).split("/").pop()] || [0, 0, 1, 1]
  readonly property real opW: opBox[2] - opBox[0]
  readonly property real opH: opBox[3] - opBox[1]
  readonly property alias status: img.status
  readonly property alias paintedWidth: img.paintedWidth
  readonly property alias paintedHeight: img.paintedHeight
  implicitWidth: img.implicitWidth
  implicitHeight: img.implicitHeight
  default property alias content: over.data

  Image {
    id: img
    // the image item IS the painted rectangle (aspect-fitted here, not by the Image): the effects below sample this item, so a
    // wider item with a letterboxed picture inside would be squeezed into the painted rect (stretched art)
    readonly property real fit: p.fillMode === Image.PreserveAspectFit && implicitWidth > 0 && implicitHeight > 0 ? Math.min(p.width / implicitWidth, p.height / implicitHeight) : 0
    anchors.centerIn: parent
    width: fit > 0 ? implicitWidth * fit : p.width
    height: fit > 0 ? implicitHeight * fit : p.height
    visible: false
    source: p.source
    fillMode: p.fillMode
    asynchronous: p.asynchronous
    smooth: true; mipmap: true
    sourceSize.width: p.sourceWidth; sourceSize.height: p.sourceHeight
  }
  // the painted rectangle of the image: the shader maps the texture over exactly this
  ShaderEffect {
    x: (p.width - width) / 2; y: (p.height - height) / 2
    width: img.paintedWidth; height: img.paintedHeight
    visible: img.status === Image.Ready && !p.art
    property variant source: img
    property size texel: Qt.size(1 / Math.max(1, width), 1 / Math.max(1, height))
    property real feather: p.blend ? Th.photoFeather : 0
    property real gain: p.blend ? Th.photoGain * Math.max(0, 1 + p.tone) : Math.max(0, 1 + p.tone)
    property real sat: p.blend ? Th.photoSat : 1
    property real mult: p.blend ? Th.photoMult : 0
    property real rim: p.blend ? Th.photoRim : 0
    property color panel: Th.base
    property color accent: Th.c
    fragmentShader: Th.shader("photoblend.frag.qsb")
  }
  // art: the drawing's own alpha, coloured flat with the tint
  MultiEffect {
    x: (p.width - width) / 2; y: (p.height - height) / 2
    width: img.paintedWidth; height: img.paintedHeight
    visible: img.status === Image.Ready && p.art && !p.rainbow
    source: img
    colorization: 1.0
    colorizationColor: p.tint
  }
  RainbowFill {
    x: (p.width - width) / 2; y: (p.height - height) / 2
    width: img.paintedWidth; height: img.paintedHeight
    visible: img.status === Image.Ready && p.art && p.rainbow
    mask: img
  }
  Item { id: over; anchors.fill: parent }
}
