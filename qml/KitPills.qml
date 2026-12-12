import QtQuick
import qs.Commons

// A row of outlined pills (presets): one is picked at a time. The same pills as the preset row of the headphone pages. The page passes model (labels), values, value.
KitRow {
  id: r
  property var model: []
  property var values: []
  property var value
  property int pick: -1
  property color tone: Th.c   // a page with its own tone (the ATH green) passes it
  onMarkChanged: if (mark === "" || mark === "failed") pick = -1
  wide: true; rowHeight: flow.height + 18
  Flow {
    id: flow
    width: r.width; spacing: 6
    Repeater {
      model: r.model
      Rectangle {
        id: pill
        required property int index
        required property string modelData
        readonly property bool on: (r.pick >= 0 ? r.pick : r.values.indexOf(r.value)) === index
        width: pt.implicitWidth + 28 + 22; height: 28; radius: 10
        color: on ? Qt.alpha(r.tone, r.mark === "applying" ? 0.4 : 0.2) : (pm.containsMouse ? Th.fa(0.06) : "transparent")
        border.width: 1; border.color: on ? Qt.alpha(r.tone, 0.7) : Th.fa(0.1)
        Behavior on color { ColorAnimation { duration: Style.duration(120) } }
        PText { id: pt; x: 14; anchors.verticalCenter: parent.verticalCenter; text: pill.modelData; px: 12.5; color: pill.on ? Th.fg : Th.mu; font.weight: pill.on ? Font.DemiBold : Font.Medium }
        Hit { name: pill.modelData; role: Accessible.RadioButton; checked: pill.on; id: pm; anchors.fill: parent; hoverEnabled: true; enabled: !r.disabled; cursorShape: Qt.PointingHandCursor; onClicked: { if (r.send(r.values[pill.index])) r.pick = pill.index } }
        ApplyMark { glyph: true; tone: r.tone; state: pill.on ? r.mark : ""; message: r.markMsg; radius: 10; onRetry: r.retry() }
      }
    }
  }
}
