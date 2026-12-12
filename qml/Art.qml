import QtQuick
import QtQuick.Window
import qs.Commons
import QtQuick.Effects
import QtQuick.Shapes
import "../js/art.js" as A

// Left-stage art of one profile: tint light, profile effect (aurora, fire,
// precision rings, bolts), floor with glow and horizon, no embers. The whole
// layer is clipped to the card and feathered away before the right column, so no
// light or particle ends on a hard edge. At rest it is a static texture; effects
// play as a burst only.
Item {
  id: art
  width: 1128
  height: 748
  property int prof: 1
  property real k: 1
  property real cx: 242
  property real heroW: 290
  property real heroTop: 72
  // soft floor light sits 18 px under the mouse body (body is horizontally centred in the photo: widest row midpoint 219.5 of 440)
  readonly property real floorY: heroTop + heroW * 852 / 440 * 0.987 + 18
  property bool bursting: false
  property real burstP: 0
  property int burstNo: 0
  readonly property color c: Th.acc(prof)
  readonly property bool lite: Th.light
  readonly property bool reduced: Style.duration(100) === 0

  // idle motion is continuous (one looping time uniform); the old one-shot burst is retired
  function play() {
    if (reduced || prof !== 1) return
    burstNo++
    bursting = true
    burstP = 0
    burstAnim.restart()
    burstEnd.restart()
  }
  NumberAnimation { id: burstAnim; target: art; property: "burstP"; from: 0; to: 1; duration: 450; easing.type: Easing.Linear }
  Timer { id: burstEnd; interval: 500; onTriggered: art.bursting = false }

  // feather to zero before the right column (x 484 of 1128)
  Item {
    id: stage
    anchors.fill: parent
    layer.enabled: true
    // symmetric about the mouse axis: the column is 484 wide, so 242 px each side; fade 150 -> 236 px
    layer.effect: ShaderEffect { property real cx: art.cx / art.width; property real x0: 150 / art.width; property real x1: 236 / art.width; fragmentShader: Th.shader("feather.frag.qsb") }

    // tint light
    Glow { x: art.cx - 380; y: 330 - 420; width: 760; height: 840; color: art.c; strength: (art.lite ? 0.10 : 0.16) * art.k }

    // ---- desktop: aurora ribbons
    Item {
      visible: art.prof === 0
      Repeater {
        model: art.prof === 0 ? A.stars(46, 11) : 0
        Rectangle {
          required property var modelData
          x: modelData[0]; y: modelData[1]; width: modelData[2]; height: width; radius: width / 2
          color: Qt.rgba(0.86, 0.92, 1, modelData[3] * 0.7)
        }
      }
    }

    // ---- precision: rings, ticks, grid, laser
    Item {
      visible: art.prof === 2
      readonly property color line: art.lite ? "#0a85b8" : "#3ee0ff"
      readonly property real b: art.bursting ? 1 : 0
      Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
          strokeColor: Qt.alpha(parent.parent.line, art.bursting ? 0.20 : 0.12); strokeWidth: 1; fillColor: "transparent"
          PathAngleArc { centerX: art.cx; centerY: 360; radiusX: 196; radiusY: 196; startAngle: 0; sweepAngle: 360 }
        }
        ShapePath {
          strokeColor: Qt.alpha(parent.parent.line, art.bursting ? 0.20 : 0.12); strokeWidth: 1; fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [2, 7]
          PathAngleArc { centerX: art.cx; centerY: 360; radiusX: 214; radiusY: 214; startAngle: 0; sweepAngle: 360 }
        }
        ShapePath { strokeColor: Qt.alpha(parent.parent.line, art.bursting ? 0.18 : 0.11); strokeWidth: 1; fillColor: "transparent"; PathSvg { path: A.ticks(art.cx, 360, false) } }
        ShapePath { strokeColor: Qt.alpha(parent.parent.line, art.bursting ? 0.34 : 0.20); strokeWidth: 1; fillColor: "transparent"; PathSvg { path: A.ticks(art.cx, 360, true) } }
        ShapePath { strokeColor: Qt.alpha(parent.parent.line, art.bursting ? 0.16 : 0.09); strokeWidth: art.lite ? 0 : 1; fillColor: "transparent"; PathSvg { path: A.grid(art.cx) } }
      }
      Item {
        visible: art.bursting
        opacity: Math.sin(Math.min(1, art.burstP) * Math.PI)
        x: 20; y: 354; width: 424 * (0.3 + 0.7 * art.burstP); height: 6
        Rectangle {
          anchors.fill: parent; radius: 3; opacity: 0.8
          gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(0.24, 0.88, 1, 0) }
            GradientStop { position: 0.35; color: Qt.rgba(0.24, 0.88, 1, 0.55) }
            GradientStop { position: 0.5; color: Qt.rgba(0.75, 0.98, 1, 0.95) }
            GradientStop { position: 0.65; color: Qt.rgba(0.24, 0.88, 1, 0.55) }
            GradientStop { position: 1; color: Qt.rgba(0.24, 0.88, 1, 0) }
          }
        }
        Rectangle {
          y: 2.3; width: parent.width; height: 1.4
          gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.95) }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
          }
        }
      }
    }

    // ---- speed: two glows and pre-built bolts (two per burst, 90 ms flash)
    Item {
      visible: art.prof === 3
      Glow { x: 120 - 260; y: 70 - 200; width: 520; height: 400; color: art.lite ? "#6a4fd0" : "#785cff"; strength: 0.12 }
      Glow { x: 360 - 240; y: 60 - 180; width: 480; height: 360; color: Th.acc(3); strength: 0.08 }
      Repeater {
        model: [ [70, -10, 108, 330, 3], [360, -10, 352, 300, 5], [235, -10, 232, 150, 7], [150, -10, 190, 280, 9], [300, -10, 280, 340, 13], [100, -10, 60, 200, 17] ]
        Shape {
          id: bolt
          required property int index
          required property var modelData
          anchors.fill: parent
          readonly property var pts: A.bolt(modelData[0], modelData[1], modelData[2], modelData[3], modelData[4])
          readonly property bool picked: art.bursting && (index % 3) === (art.burstNo % 3)
          visible: picked
          opacity: picked ? (art.burstP < 0.11 ? 1 : Math.max(0, 1 - (art.burstP - 0.11) * 1.6)) : 0
          preferredRendererType: Shape.CurveRenderer
          ShapePath { strokeColor: Qt.rgba(0.47, 0.36, 1, 0.3); strokeWidth: 9; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathPolyline { path: bolt.pts } }
          ShapePath { strokeColor: Qt.rgba(1, 0.85, 0.29, 0.7); strokeWidth: 3.5; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathPolyline { path: bolt.pts } }
          ShapePath { strokeColor: Qt.rgba(1, 0.98, 0.88, 1); strokeWidth: 1.4; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathPolyline { path: bolt.pts } }
        }
      }
    }

    // ---- floor: darkening, glow, horizon line
    Rectangle {
      y: 596; width: 1128; height: 152
      gradient: Gradient {
        GradientStop { position: 0; color: Qt.alpha(Th.bg2, 0) }
        GradientStop { position: 0.35; color: Qt.alpha(Th.bg2, 0.55) }
        GradientStop { position: 0.6; color: Qt.alpha(Th.bg2, 0.86) }
        GradientStop { position: 1; color: Qt.alpha(Th.bg2, 0.94) }
      }
    }
    Glow { x: art.cx - 330; y: art.floorY - 50; width: 660; height: 100; color: art.c; strength: 0.55 * art.k * Th.boost }
    Glow { x: art.cx - 170; y: art.floorY - 26; width: 340; height: 52; color: art.c; strength: 0.5 * art.k * Th.boost }

  }
}
