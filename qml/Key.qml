import QtQuick

// Key cap: 1 px outline, mono.
Rectangle {
  id: k
  property string text: ""
  property color tone: Th.mu
  property real px: 10.5
  implicitWidth: label.implicitWidth + 9
  implicitHeight: 17
  radius: 4
  color: "transparent"
  border.width: 1
  border.color: Th.fa(0.16)
  PText {
    id: label
    anchors.centerIn: parent
    text: k.text
    mono: true
    color: k.tone
    px: k.px
  }
}
