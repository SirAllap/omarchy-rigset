import QtQuick
import qs.Commons

// Performance: numeral, log DPI ruler with stage handles, stage strip, report
// rate. Coordinates are the mockup's, relative to the right column.
Item {
  id: pg
  required property var st
  property bool active: false
  readonly property color c: Th.pc
  readonly property var stages: st.stages
  readonly property int stage: st.stage
  readonly property real trackX: 44
  readonly property real trackW: 512
  function posx(d) { return trackX + Math.log(d / 100) / Math.LN2 / 8 * trackW }
  function dpiAt(x) { return Math.max(100, Math.min(25600, Math.round(100 * Math.pow(2, (x - trackX) / trackW * 8) / 50) * 50)) }
  readonly property var rateMs: [8, 4, 2, 1]

  // eyebrow
  Row {
    x: 2; y: FrameMetrics.eyebrowY
    spacing: 10
    PText { text: Th.names[st.cur >= 0 ? st.cur : 1].toUpperCase(); color: pg.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
    PText { text: Th.t("Onboard slot %1 / %2").arg((st.cur >= 0 ? st.cur : 1) + 1).arg(st.slotCount); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
    PText { text: Th.t("Stage %1 / 5").arg(pg.stage + 1); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
  }

  // numeral and unit
  Item {
    x: -10; y: 120
    width: 600; height: 190
    visible: pg.st.perm === "ok" && pg.st.connected
    Odo { id: odo; px: 188; value: pg.st.dpi > 0 ? pg.st.dpi : 800; color: Th.fg; y: -10 }
    PText {
      id: dpiLbl
      x: odo.width + 4
      y: odo.y + odo.px * 0.9135 - 22 * 0.969
      text: "DPI"
      color: pg.c
      px: 22
      font.weight: Font.DemiBold
      font.letterSpacing: 3.08
    }
    WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad; onWheel: function(e) { pg.st.nudge(e.angleDelta.y > 0 ? 50 : -50) } }
    // calm glow behind the numeral
    Glow { z: -1; x: -60; y: -30; width: odo.width + 160; height: 250; color: pg.c; strength: Th.light ? 0.16 : 0.3 }
  }

  PerfControls { st: pg.st; c: pg.c }
}
