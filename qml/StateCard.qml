import QtQuick
import qs.Commons

// Centred message card for the states (asleep, permission, busy).
Surf {
  id: c
  property string icon: "moon"
  property string title: ""
  property string body: ""
  property real cardW: 380
  default property alias extra: extraCol.data
  property bool spinner: false
  x: Math.round(((parent ? parent.width : 1128) - cardW) / 2)
  fillAlpha: 1
  y: Math.round(((parent ? parent.height : 748) - height) / 2)
  width: cardW
  height: col.implicitHeight + 44
  Column {
    id: col
    x: 24; y: 22; width: c.cardW - 48; spacing: 10
    Rectangle {
      anchors.horizontalCenter: parent.horizontalCenter
      width: 44; height: 44; radius: 22; color: Th.fa(0.07)
      Icon { visible: !c.spinner; anchors.centerIn: parent; name: c.icon; size: 22; color: Th.fg2 }
      Item {
        visible: c.spinner; anchors.centerIn: parent; width: 26; height: 26
        RotationAnimation on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: c.spinner && c.visible && Style.duration(100) > 0 }
        Rectangle { anchors.fill: parent; radius: 13; color: "transparent"; border.width: 3; border.color: Th.fa(0.15) }
        Rectangle { width: 13; height: 3; radius: 1.5; x: 13; y: 0; color: Th.c }
        Rectangle { width: 3; height: 13; radius: 1.5; x: 23; y: 3; color: Th.c }
      }
    }
    PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: c.title; px: 17; font.weight: Font.DemiBold; elide: Text.ElideNone }
    PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: c.body; color: Th.mu; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; lineHeight: 1.15; elide: Text.ElideNone }
    Column { id: extraCol; width: parent.width; spacing: 8 }
  }
}
