import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/keycaps.js" as KC

// The keys of a keyboard drawing (assets/art/<art>.keys.json: one record per cap, in art pixels: id, centre cx cy,
// outer size w h, face size fw fh, angle a). Over the art it paints, per key: the legend (live text, Inter, centred on
// the cap face; `legend(id)` answers the text, "\n" = two lines), a 1 px outline of the cap on hover, the cap face
// filled on select, and a hit-box. `box` is where the art is really painted, in the parent's coordinates, so the keys
// follow it at any size. `describe(id)` answers { chip: text, changed: bool, active: bool }. Nothing here writes to a device.
// Highlight colour: the backlight colour's hue turned 180 degrees in HSL, saturation at least 0.6, lightness 0.6-0.75;
// no backlight colour (off, unknown, or nearly grey) = Th.pc is the base.
Item {
  id: ov
  property string art: ""
  property rect box: Qt.rect(0, 0, 0, 0)
  property var ids: []                // empty = every key of the drawing
  property var legend: function(id) { return "" }
  property var describe: function(id) { return ({}) }
  property string selId: ""
  property string hovId: ""
  property color backlight: "transparent"
  property bool focusable: false      // Tab walks the active keys, Enter or Space picks
  property bool showLegends: true
  property bool interactive: true
  property var dim: []                // ids drawn dim (not remappable)
  property var marked: []             // ids that differ from the base layer: a small dot in the cap corner (never a fill)
  property color dotColor: hi         // the little corner dots (changed / marked keys); pages pass their mode colour
  property color selColor: hi         // fill of the SELECTED key (pages pass their layer/mode colour)
  property var faint: []              // ids whose legend is drawn very faint (transparent keys)
  signal picked(string id)
  signal hovered(string id)           // "" when the pointer leaves

  x: box.x; y: box.y; width: box.width; height: box.height

  property var geo: ({ w: 1, h: 1, keys: [] })
  FileView {
    path: ov.art === "" ? "" : String(Qt.resolvedUrl("../assets/art/" + ov.art + ".keys.json")).replace(/^file:\/\//, "")
    blockLoading: true; printErrors: false
    onLoaded: { try { ov.geo = JSON.parse(text()) } catch (e) { ov.geo = ({ w: 1, h: 1, keys: [] }) } }
  }
  readonly property real s: width / Math.max(1, geo.w)
  readonly property real unit: KC.unit(geo.keys)
  readonly property var keys: ids.length ? geo.keys.filter(k => ids.indexOf(k.id) >= 0) : geo.keys
  function keyOf(id) { for (const k of geo.keys) if (k.id === id) return k; return null }

  readonly property color base: backlight.a > 0 && backlight.hslSaturation >= 0.15 ? backlight : Th.pc
  readonly property color hi: Qt.hsla((base.hslHue + 0.5) % 1, Math.max(0.6, base.hslSaturation), Math.max(0.6, Math.min(0.75, base.hslLightness)), 1)

  // legends, then states, then hit-boxes
  Repeater {
    model: ov.keys
    Item {
      id: k
      required property var modelData
      readonly property bool sel: ov.selId === modelData.id
      readonly property bool hov: ov.hovId === modelData.id
      readonly property var info: ov.describe(modelData.id)
      readonly property bool act: info.active !== false && ov.dim.indexOf(modelData.id) < 0
      readonly property real fw: modelData.fw * ov.s
      readonly property real fh: modelData.fh * ov.s
      width: modelData.w * ov.s; height: modelData.h * ov.s
      x: modelData.cx * ov.s - width / 2; y: modelData.cy * ov.s - height / 2
      rotation: modelData.a
      activeFocusOnTab: ov.focusable && act
      Accessible.role: Accessible.Button
      Accessible.name: String(ov.legend(modelData.id)).replace(/\n/g, " ") || modelData.id
      Accessible.description: String(info.chip || "")
      Accessible.checkable: true
      Accessible.checked: sel
      Accessible.focusable: ov.focusable && act
      Accessible.onPressAction: if (act) ov.picked(modelData.id)
      Keys.onPressed: function(ev) {
        if (ev.key === Qt.Key_Return || ev.key === Qt.Key_Enter || ev.key === Qt.Key_Space) { ov.picked(modelData.id); ev.accepted = true }
        else if (ev.key === Qt.Key_Escape) { Th.releaseFocus(k); ev.accepted = true }
      }

      // selected: the cap face filled
      Rectangle {
        anchors.centerIn: parent; width: k.fw; height: k.fh; radius: Math.min(width, height) * (modelData.round ? 0.5 : 0.14)
        color: k.sel ? ov.selColor : (k.hov && k.act ? Qt.alpha(ov.hi, 0.26) : "transparent")
        Behavior on color { ColorAnimation { duration: Style.duration(120) } }
      }
      // hover: 1 px outline of the cap
      Rectangle {
        anchors.fill: parent; radius: Math.min(width, height) * (modelData.round ? 0.5 : 0.16)
        color: "transparent"; border.width: (k.hov && k.act) || k.sel || k.activeFocus ? 1 : 0; border.color: ov.hi
      }
      // legend: one size for every cap, the full name when it fits (else the short form, shrunk only if still too wide);
      // on the ISO Enter it sits in the wide top row, not in the middle of the L's bounding box
      Text {
        id: lg
        readonly property string raw: ov.legend(modelData.id)
        readonly property string long: KC.full(raw)
        visible: ov.showLegends && text !== ""
        anchors.centerIn: parent
        anchors.verticalCenterOffset: KC.isoEnter(modelData, ov.unit) ? (ov.unit * ov.s - k.fh) / 2 : 0
        text: long !== raw && wide.advanceWidth <= k.fw - 4 ? long : raw
        textFormat: Text.PlainText
        horizontalAlignment: Text.AlignHCenter; lineHeight: 0.95
        font.family: "Inter"; font.weight: Font.Medium
        font.pixelSize: Math.max(6, Math.min(k.fh, k.fw, ov.unit * ov.s) * (raw.indexOf("\n") >= 0 ? 0.3 : 0.36))
        color: k.sel ? Th.bg1 : Th.fg
        opacity: ov.faint.indexOf(modelData.id) >= 0 ? 0.28 : (k.act ? 1 : 0.5)
        scale: Math.min(1, (k.fw - 4) / Math.max(1, implicitWidth))
        TextMetrics { id: wide; font: lg.font; text: lg.long }
      }
      // differs from the base layer (Layers tab only: the page fills `marked`)
      Rectangle { visible: ov.marked.indexOf(modelData.id) >= 0; x: 3; y: 3; width: 6; height: 6; radius: 3; color: ov.dotColor; border.width: 1; border.color: Th.bg1 }
      // changed from the factory map
      Rectangle { visible: k.info.changed === true; x: k.width - 10; y: 3; width: 6; height: 6; radius: 3; color: ov.dotColor; border.width: 1; border.color: Th.bg1 }
      MouseArea { /* a11y: the key item k above carries the role, name, Tab focus and Enter / Space */
        anchors.fill: parent; hoverEnabled: ov.interactive; enabled: ov.interactive
        cursorShape: k.act ? Qt.PointingHandCursor : Qt.ArrowCursor
        onEntered: ov.hovered(modelData.id)
        onExited: if (ov.hovId === modelData.id) ov.hovered("")
        onClicked: if (k.act) { ov.picked(modelData.id); k.forceActiveFocus() }
      }
    }
  }

  // hover label: what the pointed key does, ABOVE the drawing (never over keys).
  // The selected key shows no floating label: the page's card names it.
  Rectangle {
    id: chip
    readonly property var kb: ov.keyOf(ov.hovId)
    readonly property string txt: ov.hovId !== "" ? String(ov.describe(ov.hovId).chip || "") : ""
    visible: txt !== "" && kb !== null
    z: 10
    width: Math.min(ov.width - 8, chipText.implicitWidth + 20); height: 26; radius: 9
    x: kb ? Math.max(4, Math.min(ov.width - width - 4, kb.cx * ov.s - width / 2)) : 0
    y: -height - 8
    color: Qt.alpha(Th.bg1, 0.94); border.width: 1; border.color: ov.hi
    PText { id: chipText; anchors.centerIn: parent; width: Math.min(implicitWidth, chip.width - 16); text: chip.txt; px: 12; color: Th.fg }
  }
}
