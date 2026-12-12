import QtQuick
import qs.Commons

// The number beside a slider. Click it and type an exact value; Enter applies, Escape or leaving the field cancels.
// Whole numbers only. The write and its applying / saved / failed mark belong to the page (entered()).
Item {
  id: ve
  property int value: -1             // -1 = not read yet (shows a dash)
  property int from: 0
  property int to: 100
  property string unit: ""
  property bool editable: true
  property color tone: Th.c
  property alias editing: ed.visible
  signal entered(int v)
  implicitWidth: 50; implicitHeight: 22
  function begin() { if (!editable) return; ed.visible = true; inp.text = value < 0 ? "" : String(value); inp.forceActiveFocus(); inp.selectAll() }
  function accept() {
    const n = parseInt(inp.text)
    ed.visible = false
    if (!isNaN(n)) { const v = Math.max(from, Math.min(to, n)); entered(v) }
  }
  PText { visible: !ed.visible; anchors.right: parent.right; y: 1; text: ve.value < 0 ? "–" : ve.value + ve.unit
    color: vm.containsMouse ? ve.tone : Th.dim; px: 12; font.weight: Font.Normal; font.underline: vm.containsMouse && ve.editable }
  Hit { name: Th.t("Edit value"); id: vm; anchors.fill: parent; enabled: ve.editable && !ed.visible; hoverEnabled: true; cursorShape: Qt.IBeamCursor; onClicked: ve.begin() }
  Rectangle {
    id: ed
    visible: false
    anchors.right: parent.right; width: 46; height: 22; radius: 6
    color: Th.fa(0.06); border.width: 1; border.color: Qt.alpha(ve.tone, 0.8)
    TextInput {
      id: inp
      anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 6
      verticalAlignment: TextInput.AlignVCenter; horizontalAlignment: TextInput.AlignRight
      color: Th.fg; font.pixelSize: 12; maximumLength: 3; selectByMouse: true
      validator: IntValidator { bottom: ve.from; top: ve.to }
      Keys.onReturnPressed: ve.accept()
      Keys.onEnterPressed: ve.accept()
      Keys.onEscapePressed: ed.visible = false
      onActiveFocusChanged: if (!activeFocus && ed.visible) ed.visible = false
    }
  }
}
