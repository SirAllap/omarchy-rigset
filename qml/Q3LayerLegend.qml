import QtQuick
import qs.Commons
import "../js/q3keys.js" as QK

// Keychron Q3 legend over the keyboard picture: on a Fn layer (`lyr` 1 or 3) a dark
// scrim covers the photo and every key shows what it does on that layer, read from
// `keymap` (the q3-ctl read, never written). A key that differs from the base layer
// (`lyr` - 1) glows in `tone`, the rest dim; KC_TRNS shows a dim "▽" and KC_NO "—".
// Changing layer crossfades the scrim and each legend. Hover (own mouse, or `hovId`
// from the Keys tab hit-boxes) shows a tooltip with the full keycode. `rects` are
// the photo hit-boxes normalised 0..1 (q3rects.js); `box` is where the photo is
// painted. Base layers (0, 2) show the plain photo.
Item {
  id: lg
  property rect box: Qt.rect(0, 0, 0, 0)
  property var rects: ({})
  property var keymap: null
  property int lyr: 0
  property color tone: Th.c
  property bool interactive: true      // own hover; the Keys tab feeds hovId instead
  property string hovId: ""
  property bool ready: true            // false while the photo is moving
  readonly property bool fn: lyr === 1 || lyr === 3
  readonly property int base: lyr - 1
  readonly property var ids: keymap ? QK.KEYS.map(k => k.r + "," + k.c) : []
  readonly property var diff: fn && keymap ? QK.diffIds(keymap, lyr, base) : []
  property string ownHov: ""
  readonly property string tipId: hovId !== "" ? hovId : ownHov

  x: box.x; y: box.y; width: box.width; height: box.height
  opacity: fn && ready && keymap ? 1 : 0
  visible: opacity > 0.001
  Behavior on opacity { NumberAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }

  function bounds(id) {
    const rs = lg.rects[id] || []
    if (!rs.length) return Qt.rect(0, 0, 0, 0)
    let x0 = 1, y0 = 1, x1 = 0, y1 = 0
    for (const r of rs) { x0 = Math.min(x0, r[0]); y0 = Math.min(y0, r[1]); x1 = Math.max(x1, r[0] + r[2]); y1 = Math.max(y1, r[1] + r[3]) }
    return Qt.rect(x0 * lg.width, y0 * lg.height, (x1 - x0) * lg.width, (y1 - y0) * lg.height)
  }

  Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 14; color: Qt.alpha(Th.bg1, 0.86); border.width: 1; border.color: Qt.alpha(lg.tone, 0.3) }

  Repeater {
    model: lg.ids
    Item {
      id: key
      required property string modelData
      readonly property var rs: lg.rects[modelData] || []
      readonly property var b: lg.bounds(modelData)
      readonly property int rc: parseInt(modelData.split(",")[0])
      readonly property int cc: parseInt(modelData.split(",")[1])
      readonly property var lab: lg.keymap && lg.fn ? QK.legend(lg.keymap[lg.lyr][rc][cc]) : ({ t: "", k: "none", full: "" })
      readonly property bool changed: lg.diff.indexOf(modelData) >= 0
      readonly property bool hot: lg.tipId === modelData
      property string shown: ""
      property string shownKind: "none"
      property real fade: 1
      onLabChanged: swap.restart()
      Component.onCompleted: { shown = lab.t; shownKind = lab.k }
      SequentialAnimation {
        id: swap
        NumberAnimation { target: key; property: "fade"; to: 0; duration: Style.duration(90) }
        ScriptAction { script: { key.shown = key.lab.t; key.shownKind = key.lab.k } }
        NumberAnimation { target: key; property: "fade"; to: 1; duration: Style.duration(130) }
      }
      Repeater {
        model: key.rs.length
        Item {
          id: piece
          required property int index
          readonly property var r: key.rs[index]
          x: r[0] * lg.width + 2; y: r[1] * lg.height + 2; width: r[2] * lg.width - 4; height: r[3] * lg.height - 4
          // opaque base: the photo's own (layer 1) legends never show through the scrim
          Rectangle { anchors.fill: parent; radius: 7; color: Th.bg1 }
          Rectangle {
            anchors.fill: parent; radius: 7
            color: key.changed ? Qt.alpha(lg.tone, key.hot ? 0.42 : 0.26) : Qt.alpha(Th.fg, key.hot ? 0.1 : 0.04)
            border.width: key.changed || key.hot ? 1 : 0
            border.color: key.changed ? lg.tone : Qt.alpha(Th.fg, 0.4)
            Behavior on color { ColorAnimation { duration: Style.duration(180) } }
          }
          // soft glow under a changed key
          Rectangle {
            anchors.fill: parent; anchors.margins: -3; radius: 10; z: -1
            color: Qt.alpha(lg.tone, key.changed ? 0.16 : 0)
            Behavior on color { ColorAnimation { duration: Style.duration(180) } }
          }
          PText {
            id: txt
            // every piece: the two halves of the ISO enter read as keys of their own
            anchors.centerIn: parent
            // never elided: a long name shrinks to fit the key
            elide: Text.ElideNone
            width: implicitWidth
            scale: Math.min(1, (piece.width - 4) / Math.max(1, implicitWidth))
            text: key.shown
            px: Math.max(8, Math.min(13, piece.height * 0.34))
            font.weight: key.changed ? Font.DemiBold : Font.Normal
            color: key.changed ? Th.fg : (key.shownKind === "key" ? Th.mu : Th.dim)
            opacity: key.fade * (key.shownKind === "key" || key.changed ? 1 : 0.55)
          }
          MouseArea { /* a11y: hover only: the legend is a drawing, the keys are picked in the keyboard overlay */
            anchors.fill: parent; hoverEnabled: lg.interactive; enabled: lg.interactive && lg.visible
            onEntered: lg.ownHov = key.modelData
            onExited: if (lg.ownHov === key.modelData) lg.ownHov = ""
          }
        }
      }
    }
  }

  // tooltip: the full keycode of the key under the pointer
  Rectangle {
    id: tip
    readonly property rect kb: lg.bounds(lg.tipId)
    readonly property var info: lg.tipId !== "" && lg.keymap ? QK.legend(lg.keymap[lg.lyr][parseInt(lg.tipId.split(",")[0])][parseInt(lg.tipId.split(",")[1])]) : null
    visible: info !== null && kb.width > 0 && lg.fn
    z: 10
    width: Math.min(lg.width - 8, tipText.implicitWidth + 20); height: 22; radius: 9
    x: Math.max(4, Math.min(lg.width - width - 4, kb.x + kb.width / 2 - width / 2))
    y: Math.max(-3, kb.y - height - 6)   // above the key; the top row stays inside the scrim frame
    color: Qt.alpha(Th.bg1, 0.96); border.width: 1; border.color: lg.tone
    PText { id: tipText; anchors.centerIn: parent; text: tip.info ? tip.info.full : ""; px: 12; color: Th.fg }
  }
}
