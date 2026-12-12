import QtQuick
import qs.Commons

// The controls of the Performance page: log DPI ruler with stage handles, stage strip, report rate. Coordinates are the mockup's,
// relative to the right column. Used by PerfPage (the gaming mouse page) and by the mouse-gaming wiring kit, so both look the same.
// st is a Store, or any object with the same members: stages, stage, cur, slotCount, dpi, rate (ms), dragging, nudge(d), previewDpi(v),
// dragTo(v), commitDpi(), setStage(i), setRate(ms).
Item {
  id: pg
  required property var st
  property color c: Th.pc
  width: 600; height: 748
  readonly property var stages: st.stages
  readonly property int stage: st.stage
  readonly property real trackX: 44
  readonly property real trackW: 512
  function posx(d) { return trackX + Math.log(d / 100) / Math.LN2 / 8 * trackW }
  function dpiAt(x) { return Math.max(100, Math.min(25600, Math.round(100 * Math.pow(2, (x - trackX) / trackW * 8) / 50) * 50)) }
  readonly property var rateMs: [8, 4, 2, 1]

  // ruler
  Item {
    id: ruler
    y: 352; width: 600; height: 110
    Repeater {
      model: [ { x: 0, ic: "minus", d: -50 }, { x: 572, ic: "plus", d: 50 } ]
      Rectangle {
        required property var modelData
        x: modelData.x; y: 25; width: 28; height: 28; radius: 14
        color: ma.containsMouse ? Th.fa(0.06) : "transparent"
        border.width: 1; border.color: Th.fa(0.12)
        Icon { anchors.centerIn: parent; name: modelData.ic; size: 14; color: Th.mu }
        Hit { name: modelData.d < 0 ? Th.t("Lower DPI") : Th.t("Raise DPI"); id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.st.nudge(modelData.d) }
      }
    }
    Rectangle { x: pg.trackX; y: 37; width: pg.trackW; height: 4; radius: 2; color: Th.fa(0.1) }
    Rectangle {
      x: pg.trackX; y: 37; width: Math.max(0, pg.posx(pg.stages[pg.stage]) - pg.trackX); height: 4; radius: 2
      gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: Qt.alpha(pg.c, 0.15) }
        GradientStop { position: 1; color: pg.c }
      }
    }
    // soft glow along the filled track end (no hard edge: fades both ways)
    Glow { x: pg.posx(pg.stages[pg.stage]) - 70; y: 39 - 16; width: 140; height: 32; color: pg.c; strength: Th.light ? 0.3 : 0.55 }
    Repeater {
      model: 33
      Rectangle {
        required property int index
        readonly property bool big: index % 4 === 0
        x: pg.posx(100 * Math.pow(2, index / 4)) - 0.5
        y: 50; width: 1; height: big ? 9 : 5
        color: Th.fa(big ? 0.34 : 0.16)
      }
    }
    Repeater {
      model: ["100", "200", "400", "800", "1.6k", "3.2k", "6.4k", "12.8k", "25.6k"]
      PText {
        required property int index
        required property string modelData
        x: pg.posx(100 * Math.pow(2, index)) - 30; y: 64; width: 60
        horizontalAlignment: Text.AlignHCenter
        text: modelData; mono: true; color: Th.mu; px: 12; font.weight: Font.Normal
      }
    }
    Repeater {
      model: 5
      Item {
        id: node
        required property int index
        readonly property bool on: index === pg.stage
        readonly property real nx: pg.posx(pg.stages[index])
        // stages sharing a value show one merged label, drawn by the first of them
        readonly property bool first: { for (let i = 0; i < index; i++) if (pg.stages[i] === pg.stages[index]) return false; return true }
        readonly property string lbl: {
          let r = []
          for (let i = 0; i < 5; i++) if (pg.stages[i] === pg.stages[index]) r.push(i + 1)
          // a run of neighbouring stages reads as a range ("1-5"), anything else stays a list
          return r.length > 2 && r[r.length - 1] - r[0] === r.length - 1 ? r[0] + "-" + r[r.length - 1] : r.join("\u00b7")
        }
        // labels of different values that sit close on the ruler alternate between two heights
        readonly property int lvl: {
          let n = 0
          for (let i = 0; i < index; i++) {
            let firstOfI = true
            for (let j = 0; j < i; j++) if (pg.stages[j] === pg.stages[i]) { firstOfI = false; break }
            if (firstOfI && pg.stages[i] !== pg.stages[index] && Math.abs(pg.posx(pg.stages[i]) - nx) < 30) n++
          }
          return n % 2
        }
        readonly property bool grpOn: { for (let i = 0; i < 5; i++) if (pg.stages[i] === pg.stages[index] && i === pg.stage) return true; return false }
        PText {
          visible: node.first
          x: node.nx - implicitWidth / 2; y: 8 - 12 * node.lvl; width: implicitWidth
          text: node.lbl; mono: true; px: 11.5
          color: node.grpOn ? pg.c : Th.dim; font.weight: node.grpOn ? Font.Bold : Font.Medium
        }
        Rectangle {
          visible: !node.on
          x: node.nx - 5; y: 34; width: 10; height: 10; radius: 5
          color: Th.bg1; border.width: 1.5; border.color: Th.mu
        }
      }
    }
    // selected handle
    Rectangle {
      id: handle
      x: pg.posx(pg.stages[pg.stage]) - 10; y: 29; width: 20; height: 20; radius: 10
      color: "#ffffff"
      Behavior on x { enabled: !pg.st.dragging; NumberAnimation { duration: Style.duration(120); easing.type: Easing.OutCubic } }
      Rectangle { anchors.centerIn: parent; width: 26; height: 26; radius: 13; color: "transparent"; border.width: 1; border.color: Qt.alpha(pg.c, 0.4) }
    }
    Glow { x: handle.x - 12; y: handle.y - 12; width: 44; height: 44; color: pg.c; strength: 0.4 * Th.boost }
    Hit { name: Th.t("DPI"); description: String(pg.stages[pg.stage]); role: Accessible.Slider
onStepped: function(d) { pg.st.nudge(d * 50) }

      id: drag
      x: 36; y: 0; width: 528; height: 90
      cursorShape: Qt.PointingHandCursor
      property bool grab: false
      function nearest(mx) {
        let best = -1, dist = 14
        for (let i = 0; i < 5; i++) { const dd = Math.abs(pg.posx(pg.stages[i]) - (mx + 36)); if (dd < dist) { dist = dd; best = i } }
        return best
      }
      onPressed: function(m) {
        const n = nearest(m.x)
        if (n >= 0 && n !== pg.st.stage) { pg.st.stage = n; pg.st.previewDpi(pg.stages[n]) }
        grab = true
        pg.st.dragTo(pg.dpiAt(m.x + 36))
      }
      onPositionChanged: function(m) { if (grab) pg.st.dragTo(pg.dpiAt(m.x + 36)) }
      onReleased: { grab = false; pg.st.commitDpi() }
      onCanceled: { grab = false; pg.st.commitDpi() }
      onWheel: function(w) { pg.st.nudge(w.angleDelta.y > 0 ? 50 : -50) }
    }
  }

  // stage strip
  Rectangle {
    y: 480; width: 600; height: 54; radius: 14
    color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
    Row {
      x: 4; y: 4; spacing: 2
      Repeater {
        model: 5
        Rectangle {
          id: cell
          required property int index
          readonly property bool on: index === pg.stage
          width: (592 - 8) / 5; height: 44; radius: 10
          color: on ? Qt.alpha(pg.c, 0.17) : (cm.containsMouse ? Th.fa(0.04) : "transparent")
          Behavior on color { ColorAnimation { duration: Style.duration(120) } }
          Row {
            anchors.centerIn: parent; spacing: 9
            PText { text: String(cell.index + 1); mono: true; px: 11; opacity: 0.65; color: cell.on ? pg.c : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
            PText { text: String(pg.stages[cell.index]); px: 16; font.weight: cell.on ? Font.DemiBold : Font.Medium; font.features: ({ "tnum": 1 }); color: cell.on ? pg.c : Th.fg2; anchors.verticalCenter: parent.verticalCenter }
            Icon { visible: cell.on; name: "star"; size: 12; color: pg.c; anchors.verticalCenter: parent.verticalCenter }
          }
          Hit { name: String(pg.stages[cell.index]) + " DPI"; role: Accessible.RadioButton; checked: cell.on; id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.st.setStage(cell.index) }
        }
      }
    }
  }

  // report rate
  Item {
    y: 578; width: 600; height: 34
    PText { y: 8; width: 86; text: Th.t("Report rate"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
    Seg { accName: Th.t("Report rate");
      x: 100
      model: ["125", "250", "500", "1000 Hz"]
      index: Math.max(0, pg.rateMs.indexOf(pg.st.rate))
      tone: Th.fg
      onPicked: function(i) { pg.st.setRate(pg.rateMs[i]) }
    }
    Row {
      anchors.right: parent.right; y: 9; spacing: 8
      Rectangle { y: 3; width: 7; height: 7; radius: 3.5; color: pg.c
        Rectangle { anchors.centerIn: parent; width: 13; height: 13; radius: 6.5; color: "transparent"; border.width: 3; border.color: Qt.alpha(pg.c, 0.2) } }
      PText { text: Th.t("%1 ms between reports").arg(pg.st.rate); color: Th.dim; px: 12; font.weight: Font.Normal }
    }
  }
}
