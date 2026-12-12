import QtQuick
import qs.Commons

// Odometer numeral: each changed digit rolls vertically (a digit that does not
// change does not move). Inter at weight 500 with the display optical size,
// drawn as direct text (no layer, no mask) so it stays crisp at 1.25 scale.
Item {
  id: od
  property int value: 800
  property real px: 188
  property color color: Th.fg
  property real spacing: -0.05
  property int weight: Font.Medium
  property int from: value
  property int last: value
  property real p: 1
  readonly property string ns: String(Math.max(0, value))
  readonly property string os: String(Math.max(0, from))
  readonly property int n: Math.max(ns.length, os.length)
  readonly property real cellW: Math.round(metrics.advanceWidth + spacing * px)
  implicitWidth: row.implicitWidth
  implicitHeight: Math.round(px * 1.1)

  TextMetrics {
    id: metrics
    font.family: Th.sans
    font.pixelSize: od.px
    font.weight: od.weight
    font.features: ({ "tnum": 1 })
    text: "0"
  }

  onValueChanged: {
    from = last
    last = value
    p = 0
    roll.restart()
  }
  NumberAnimation { id: roll; target: od; property: "p"; from: 0; to: 1; duration: Style.duration(260); easing.type: Easing.OutCubic }

  Row {
    id: row
    Repeater {
      model: od.n
      Item {
        id: cell
        required property int index
        readonly property string nd: od.ns[index - (od.n - od.ns.length)] || ""
        readonly property string odg: od.os[index - (od.n - od.os.length)] || ""
        readonly property bool same: nd === odg
        readonly property real wf: same || (nd !== "" && odg !== "") ? 1 : (nd !== "" ? od.p : 1 - od.p)
        width: od.cellW * (od.p >= 1 && nd === "" ? 0 : wf)
        height: od.implicitHeight
        clip: !same && od.p < 1
        Text {
          visible: cell.same || od.p >= 1
          text: cell.nd
          height: od.implicitHeight
          verticalAlignment: Text.AlignVCenter
          textFormat: Text.PlainText
          renderType: od.px >= 40 ? Text.CurveRendering : Text.QtRendering
          color: od.color
          font: metrics.font
        }
        Text {
          visible: !cell.same && od.p < 1
          text: cell.odg
          y: -od.p * 1.1 * od.px
          height: od.implicitHeight
          verticalAlignment: Text.AlignVCenter
          textFormat: Text.PlainText
          renderType: od.px >= 40 ? Text.CurveRendering : Text.QtRendering
          color: od.color
          opacity: Math.max(0, 1 - od.p * 1.3)
          font: metrics.font
        }
        Text {
          visible: !cell.same && od.p < 1
          text: cell.nd
          y: (1 - od.p) * 1.1 * od.px
          height: od.implicitHeight
          verticalAlignment: Text.AlignVCenter
          textFormat: Text.PlainText
          renderType: od.px >= 40 ? Text.CurveRendering : Text.QtRendering
          color: od.color
          opacity: Math.min(1, od.p * 1.5)
          font: metrics.font
        }
      }
    }
  }
}
