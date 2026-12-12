pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons as Commons

// Q3 colour source. "Theme": the RGB colour follows the Omarchy accent on every theme
// change (hue from the Omarchy accent, saturation from the user), written live to the
// keyboard (never saved to its memory by itself: only the Save button does that). "Manual": nothing happens on its own. Lives while the bar widget lives, so
// it also follows a theme change made with the panel closed.
Singleton {
  id: q
  property bool follow: false
  property int sat: 255           // 0..255, the user's saturation for theme colours
  property bool ready: false
  signal applied(var lighting)
  signal failed(string msg)
  property bool busy: false      // a colour write is running; one more asked meanwhile runs right after (latest wins)
  property bool again: false
  readonly property string helper: Th.helper("q3-ctl")

  function hueOf(c) {
    c = Qt.color(c)
    const mx = Math.max(c.r, c.g, c.b), mn = Math.min(c.r, c.g, c.b), d = mx - mn
    if (d <= 0) return 0
    let h = mx === c.r ? ((c.g - c.b) / d) % 6 : (mx === c.g ? (c.b - c.r) / d + 2 : (c.r - c.g) / d + 4)
    h = h * 60; if (h < 0) h += 360
    return Math.round(h / 360 * 255) % 256
  }
  function setFollow(on) { follow = on; store(); if (on) apply() }
  function setSat(v) { sat = Math.max(0, Math.min(255, Math.round(v))); store(); if (follow) apply() }
  function store() { file.setText(JSON.stringify({ follow: follow, sat: sat })) }
  function apply() {
    if (!follow) return
    if (busy) { again = true; return }
    // a grey accent has no hue: keep it white instead of turning it red at full saturation
    const a = Qt.color(Commons.Color.accent)
    const grey = Math.max(a.r, a.g, a.b) - Math.min(a.r, a.g, a.b) < 0.08
    busy = true
    // the shared q3-ctl lane (warm process, one request at a time with the page's own writes)
    hq.run(["light", "color", String(hueOf(a)), String(grey ? 0 : sat)], function(r) {
      busy = false
      if (r && r.ok) q.applied(r.lighting); else q.failed(Th.err(r || {}))
      if (again) { again = false; apply() }
    }, { write: true })
  }

  HelperQueue { id: hq; helper: q.helper }
  FileView {
    id: file
    path: Th.stateDir + "/q3-theme.json"
    printErrors: false
    onLoaded: { try { const o = JSON.parse(text()); q.follow = !!o.follow; if (o.sat !== undefined) q.sat = o.sat } catch (e) {} q.ready = true; if (q.follow) q.apply() }
    onLoadFailed: q.ready = true
  }
  // a theme switch re-tints Th.c (sometimes in a few steps): wait for it to settle
  Connections { target: Commons.Color; function onAccentChanged() { if (q.ready && q.follow) settle.restart() } }
  Timer { id: settle; interval: 600; onTriggered: q.apply() }
}
