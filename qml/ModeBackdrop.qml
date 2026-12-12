import QtQuick
import QtQuick.Window
import qs.Commons

// The animated backdrop behind a device's art, one shader (ambient.frag.qsb) for every page: the PRO X profile
// look (Ambient.qml) and every other device page (DeviceFrame). It fills its parent (the card) and paints its own
// box inside it.
//   kind   "desktop" aurora bands | "gaming" arcade scanlines + sweep | "precision" reticle | "speed" diagonal streaks
//   tone   the mode colour the art uses (c1); c2 / c3 default to analogue hues of it (the PRO X passes its teal / cyan)
//   cx     centre of the art in card px;  spread  widens the box and its side feather (a full-width photo)
//   still  calm / frozen: one fixed frame, no clock (a muted mic)
// Cost: one ShaderEffect and one 30 fps Timer that runs only while this item is visible, its window is open and
// motion is on (`running`); nothing else is kept. The shader reads whole multiples of the loop phase: seamless.
Item {
  id: bd
  property string kind: "desktop"
  property color tone: Th.c
  property color c2: Qt.hsla((tone.hslHue + 1.07) % 1, tone.hslSaturation, tone.hslLightness, 1)
  property color c3: Qt.hsla((tone.hslHue + 0.93) % 1, tone.hslSaturation, tone.hslLightness, 1)
  property real cx: 242
  property real spread: 1
  property bool still: false
  property real burst: -1                  // PRO X Gaming switch sweep, 0..1, negative when idle
  readonly property var kinds: ["desktop", "gaming", "precision", "speed"]
  readonly property int prof: Math.max(0, kinds.indexOf(kind))
  readonly property bool reduced: Style.duration(100) === 0
  readonly property bool live: bd.visible && width > 0 && Window.window !== null && Window.window.visible && !reduced
  readonly property bool running: live && !still
  readonly property var period: [16000, 5000, 10000, 8000]
  property real amb: 0.3
  readonly property real t0: Date.now()
  Timer {
    interval: 33; repeat: true; running: bd.running; triggeredOnStart: true
    onTriggered: bd.amb = ((Date.now() - bd.t0) % bd.period[bd.prof]) / bd.period[bd.prof]
  }

  // box of each look (card px at the 1128 x 748 layout): aurora low, scanlines high, reticle mid, streaks full height
  readonly property real bx: prof === 0 ? -43 : 10
  readonly property real bw: prof === 0 ? 570 : 464
  ShaderEffect {
    id: fx
    x: bd.cx - 242 + bd.bx - (bd.spread - 1) * bd.bw / 2
    y: bd.prof === 0 ? 150 : (bd.prof === 1 ? 40 : (bd.prof === 2 ? 120 : 0))
    width: bd.bw * bd.spread
    height: bd.prof === 0 ? 380 : (bd.prof === 2 ? 480 : 600)
    opacity: bd.still ? 0.5 : 1
    property real time: bd.amb
    property real kind: bd.prof
    property real aspect: width / height
    property real hpx: height
    property real burst: bd.burst
    property real offx: x
    property real offy: y
    property real cardW: bd.width
    property real cardH: bd.height
    property real cardR: Style.cornerRadius
    property real fcx: bd.cx
    property real fsc: bd.spread
    property real lite: Th.light ? 1 : 0
    property color c1: bd.tone
    property color c2: bd.c2
    property color c3: bd.c3
    blending: true
    fragmentShader: Th.shader("ambient.frag.qsb")
  }
}
