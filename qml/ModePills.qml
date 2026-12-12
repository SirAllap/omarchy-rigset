import QtQuick
import qs.Commons

// THE mode switcher (top-left pills): every page, PRO X included, draws its profile / layer / listening-mode / preset / host
// pills with this one component, so a change to the pill look reaches all of them. model: [{ ic, n, s?, tc?, num, on, enabled? }];
// tc is the mode's colour (Th.mode(i)), tone the fallback for a pill without one.
// Compact pattern: the active pill shows icon + full label + number, the others icon + number (label as a tooltip).
// When the active label would not fit in `avail`, its short label (s) is used.
Rectangle {
  id: mp
  property var model: []
  property color tone: Th.c
  property bool readOnly: false
  property bool iconless: false        // layer sub-chips: the number (model k) and the short name only, no icon
  property real avail: 100000
  readonly property real gap: 6
  readonly property real chrome: (iconless ? 14 : 22 + FrameMetrics.swIcon + gap) + 17   // padding + icon + gap + number key
  signal picked(int i)

  visible: model.length > 0
  width: pillRow.width + 8; height: FrameMetrics.swH; radius: FrameMetrics.swRadius
  color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.1)
  Row {
    id: pillRow
    x: FrameMetrics.swInset; y: FrameMetrics.swInset; spacing: 2
    Repeater {
      model: mp.model
      Rectangle {
        id: pill
        required property int index
        required property var modelData
        readonly property bool on: !!modelData.on
        readonly property bool avail: modelData.enabled === undefined || !!modelData.enabled
        readonly property bool hasLabel: String(modelData.n || "") !== ""
        // the colour of this mode (modelData.tc), so an inactive pill already shows it; the active one is the page tone
        readonly property color mc: modelData.tc !== undefined ? modelData.tc : mp.tone
        readonly property TextMetrics full: TextMetrics { font.family: Th.sans; font.pixelSize: FrameMetrics.swPx; font.weight: Font.DemiBold; text: pill.modelData.n }
        // room the active pill has for its label: the box minus the other pills in compact form
        readonly property real room: mp.avail - (mp.model.length - 1) * (mp.chrome + 2) - mp.chrome
        readonly property bool useShort: !!modelData.s && full.advanceWidth > room
        readonly property bool showLabel: on && hasLabel
        width: Math.round(pr.implicitWidth + (mp.iconless ? 14 : 22)); height: FrameMetrics.swPillH; radius: FrameMetrics.swPillRadius
        opacity: avail ? 1 : 0.4
        border.width: on ? 1 : 0; border.color: Qt.alpha(pill.mc, 0.34)
        color: on ? Qt.alpha(pill.mc, 0.16) : (pm.containsMouse && avail && !mp.readOnly ? Th.fa(0.05) : "transparent")
        Behavior on color { ColorAnimation { duration: Style.duration(220) } }
        Behavior on width { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
        Row {
          id: pr
          anchors.centerIn: parent; spacing: mp.gap
          Item {
            visible: !mp.iconless
            width: mp.iconless ? 0 : FrameMetrics.swIcon; height: FrameMetrics.swIcon; anchors.verticalCenter: parent.verticalCenter
            readonly property bool fnLayer: String(pill.modelData.ic || "").endsWith("-fn")
            Icon { visible: !pill.modelData.img; name: pill.modelData.ic; size: FrameMetrics.swIcon; color: pill.mc; opacity: pill.on ? 1 : 0.55 }
            // an app chip: the app's own icon (modelData.img is a file path)
            Image { visible: !!pill.modelData.img; anchors.fill: parent; source: pill.modelData.img ? "file://" + pill.modelData.img : ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; mipmap: true }
            // "fn" keycap badge at the icon's bottom-right (same 1px border and rounded look as the footer Key)
            Rectangle {
              visible: parent.fnLayer
              width: 12; height: 10; radius: 3; x: parent.width - width + 1; y: parent.height - height + 1
              color: pill.on ? Qt.alpha(pill.mc, 0.16) : Th.bg2
              border.width: 1; border.color: pill.on ? Qt.alpha(pill.mc, 0.5) : Th.fa(0.22)
              PText { anchors.centerIn: parent; text: "fn"; mono: true; px: 7; color: pill.on ? pill.mc : Th.mu }
            }
          }
          PText { visible: pill.showLabel; text: pill.useShort ? pill.modelData.s : pill.modelData.n; color: pill.mc; px: FrameMetrics.swPx; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
          Key { visible: pill.modelData.k !== undefined || pill.modelData.num > 0; text: String(pill.modelData.k !== undefined ? pill.modelData.k : pill.modelData.num); tone: pill.on ? pill.mc : Th.mu; opacity: pill.on ? 1 : 0.5; anchors.verticalCenter: parent.verticalCenter }
        }
        Hit { name: pill.modelData.n; role: Accessible.RadioButton; checked: pill.on; id: pm; anchors.fill: parent; enabled: pill.avail && !mp.readOnly; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: mp.picked(pill.index) }
        // label of an inactive pill, after a short hover
        Timer { id: tipT; interval: 450; running: pm.containsMouse && !pill.on && pill.hasLabel }
        Rectangle {
          visible: tipT.running === false && pm.containsMouse && !pill.on && pill.hasLabel
          z: 10; x: Math.round((pill.width - width) / 2); y: pill.height + 6
          width: tipTxt.implicitWidth + 16; height: 24; radius: 7
          color: Th.bg2; border.width: 1; border.color: Th.fa(0.14)
          PText { id: tipTxt; anchors.centerIn: parent; text: pill.modelData.n; color: Th.fg; px: 12 }
        }
      }
    }
  }
}
