import QtQuick
import qs.Commons

// The master switch of the Rigset Output chain, first on every Sound tab: "Rigset Output · Off: sound goes straight to <device>".
// While it is off the page disables every control of the chain (equaliser, presets, sliders, limiter, keys) and this block says why,
// in one static line under the switch (the line's room is always kept, so nothing moves between states). It holds no state.
Item {
  id: m
  property bool on: false
  property color tone: Th.c
  property bool card: false               // true: the switch sits in a rounded card (System audio); false: plain row (headphone pages)
  property bool canToggle: true
  property string device: ""              // the output the sound goes to while the chain is off
  property string onText: ""              // right side while on (the output the chain plays on)
  property string note: ""                // a message that replaces the right side (a failed write, no device)
  property bool noteWarn: false
  property string applyState: ""
  property string applyMsg: ""
  signal toggled()
  signal retry()
  readonly property real rowH: card ? Math.max(46, tog.pillH + 16) : 34
  readonly property real hintH: 22
  readonly property real blockH: rowH + hintH
  readonly property string offText: Th.t("Off: sound goes straight to %1").replace("%1", m.device)
  readonly property string hintText: Th.t("Turn it on to use the equaliser and presets")
  height: blockH
  Rectangle {
    id: row
    width: m.width; height: m.rowH; radius: 14
    visible: m.card
    color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
  }
  Item {
    width: m.width; height: m.rowH
    Tog { accName: Th.t("Rigset Output"); id: tog; x: m.card ? 16 : 0; y: m.card ? (m.rowH - height) / 2 : 6; on: m.on; tone: m.tone; enabled: m.canToggle
      applyState: m.applyState; applyMsg: m.applyMsg; onRetry: m.retry(); onToggled: m.toggled() }
    PText { visible: m.applyState !== "failed"; x: (m.card ? 66 : 50); y: m.card ? 14 : 8; text: Th.t("Rigset Output"); color: m.on ? Th.fg : Th.mu; px: 13; font.weight: Font.Normal }
    PText { visible: m.applyState !== "failed"; x: (m.card ? 66 : 50) + 130; y: m.card ? 15 : 9; width: parent.width - x - (m.card ? 20 : 0)
      horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; font.weight: Font.Normal; px: 12
      color: m.note !== "" && m.noteWarn ? Th.warn : Th.dim
      text: m.note !== "" ? m.note : (m.on ? m.onText : m.offText) }
  }
  PText { visible: !m.on; x: m.card ? 16 : 0; y: m.rowH + 6; width: parent.width - x; text: m.hintText; color: Th.dim; px: 12; font.weight: Font.Normal; elide: Text.ElideRight }
}
