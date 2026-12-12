import QtQuick
import qs.Commons
import QtQuick.Shapes

// Battery readout: percentage and a 34x16 glyph (outline, nub, fill = charge,
// bolt while charging). Red under 20 %.
Item {
  id: b
  property int pct: 0
  property bool charging: false
  // a device that only reports steps (MX Master: 100/50/20/5) shows the step as a word, not a fake exact percentage
  property string word: ""
  readonly property color tone: pct < 20 && !charging ? Th.urgent : (charging ? Th.warn : (pct < 40 ? Th.warn : Th.mix(Th.good, Th.bg1, 0.25)))
  implicitWidth: row.implicitWidth
  implicitHeight: 34
  Row {
    id: row
    anchors.verticalCenter: parent.verticalCenter
    spacing: 9
    PText { anchors.verticalCenter: parent.verticalCenter; text: b.word !== "" ? Th.t(b.word) : b.pct + "%"; px: 14; font.weight: 650; font.features: ({ "tnum": 1 }); color: b.pct < 20 && !b.charging ? Th.urgent : Th.fg }
    Item {
      width: 34; height: 16; anchors.verticalCenter: parent.verticalCenter
      Rectangle { width: 30; height: 15; radius: 4; color: "transparent"; border.width: 1.5; border.color: Th.fa(0.55) }
      Rectangle { x: 31.2; y: 5; width: 2.2; height: 6; radius: 1.1; color: Th.fa(0.55) }
      Rectangle { x: 3.5; y: 3.5; width: Math.max(2, 23 * b.pct / 100); height: 9; radius: 2; color: b.tone
        Behavior on width { NumberAnimation { duration: Style.duration(300); easing.type: Easing.OutCubic } } }
      Shape {
        visible: b.charging; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
        ShapePath { fillColor: Th.bg1; strokeColor: Qt.alpha("#ffffff", 0.9); strokeWidth: 0.7; PathSvg { path: "M17 2.5 11.5 9h4l-1 4.5L20 7h-4z" } }
      }
      // low-battery pulse
      Rectangle {
        visible: b.pct < 20 && !b.charging; x: -2; y: -2; width: 34; height: 19; radius: 5; color: "transparent"; border.width: 1; border.color: Th.urgent
        SequentialAnimation on opacity { running: parent.visible && Style.duration(100) > 0; loops: Animation.Infinite
          NumberAnimation { from: 0.35; to: 1; duration: 800; easing.type: Easing.InOutSine }
          NumberAnimation { from: 1; to: 0.35; duration: 800; easing.type: Easing.InOutSine } }
      }
    }
  }
}
