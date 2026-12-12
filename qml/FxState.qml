pragma Singleton
import QtQuick
import Quickshell.Io
import "../js/modetone.js" as MT

// Last known look of each device's backdrop (DeviceFx params), published by its page
// through DeviceFrame and read by AllHome.info() for the tiles. Nothing is polled:
// a device with no entry yet gets a calm default.
QtObject {
  id: st
  property var map: ({})
  property var sig: ({})

  // Output level of the Bluetooth headphone sink (helpers/sink-level: PipeWire monitor of the sink, ~12 lines/s).
  // One process serves every headphone backdrop (tile and page); it runs only while one of them is drawing.
  property int audioUsers: 0
  property real sinkLevel: -1                          // 0..1; -1 = no sink / no data
  property var sinkBands: [0, 0, 0, 0, 0, 0, 0, 0]
  property string sinkName: ""                         // the Bluetooth sink being read
  property bool sinkActive: false                      // it is the default sink and a stream plays on it
  property double sinkRx: 0
  function audioUse(on) { st.audioUsers = Math.max(0, st.audioUsers + (on ? 1 : -1)) }
  readonly property Process sinkProc: Process {
    running: st.audioUsers > 0
    command: [Th.helper("sink-level")]
    stdout: SplitParser {
      onRead: function(line) {
        let o
        try { o = JSON.parse(line) } catch (x) { return }
        st.sinkRx = Date.now()
        if (!o || !o.ok) { st.sinkLevel = -1; st.sinkActive = false; st.sinkName = ""; return }
        st.sinkName = o.sink || ""
        st.sinkActive = !!o.active
        st.sinkLevel = o.level
        st.sinkBands = o.bands
      }
    }
    onRunningChanged: if (!running) { st.sinkLevel = -1; st.sinkActive = false }
  }
  // a stalled reader (sink gone, process hung) must not freeze the bars
  readonly property Timer sinkStale: Timer {
    running: st.audioUsers > 0; interval: 1500; repeat: true
    onTriggered: if (Date.now() - st.sinkRx > 3000) { st.sinkLevel = -1; st.sinkActive = false }
  }
  // The sink the user chose for sound (default sink; the chain's target when Rigset Output is on), re-read every second
  // by `audio-ctl status` while a screen that shows the "Sound here" marker is open (outUse).
  property string outSink: ""
  property int outUsers: 0
  function outUse(on) { st.outUsers = Math.max(0, st.outUsers + (on ? 1 : -1)) }
  readonly property Process outProc: Process {
    command: [Th.helper("audio-ctl"), "status"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      let o = null
      try { o = JSON.parse(text) } catch (x) { o = null }
      if (o && o.ok !== false) st.outSink = MT.outputSink(o)
    } }
  }
  readonly property Timer outPoll: Timer {
    running: st.outUsers > 0; interval: 1000; repeat: true; triggeredOnStart: true
    onTriggered: if (!st.outProc.running) st.outProc.running = true
  }
  // DH747 BCORNE has two modes, Normal (0) and Gaming (1): Gaming while rigset-appwatch has the game layout on the board
  // (its state file bcorne-game.json). Page, tile and tip read this one value (Th.bcorneTone).
  property bool bcGame: false
  readonly property FileView bcFile: FileView {
    path: Th.stateDir + "/bcorne-game.json"; watchChanges: true; printErrors: false
    onFileChanged: reload()
    onLoaded: { let o = null; try { o = JSON.parse(text()) } catch (x) { o = null } st.bcGame = !!o && o.applied === true }
    onLoadFailed: st.bcGame = false
  }
  // the file does not exist before the watcher's first run, and a missing file cannot be watched
  readonly property Timer bcWait: Timer { running: !st.bcFile.loaded; interval: 30000; repeat: true; onTriggered: st.bcFile.reload() }
  function get(id) { return st.map[id] || null }
  // add to what is known (the startup probe knows only the mode; the page later adds the look)
  function merge(id, patch) { put(id, Object.assign({}, st.map[id] || {}, patch)) }
  function put(id, o) {
    const s = JSON.stringify(o)
    if (st.sig[id] === s) return
    st.sig[id] = s
    const m = Object.assign({}, st.map)
    m[id] = o
    st.map = m
  }
}
