import QtQuick
import qs.Commons

// Labelled switch. value is 0/1 (or a bool); the page writes 0 or 1.
// inline: the label sits right of the switch (the layout of the headphone pages) instead of in the label column.
KitRow {
  id: r
  property var value: 0
  property color tone: Th.neutral
  property int pick: -1
  property bool inline: false
  readonly property bool isOn: pick >= 0 ? pick === 1 : !!value
  onMarkChanged: if (mark === "" || mark === "failed") pick = -1
  wide: inline
  rowHeight: inline ? 46 : FrameMetrics.rowH
  PText { visible: r.inline; x: 50; y: 8; text: r.label; color: r.isOn ? Th.fg : Th.mu; px: 13; font.weight: Font.Normal }
  Tog {
    accName: r.label; x: 0; y: 6; on: r.isOn; tone: r.tone
    applyState: r.mark; applyMsg: r.markMsg; onRetry: r.retry()
    onToggled: { const next = r.isOn ? 0 : 1; if (!r.disabled && r.send(next)) r.pick = next }
  }
}
