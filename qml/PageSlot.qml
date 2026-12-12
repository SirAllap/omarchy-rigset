import QtQuick

// A device page that is built when first needed and kept after that. `want` = the page is on screen (it also
// shows the slot). `warm` = the device is present and the idle warm-up reached this slot: the page is built before
// the user clicks its tab, one at a time, so a switch only has to show it. Nothing for an absent device is ever built.
Loader {
  id: slot
  property bool want: false
  property bool warm: false
  property Component page: null
  property bool built: false
  readonly property bool need: want || warm
  onNeedChanged: if (need) built = true
  Component.onCompleted: if (need) built = true
  visible: want
  active: built
  sourceComponent: page
}
