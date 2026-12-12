import QtQuick
import qs.Commons

// The failed message of a control, IN the layout flow: its own line under the row (full text, wraps, pushes what follows down),
// Retry as a small text button at the end of the line. Height 0 and invisible unless state is "failed". Never placed over another control.
//   Column { ...row...; ApplyNote { width: parent.width; state: ap.state("k"); message: ap.msg("k"); onRetry: ap.retry("k") } }
Item {
  id: n
  property string state: ""
  property string message: ""
  signal retry()
  readonly property bool shown: state === "failed"
  visible: shown
  height: shown ? Math.max(tx.implicitHeight, ry.implicitHeight) + 8 : 0
  PText {
    id: tx
    objectName: "failnote"
    y: 4; width: n.width - ry.width - 12
    wrapMode: Text.WordWrap; lineHeight: 1.3; px: 11.5; color: Th.urgent
    text: n.message !== "" ? n.message : Th.t("Not saved")
    elide: Text.ElideNone
  }
  PText {
    id: ry
    objectName: "retrylink"
    y: 4; x: n.width - width
    text: Th.t("Retry"); px: 11.5; color: Th.urgent; font.weight: Font.DemiBold; font.underline: true
    Hit { name: Th.t("Retry"); anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: n.retry() }
  }
}
