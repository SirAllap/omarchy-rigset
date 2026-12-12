import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// Base of every control row of the shared kit (KitSegRow, KitSliderRow, KitToggleRow, KitStagePicker, KitRuler, KitEq).
// ONE state model for every device and every control: state is one of
//   idle | applying | saved | failed | disabled | absent
// The page only passes values and a write function. No device name lives in the kit.
//   key       names the control in ap (also the name the write function receives)
//   ap        the page's ApplyState (one per page; shared, owned by the applying-state work)
//   write     function(name, value, done) -> true when it took the write, false when it refused it; done(ok, message) when the device answered
//   disabled  the control is there but cannot be used now (dimmed, clicks ignored)
//   absent    the device does not have this feature: nothing is drawn, no gap in a Column
Item {
  id: r
  property string label: ""
  property string key: ""
  property var ap: null
  property var write: null
  property bool disabled: false
  property bool absent: false
  property bool wide: false              // true: no label, the control takes the whole 600 px (rulers, pickers, boxes)
  property real rowHeight: FrameMetrics.rowH
  property int index: -1                 // >= 0: on the shared 50 px pitch by itself (outside a Column)
  default property alias control: slot.data
  readonly property string mark: ap && key !== "" ? ap.state(key) : ""
  readonly property string markMsg: ap && key !== "" ? ap.msg(key) : ""
  readonly property string state: absent ? "absent" : (disabled ? "disabled" : (mark !== "" ? mark : "idle"))
  // a click, a drag release, a key: ignored when disabled or absent
  function send(v) {
    if (disabled || absent || !ap || !write) return false
    return KF.send(ap, key, function (val, done) { return r.write(r.key, val, done) }, v)
  }
  function retry() { if (ap) ap.retry(key) }
  visible: !absent
  Binding on y { when: r.index >= 0; value: FrameMetrics.row(r.index) }
  width: 600; height: rowHeight + note.height
  PText { visible: !r.wide; y: 8; width: FrameMetrics.labelW; text: r.label; color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
  Item { id: slot; x: r.wide ? 0 : FrameMetrics.ctlX; width: r.width - x; height: r.rowHeight; opacity: r.disabled ? 0.4 : 1 }
  // the failed message: its own line under the row, in the flow (the row grows, nothing is covered)
  ApplyNote { id: note; y: r.rowHeight; width: r.width; state: r.mark; message: r.markMsg; onRetry: r.retry() }
}
