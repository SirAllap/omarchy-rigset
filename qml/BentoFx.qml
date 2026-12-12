pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import qs.Commons

// Backdrop of a PRO X tile: the detail view's own ambient shader (ambient.frag.qsb)
// with the same boxes, colours, 30 fps clock and 5-16 s loops as Ambient.qml, scaled
// to the tile height and centred on the mouse picture. The shader's side feather is
// centred on the mouse (fcx) and scaled (fsc), so left and right fade the same.
Item {
  id: fx
  property int kind: 0
  property color tone: Th.c        // kept for callers; the shader uses the profile colours
  property real cx: width * 0.3    // centre of the mouse picture (tile px)
  clip: true
  readonly property int prof: Math.max(0, Math.min(3, kind))
  readonly property real s: height / 748
  readonly property bool lite: Th.light
  readonly property bool reduced: Style.duration(100) === 0
  readonly property bool live: fx.visible && width > 0 && Window.window !== null && Window.window.visible && !reduced
  readonly property var period: [16000, 5000, 10000, 8000]
  property real amb: 0
  readonly property real t0: Date.now()
  Timer {
    interval: 33; repeat: true; running: fx.live; triggeredOnStart: true
    onTriggered: fx.amb = ((Date.now() - fx.t0) % fx.period[fx.prof]) / fx.period[fx.prof]
  }

  ShaderEffect {
    // full tile width: the effect reaches both borders and fades out on them the same way
    x: 0
    y: (fx.prof === 0 ? 150 : (fx.prof === 1 ? 40 : (fx.prof === 2 ? 120 : 0))) * fx.s
    width: fx.width
    height: (fx.prof === 0 ? 380 : (fx.prof === 2 ? 480 : 600)) * fx.s
    property real time: fx.amb
    property real kind: fx.prof
    property real aspect: width / height
    property real hpx: height
    property real burst: -1
    property real offx: x
    property real offy: y
    property real cardW: fx.width
    property real cardH: fx.height
    property real cardR: 18
    property real fcx: fx.cx
    // no column feather in a tile: the box is the tile, its edge fade is the border blend
    property real fsc: 100
    property real lite: fx.lite ? 1 : 0
    property color c1: Th.acc(fx.prof)
    property color c2: fx.lite ? "#1d9c88" : "#5ee2c8"
    property color c3: fx.lite ? "#1d7fb0" : "#4fb8e8"
    blending: true
    fragmentShader: Th.shader("ambient.frag.qsb")
  }
}
