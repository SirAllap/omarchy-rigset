import QtQuick
import qs.Commons
import "../js/keys.js" as K

// The action picker shared by every remap page: Mouse functions / Keyboard key / Media, search,
// key capture. It knows no device: the page gives it the mouse functions it offers, the row it
// edits (tag), the action now set (current) and a note for the key tab; it answers with assigned(act).
Surf {
  id: ap
  fillAlpha: 1
  property color c: Th.c
  property string tag: ""
  property var mouseItems: []     // [{ label, name }]
  property var current: null      // { kind, name | code | mod+key } or null
  property string keyNote: ""
  property var sysItems: []       // [{ label, mod, usage }] the system's own shortcuts (Hyprland binds); none = no such category
  property string cat: mouseItems.length > 0 ? "mouse" : "media"
  property string query: ""
  property int capMod: 0
  property int capUsage: 0
  property string capLabel: ""
  property bool capturing: false
  property bool autoCapture: false   // the key category listens as soon as it is shown
  // a keyboard offers no mouse functions: that category is left out
  readonly property var cats: [
    { id: "mouse", icon: "mouse", label: "Mouse functions" },
    { id: "key", icon: "kbd", label: "Keyboard key" },
    { id: "media", icon: "play", label: "Media" },
    { id: "combo", icon: "shield", label: "Hyprland & system" }
  ].filter(c => (c.id !== "mouse" || mouseItems.length > 0) && (c.id !== "combo" || sysItems.length > 0))
  property alias searching: search.activeFocus
  signal assigned(var act)
  function startCapture() { capturing = true; capMod = 0; capUsage = 0; capLabel = ""; capture.forceActiveFocus() }
  function stopCapture() { if (capturing) capturing = false }
  function reset() { stopCapture(); cat = mouseItems.length > 0 ? "mouse" : "media"; query = ""; search.focus = false }
  // the page now edits another row: drop the key captured for the old one, keep the category (and listen again on the key one)
  function retarget() { capMod = 0; capUsage = 0; capLabel = ""; syncCapture() }
  function syncCapture() { if (autoCapture && visible && cat === "key" && query === "") startCapture() }
  onCatChanged: syncCapture()
  onVisibleChanged: if (!visible) stopCapture(); else syncCapture()
  // the key pane (capture box, modifiers, note, Assign) needs this much; a page never sets less
  readonly property real keyNeed: 54 + 8 + assignBtn.y + assignBtn.height + 12
  width: 600; height: 306   // default size; a page may resize it (the inner boxes follow)
  // search
  Rectangle {
    x: 8; y: 8; width: ap.width - 16; height: 40; radius: 10; color: Th.fa(0.05)
    Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 15; color: Th.mu }
    TextInput {
      id: search
      x: 38; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 38 - rowTag.implicitWidth - 24
      text: ap.query; color: Th.fg; font.family: Th.sans; font.pixelSize: 13; clip: true
      onTextEdited: ap.query = text
      selectByMouse: true
      Keys.onEscapePressed: function(e) { focus = false; e.accepted = true }
      PText { visible: search.text === "" && !search.activeFocus; text: Th.t("Search actions"); color: Th.mu; font.weight: Font.Normal }
    }
    PText { id: rowTag; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
      text: ap.tag.toUpperCase(); mono: true; color: Th.dim; px: 11; font.weight: Font.Normal }
  }
  // categories
  Column {
    x: 8; y: 54; width: 176; spacing: 2
    Repeater {
      model: ap.cats
      Rectangle {
        required property var modelData
        readonly property bool on: ap.cat === modelData.id
        width: 176; height: 34; radius: 8
        color: on ? Qt.alpha(ap.c, 0.15) : (cmo.containsMouse ? Th.fa(0.04) : "transparent")
        Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 15; color: on ? ap.c : Th.fg2 }
        PText { x: 35; anchors.verticalCenter: parent.verticalCenter; text: Th.t(modelData.label); px: 13; font.weight: Font.Normal; color: on ? Th.fg : Th.fg2 }
        Hit { name: Th.t(modelData.label); role: Accessible.RadioButton; checked: parent.on;
          id: cmo; anchors.fill: parent; hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: { ap.cat = modelData.id; ap.query = ""; if (modelData.id === "key") ap.startCapture(); else ap.stopCapture() }
        }
      }
    }
  }
  // detail
  Rectangle {
    x: 190; y: 54; width: ap.width - 198; height: ap.height - 62; radius: 10; color: Th.fa(0.03)

    // list categories (mouse, dpi, media, system) and search results
    // scrolls inside the detail box: long search results never spill past the card
    Flickable {
      id: listFlick
      visible: ap.cat !== "key" || ap.query !== ""
      x: 8; y: 8; width: parent.width - 16; height: parent.height - 16
      clip: true
      contentHeight: list.height
      boundsBehavior: Flickable.StopAtBounds
      onVisibleChanged: contentY = 0
    Column {
      id: list
      width: listFlick.width; spacing: 2
      readonly property var items: {
        const out = []
        const q = ap.query.toLowerCase()
        function add(cat, label, act) { if (!q && cat !== ap.cat) return; if (q && Th.t(label).toLowerCase().indexOf(q) < 0) return; out.push({ label: label, act: act }) }
        for (let i = 0; i < ap.mouseItems.length; i++) add("mouse", ap.mouseItems[i].label, { kind: "mouse", name: ap.mouseItems[i].name })
        for (let i = 0; i < K.MEDIA.length; i++) add("media", K.MEDIA[i].label, { kind: "media", code: K.MEDIA[i].code })
        for (let i = 0; i < ap.sysItems.length; i++) add("combo", ap.sysItems[i].label, { kind: "key", mod: ap.sysItems[i].mod, key: ap.sysItems[i].usage })
        return out
      }
      Repeater {
        model: list.items
        Rectangle {
          required property var modelData
          id: item
          readonly property var curB: ap.current
          readonly property bool current: !!modelData.act && !!curB && curB.kind === modelData.act.kind
            && (curB.kind === "mouse" ? curB.name === modelData.act.name : (curB.kind === "media" ? curB.code === modelData.act.code : (curB.mod === modelData.act.mod && curB.key === modelData.act.key)))
          width: list.width; height: 32; radius: 8
          color: current ? Qt.alpha(ap.c, 0.12) : (im.containsMouse ? Th.fa(0.06) : "transparent")
          Behavior on color { ColorAnimation { duration: Style.duration(120) } }
          PText { x: 10; anchors.verticalCenter: parent.verticalCenter; text: Th.t(modelData.label); px: 13; font.weight: item.current ? Font.Medium : Font.Normal; color: item.current ? ap.c : Th.fg }
          Icon { visible: item.current; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 14; color: ap.c }
          Hit { name: Th.t(modelData.label); role: Accessible.RadioButton; checked: item.current; id: im; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ap.assigned(modelData.act) }
        }
      }
    }
    }
    ScrollCue { target: listFlick }

    // keyboard capture
    Item {
      id: keyBox
      visible: ap.cat === "key" && ap.query === ""
      anchors.fill: parent
      PText { x: 16; y: 14; text: Th.t("Press the combination"); color: Th.mu; px: 12; font.weight: Font.Normal }
      Rectangle {
        x: 16; y: 38; width: keyBox.width - 32; height: 52; radius: 10
        color: Qt.alpha(ap.c, 0.07); border.width: 1; border.color: Qt.alpha(ap.c, ap.capturing ? 0.55 : 0.25)
        Row {
          x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 8
          Repeater {
            id: kr
            model: {
              const out = []
              if (ap.capMod & 1) out.push("Ctrl")
              if (ap.capMod & 2) out.push("Shift")
              if (ap.capMod & 4) out.push("Alt")
              if (ap.capMod & 8) out.push("Super")
              if (ap.capLabel !== "") out.push(ap.capLabel)
              return out
            }
            Row {
              required property int index
              required property string modelData
              spacing: 8
              PText { visible: index > 0; text: "+"; color: Th.dim; anchors.verticalCenter: parent.verticalCenter }
              Rectangle {
                readonly property bool last: ap.capLabel !== "" && index === kr.count - 1
                width: Math.max(40, kt.implicitWidth + 20); height: 30; radius: 7
                color: last ? Qt.alpha(ap.c, 0.2) : Th.fa(0.1)
                PText { id: kt; anchors.centerIn: parent; text: modelData; mono: true; px: 13; font.weight: Font.DemiBold; color: parent.last ? ap.c : Th.fg }
              }
            }
          }
        }
        PText { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
          text: ap.capturing ? Th.t("listening") : Th.t("click to capture"); color: Th.dim; px: 12; font.weight: Font.Normal }
        Hit { name: Th.t("Capture a key"); description: ap.capturing ? Th.t("listening") : Th.t("click to capture"); anchors.fill: parent; onClicked: ap.startCapture() }
      }
      Row {
        x: 16; y: 102; spacing: 6
        Repeater {
          model: [ { n: "Ctrl", b: 1 }, { n: "Shift", b: 2 }, { n: "Alt", b: 4 }, { n: "Super", b: 8 } ]
          Chip {
            required property var modelData
            readonly property bool on: (ap.capMod & modelData.b) !== 0
            text: modelData.n; tone: on ? ap.c : Th.fg2; tinted: on; px: 12
            Hit { name: parent.modelData.n; role: Accessible.CheckBox; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: ap.capMod = ap.capMod ^ parent.modelData.b }
          }
        }
      }
      PText { id: noteText; x: 16; y: 142; width: keyBox.width - 32; text: ap.keyNote; color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap }
      Btn {
        id: assignBtn
        x: 16; y: noteText.y + noteText.height + 12; h: 34; px: 13; primary: true; icon: "check"
        enabledState: ap.capUsage > 0
        text: Th.t("Assign") + (ap.capUsage > 0 ? " " + K.labelFor(ap.capMod, ap.capUsage) : "")
        onClicked: { ap.assigned({ kind: "key", mod: ap.capMod, key: ap.capUsage }); ap.stopCapture() }
      }
    }
    // raw key catcher
    Item {
      id: capture
      focus: ap.capturing
      Keys.onPressed: function(e) {
        if (!ap.capturing) return
        e.accepted = true
        if (e.key === Qt.Key_Escape) { ap.stopCapture(); return }
        if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && ap.capUsage > 0) {
          ap.assigned({ kind: "key", mod: ap.capMod, key: ap.capUsage }); ap.stopCapture(); return
        }
        if (e.key === Qt.Key_Control || e.key === Qt.Key_Shift || e.key === Qt.Key_Alt || e.key === Qt.Key_Meta || e.key === Qt.Key_Super_L || e.key === Qt.Key_Super_R) {
          ap.capMod = K.modMask(e.modifiers & Qt.ControlModifier, e.modifiers & Qt.ShiftModifier, e.modifiers & Qt.AltModifier, e.modifiers & Qt.MetaModifier)
          return
        }
        const k = K.fromQt(e.key)
        if (!k) return
        ap.capMod = K.modMask(e.modifiers & Qt.ControlModifier, e.modifiers & Qt.ShiftModifier, e.modifiers & Qt.AltModifier, e.modifiers & Qt.MetaModifier)
        ap.capUsage = k.usage
        ap.capLabel = k.label
      }
    }
  }
}
