import QtQuick
import QtQuick.Effects
import qs.Commons

// The "APPS & GAMES" list of the PRO X and of the keyboards: a row per game (icon, name, match rule, a short summary, a switch),
// the "Add a game from a running window" hint and the running-window picker. One QML for every page; the page keeps the data.
//   apps: [{ name, match, by, enabled, icon }]   summaries: one short text per row ("400 DPI · 1000 Hz")   live: the row in use, or -1
// The page answers: toggled(i, on), opened(i) (a click on the row), afterRequested(), scanRequested() (refresh `windows`), addRequested() (add the picked window).
// With showHeader the label row and the "When the game closes" button are drawn here (origin = their top); without, the page draws them.
Item {
  id: gl
  width: 600
  height: listY + flick.height
  property var apps: []
  // an optional first row with only a switch (BCORNE "All detected games"): { name, sub, on, live }; null = none
  property var topRow: null
  signal topToggled()
  property real viewH: 172                   // the list scrolls above this height
  property var summaries: []
  property int live: -1
  property color tone: Th.pc
  property var windows: []
  property var winIcons: ({})
  property bool showHeader: true
  property string afterText: ""
  property string footText: ""
  property real bottomY: 458                 // the lowest y the picker may reach, in this item's coordinates
  property Item scope: null                  // the page, for a tap outside the picker
  property int ruleSel: -1                   // the row picked with the keyboard
  property bool pickOpen: false              // the window picker shows only after the add hint is clicked
  property int pickSel: 0
  property real pickFlash: 0
  readonly property real listY: showHeader ? 40 : 0
  readonly property Item addHintItem: addHint
  signal toggled(int index, bool on)
  signal opened(int index)
  signal afterRequested()
  signal scanRequested()
  signal addRequested()

  // keep the row in view
  function reveal(i) {
    const off = topRow ? 60 : 0, top = off + i * 60
    const total = off + apps.length * 60 - 4
    let y = flick.contentY
    if (top < y) y = top
    else if (top + 56 > y + viewH) y = top + 56 - viewH
    scrollAnim.stop()
    scrollAnim.from = flick.contentY
    scrollAnim.to = Math.max(0, Math.min(y, total - viewH))
    scrollAnim.start()
  }
  // the add hint opens the picker, rescans and flashes it so the click visibly lands
  function rescan() { pickOpen = true; scanRequested(); pickSel = 0; flashAnim.restart() }
  SequentialAnimation { id: flashAnim
    NumberAnimation { target: gl; property: "pickFlash"; from: 0; to: 1; duration: Style.duration(140); easing.type: Easing.OutCubic }
    NumberAnimation { target: gl; property: "pickFlash"; to: 0; duration: Style.duration(700); easing.type: Easing.InOutQuad } }

  Row {
    visible: gl.showHeader
    x: 2; y: 8; spacing: 12
    PText { text: Th.t("APPS & GAMES"); id: appsLab; color: gl.tone; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.72 }
    // the hint gives way to the button on its right: it ends in "…" rather than running under it
    PText { text: Th.t("Follows the focused window"); color: Th.dim; px: 12; font.letterSpacing: 0.72
            width: Math.min(implicitWidth, afterBtn.x - 2 - appsLab.width - 12 - 16); elide: Text.ElideRight }
  }
  Btn { id: afterBtn; visible: gl.showHeader; anchors.right: parent.right; y: 0; h: 26; // says what it sets, not only where it leads
    text: gl.afterText; onClicked: gl.afterRequested() }

  Flickable {
    id: flick
    y: gl.listY; width: 600; height: Math.min(gl.viewH, appCol.height); clip: true
    Behavior on height { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
    contentHeight: appCol.height
    boundsBehavior: Flickable.StopAtBounds
    NumberAnimation { id: scrollAnim; target: flick; property: "contentY"; duration: Style.duration(180); easing.type: Easing.OutCubic }
    Column {
      id: appCol
      width: 600; spacing: 4
      Rectangle {
        visible: !!gl.topRow
        width: 600; height: 56; radius: 14
        readonly property bool isLive: !!gl.topRow && !!gl.topRow.live
        color: isLive ? Th.selFill() : Th.fa(0.035)
        border.width: 1; border.color: isLive ? Qt.alpha(gl.tone, 0.38) : Th.fa(0.06)
        opacity: gl.topRow && gl.topRow.on ? 1 : 0.6
        Rectangle { x: 9; y: 9; width: 36; height: 36; radius: 10; color: Qt.alpha(gl.tone, 0.16)
          Icon { anchors.centerIn: parent; name: "swords"; size: 18; color: gl.tone } }
        Row { x: 59; y: 10; spacing: 8
          PText { text: gl.topRow ? gl.topRow.name : ""; px: 14; font.weight: Font.DemiBold }
          Rectangle { visible: !!gl.topRow && !!gl.topRow.live; y: 1; width: topLv.implicitWidth + 12; height: 17; radius: 5; color: gl.tone
            PText { id: topLv; anchors.centerIn: parent; text: Th.t("LIVE"); mono: true; px: 10; font.weight: Font.Bold; color: Th.on; font.letterSpacing: 0.6 } } }
        PText { x: 59; y: 31; width: 450; text: gl.topRow ? gl.topRow.sub : ""; px: 11.5; color: Th.dim; font.weight: Font.Normal }
        Tog { accName: gl.topRow ? String(gl.topRow.name || "") : ""; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; on: !!gl.topRow && !!gl.topRow.on; tone: gl.tone; onToggled: gl.topToggled() }
      }
      Repeater {
        model: gl.apps
        Rectangle {
          id: ar
          required property int index
          required property var modelData
          readonly property color ac: gl.tone
          readonly property bool isLive: gl.live === index
          readonly property bool sel: gl.ruleSel === index
          readonly property bool byTitle: modelData.by ? modelData.by === "title" : String(modelData.match) !== String(modelData.cls)
          width: 600; height: 56; radius: 14; clip: true
          color: isLive ? Th.selFill() : (hdrMa.containsMouse ? Th.fa(0.05) : Th.fa(0.035))
          Behavior on color { ColorAnimation { duration: Style.duration(120) } }
          border.width: 1; border.color: sel ? Qt.alpha(ac, 0.7) : (isLive ? Qt.alpha(ac, 0.38) : Th.fa(0.06))
          opacity: modelData.enabled ? 1 : 0.6
          Item {
            id: hdr
            width: 600; height: 56
            Hit { name: ar.modelData.name; role: Accessible.RadioButton; checked: ar.sel; id: hdrMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: gl.opened(ar.index) }
            // the app's real icon (cached by rigset-ctl icon), the letter tile is the fallback
            // full-bleed icon clipped to the same rounded square as the letter tile
            Item {
              visible: ico.status === Image.Ready
              x: 9; y: 9; width: 36; height: 36
              Image {
                id: ico
                anchors.fill: parent
                visible: false
                source: ar.modelData.icon ? "file://" + ar.modelData.icon : ""
                asynchronous: true; fillMode: Image.PreserveAspectCrop; mipmap: true; smooth: true
                sourceSize.width: 108; sourceSize.height: 108
              }
              Rectangle { id: icoMask; anchors.fill: parent; radius: 10; visible: false; layer.enabled: true; layer.smooth: true }
              MultiEffect { anchors.fill: parent; source: ico; maskEnabled: true; maskSource: icoMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
              Rectangle { anchors.fill: parent; radius: 10; color: "transparent"; border.width: 1; border.color: Th.fa(0.12) }
            }
            Rectangle {
              visible: ico.status !== Image.Ready
              x: 9; y: 9; width: 36; height: 36; radius: 10
              gradient: Gradient { orientation: Gradient.Vertical
                GradientStop { position: 0; color: ar.ac }
                GradientStop { position: 1; color: Qt.alpha(ar.ac, 0.55) } }
              PText { anchors.centerIn: parent; text: String(ar.modelData.name).charAt(0).toUpperCase(); color: Th.on; px: 16; font.weight: Font.Bold }
            }
            Row {
              x: 59; y: 10; spacing: 8
              PText { text: ar.modelData.name; px: 14; font.weight: Font.DemiBold; width: Math.min(implicitWidth, 200, Math.max(60, sumText.x - 59 - 12 - (ar.isLive ? lvBadge.width + 8 : 0))) }
              Rectangle {
                id: lvBadge
                visible: ar.isLive; y: 1; width: lv.implicitWidth + 12; height: 17; radius: 5; color: ar.ac
                PText { id: lv; anchors.centerIn: parent; text: Th.t("LIVE"); mono: true; px: 10; font.weight: Font.Bold; color: Th.on; font.letterSpacing: 0.6 }
              }
            }
            PText { x: 59; y: 31; width: 200; text: ar.byTitle ? Th.t("window title") + " · " + ar.modelData.match : ar.modelData.match; mono: true; px: 11; color: Th.dim; font.weight: Font.Normal }
            Tog { accName: ar.modelData.name; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; on: ar.modelData.enabled; tone: ar.ac; onToggled: gl.toggled(ar.index, !ar.modelData.enabled) }
            // summary: what the game changes
            PText { id: sumText
              anchors.right: parent.right; anchors.rightMargin: 64; anchors.verticalCenter: parent.verticalCenter
              text: gl.summaries[ar.index] || ""; px: 12.5; font.features: ({ "tnum": 1 }); color: Th.mu; font.weight: Font.Medium }
          }
        }
      }
      // hint while only the starter rule is listed
      Rectangle {
        id: addHint
        width: 600; height: 40; radius: 12; color: hintMa.containsMouse ? Th.fa(0.05) : "transparent"
        border.width: 1; border.color: Th.fa(0.08)
        Row { anchors.centerIn: parent; spacing: 8
          Icon { name: "plus"; size: 14; color: Th.mu; anchors.verticalCenter: parent.verticalCenter }
          PText { text: Th.t("Add a game from a running window"); color: Th.mu; px: 13; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
        Hit { name: Th.t("Add a game from a running window"); id: hintMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: gl.rescan() }
      }
    }
  }

  ScrollCue { target: flick }

  // running windows (the one shared picker; a tap outside it, Esc, Add or a pick closes it)
  WinPicker {
    id: pick
    open: gl.pickOpen
    tone: gl.tone
    scope: gl.scope || gl.parent
    keep: [addHint]
    windows: gl.windows
    icons: gl.winIcons
    sel: gl.pickSel
    flash: gl.pickFlash
    showEnter: true
    addText: Th.t("Add")
    footText: gl.footText
    // rows that fit above the footer hints, judged on the list height it is heading for
    readonly property real listH: Math.min(gl.viewH, gl.apps.length * 60 + (gl.topRow ? 100 : 40))
    maxRows: Math.max(1, Math.min(5, Math.floor((gl.bottomY - (gl.listY + listH + 8) - 88) / 42)))
    y: gl.listY + flick.height + 8
    onSelected: function(i) { gl.pickSel = i }
    onAddRequested: gl.addRequested()
    onDismissed: gl.pickOpen = false
  }
}
