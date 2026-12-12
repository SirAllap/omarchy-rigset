import QtQuick
import qs.Commons

// Two-click confirm for a risky button. First press() arms it (armed = true, so the button can say
// "Click again to confirm"); a second press() inside `ms` fires confirmed(); otherwise it disarms by itself.
Item {
  id: arm
  property int ms: Th.confirmMs
  readonly property bool armed: _armed
  property bool _armed: false
  signal confirmed()

  function press() {
    if (_armed) { _armed = false; timer.stop(); confirmed() }
    else { _armed = true; timer.restart() }
  }
  function reset() { _armed = false; timer.stop() }

  visible: false; width: 0; height: 0
  Timer { id: timer; interval: arm.ms; onTriggered: arm._armed = false }
}
