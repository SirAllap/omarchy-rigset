import QtQuick

// "Typing layout" row for a keyboard Device tab: the system layout used for this
// keyboard only. System = the Omarchy layout shared by every keyboard.
Item {
  id: r
  property string match: ""
  property color tone: Th.c
  width: 600; height: 46
  Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
  PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Typing layout"); color: Th.mu; px: 13; font.weight: Font.Normal }
  Seg {
    accName: Th.t("Typing layout")
    x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter
    model: KbLayout.options.map(o => o.c === "system" ? Th.t("System") + " · " + KbLayout.global.toUpperCase() : Th.t(o.n))
    index: Math.max(0, KbLayout.options.findIndex(o => o.c === KbLayout.choice(r.match)))
    tone: r.tone
    onPicked: function(i) { KbLayout.set(r.match, KbLayout.options[i].c) }
  }
}
