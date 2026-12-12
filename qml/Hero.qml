import QtQuick
import qs.Commons
import QtQuick.Effects

// The mouse: Logitech photo (local asset) lit from its own alpha: rim on the
// silhouette, bounce from the floor, halo, reflection, contact shadows, the
// status LED with link rings, the wheel glint and, on the Buttons tab, numbered
// nodes. Falls back to a plain silhouette when the photo is not installed.
Item {
  id: h
  property real w: 290
  property real topY: 64
  property bool nodes: false
  signal nodePicked(int i)   // a click on a numbered button dot
  property int sel: -1
  property bool awake: true
  property int rate: 1
  property bool shown: true
  readonly property real sc: w / 440
  readonly property real ph: w * 852 / 440
  x: 242 - w / 2
  y: topY
  width: w
  height: ph
  Behavior on w { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
  Behavior on topY { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }

  property real glintP: 0
  function glint() { glintAnim.restart() }
  NumberAnimation { id: glintAnim; target: h; property: "glintP"; from: 0; to: 1; duration: Style.duration(420); easing.type: Easing.OutCubic }

  // frosted glass body: the backdrop layer (set by CardView) blurred inside the silhouette of hero.png, under a mostly solid tint; null = opaque body
  property Item backdrop: null
  property string grainMode: "tint"   // "tint" (default) | "color" | "gradient"
  readonly property url art: Th.localArt("")
  readonly property bool photo: img.status === Image.Ready
  // grain + line art (white on alpha, same 440x852 frame), tinted by the profile colour; the photo path below stays as the fallback
  readonly property bool grain: grainProbe.status === Image.Ready
  Image { id: grainProbe; visible: false; /* devicephoto-ok: readiness probe */ source: Th.asset("art/prox-art.png"); sourceSize: Qt.size(1, 1) }
  Image { id: silImg; visible: false; source: Th.asset("sil/prox-sil.png"); sourceSize: Qt.size(Math.ceil(Math.max(h.w, 290) * 2), Math.ceil(Math.max(h.w, 290) * 852 / 440 * 2)); smooth: true; mipmap: true /* devicephoto-ok: silhouette mask only */ }
  Image { id: img; visible: false; /* devicephoto-ok: raw texture for the rim shader */ source: h.art != "" ? h.art + "hero.png" : ""; smooth: true; sourceSize: Qt.size(Math.ceil(Math.max(h.w, 290) * 2), Math.ceil(Math.max(h.w, 290) * 852 / 440 * 2)); mipmap: true }   // fixed size: the mask must not reload (and go empty for a frame) while the width animates between tabs
  Image { id: maskWheel; visible: false; source: h.art != "" ? h.art + "m-wheel.png" : ""; smooth: true }
  Image { id: maskFwd; visible: false; source: h.art != "" ? h.art + "m-fwd.png" : ""; smooth: true }
  Image { id: fadeHalo; visible: false; source: Th.asset("fade-halo.png") }
  Image { id: fadeRefl; visible: false; source: Th.asset("fade-refl.png") }

  // soft light behind the mouse: a feathered sprite well inside its own bounds
  // (a blurred copy of the photo was cut flat by its item edge)
  Glow { readonly property real hw: Math.min(h.w * 0.95, h.x + h.w / 2 - 26); x: h.w / 2 - hw; y: h.ph * 0.06; width: 2 * hw; height: h.ph * 0.9; color: Th.pc; strength: Th.light ? 0 : 0.16 }   // symmetric about the mouse axis

  // reflection on the floor
  MultiEffect {
    x: 0
    y: h.ph + 5
    width: h.w
    height: h.ph
    visible: h.photo || h.grain
    source: reflSrc
    blurEnabled: true
    blurMax: 8
    blur: 0.25
    maskEnabled: true
    maskSource: fadeRefl
    opacity: Th.light ? 0.30 : 0.42
    transform: Scale { origin.y: h.ph / 2; yScale: -1 }
  }
  ShaderEffectSource { id: reflSrc; sourceItem: grp; live: false; visible: false; hideSource: false }
  Timer { id: reflUpdate; interval: 340; onTriggered: reflSrc.scheduleUpdate() }
  Connections { target: Th; function onCChanged() { reflUpdate.restart() } }
  Connections { target: img; function onStatusChanged() { reflUpdate.restart() } }

  // contact shadows
  Image { x: h.w * 0.18; y: h.ph - 22; width: h.w * 0.64; height: 44; source: Th.asset("shadow.png"); opacity: Th.light ? 0.55 : 1 }
  Image { x: -h.w * 0.05; y: h.ph - 44; width: h.w * 1.1; height: 90; source: Th.asset("shadow.png"); opacity: Th.light ? 0.28 : 0.55 }

  Item {
    id: grp
    anchors.fill: parent
    FrostedBody { anchors.fill: parent; backdrop: h.backdrop; mask: silImg; tone: Th.pc; live: h.shown; origin: Qt.point(h.x, h.y) }
    // light themes: the black mouse reads as a hole on a pale page, so it is lifted a little
    DevicePhoto { anchors.fill: parent; source: img.source; sourceWidth: img.sourceSize.width; sourceHeight: img.sourceSize.height; visible: h.photo && !h.grain
                  tone: Th.light ? 0.14 : 0 }
    ShaderEffect {
      anchors.fill: parent
      visible: h.photo && !h.grain && !Th.light
      property variant src: img
      property color tint: Th.pc
      property size texel: Qt.size(1 / h.w, 1 / h.ph)
      property real rimR: Math.max(1.1, 1.5 * h.sc)
      property real add: Th.additive ? 1 : 0
      property real bounce: Th.light ? 0.24 : 0.3
      property vector2d light: Qt.vector2d(h.ry / 10, -h.rx / 10)
      blending: true
      fragmentShader: Th.shader("hero.frag.qsb")
    }
    // grain + lines in the profile colour (GrainArt: same 440x852 frame as the photo); the photo path above is the fallback
    GrainArt { anchors.fill: parent; visible: h.grain; opacity: Th.light ? 0.9 : 1; tone: Th.pc; mode: h.grainMode }
    // fallback silhouette
    Rectangle {
      visible: !h.photo && !h.grain
      anchors.fill: parent
      anchors.leftMargin: h.w * 0.08
      anchors.rightMargin: h.w * 0.08
      radius: width / 2
      gradient: Gradient {
        GradientStop { position: 0; color: Th.mix(Th.bg1, Th.fg, 0.12) }
        GradientStop { position: 1; color: Th.mix(Th.bg1, Th.pc, 0.25) }
      }
      border.width: 1
      border.color: Qt.alpha(Th.pc, 0.6)
      Rectangle { x: parent.width / 2; width: 1; height: parent.height * 0.4; color: Th.fa(0.2) }
    }
  }

  // wheel glint (flash on a DPI change)
  MultiEffect {
    anchors.fill: parent
    visible: h.photo && h.glintP > 0 && h.glintP < 1
    source: maskWheel
    colorization: 1
    colorizationColor: Qt.tint("#ffffff", Qt.alpha(Th.pc, 0.45))
    opacity: Math.sin(h.glintP * Math.PI) * 0.9
  }

  // status LED: dot, two static rings and one travelling ring
  Item {
    id: led
    // the photo's LED centre (measured from hero.png: 220.0, 434.5 of 440x852); our own dot covers it so dot and rings share one centre
    x: 220.0 * h.sc
    y: 434.5 * h.sc
    visible: h.awake
    Rectangle { x: -3.5; y: -3.5; width: 7; height: 7; radius: 3.5; color: Th.pc; antialiasing: true }
    Rectangle { x: -6; y: -6; width: 12; height: 12; radius: 6; color: "transparent"; border.width: 1; border.color: Qt.alpha(Th.pc, 0.7); antialiasing: true }
    Rectangle { x: -16; y: -16; width: 32; height: 32; radius: 16; color: "transparent"; border.width: 1; border.color: Qt.alpha(Th.pc, 0.38) }
    Rectangle { x: -28; y: -28; width: 56; height: 56; radius: 28; color: "transparent"; border.width: 1; border.color: Qt.alpha(Th.pc, 0.16) }
    Rectangle {
      id: pulse
      x: -16; y: -16; width: 32; height: 32; radius: 16
      color: "transparent"
      border.width: 1
      border.color: Th.pc
      opacity: 0
      transformOrigin: Item.Center
      // driven by a 30 fps clock: nothing redraws during the pause between pulses
      readonly property real cycle: 900 * Math.max(1, h.rate) + 1700
      property real t0: Date.now()
      Timer {
        interval: 33; repeat: true
        running: h.shown && h.awake && h.visible && h.Window.window !== null && h.Window.window.visible && Style.duration(100) > 0
        onTriggered: {
          const d = 900 * Math.max(1, h.rate)
          const e = (Date.now() - pulse.t0) % pulse.cycle
          if (e < d) { const k = 1 - Math.pow(1 - e / d, 3); pulse.scale = 1 + 1.2 * k; pulse.opacity = 0.5 * (1 - k) }
          else if (pulse.opacity !== 0) { pulse.scale = 1; pulse.opacity = 0 }
        }
      }
    }
  }

  // Buttons tab: forward highlight and numbered nodes
  readonly property var nodePos: [[124.75, 209], [314.75, 209], [220, 84], [30, 456.5], [22.5, 332]]
  MultiEffect {
    anchors.fill: parent
    visible: h.photo && h.nodes && h.sel === 4
    source: maskFwd
    colorization: 1
    colorizationColor: Th.pc
    blurEnabled: true
    blurMax: 16
    blur: 0.6
    opacity: 0.8
  }
  Repeater {
    model: h.nodes ? 5 : 0
    Rectangle {
      required property int index
      readonly property bool on: index === h.sel
      x: h.nodePos[index][0] * h.sc - 11
      y: h.nodePos[index][1] * h.sc - 11
      width: 22
      height: 22
      radius: 11
      color: on ? Th.pc : Qt.alpha(Th.bg2, 0.85)
      border.width: 1
      border.color: on ? Qt.alpha("#ffffff", 0.8) : Th.fa(0.3)
      Rectangle {
        visible: parent.on
        anchors.centerIn: parent
        width: 32
        height: 32
        radius: 16
        color: "transparent"
        border.width: 5
        border.color: Qt.alpha(Th.pc, 0.25)
      }
      PText { anchors.horizontalCenter: parent.horizontalCenter; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 0.5; horizontalAlignment: Text.AlignHCenter; width: parent.width; text: String(parent.index + 1); px: 11; font.weight: Font.Bold; color: parent.on ? Th.on : Th.fg2 }
      Hit { name: Th.t("Button %1").arg(parent.index + 1); role: Accessible.RadioButton; checked: parent.on; anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: h.nodePicked(parent.index) }
    }
  }
  // ---------------------------------------------------------------- 3D motion
  // Hover: the mouse tilts toward the pointer (perspective, spring-smoothed).
  // Buttons tab: selecting a button zooms in on it and turns its face to the viewer;
  // moving to another button glides there, deselecting glides back.
  readonly property bool zoomed: false   // no zoom/pan on button select: a moving photo looks cheap; wait for the real 3D model
  readonly property var zoomTilt: [[8, -6], [8, 6], [10, 0], [-2, 16], [4, 16]]   // [rotX, rotY] per button: side buttons turn their face to us
  property real hoverX: 0      // -1..1 pointer position over the mouse
  property real hoverY: 0
  readonly property real rx: 0   // no tilt: a flat photo tilting reads as paper
  readonly property real ry: 0
  property real zs: h.zoomed ? 1.25 : 1
  readonly property var focusPt: h.zoomed ? h.nodePos[h.sel] : [220, 426]
  // pan so the focused button sits near the stage centre, clamped so the zoomed mouse stays in its column
  property real px: h.zoomed ? Math.max(16 - h.x - h.w / 2 + h.w * h.zs / 2, Math.min(468 - h.x - h.w / 2 - h.w * h.zs / 2, (h.w / 2 - h.focusPt[0] * h.sc) * h.zs * 0.85)) : 0
  property real py: h.zoomed ? Math.max(76 - h.topY - h.ph / 2 + h.ph * h.zs / 2, Math.min(736 - h.topY - h.ph / 2 - h.ph * h.zs / 2, (h.ph / 2 - h.focusPt[1] * h.sc) * h.zs * 0.6)) : 0   // stays under the profile switcher and above the card bottom
  Behavior on zs { NumberAnimation { duration: Style.duration(520); easing.type: Easing.OutQuint } }
  Behavior on px { NumberAnimation { duration: Style.duration(520); easing.type: Easing.OutQuint } }
  Behavior on py { NumberAnimation { duration: Style.duration(520); easing.type: Easing.OutQuint } }
  transform: Matrix4x4 {
    matrix: {
      const cx = h.w / 2, cy = h.ph / 2, d = 1400
      const a = h.rx * Math.PI / 180, b = h.ry * Math.PI / 180
      const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b)
      const T1 = Qt.matrix4x4(1,0,0,-cx, 0,1,0,-cy, 0,0,1,0, 0,0,0,1)
      const R = Qt.matrix4x4(cb,0,sb,0, 0,1,0,0, -sb,0,cb,0, 0,0,0,1).times(Qt.matrix4x4(1,0,0,0, 0,ca,-sa,0, 0,sa,ca,0, 0,0,0,1))
      const S = Qt.matrix4x4(h.zs,0,0,0, 0,h.zs,0,0, 0,0,h.zs,0, 0,0,0,1)
      const Pp = Qt.matrix4x4(1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,-1/d,1)
      const T2 = Qt.matrix4x4(1,0,0,cx + h.px, 0,1,0,cy + h.py, 0,0,1,0, 0,0,0,1)
      return T2.times(Pp).times(S).times(R).times(T1)
    }
  }
}
