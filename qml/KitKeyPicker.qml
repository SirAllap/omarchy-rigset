import QtQuick

// The bottom half of a Vial-style editor: category tabs, a search field and a grid of key caps. No device name lives here.
//   cats      [{ id, name, codes: [int] }]    name goes through Th.t()
//   describe  function(code) -> { s, l }      s = short cap text, l = long name (shown on the hover line)
//   current   code of the selected key (highlighted); -1 none
// Fills the box the parent gives it; only the grid scrolls, inside itself.
Item {
  id: kp
  property var cats: []
  property var describe: function (code) { return { s: String(code), l: String(code) } }
  property int current: -1
  property int tab: 0
  property string query: ""
  property int hoverCode: -1
  signal chosen(int code)

  readonly property real capW: 52
  readonly property real capH: 44
  readonly property real gapPx: 6
  function info(code) { var d = describe(code); return d || { s: "", l: "" } }
  // searching looks in every category, not only the open tab
  readonly property var shown: {
    var q = query.trim().toLowerCase()
    if (q === "") return cats.length ? (cats[Math.min(tab, cats.length - 1)].codes || []) : []
    var out = [], seen = ({})
    for (var i = 0; i < cats.length; i++) {
      var cs = cats[i].codes || []
      for (var j = 0; j < cs.length; j++) {
        if (seen[cs[j]]) continue
        var d = info(cs[j])
        if (String(d.s).toLowerCase().indexOf(q) >= 0 || String(d.l).toLowerCase().indexOf(q) >= 0) { seen[cs[j]] = true; out.push(cs[j]) }
      }
    }
    return out
  }
  readonly property int lineCode: hoverCode >= 0 ? hoverCode : current

  // tabs + search on one row
  Item {
    id: head
    width: parent.width; height: Math.max(32, trow.height)
    // every category stays in sight: the pills wrap to a second line instead of scrolling out of view
    Item {
      id: tabs
      anchors { left: parent.left; right: sbox.left; rightMargin: 10; top: parent.top }
      Flow {
        id: trow
        width: parent.width
        spacing: 4
        Repeater {
          model: kp.cats.length
          delegate: Rectangle {
            id: tb
            required property int index
            readonly property bool on: kp.query === "" && kp.tab === index
            height: 28; width: tl.implicitWidth + 18; radius: 8
            color: on ? Qt.alpha(Th.c, 0.18) : (tm.containsMouse ? Th.fa(0.08) : "transparent")
            border.width: 1; border.color: on ? Th.c : Th.fa(0.14)
            PText { id: tl; anchors.centerIn: parent; text: Th.t(kp.cats[tb.index].name); px: 12; color: tb.on ? Th.c : Th.fg; elide: Text.ElideNone }
            Hit { name: Th.t(kp.cats[tb.index].name); role: Accessible.PageTab; checked: tb.on; id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { kp.query = ""; kp.tab = tb.index } }
          }
        }
      }
    }
    Rectangle {
      id: sbox
      anchors { right: parent.right; top: parent.top }
      height: 28; width: Math.min(180, Math.max(120, kp.width * 0.24)); radius: 8
      color: Th.fa(0.05); border.width: 1; border.color: si.activeFocus ? Th.c : Th.fa(0.16)
      PText { anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter } visible: si.text === ""; text: Th.t("Search keys"); color: Th.mu; px: 12.5; font.weight: Font.Normal }
      TextInput {
        id: si
        anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
        color: Th.fg; selectionColor: Th.c; selectedTextColor: Th.on
        font.family: Th.sans; font.pointSize: 12.5 * 0.75; clip: true
        onTextChanged: kp.query = text
      }
    }
  }

  // the grid: caps wrap to the width, the Flickable scrolls only when they do not fit
  Flickable {
    id: gridView
    anchors { left: parent.left; right: parent.right; top: head.bottom; topMargin: 10; bottom: line.top; bottomMargin: 8 }
    contentWidth: width; contentHeight: flow.height
    clip: true; boundsBehavior: Flickable.StopAtBounds
    Flow {
      id: flow
      width: gridView.width - 8
      spacing: kp.gapPx
      Repeater {
        model: kp.shown
        delegate: Rectangle {
          id: cp
          required property var modelData
          readonly property var d: kp.info(modelData)
          readonly property bool on: kp.current === modelData
          width: kp.capW; height: kp.capH; radius: 7
          color: on ? Qt.alpha(Th.c, 0.18) : (cm.containsMouse ? Th.fa(0.14) : Th.fa(0.06))
          border.width: on ? 2 : 1
          border.color: on ? Th.c : (cm.containsMouse ? Th.fa(0.4) : Th.fa(0.2))
          PText {
            anchors.centerIn: parent; width: parent.width - 8; horizontalAlignment: Text.AlignHCenter
            text: cp.d.s; color: cp.on ? Th.c : Th.fg; px: 13
            fontSizeMode: Text.Fit; minimumPointSize: 3; elide: Text.ElideNone
          }
          Hit { name: cp.d.s; role: Accessible.RadioButton; checked: cp.on;
            id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: kp.chosen(cp.modelData)
            onContainsMouseChanged: { if (containsMouse) kp.hoverCode = cp.modelData; else if (kp.hoverCode === cp.modelData) kp.hoverCode = -1 }
          }
        }
      }
    }
    PText {
      visible: kp.shown.length === 0
      anchors.centerIn: parent; text: Th.t("No keys match"); color: Th.mu; font.weight: Font.Normal
    }
  }
  // long name of the hovered key (or the selected one), always on the last line
  PText {
    id: line
    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
    height: 18
    text: kp.lineCode >= 0 ? kp.info(kp.lineCode).l : ""
    color: Th.mu; px: 12; font.weight: Font.Normal
  }
}
