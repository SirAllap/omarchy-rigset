import QtQuick
import qs.Commons

// Idle motion of one PRO X profile: ModeBackdrop with the profile's own colours and the Gaming switch sweep.
// It lives outside the clipped background layers so a moving frame never re-renders them.
Item {
  id: am
  width: 1128
  height: 748
  property int prof: 0
  property real burstP: 0
  property bool bursting: false
  readonly property bool lite: Th.light
  readonly property bool live: bd.running

  function play() {
    if (bd.reduced || prof !== 1) return
    bursting = true
    burstP = 0
    burstAnim.restart()
    burstEnd.restart()
  }
  NumberAnimation { id: burstAnim; target: am; property: "burstP"; from: 0; to: 1; duration: 450; easing.type: Easing.Linear }
  Timer { id: burstEnd; interval: 500; onTriggered: am.bursting = false }

  ModeBackdrop {
    id: bd
    anchors.fill: parent
    kind: ["desktop", "gaming", "precision", "speed"][Math.max(0, Math.min(3, am.prof))]
    burst: am.bursting ? am.burstP : -1
    tone: am.prof === 0 ? (am.lite ? "#3a5fd0" : "#7aa2f7") : am.prof === 1 ? (am.lite ? "#7c3aed" : "#a970ff") : am.prof === 2 ? (am.lite ? "#0a85b8" : "#3ee0ff") : (am.lite ? "#a8690c" : "#ffd84a")
    c2: am.lite ? "#1d9c88" : "#5ee2c8"
    c3: am.lite ? "#1d7fb0" : "#4fb8e8"
  }
}
