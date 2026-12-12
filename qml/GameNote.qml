import QtQuick
import Quickshell.Io
import "../js/gamenote.js" as GN

// The one notice for a game gaining or losing focus, for every device that changed (the PRO X game profile and the BCORNE game layout).
// Store says what the PRO X did (proxGame), rigset-appwatch's state file says what the BCORNE did (bcorne-game.json, with "busy" while it writes).
// A short wait lets the second device report; a busy device holds the note back (5 s at most). Shown once, through the profile OSD.
Item {
  id: gn
  property var store: null
  property string stateDir: ""
  property var tr: function(s) { return s }
  property var s: GN.create()
  signal note(bool on, string title, string detail)

  function proxChanged(on) { GN.onProx(s, on); wait.restart() }
  function bcDoc(doc) {
    const had = GN.pending(s)
    GN.onBc(s, doc)
    if (GN.pending(s) && (!had || !s.bcBusy)) wait.restart()
    if (s.bcBusy && GN.pending(s)) cap.start()
  }
  function flush(waitedOut) {
    if (!GN.ready(s, waitedOut)) return
    cap.stop()
    const n = GN.take(s, tr)
    gn.note(n.on, n.title, n.detail)
  }
  Timer { id: wait; interval: 200; onTriggered: gn.flush(false) }
  Timer { id: cap; interval: 5000; onTriggered: gn.flush(true) }

  Connections { target: gn.store; function onGameNote(on) { gn.proxChanged(on) } }
  FileView {
    path: gn.stateDir + "/bcorne-game.json"; watchChanges: true; printErrors: false
    onFileChanged: reload()
    onLoaded: { let o = null; try { o = JSON.parse(text()) } catch (x) { o = null } gn.bcDoc(o) }
  }
}
