pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: ytab
  required property var pg
  visible: ytab.pg.tab === ytab.pg.infoTab; width: 600; height: FrameMetrics.listRow(6) + 18 + 112 + 18 + 150 + 18 + 24
  // ===== Device =====
  Column {
    visible: ytab.pg.tab === ytab.pg.infoTab
    y: FrameMetrics.listRow(0); width: 600
    Repeater {
      model: [
        [Th.t("Model"), "Blue Yeti Nano"],
        [Th.t("USB"), (ytab.pg.st && ytab.pg.st.usb ? ytab.pg.st.usb.id + " · bcd " + ytab.pg.st.usb.bcd : (ytab.pg.e.vid || "046d") + ":" + (ytab.pg.e.pid || "0ab1"))],
        [Th.t("Format"), Th.t("24-bit · 48 kHz · USB-C")],
        [Th.t("Default input"), ytab.pg.curProf ? Th.t(ytab.pg.curProf.n) + " · " + ytab.pg.defName : (ytab.pg.defName || "–")],
        [Th.t("Raw source"), ytab.pg.natName || "–"],
        [Th.t("Capture gain"), ytab.pg.gain >= 0 ? ytab.pg.gain + " dB " + Th.t("of") + " 0-33 · ALSA Mic" : "–"]
      ]
      Item {
        id: row
        required property var modelData
        width: 600; height: 38
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
        PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: row.modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
        PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 450; text: row.modelData[1]; px: 13.5; wrapMode: Text.WrapAnywhere; maximumLineCount: 2; elide: Text.ElideNone }
      }
    }
  }
  // pickup pattern: two tiles with the polar shape of each mode; the lit one is what the mic uses now
  Item {
    visible: ytab.pg.tab === ytab.pg.infoTab
    y: FrameMetrics.listRow(6) + 18; width: 600; height: 112
    Repeater {
      model: [ { k: "cardioid", n: Th.t("Cardioid"), d: Th.t("Only you · the room is quieter · for calls") },
               { k: "omni", n: Th.t("Omni"), d: Th.t("All around · a table of people") } ]
      Rectangle {
        id: tile
        required property var modelData
        required property int index
        readonly property bool on: (ytab.pg.patternWant || ytab.pg.pattern) === modelData.k
        readonly property bool busy: ytab.pg.patternWant === modelData.k
        x: index * 306; width: 294; height: 112; radius: 16
        color: on ? Qt.alpha(ytab.pg.tone, 0.12) : (ma.containsMouse ? Th.fa(0.05) : Th.fa(0.03))
        border.width: 1
        border.color: on ? Qt.alpha(ytab.pg.tone, busy ? 0.35 + 0.45 * pulse.v : 0.7) : Th.fa(0.08)
        Behavior on color { ColorAnimation { duration: 180 } }
        QtObject { id: pulse; property real v: 0 }
        SequentialAnimation { running: tile.busy && tile.visible; loops: Animation.Infinite
          NumberAnimation { target: pulse; property: "v"; to: 1; duration: 420 } NumberAnimation { target: pulse; property: "v"; to: 0; duration: 420 } }
        // polar plot: guide rings, the pickup shape (front = up), the mic in the middle
        Item {
          x: 16; y: 16; width: 80; height: 80
          Repeater { model: [1, 0.66, 0.33]
            Rectangle { required property real modelData; anchors.centerIn: parent; width: 76 * modelData; height: width; radius: width / 2; color: "transparent"; border.width: 1; border.color: Th.fa(0.07) } }
          Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 1; height: parent.height; color: Th.fa(0.06) }
          Rectangle { anchors.verticalCenter: parent.verticalCenter; height: 1; width: parent.width; color: Th.fa(0.06) }
          Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
              strokeWidth: 2
              strokeColor: tile.on ? ytab.pg.tone : Th.mu
              fillColor: tile.on ? Qt.alpha(ytab.pg.tone, 0.22) : Th.fa(0.05)
              joinStyle: ShapePath.RoundJoin
              PathPolyline {
                path: {
                  const pts = [], R = 38, c = 40
                  for (let i = 0; i <= 96; i++) {
                    const t = i / 96 * Math.PI * 2
                    const r = tile.modelData.k === "omni" ? R * 0.92 : R * 0.5 * (1 + Math.cos(t))
                    pts.push(Qt.point(c + r * Math.sin(t), c - r * Math.cos(t) + (tile.modelData.k === "omni" ? 0 : R * 0.18)))
                  }
                  return pts
                }
              }
            }
          }
          Rectangle { anchors.centerIn: parent; width: 7; height: 7; radius: 3.5; color: tile.on ? "#ffffff" : Th.mu }
        }
        Column {
          x: 112; anchors.verticalCenter: parent.verticalCenter; width: 168; spacing: 5
          Row { spacing: 8
            PText { text: tile.modelData.n; px: 16; font.weight: Font.DemiBold; color: tile.on ? Th.fg : Th.fg2 }
            Rectangle { visible: tile.on; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 3.5; color: ytab.pg.tone } }
          PText { width: parent.width; text: tile.busy ? Th.t("Applying…") : tile.modelData.d; px: 12; color: Th.dim; wrapMode: Text.WordWrap; font.weight: Font.Normal }
        }
        Hit { name: tile.modelData.n; role: Accessible.RadioButton; checked: tile.on; id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ytab.pg.setPattern(tile.modelData.k) }
        ApplyMark { state: tile.modelData.k === ytab.pg.patMark ? ytab.pg.applier.state("pattern") : ""; message: ytab.pg.applier.msg("pattern"); radius: 14; onRetry: ytab.pg.applier.retry("pattern") }
      }
    }
    PText { visible: ytab.pg.pattern === ""; anchors.centerIn: parent; text: Th.t("Pattern not readable: is the Yeti plugged in?"); color: Th.dim; px: 12 }
  }
  Rectangle {
    visible: ytab.pg.tab === ytab.pg.infoTab
    y: FrameMetrics.listRow(6) + 18 + 112 + 18; width: 600; height: 150; radius: 14
    color: Th.fa(0.035); border.width: 1; border.color: Th.fa(0.08)
    PText { x: 20; y: 16; text: Th.t("PHYSICAL CONTROLS"); color: Th.dim; mono: true; px: 11; font.letterSpacing: 2.6; font.weight: Font.Normal }
    Column {
      x: 20; y: 44; width: 560; spacing: 8
      PText { width: parent.width; text: ytab.pg.knobMode === "gain" ? Th.t("Front knob: mic gain, 1 dB a step. Press it to mute the mic (LED red when muted).") : Th.t("Front knob: PC volume. Press it to mute the mic (LED red when muted)."); color: Th.fg2; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      PText { width: parent.width; text: Th.t("Rear PATTERN button: cardioid (only you, the room is quieter) or omni (all around). Its two lights show which one is on; the pattern above follows it and can set it."); color: Th.fg2; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    }
  }
  PText { visible: ytab.pg.tab === ytab.pg.infoTab; y: FrameMetrics.listRow(6) + 18 + 112 + 18 + 150 + 18; width: 600; text: Th.t("Mute here silences the signal; the red ring only follows the front knob press. No sidetone on the Nano."); color: Th.dim; px: 11.5; font.weight: Font.Normal }
}
