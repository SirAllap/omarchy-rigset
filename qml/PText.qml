import QtQuick

// Plain-text label (never markup) in the panel's type. `px` may be fractional.
Text {
  property bool mono: false
  property real px: 13
  textFormat: Text.PlainText
  renderType: px >= 40 ? Text.CurveRendering : Text.NativeRendering
  font.hintingPreference: Font.PreferNoHinting
  font.preferTypoLineMetrics: true
  color: Th.fg
  font.family: mono ? Th.mono : Th.sans
  font.pointSize: px * 0.75
  font.weight: Font.Medium
  elide: Text.ElideRight
}
