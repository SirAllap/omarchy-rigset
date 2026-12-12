pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Per-keyboard system layout (Hyprland, never the keyboard). Choices live in
// ~/.local/state/io.github.sirallap.rigset/kb-layouts.json and are re-applied when the shell starts.
Singleton {
  id: k
  property string global: "us"
  property var choices: ({})
  readonly property string helper: Th.helper("kb-layout")
  readonly property var options: [ { c: "system", n: "System" }, { c: "us", n: "English (US)" }, { c: "es", n: "Spanish" } ]
  function choice(m) { return choices[m] || "system" }
  function set(m, c) { const x = Object.assign({}, choices); x[m] = c; choices = x; run([helper, "set", m, c]) }
  function run(cmd) { if (proc.running) queue.push(cmd); else { proc.command = cmd; proc.running = true } }
  property var queue: []
  Process {
    id: proc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { const l = String(text).trim().split("\n"); const r = JSON.parse(l[l.length - 1]); if (r.ok && r.choices) { k.choices = r.choices; k.global = r.global } } catch (e) {}
        if (k.queue.length) { const c = k.queue.shift(); proc.command = c; proc.running = true }
      }
    }
  }
  Component.onCompleted: { run([helper, "apply"]); run([helper, "get"]) }
}
