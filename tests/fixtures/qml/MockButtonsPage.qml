import QtQuick
import "../../../qml"

// ButtonsPage on a fake store: counts writes, never touches a device.
Item {
  id: mk
  width: 600; height: 748
  property bool active: false
  property alias writes: fake.writes
  property alias page: pg
  QtObject {
    id: fake
    property int writes: 0
    property int cur: 1
    property var slots: [null, { buttons: [
      { kind: "mouse", name: "left" }, { kind: "mouse", name: "right" }, { kind: "mouse", name: "middle" },
      { kind: "key", mod: 0, key: 0x2b }, { kind: "media", code: 0xcd }] }, null, null]
    function writeButton(s, i, b) { writes++ }
    function copyButtonsFrom(a, b) { writes++ }
    function restoreOriginal() { writes++ }
  }
  ButtonsPage { id: pg; width: 600; height: 748; st: fake; active: mk.active }
}
