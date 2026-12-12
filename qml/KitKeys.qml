import QtQuick
import qs.Commons

// The "all keys" list of a wiring kit page: a dimmed scrim and a card with one row per shortcut. The page passes rows [[text, key]] and sets shown.
// It lists only keys the page really answers to. Click outside to close.
Item {
  id: k
  property bool shown: false
  property var rows: []
  signal closed()
  anchors.fill: parent
  visible: shown
  z: 60
  Rectangle { anchors.fill: parent; color: Qt.alpha(Th.bg2, 0.6) }
  MouseArea { /* a11y: closes the overlay by a click outside it; Esc closes it from the keyboard */ anchors.fill: parent; onClicked: k.closed() }
  Surf {
    x: 304; y: 228; width: 520; height: 66 + Math.ceil(k.rows.length / 2) * 48 + 24
    PText { x: 24; y: 22; text: Th.t("Keyboard shortcuts"); px: 17; font.weight: Font.DemiBold }
    Grid {
      x: 24; y: 66; columns: 2; spacing: 8
      Repeater {
        model: k.rows
        Rectangle {
          required property var modelData
          width: 234; height: 40; radius: 10; color: Th.fa(0.05)
          PText { x: 12; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.fg2; px: 13; font.weight: Font.Normal }
          Key { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; px: 11.5 }
        }
      }
    }
  }
}
