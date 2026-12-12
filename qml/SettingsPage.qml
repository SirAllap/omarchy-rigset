import QtQuick
import qs.Commons

// Rigset Settings (the gear at the far right of the top bar). Sections: Ignored devices (each with "Show again"), New devices
// (show new-device cards), Language. Same kit as every page (KitToggleRow, KitSegRow, Btn, ApplyState):
// a change shows its mark on the control, a failure shows an ApplyNote under it, nothing floats. Backend: rigset-ctl prefs / prefs-set.
Item {
  id: pg
  property bool active: false
  property int tab: 0
  property var e: ({})
  width: 1128; height: 748
  readonly property bool blockKeys: false
  function tabStep(d) {}
  function setTab(i) {}
  function key(k) {}
  function esc() { return false }
  readonly property string helper: Th.helper("rigset-ctl")
  property var prefs: ({ newdev: true, language: "" })
  property var ignored: []
  property string sect: ""          // "ignored" when the card's Ignored devices (N) button opened the page
  readonly property real colW: 600
  function showSection(s) { sect = s; Qt.callLater(function() { flick.contentY = s === "ignored" ? 0 : flick.contentY }) }
  function read() {
    hq.run(["prefs"], function(r) {
      if (!r.ok) return
      pg.prefs = r.prefs || pg.prefs
      pg.ignored = r.ignored || []
      Th.lang = pg.prefs.language || ""
    })
  }
  onActiveChanged: if (active) read()
  Component.onCompleted: read()
  HelperQueue { id: hq; helper: pg.helper }
  ApplyState { id: ap }
  function write(name, value, done) {
    return hq.run(["prefs-set", name, name === "newdev" ? (value ? "on" : "off") : String(value)], function(r) {
      if (r.ok) { pg.prefs = r.prefs; if (name === "language") Th.lang = r.prefs.language || "" }
      done(!!r.ok, r.ok ? "" : Th.err(r))
    })
  }
  function showAgain(id) {
    hq.run(["newdev-unignore", id], function(r) { if (r.ok) pg.read() })
  }

  Flickable {
    id: flick
    x: 0; y: 0; width: parent.width; height: parent.height
    contentWidth: width; contentHeight: col.implicitHeight + 64
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    Column {
      id: col
      x: 32; y: 28; width: pg.colW; spacing: 26
      PText { width: parent.width; text: Th.t("Settings"); px: 20; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; elide: Text.ElideNone }

      // ---- Ignored devices
      Column {
        id: ignSec
        width: parent.width; spacing: 10
        PText { width: parent.width; text: Th.t("Ignored devices") + " (" + pg.ignored.length + ")"; px: 10.5; color: Th.mu; font.capitalization: Font.AllUppercase; font.letterSpacing: 1; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        PText { visible: pg.ignored.length === 0; width: parent.width; text: Th.t("No ignored devices."); px: 12.5; color: Th.mu; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Repeater {
          model: pg.ignored
          Item {
            id: ir
            required property var modelData
            width: ignSec.width; height: Math.max(34, nm.implicitHeight + 12)
            Rectangle { anchors.fill: parent; radius: 10; color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.07) }
            PText { id: nm; x: 14; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 28 - sa.width - 12; text: ir.modelData.name || ir.modelData.id; px: 13; wrapMode: Text.WordWrap; elide: Text.ElideNone }
            Btn { id: sa; objectName: "showAgain"; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Show again"); h: 24; px: 11; onClicked: pg.showAgain(ir.modelData.id) }
          }
        }
      }

      // ---- New devices
      Column {
        width: parent.width; spacing: 8
        PText { width: parent.width; text: Th.t("New devices"); px: 10.5; color: Th.mu; font.capitalization: Font.AllUppercase; font.letterSpacing: 1; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        KitToggleRow { objectName: "newdevRow"; inline: true; label: Th.t("Show new-device cards"); key: "newdev"; ap: ap; write: pg.write; value: pg.prefs.newdev }
      }

      // ---- Language
      Column {
        width: parent.width; spacing: 8
        PText { width: parent.width; text: Th.t("Language"); px: 10.5; color: Th.mu; font.capitalization: Font.AllUppercase; font.letterSpacing: 1; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        KitSegRow { objectName: "langRow"; wide: true; key: "language"; ap: ap; write: pg.write; model: [Th.t("System"), "English", "Español"]; values: ["auto", "en", "es"]; value: pg.prefs.language === "" ? "auto" : pg.prefs.language }
      }
    }
  }
}
