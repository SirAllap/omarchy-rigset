import QtQuick
import qs.Commons

// Outline button; `primary` fills with `tone` (default: the profile accent).
Rectangle {
  id: b
  property string text: ""
  property string icon: ""
  property bool primary: false
  property color tone: Th.c   // fill colour of a primary button; default = profile accent
  property bool enabledState: true
  property real h: 30
  property real px: 12.5
  property string applyState: ""
  property string applyMsg: ""
  property string accName: text   // spoken name; set it on a button with an icon and no text
  signal clicked()
  signal retry()
  implicitWidth: row.implicitWidth + 24
  implicitHeight: h
  radius: 10
  color: primary ? (enabledState ? tone : Qt.alpha(tone, 0.16)) : (area.containsMouse && enabledState ? Th.fa(0.06) : "transparent")
  border.width: primary ? 0 : 1
  border.color: Th.fa(0.1)
  opacity: enabledState || primary ? 1 : 0.45
  Behavior on color { ColorAnimation { duration: Style.duration(120) } }
  Row {
    id: row
    anchors.centerIn: parent
    spacing: 7
    Icon { visible: b.icon !== ""; name: b.icon; size: 14; color: b.primary ? (b.enabledState ? Th.on : Th.c) : Th.mu; anchors.verticalCenter: parent.verticalCenter }
    PText { text: b.text; color: b.primary ? (b.enabledState ? Th.on : Th.readable(tone, Th.bg1, 4.5)) : Th.mu; px: b.px; font.weight: b.primary ? Font.DemiBold : Font.Medium; anchors.verticalCenter: parent.verticalCenter }
  }
  scale: area.pressed ? 0.96 : 1
  Behavior on scale { NumberAnimation { duration: Style.duration(70) } }
  ApplyMark { state: b.applyState; message: b.applyMsg; radius: 10; onRetry: b.retry() }
  Hit {
    id: area
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    enabled: b.enabledState
    name: b.accName
    ringRadius: b.radius
    onClicked: if (b.enabledState) b.clicked()
  }
}
