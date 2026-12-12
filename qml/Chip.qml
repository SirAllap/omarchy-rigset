import QtQuick
import qs.Commons

// Pill with an optional icon. `tone` colours the text; the fill follows it
// when `tinted`.
Rectangle {
  id: c
  property string text: ""
  property string icon: ""
  property string iconSrc: ""   // an image file (an app icon) instead of a glyph
  property color tone: Th.fg2
  property bool tinted: false
  property real h: 28
  property real px: 12.5
  property bool strong: false
  property real maxWidth: -1   // > 0: the chip stops growing here and its text elides
  implicitWidth: maxWidth > 0 ? Math.min(row.implicitWidth + 22, maxWidth) : row.implicitWidth + 22
  implicitHeight: h
  radius: 9
  color: tinted ? Qt.alpha(tone, 0.15) : Th.fa(0.06)
  Behavior on color { ColorAnimation { duration: Style.duration(220) } }
  Row {
    id: row
    anchors.centerIn: parent
    spacing: 7
    Image { visible: c.iconSrc !== ""; source: c.iconSrc; width: 16; height: 16; sourceSize: Qt.size(32, 32); fillMode: Image.PreserveAspectFit; anchors.verticalCenter: parent.verticalCenter }
    Icon { visible: c.icon !== "" && c.iconSrc === ""; name: c.icon; size: 14; color: c.tone; anchors.verticalCenter: parent.verticalCenter }
    PText {
      text: c.text; color: c.tone; px: c.px; font.weight: c.strong ? Font.DemiBold : Font.Medium; anchors.verticalCenter: parent.verticalCenter
      width: c.maxWidth > 0 ? Math.min(implicitWidth, c.maxWidth - 22 - (c.icon !== "" || c.iconSrc !== "" ? 21 : 0)) : implicitWidth
    }
  }
}
