import QtQuick
import qs.Commons
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Io
import "../js/micannounce.js" as MA

// Mic mute, on screen with the panel closed. Mute: a red bubble says "Mic muted"; unmute: a green one says
// "Mic live". Both leave after the usual hold, nothing stays on screen.
// Source: the Yeti level file (yeti-level.json, written by the guard's probe or analyser while the Yeti is connected): PC mute (ALSA switch off) or the
// front-knob mute (exact digital silence, verdict "silent"). The same stream gives the level meter and the dB;
// a stale sample shows neither. No data for 4 s while muted: the state drops quietly.
PanelWindow {
  id: win
  required property var store
  readonly property var focusedScreen: {
    const n = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : ""
    const list = Quickshell.screens
    for (let i = 0; i < list.length; i++) if (list[i].name === n) return list[i]
    return list.length ? list[0] : null
  }
  screen: focusedScreen
  visible: badge.active
  color: "transparent"
  exclusionMode: ExclusionMode.Ignore
  implicitWidth: 480
  implicitHeight: 196
  anchors.bottom: true
  mask: Region {}
  WlrLayershell.namespace: "sirallap-rigset-micmute"
  WlrLayershell.layer: WlrLayer.Overlay
  WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

  // ---- state from the level stream
  property bool muted: false
  property string why: ""          // "knob" | "pc"
  property real lastRx: 0
  property var db: null            // held peak of the live mic, dBFS; null = not measured
  property var bars: []            // last five peaks, 0..1
  function onLevel(line) {
    let o
    try { o = JSON.parse(line) } catch (x) { return }
    if (!o || !o.ok) return
    // a leftover file from an earlier session (the analyser is not running) must not raise a mute bubble at shell start
    if (typeof o.ts === "number" && Date.now() / 1000 - o.ts > 4) return
    if (MA.warmup(o)) return          // a freshly started analyser: not a state change
    lastRx = Date.now()
    const pc = !!o.alsa && o.alsa.on === false
    const knob = o.verdict === "silent"
    // the origin stays while the red bubble is on screen
    if (pc || knob) why = pc ? "pc" : "knob"
    const fresh = !pc && !knob && Date.now() / 1000 - o.ts < 4 && typeof o.peak_db === "number"
    db = fresh ? Math.round(typeof o.hold_db === "number" ? o.hold_db : o.peak_db) : null
    // dB shown <=> exactly five bars: older slots not measured yet stay 0 (drawn at the minimum height);
    // no fresh sample = no dB and no bars. Speech peaks sit at -35..-6 dBFS, so -54..-6 maps to 0..1.
    bars = fresh ? [0, 0, 0, 0].concat(bars).slice(-4).concat(Math.max(0, Math.min(1, (o.peak_db + 54) / 48))).slice(-5) : []
    setMuted(pc || knob)
  }
  // what the bubble last said lives here only (js/micannounce.js): panel opens, page switches and the page analyser
  // re-reading the same state never raise it again
  property var ann: MA.init()
  // The level file is written while a Yeti is connected, by `yeti-ctl guard`: a cheap probe (16 kHz, exact zeros only) when nobody
  // records, the full analyser when an app does. The knob mute is internal to the mic and visible only as digital zeros, so it
  // shows with the panel closed and nobody recording. Yeti unplugged: nothing runs. The guard sleeps on pactl subscribe.
  Process {
    id: guardProc
    running: true
    command: [Th.helper("yeti-ctl"), "guard"]
    onExited: guardT.restart()
  }
  Timer { id: guardT; interval: 1000; onTriggered: guardProc.running = true }
  FileView {
    path: Th.stateDir + "/yeti-level.json"
    watchChanges: true; printErrors: false
    onFileChanged: reload()
    onLoaded: win.onLevel(text().trim())
  }
  // stale-sample check: only ticks while the mic is muted
  Timer { interval: 1000; repeat: true; running: win.muted; onTriggered: if (win.muted && Date.now() - win.lastRx > 4000) win.setMuted(false, true) }

  function setMuted(m, quiet) {
    if (quiet) {
      if (!muted) return
      ann = MA.stale(ann)
      muted = false
      if (store) store.micMuted = false
      return
    }
    const r = MA.step(ann, { verdict: m ? "silent" : "live", mode: "probe" })
    ann = r.st
    if (m !== muted) { muted = m; if (store) store.micMuted = m }
    if (r.bubble !== null) badge.showMic(r.bubble)
  }

  ToastBadge {
    id: badge
    x: 0; y: 0; width: parent.width; height: 112
    showDpi: false
    micSubMuted: "Yeti Nano · " + (win.why === "pc" ? Th.t("from the PC") : Th.t("from the knob"))
    micSubLive: win.db === null ? "Yeti Nano" : "Yeti Nano · " + String(win.db).replace("-", "\u2212") + " dB"
    micBars: win.bars
  }
}
