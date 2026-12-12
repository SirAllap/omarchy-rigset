import QtQuick
import qs.Commons

// Segmented control with a sliding thumb.
Rectangle {
  id: s
  property var model: []
  property int index: 0
  property color tone: Th.fg
  property bool locked: false
  property var dimmed: []   // indexes that stay visible but cannot be picked
  property var marked: []   // indexes that stay clickable and carry a small dot (e.g. a codec another device holds)
  property string applyState: ""     // from an ApplyState: "" | applying | saved | failed (the picked cell shows it)
  property string applyMsg: ""
  property string accName: ""   // spoken name of the group; each cell is a radio button named by its text
  signal picked(int i)
  signal retry()
  implicitWidth: row.implicitWidth + 8
  implicitHeight: 34
  radius: 11
  color: Th.fa(0.045)
  border.width: 1
  border.color: Th.fa(0.07)
  Rectangle {
    id: thumb
    y: 3
    height: 26
    radius: 8
    color: s.applyState === "applying" ? Qt.alpha(s.tone === Th.fg ? Th.c : s.tone, 0.85) : (s.applyState === "failed" ? Qt.alpha(Th.urgent, 0.3) : Th.fa(0.11))
    Behavior on color { ColorAnimation { duration: Style.duration(90) } }
    visible: s.index >= 0   // index -1: nothing selected
    readonly property Item cell: row.children[Math.max(0, Math.min(s.index, row.children.length - 1))]
    x: 4 + (cell ? cell.x : 0)
    width: cell ? cell.width : 0
    Behavior on x { NumberAnimation { duration: Style.duration(120); easing.type: Easing.OutCubic } }
    Behavior on width { NumberAnimation { duration: Style.duration(120); easing.type: Easing.OutCubic } }
    ApplyMark { tone: s.tone === Th.fg ? Th.c : s.tone; state: s.applyState; message: s.applyMsg; radius: 8; onRetry: s.retry() }
  }
  Row {
    id: row
    x: 4
    y: 3
    spacing: 2
    Repeater {
      model: s.model
      Item {
        required property int index
        required property string modelData
        width: Math.max(44, lab.implicitWidth + 20)
        height: 26
        opacity: s.dimmed.indexOf(index) >= 0 ? 0.38 : 1
        scale: ma.pressed ? 0.93 : 1
        Behavior on scale { NumberAnimation { duration: Style.duration(70) } }
        PText {
          id: lab
          anchors.centerIn: parent
          text: parent.modelData
          px: 12.5
          font.features: ({ "tnum": 1 })
          color: parent.index === s.index ? (s.applyState === "applying" ? Th.on : s.tone) : Th.mu
        }
        Rectangle { visible: s.marked.indexOf(parent.index) >= 0; width: 5; height: 5; radius: 3; x: parent.width - 9; y: 4; color: Th.dim }
        Hit { id: ma; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; name: parent.modelData; description: s.accName; role: Accessible.RadioButton; checked: parent.index === s.index; enabled: !s.locked && s.dimmed.indexOf(parent.index) < 0; ringRadius: 8; onClicked: if (!s.locked && s.dimmed.indexOf(parent.index) < 0) s.picked(parent.index) }
      }
    }
  }
}
