pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: ytab
  required property var pg
  visible: ytab.pg.tab === 1; width: 600; height: FrameMetrics.l(468) + 150
  // ===== Profiles =====
  Row {
    visible: ytab.pg.tab === 1
    y: FrameMetrics.listRow(0); spacing: 8
    Repeater {
      model: ytab.pg.profs
      Rectangle {
        id: card
        required property int index
        required property var modelData
        readonly property bool cur: ytab.pg.effKey === modelData.key
        readonly property bool avail: ytab.pg.profAvail(modelData)
        width: 144; height: 176; radius: 14
        opacity: avail ? 1 : 0.4
        scale: cm.pressed ? 0.985 : 1
        Behavior on scale { NumberAnimation { duration: Style.duration(90) } }
        color: cur ? Qt.alpha(ytab.pg.tone, 0.14) : (cm.containsMouse && avail ? Th.fa(0.06) : Th.fa(0.035))
        border.width: 1; border.color: cur ? Qt.alpha(ytab.pg.tone, 0.45) : Th.fa(0.08)
        Behavior on color { ColorAnimation { duration: Style.duration(160) } }
        Icon { x: 14; y: 14; name: card.modelData.ic; size: 20; color: card.cur ? ytab.pg.tone : Th.mu }
        Key { anchors.right: parent.right; anchors.rightMargin: 12; y: 14; text: String(card.index + 1) }
        Column {
          x: 14; y: 54; width: parent.width - 28; spacing: 4
          PText { text: Th.t(card.modelData.n); px: 17; font.weight: Font.DemiBold; color: card.cur ? ytab.pg.tone : Th.fg }
          PText { width: parent.width; text: Th.t(card.modelData.d); px: 11.5; color: Th.fg2; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2 }
          PText { width: parent.width; topPadding: 6; text: ytab.pg.tagsOf(card.modelData.key); px: 11; color: card.cur ? ytab.pg.tone : Th.dim; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 4 }
        }
        ApplyMark { state: card.modelData.key === ytab.pg.profMark ? ytab.pg.applier.state("profile") : ""; message: ytab.pg.applier.msg("profile"); radius: 14; onRetry: ytab.pg.applier.retry("profile") }
        Hit { name: Th.t(card.modelData.n); role: Accessible.RadioButton; checked: card.cur; id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: card.avail ? Qt.PointingHandCursor : Qt.ArrowCursor
          onClicked: if (card.avail) ytab.pg.useProfile(card.modelData)
          onContainsMouseChanged: ytab.pg.peek = containsMouse ? card.modelData.key : "" }
      }
    }
  }
  Row {
    visible: ytab.pg.tab === 1 && !!ytab.pg.vs && !ytab.pg.vs.active
    y: FrameMetrics.l(298); spacing: 12
    PText { text: Th.t("Rigset Voice is not running."); color: Th.warn; px: 11.5; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter }
    Btn { h: 24; px: 11.5; icon: "play"; text: Th.t("Start it"); applyState: ytab.pg.applier.state("voice"); applyMsg: ytab.pg.applier.msg("voice"); onRetry: ytab.pg.applier.retry("voice"); onClicked: ytab.pg.voiceStart() }
  }
  // start with the computer
  Rectangle {
    visible: ytab.pg.tab === 1
    y: FrameMetrics.l(334); width: 600; height: 112; radius: 14
    color: Th.fa(0.035); border.width: 1; border.color: Th.fa(0.08)
    PText { x: 18; y: 16; text: Th.t("Start with the computer"); px: 14.5; font.weight: Font.DemiBold }
    PText { x: 18; y: 40; width: 440; text: Th.t("Creates the voice sources at login, so apps find them without opening this panel."); color: Th.dim; px: 11.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    Tog { accName: Th.t("Start with the computer"); anchors.right: parent.right; anchors.rightMargin: 18; y: 16; on: ytab.pg.autostart; tone: ytab.pg.tone; opacity: ytab.pg.unit ? 1 : 0.4; applyState: ytab.pg.applier.state("autostart"); applyMsg: ytab.pg.applier.msg("autostart"); onRetry: ytab.pg.applier.retry("autostart"); onToggled: ytab.pg.toggleAutostart() }
    Row {
      x: 18; y: 78; spacing: 8
      Repeater {
        // one plain status: whether the sources exist right now (the service details are not the user's concern)
        model: ytab.pg.unit ? [ { t: ytab.pg.voicesUp ? Th.t("Voice sources running") : Th.t("Voice sources not running"), ok: ytab.pg.voicesUp } ] : []
        Chip { required property var modelData; h: 22; px: 11; text: modelData.t; tone: modelData.ok ? ytab.pg.tone : Th.mu; tinted: modelData.ok }
      }
    }
  }
  // hear yourself: live in the headphones, click the profiles above to compare them while you talk
  Rectangle {
    visible: ytab.pg.tab === 1
    readonly property bool on: ytab.pg.listen !== ""
    y: FrameMetrics.l(468); width: 600; height: on ? 128 : 96; radius: 14
    Behavior on height { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    color: on ? Qt.alpha(ytab.pg.tone, 0.08) : "transparent"; border.width: 1; border.color: on ? Qt.alpha(ytab.pg.tone, 0.45) : Th.fa(0.1)
    Icon { x: 20; y: 18; name: "headphones"; size: 18; color: parent.on ? ytab.pg.tone : Th.fg2 }
    PText { x: 48; y: 16; text: Th.t("Hear yourself"); px: 14.5; font.weight: Font.DemiBold }
    PText { x: 20; y: 46; width: 460; wrapMode: Text.WordWrap; px: 11.5; font.weight: Font.Normal; color: parent.on ? Th.fg2 : Th.dim
      text: !parent.on ? Th.t("Hear what the others hear, live, in your headphones. Then click a profile above to compare them while you talk. Headphones only: speakers will howl.")
        : (ytab.pg.listen === "raw" ? Th.t("Listening to the bare mic, no filters.") : Th.t("Listening to") + " " + (ytab.pg.curProf ? Th.t(ytab.pg.curProf.n) : Th.t("Custom")) + ". " + Th.t("Click another profile to hear it.")) }
    Tog { accName: Th.t("Hear yourself"); anchors.right: parent.right; anchors.rightMargin: 18; y: 16; on: parent.on; tone: ytab.pg.tone; onToggled: ytab.pg.setListen(parent.on ? "" : "voice") }
    Seg { accName: Th.t("Hear yourself");
      visible: parent.on; x: 20; y: 86
      model: [Th.t("With the profile"), Th.t("Bare mic")]
      index: ytab.pg.listen === "raw" ? 1 : 0
      tone: ytab.pg.tone
      onPicked: function(i) { ytab.pg.setListen(i === 1 ? "raw" : "voice") }
    }
  }
}
