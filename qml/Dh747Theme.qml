pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons as Commons

// DH747 BCORNE colour source (same model as Q3Theme). "Follow theme" on: the board's colour follows the Omarchy accent on
// every theme change (hue from the accent, saturation from the user). Off: nothing happens on its own. The user turns it
// on from the Lighting tab; that switch is the user action that allows the later writes. Lives while the bar widget lives,
// so it also follows a theme change made with the panel closed.
Singleton {
  id: q
  property bool follow: false
  property int sat: 255
  // the Normal lighting colour the board really has (0..255, -1 unknown): the UI colour of Normal mode. Never taken from the board while it
  // runs the Gaming rainbow; kept in the same file so the All tile has it at startup.
  property int hue: -1
  property int nSat: 255
  property bool ready: false
  signal applied(var r)
  signal failed(string msg)
  property bool busy: false
  property bool again: false

  function hueOf(c) {
    c = Qt.color(c)
    const mx = Math.max(c.r, c.g, c.b), mn = Math.min(c.r, c.g, c.b), d = mx - mn
    if (d <= 0) return 0
    let h = mx === c.r ? ((c.g - c.b) / d) % 6 : (mx === c.g ? (c.b - c.r) / d + 2 : (c.r - c.g) / d + 4)
    h = h * 60; if (h < 0) h += 360
    return Math.round(h / 360 * 255) % 256
  }
  function setFollow(on) { follow = on; store(); if (on) apply() }
  function store() { file.setText(JSON.stringify({ follow: follow, sat: sat, hue: hue, nSat: nSat })) }
  // what a board read said: only a lit, non-Gaming read is the Normal colour
  function noteBoard(effect, h, s) {
    if (FxState.bcGame || effect === undefined || effect < 1 || h === undefined || h < 0) return
    if (h === hue && s === nSat) return
    hue = h; nSat = s; store()
  }
  function apply() {
    if (!follow) return
    if (FxState.bcGame) { again = true; return }      // Gaming owns the LEDs (rainbow): the new accent is written when the game closes
    if (busy) { again = true; return }
    const a = Qt.color(Commons.Color.accent)
    const grey = Math.max(a.r, a.g, a.b) - Math.min(a.r, a.g, a.b) < 0.08   // a grey accent has no hue: white, not red
    busy = true
    hq.run(["set", "color", hueOf(a) + "," + (grey ? 0 : sat)], function(r) {
      busy = false
      if (r && r.ok) q.applied(r); else q.failed(Th.err(r || {}))
      if (again) { again = false; apply() }
    }, { write: true })
  }

  HelperQueue { id: hq; helper: Th.helper("dh747-bcorne-ctl"); timeout: 20000 }
  FileView {
    id: file
    path: Th.stateDir + "/dh747-bcorne-theme.json"
    printErrors: false
    onLoaded: { try { const o = JSON.parse(text()); q.follow = !!o.follow; if (o.sat !== undefined) q.sat = o.sat; if (o.hue !== undefined) q.hue = o.hue; if (o.nSat !== undefined) q.nSat = o.nSat } catch (e) {} q.ready = true }
    onLoadFailed: q.ready = true
  }
  Connections { target: FxState; function onBcGameChanged() { if (!FxState.bcGame && q.follow && q.again) { q.again = false; q.apply() } } }
  // a theme switch re-tints the accent (sometimes in a few steps): wait for it to settle
  Connections { target: Commons.Color; function onAccentChanged() { if (q.ready && q.follow) settle.restart() } }
  Timer { id: settle; interval: 600; onTriggered: q.apply() }
}
