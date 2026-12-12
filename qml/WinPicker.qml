import QtQuick

// The one running-window picker: PRO X "Add a game", MX Master and MX Keys "Add an app".
// The owner keeps `open`, `sel` and the add action; this card only draws the list and reports what the person did:
//   selected(i)  a row was clicked          addRequested()  Add button, or a double click on a row
//   dismissed()  a tap outside the card and outside `keep` (the add hint that opens it)
// Esc is the owner's page-level esc(), which sets `open` false.
// Names wrap on two lines (never elided); the class line wraps anywhere on two lines.
Surf {
  id: wp
  property bool open: false
  property var windows: []            // [{ cls, name, sub, ws }]
  property var icons: ({})            // cls -> icon file
  property int sel: 0
  property int maxRows: 4
  property real flash: 0
  property string footText: ""        // already translated by the owner
  property string addText: ""
  property string addIcon: ""
  property bool showEnter: false
  property Item scope: null           // the page: a tap anywhere in it, outside the card and `keep`, dismisses
  property var keep: []
  readonly property int shownRows: Math.max(1, Math.min(maxRows, windows.length))
  signal selected(int index)
  signal addRequested()
  signal dismissed()

  visible: open
  width: 600; height: 42 + shownRows * 42 + 46

  // a tap at p (in `scope` coordinates) outside the card and outside `keep` dismisses
  function tapAt(p) {
    if (!open) return
    if (contains(mapFromItem(scope, p))) return
    for (let i = 0; i < keep.length; i++) if (keep[i] && keep[i].contains(keep[i].mapFromItem(scope, p))) return
    dismissed()
  }
  TapHandler { /* a11y: a click outside the list closes it; Esc closes it from the keyboard */
    parent: wp.scope
    enabled: wp.open && wp.scope !== null
    gesturePolicy: TapHandler.ReleaseWithinBounds
    grabPermissions: PointerHandler.ApprovesTakeOverByAnything
    onTapped: function(ev, btn) { wp.tapAt(point.position) }
  }

  Rectangle { anchors.fill: parent; radius: 16; color: Qt.alpha(wp.tone, 0.10 * wp.flash); border.width: 2; border.color: Qt.alpha(wp.tone, wp.flash); visible: wp.flash > 0 }
  PText { x: 18; y: 14; text: Th.t("PICK A RUNNING WINDOW"); color: Th.mu; px: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.6 }
  PText { anchors.right: parent.right; anchors.rightMargin: 18; y: 14; text: "hyprctl clients · " + Th.t("live"); mono: true; color: Th.dim; px: 11; font.weight: Font.Normal }
  PText { visible: wp.windows.length === 0; x: 18; y: 42 + 10; text: Th.t("No windows found"); color: Th.dim; px: 13; font.weight: Font.Normal }
  Flickable {
    id: winFlick
    x: 8; y: 42; width: 584; height: wp.shownRows * 42 - 2; clip: true
    contentHeight: winCol.height
    boundsBehavior: Flickable.StopAtBounds
    Column {
      id: winCol
      width: 584; spacing: 2
      Repeater {
        model: wp.windows
        Rectangle {
          id: wr
          required property int index
          required property var modelData
          readonly property bool on: index === wp.sel
          objectName: "winRow"
          width: 584; height: 40; radius: 9
          color: on ? Th.selFill() : (wm.containsMouse ? Th.fa(0.04) : "transparent")
          Rectangle { visible: wr.on; x: 0; y: 9; width: 2; height: parent.height - 18; radius: 1; color: wp.tone }
          Rectangle { x: 10; y: 7; width: 26; height: 26; radius: 7; color: Th.fa(0.09); border.width: wico.status === Image.Ready ? 1 : 0; border.color: Th.fa(0.10)
            PText { visible: wico.status !== Image.Ready; anchors.centerIn: parent; text: wr.modelData.name.charAt(0); px: 12; font.weight: Font.DemiBold; color: Th.fg2 }
            Image { id: wico; anchors.fill: parent; anchors.margins: 2
              source: wp.icons[wr.modelData.cls] ? "file://" + wp.icons[wr.modelData.cls] : ""
              asynchronous: true; fillMode: Image.PreserveAspectFit; mipmap: true; sourceSize.width: 64; sourceSize.height: 64 } }
          PText { objectName: "winName"; x: 48; width: 220; anchors.verticalCenter: parent.verticalCenter
            text: wr.modelData.name; px: 13.5; font.weight: 550
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 2; elide: Text.ElideNone }
          PText { objectName: "winSub"; x: 276; width: Math.max(40, wr.width - 276 - wsLbl.implicitWidth - 22); anchors.verticalCenter: parent.verticalCenter
            text: wr.modelData.sub; mono: true; px: 11.5; color: Th.dim; font.weight: Font.Normal
            wrapMode: Text.WrapAnywhere; maximumLineCount: 2; elide: Text.ElideNone }
          PText { id: wsLbl; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
            text: wr.modelData.ws > 0 ? Th.t("workspace %1").arg(wr.modelData.ws) : ""; px: 12; color: wr.on ? wp.tone : Th.dim; font.weight: Font.Normal }
          Hit { name: wr.modelData.name; role: Accessible.RadioButton; checked: wr.on; id: wm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: wp.selected(wr.index)
            onDoubleClicked: { wp.selected(wr.index); wp.addRequested() } }
        }
      }
    }
  }
  ScrollCue { target: winFlick }
  PText { x: 18; y: 42 + wp.shownRows * 42 + 11; width: 360; text: wp.footText; color: Th.dim; px: 12; font.weight: Font.Normal }
  Row { visible: wp.showEnter; anchors.right: parent.right; anchors.rightMargin: 18; y: 42 + wp.shownRows * 42 + 10; spacing: 6
    Key { text: "Enter" }
    PText { text: Th.t("add"); color: Th.dim; px: 12; font.weight: Font.Normal } }
  Btn { objectName: "winAdd"; anchors.right: parent.right; anchors.rightMargin: wp.showEnter ? 90 : 18; y: 42 + wp.shownRows * 42 + 8; h: 26
    icon: wp.addIcon; text: wp.addText; enabledState: wp.windows.length > 0; onClicked: wp.addRequested() }
}
