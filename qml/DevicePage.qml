import QtQuick

// Device: what the mouse reports over HID++, mode, privacy chips, settings path.
Item {
  id: pg
  required property var st
  property bool active: false
  readonly property color c: Th.pc
  readonly property var spec: st.spec
  readonly property string settingsPath: "~/.local/state/io.github.sirallap.rigset/settings.json"
  readonly property var rows: [
    [Th.t("Model"), spec.model || st.deviceName || "\u2013"],
    [Th.t("Sensor"), (spec.sensor || "\u2013") + " \u00b7 " + Th.t("%1 to %2 DPI, step 50").arg(st.dpiMin).arg(st.dpiMax)],
    [Th.t("Buttons"), Th.t("5: left, right, middle, back, forward")],
    [Th.t("Weight"), spec.weight ? spec.weight + " g" : "\u2013"],
    [Th.t("Connection"), (spec.link || "") + (st.spec.link ? " " : "") + (st.charging ? Th.t("receiver, cable") : Th.t("receiver"))],
    [Th.t("Battery"), st.battery >= 0 ? st.battery + "% \u00b7 " + (st.charging ? Th.t("charging over the cable") : Th.t("on battery")) : "\u2013"],
    [Th.t("Onboard memory"), Th.t("%1 slots \u00b7 %2 used").arg(st.slotCount).arg(st.profiles.length)]
  ]

  Row {
    x: 2; y: FrameMetrics.eyebrowY; spacing: 12
    PText { text: Th.t("DEVICE"); color: pg.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
    PText { text: Th.t("Read from the mouse over HID++"); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
  }
  Column {
    y: 118; width: 600
    Repeater {
      model: pg.rows
      Item {
        required property int index
        required property var modelData
        width: 600; height: 38
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
        PText { width: 150; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
        PText { x: 150; anchors.verticalCenter: parent.verticalCenter; width: 380; text: modelData[1]; px: 13.5 }
      }
    }
  }
  Item {
    y: 446; width: 600; height: 40
    PText { y: 10; width: 150; text: Th.t("Mode"); color: Th.mu; px: 13; font.weight: Font.Normal }
    Seg { accName: Th.t("Mode"); x: 164; model: [Th.t("Host"), Th.t("Onboard")]; index: pg.st.onboard ? 1 : 0; onPicked: function(i) { pg.st.setMode(i === 1) } }
    PText { x: 164 + 190; y: 2; width: 600 - 164 - 190; text: Th.t("Host: this PC drives DPI. Onboard: the mouse runs a stored profile on any PC."); color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
  }
  Row {
    y: 512; spacing: 8
    PText { text: [Th.t("Offline"), Th.t("No account"), Th.t("No telemetry"), Th.t("Follows the Omarchy theme")].join("  \u00b7  "); color: Th.mu; px: 12.5; font.weight: Font.Normal }
  }
  Rectangle {
    y: 566; width: 600; height: 92; radius: 14
    color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
    PText { x: 14; y: 14; text: Th.t("Settings: one JSON file, yours to version"); color: Th.dim; px: 12; font.weight: Font.Normal }
    Btn { anchors.right: parent.right; anchors.rightMargin: 14; y: 8; h: 26; icon: "copy"; text: Th.t("Copy path"); applyState: pg.st.ap.state("copy:path"); applyMsg: pg.st.ap.msg("copy:path"); onRetry: pg.st.ap.retry("copy:path")
      onClicked: pg.st.copyText(pg.settingsPath.replace("~", pg.st.home), "copy:path") }
    PText { x: 14; y: 44; text: pg.settingsPath; mono: true; px: 12; color: Th.fg2; font.weight: Font.Normal }
    PText { x: 14; y: 64; text: '"profiles": [ { "name": "Gaming", "dpi": 800, "rate": 1 } ]'; mono: true; px: 12; color: Th.dim; font.weight: Font.Normal }
  }
}
