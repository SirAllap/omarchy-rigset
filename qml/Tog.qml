import QtQuick
import qs.Commons

// 38x22 switch.
Rectangle {
  id: t
  property bool on: false
  property color tone: Th.c
  property string applyState: ""
  property string applyMsg: ""
  property string accName: ""   // spoken name, e.g. "Mute"
  signal toggled()
  signal retry()
  width: 38
  height: 22
  radius: 11
  color: on ? tone : Th.fa(0.16)
  Behavior on color { ColorAnimation { duration: Style.duration(160) } }
  Rectangle {
    width: 16
    height: 16
    radius: 8
    y: 3
    x: t.on ? 19 : 3
    color: "#ffffff"
    border.width: Th.knobBw
    border.color: Th.knobEdge
    Behavior on x { NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }
  }
  scale: ma.pressed ? 0.92 : 1
  Behavior on scale { NumberAnimation { duration: Style.duration(70) } }
  readonly property real pillH: mk.pillH
  ApplyMark { id: mk; state: t.applyState; message: t.applyMsg; tone: t.tone; radius: 11; onRetry: t.retry() }
  Hit { id: ma; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; name: t.accName; role: Accessible.CheckBox; checked: t.on; ringRadius: 11; onClicked: t.toggled() }
}
