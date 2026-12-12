import QtQuick
import "../../../qml"
import "../../../js/q3keys.js" as QK
import "../../../js/mxkeys.js" as MK

// Legend debug for a keyboard drawing: the art at 2x with KeyOverlay on it, every key showing its id (or the text legend(id) gives).
// Used by tests/render_art_wiring.py. Nothing is read from or written to a device.
Item {
  id: m
  property string art: "bcorne"
  property string mode: "id"           // id: the key id | q3: the layer of `keymap` as Q3Page shows it | mx: the Spanish ISO legends of mxkeys.js
  property var keymap: null
  property int lyr: 0
  function text(id) {
    if (mode === "q3") { if (!keymap) return ""; const p = id.split(","); const l = QK.legend(keymap[lyr][parseInt(p[0])][parseInt(p[1])]); return l.k === "key" ? l.t : "" }
    if (mode === "mx") { const k = MK.byId(id); return k ? k.t : "" }
    return id
  }
  property real zoom: 2
  property var fakeSel: ""
  width: 1128; height: 748
  readonly property size sz: Qt.size(img.implicitWidth, img.implicitHeight)
  Flickable {
    anchors.fill: parent; contentWidth: img.implicitWidth * m.zoom; contentHeight: img.implicitHeight * m.zoom
    Item {
      width: img.implicitWidth * m.zoom; height: img.implicitHeight * m.zoom
      DevicePhoto { id: img; width: implicitWidth * m.zoom; height: implicitHeight * m.zoom; source: Qt.resolvedUrl("../../assets/art/" + m.art + "-art.png"); tint: Th.pc }
      KeyOverlay { art: m.art; box: Qt.rect(0, 0, img.width, img.height); legend: function(id) { return m.text(id) }; selId: m.fakeSel }
    }
  }
}
