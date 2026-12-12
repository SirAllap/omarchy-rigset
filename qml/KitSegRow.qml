import QtQuick
import qs.Commons

// Labelled segmented control (modes, rates, presets). The page passes model (labels), values (what it writes), value (what the device has now).
KitRow {
  id: r
  property var model: []
  property var values: []
  property var value
  property int pick: -1                  // the picked cell shows at once; it clears when the write ends
  onMarkChanged: if (mark === "" || mark === "failed") pick = -1
  Seg {
    accName: r.label; model: r.model; index: r.pick >= 0 ? r.pick : r.values.indexOf(r.value); locked: r.disabled
    applyState: r.mark; applyMsg: r.markMsg; onRetry: r.retry()
    onPicked: function(i) { if (r.send(r.values[i])) r.pick = i }
  }
}
