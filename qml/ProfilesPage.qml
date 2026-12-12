import QtQuick
import QtQuick.Effects
import qs.Commons

// Profiles & Games: the four profiles, auto-switch rules by focused window,
// a picker of running windows, and what happens after the game.
Item {
  id: pg
  required property var st
  property bool active: false
  property bool after: false
  property alias pickSel: list.pickSel
  property alias pickOpen: list.pickOpen   // the window picker shows only after the add hint is clicked
  readonly property color c: Th.pc
  readonly property var winList: st.windows

  // the rule being edited (full editor), the keyboard-focused rule, the DPI field being edited
  property int editRule: -1
  property alias ruleSel: list.ruleSel
  property var editItem: null
  readonly property bool editing: editItem !== null
  readonly property var rateHz: [0, 125, 250, 500, 1000]

  onActiveChanged: { pickOpen = false; if (active) st.loadWindows(); else { after = false; editRule = -1; ruleSel = -1; leave() } }
  function toggleRule(i) { if (editItem) editItem.focus = false; ruleSel = i; editRule = editRule === i ? -1 : i; revealRule(i) }
  function revealRule(i) { list.reveal(i) }
  // a tap outside the DPI field releases its focus (keys go back to the panel)
  TapHandler { /* a11y: clears the selection on a click on the empty page; the keyboard picks with the tiles */
    enabled: pg.editItem !== null
    gesturePolicy: TapHandler.DragThreshold
    grabPermissions: PointerHandler.ApprovesTakeOverByAnything
    onTapped: function(ev, btn) {
      const it = pg.editItem
      if (it && !it.contains(it.mapFromItem(pg, point.position))) it.focus = false
    }
  }
  // keyboard: e focuses the rules, Up/Down pick one, Enter opens its editor, Esc closes it
  function move(dx, dy) {
    if (after || editRule >= 0) return
    if (ruleSel >= 0) {
      if (dy) { const n = st.apps.length; if (n > 0) { ruleSel = Math.max(0, Math.min(n - 1, ruleSel + dy)); revealRule(ruleSel) } }
      return
    }
    if (dy && pickOpen && winList.length > 0) pickSel = Math.max(0, Math.min(winList.length - 1, pickSel + dy))
  }
  function activate() { if (editRule >= 0) return; if (ruleSel >= 0) toggleRule(ruleSel); else if (pickOpen) addPicked() }
  function key(t) {
    if (after || editRule >= 0) return false
    if (t === "e" || t === "E") { ruleSel = ruleSel >= 0 ? -1 : (st.apps.length > 0 ? 0 : -1); return true }
    return false
  }
  // true when it consumed Esc
  function leave() {
    if (after) { after = false; return true }
    if (pickOpen) { pickOpen = false; return true }
    if (editItem) { editItem.focus = false; return true }
    if (editRule >= 0) { if (editor.leave()) return true; editRule = -1; return true }
    if (ruleSel >= 0) { ruleSel = -1; return true }
    return false
  }
  function addPicked() { const w = winList[pickSel]; if (w) { st.addApp(w.cls, w.name, w.pid, w.title); pickOpen = false } else rescan() }
  function rescan() { list.rescan() }

  function pinfo(i) {
    const p = st.profiles[i]
    if (!p) return ""
    return Th.t("%1 DPI").arg(p.dpi) + " \u00b7 " + Th.t("%1 Hz").arg(1000 / p.rate)
  }

  // ------------------------------------------------------------ apps view
  Item {
    id: appsView
    anchors.fill: parent
    visible: !pg.after && pg.editRule < 0
    Row {
      x: 2; y: FrameMetrics.eyebrowY; spacing: 12
      PText { text: Th.t("PROFILES"); color: pg.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
      PText { text: Th.t("Click applies. Stored in the mouse"); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
    }
    Row {
      y: 122; spacing: 8
      Repeater {
        model: 4
        Rectangle {
          id: tile
          required property int index
          readonly property bool on: index === pg.st.cur
          width: 144; height: 96; radius: 14
          readonly property string ast: on ? pg.st.ap.state("profile") : ""
          color: ast === "applying" ? Qt.alpha(Th.acc(index), 0.34) : Th.fa(0.04)
          scale: tm.pressed ? 0.96 : 1
          Behavior on scale { NumberAnimation { duration: Style.duration(70) } }
          ApplyMark { state: tile.ast; message: pg.st.ap.msg("profile"); tone: Th.acc(tile.index); onRetry: pg.st.ap.retry("profile") }
          border.width: 1; border.color: on ? Qt.alpha(Th.acc(index), 0.55) : Th.fa(0.08)
          Behavior on border.color { ColorAnimation { duration: Style.duration(160) } }
          // the glow is clipped here, not on the tile: the applying badge sits over the tile's corner
          Item { anchors.fill: parent; clip: true; Glow { x: -30; y: 40; width: 204; height: 130; color: Th.acc(tile.index); strength: tile.on ? 0.42 : (tm.containsMouse ? 0.3 : 0.2) } }
          Icon { x: 14; y: 12; name: Th.icons[tile.index]; size: 18; color: Th.acc(tile.index) }
          Key { anchors.right: parent.right; anchors.rightMargin: 14; y: 12; text: String(tile.index + 1) }
          PText { x: 14; y: 40; text: Th.names[tile.index]; px: 14; font.weight: Font.DemiBold }
          PText { x: 14; y: 62; text: pg.pinfo(tile.index); color: Th.dim; px: 11.5; font.features: ({ "tnum": 1 }) }
          Hit { name: Th.names[tile.index]; role: Accessible.RadioButton; checked: tile.on; id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.st.selectProfile(tile.index) }
        }
      }
    }
    AppsGamesList {
      id: list
      y: 242
      apps: pg.st.apps
      summaries: pg.st.apps.map(function(a, i) { const v = pg.st.ruleView(i); return v ? Th.t("%1 DPI").arg(v.dpi) + " \u00b7 " + Th.t("%1 Hz").arg(v.hz) : "" })
      live: pg.st.autoLive ? pg.st.liveApp : -1
      tone: pg.c
      windows: pg.winList
      winIcons: pg.st.winIcons
      scope: pg
      afterText: Th.t("When the game closes") + " · " + (pg.st.after.mode === "stay" ? Th.t("stay") : (pg.st.after.mode === "desktop" ? Th.t("Desktop") : Th.t("go back")))
      footText: Th.t("Then set its own DPI and buttons")
      bottomY: 700 - 242
      onToggled: function(i, on) { pg.st.setApp(i, "enabled", on) }
      onOpened: function(i) { pg.toggleRule(i) }
      onAfterRequested: pg.after = true
      onScanRequested: pg.st.loadWindows()
      onAddRequested: pg.addPicked()
    }
  }

  // ---------------------------------------------------------- rule editor
  RuleEditor {
    id: editor
    width: 600; height: 748
    st: pg.st; c: pg.c
    visible: pg.editRule >= 0 && pg.editRule < pg.st.apps.length
    idx: pg.editRule
    onClose: pg.editRule = -1
  }
  readonly property int editSel: editor.sel
  function pickButton(i) { editor.sel = i }
  readonly property bool editorBusy: editRule >= 0 && (editor.capturing || editor.searching)

  // ----------------------------------------------------------- after view
  Item {
    anchors.fill: parent
    visible: pg.after
    Row {
      x: 2; y: FrameMetrics.eyebrowY; spacing: 12
      PText { text: Th.t("AFTER THE GAME"); color: pg.c; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
      PText { text: Th.t("What the mouse does when the game closes"); color: Th.dim; px: 12; font.letterSpacing: 0.72 }
    }
    Btn { anchors.right: parent.right; y: 78; h: 26; text: Th.t("Back to apps"); onClicked: pg.after = false }
    // timeline
    Item {
      id: tl
      y: 128; width: 600; height: 96
      readonly property int prevIdx: pg.st.autoPrev.prof >= 0 ? pg.st.autoPrev.prof : 0
      readonly property int gameIdx: 1
      readonly property var gameApp: pg.st.apps[pg.st.liveApp >= 0 ? pg.st.liveApp : 0]
      readonly property bool backIsGame: pg.st.after.mode === "stay"
      readonly property int backIdx: pg.st.after.mode === "stay" ? gameIdx : (pg.st.after.mode === "desktop" ? 0 : prevIdx)
      readonly property var seq: [prevIdx, gameIdx, gameIdx, backIdx]
      Rectangle {
        x: 60; y: 44; width: 480; height: 3; radius: 2
        gradient: Gradient { orientation: Gradient.Horizontal
          GradientStop { position: 0; color: Th.acc((tl.seq || [0, 0, 0, 0])[0]) }
          GradientStop { position: 0.2; color: Th.acc((tl.seq || [0, 0, 0, 0])[0]) }
          GradientStop { position: 0.36; color: Th.acc((tl.seq || [0, 0, 0, 0])[1]) }
          GradientStop { position: 0.64; color: Th.acc((tl.seq || [0, 0, 0, 0])[2]) }
          GradientStop { position: 0.82; color: Th.acc((tl.seq || [0, 0, 0, 0])[3]) }
          GradientStop { position: 1; color: Th.acc((tl.seq || [0, 0, 0, 0])[3]) } }
      }
      Repeater {
        model: [ { n: "before" }, { n: "game focused" }, { n: "game closed" }, { n: "back" } ]
        Item {
          required property int index
          required property var modelData
          readonly property int pi: parent.seq[index]
          readonly property real nx: 60 + index * 160
          PText { x: nx - 70; y: 8; width: 140; horizontalAlignment: Text.AlignHCenter; px: 12.5; font.weight: Font.DemiBold; color: Th.acc(pi)
            text: (index === 1 || index === 2 || (index === 3 && tl.backIsGame)) ? (tl.gameApp ? tl.gameApp.name : Th.t("Game"))
              : Th.names[pi] + " " + (pg.st.profiles[pi] ? pg.st.profiles[pi].dpi : "") }
          Rectangle { x: nx - 7; y: 38; width: 14; height: 14; radius: 7; color: Th.bg1; border.width: 3; border.color: Th.acc(pi) }
          PText { x: nx - 70; y: 62; width: 140; horizontalAlignment: Text.AlignHCenter; px: 12; color: Th.dim; font.weight: Font.Normal
            text: index === 3 ? Th.t("back after %1 s").arg(pg.st.after.wait) : Th.t(modelData.n) }
        }
      }
    }
    RadioRows {
      y: 252
      value: String(pg.st.after.mode || "")
      model: [
        { id: "previous", t: "Return to the previous profile", d: "The one you had before" },
        { id: "stay", t: "Stay on the game profile", d: "Until you pick another" },
        { id: "desktop", t: "Always return to Desktop", d: "Ignore what was active before" }
      ]
      onPicked: function(id) { pg.st.setAfter("mode", id) }
    }
    Item {
      y: 462; width: 600; height: 34
      PText { y: 8; width: 86; text: Th.t("Wait"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Seg { accName: Th.t("Wait"); x: 100; model: ["0 s", "1 s", "3 s", "5 s"]; index: [0, 1, 3, 5].indexOf(pg.st.after.wait); onPicked: function(i) { pg.st.setAfter("wait", [0, 1, 3, 5][i]) } }
      PText { x: 100 + 4 * 52 + 24; y: 9; text: Th.t("after the game window closes"); color: Th.dim; px: 12; font.weight: Font.Normal }
    }
    Item {
      y: 512; width: 600; height: 34
      PText { y: 8; width: 86; text: Th.t("Only if"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      Tog { accName: Th.t("after the game window closes"); x: 100; y: 6; on: !!pg.st.after.fsOnly; tone: Th.c; onToggled: pg.st.setAfter("fsOnly", !pg.st.after.fsOnly) }
      PText { x: 152; y: 8; text: Th.t("the game was fullscreen"); color: Th.fg2; px: 13; font.weight: Font.Normal }
    }
  }
}
