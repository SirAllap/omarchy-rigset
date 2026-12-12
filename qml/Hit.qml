import QtQuick

// The one click area for a control. Mouse as before, plus what a keyboard and a screen reader need:
// Tab focus, Enter / Space press it, a focus ring, and Accessible role + name (+ checked state).
// `name` is the spoken label (already translated); a Hit with no name is skipped by Tab.
// Sliders: set `role: Accessible.Slider` and handle `onStepped(d)` (d = -1 or 1; arrows and screen-reader increase/decrease).
MouseArea {
  id: h
  property string name: ""
  property string description: ""
  property int role: Accessible.Button
  property bool checkable: role === Accessible.CheckBox || role === Accessible.RadioButton
  property bool checked: false
  readonly property bool slider: role === Accessible.Slider
  property real ringRadius: parent && parent.radius !== undefined ? Number(parent.radius) : 8
  signal stepped(int d)
  activeFocusOnTab: enabled && visible && name !== ""
  Accessible.role: h.role
  Accessible.name: h.name
  Accessible.description: h.description
  Accessible.focusable: h.activeFocusOnTab
  Accessible.checkable: h.checkable
  Accessible.checked: h.checked
  Accessible.ignored: h.name === ""
  Accessible.onPressAction: if (!h.slider) h.clicked(null)
  Accessible.onIncreaseAction: h.stepped(1)
  Accessible.onDecreaseAction: h.stepped(-1)
  Keys.onPressed: function(e) {
    if (h.slider) {
      if (e.key === Qt.Key_Left || e.key === Qt.Key_Down) { h.stepped(-1); e.accepted = true }
      else if (e.key === Qt.Key_Right || e.key === Qt.Key_Up) { h.stepped(1); e.accepted = true }
    } else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter || e.key === Qt.Key_Space) { h.clicked(null); e.accepted = true }
    if (e.key === Qt.Key_Escape) { Th.releaseFocus(h); e.accepted = true }
  }
  // the focus ring: 2 px, the accent, only while the keyboard is here
  Rectangle {
    visible: h.activeFocus
    anchors.fill: parent; anchors.margins: -2
    radius: h.ringRadius + 2; color: "transparent"; border.width: 2; border.color: Th.c
  }
}
