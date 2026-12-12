import QtQuick
import Quickshell.Io
import qs.Commons

// The running windows for an "Add a game from a running window" picker, and their icons (rigset-ctl icon, no HID).
// scan() reads `hyprctl -j clients`; windows = [{ pid, cls, name, sub, title, ws }], winIcons = { class: icon file }.
Item {
  id: ws
  property var windows: []
  property var winIcons: ({})
  property var iconQ: []
  property var iconJob: null
  readonly property string helper: Th.helper("rigset-ctl")

  function scan() { clientsProc.running = true }
  function pretty(cls, title) {
    if (/^steam_(proton|app)/i.test(cls) && title) return title
    return cls.charAt(0).toUpperCase() + cls.slice(1)
  }
  function parse(text) { try { return JSON.parse(String(text)) } catch (e) { return null } }
  function nextIcon() {
    if (iconProc.running || iconQ.length === 0) return
    iconJob = iconQ[0]; iconQ = iconQ.slice(1)
    iconProc.command = [helper, "icon", iconJob.cls, String(iconJob.pid), iconJob.title]
    iconProc.running = true
  }
  Process {
    id: iconProc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      const r = ws.parse(text), j = ws.iconJob
      ws.iconJob = null
      if (r && r.ok && r.path && j) { const w = Object.assign({}, ws.winIcons); w[j.cls] = r.path; ws.winIcons = w }
      ws.nextIcon()
    } }
  }
  Process {
    id: clientsProc
    command: ["hyprctl", "-j", "clients"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        const list = ws.parse(text)
        if (!Array.isArray(list)) return
        const seen = {}, out = []
        for (let i = 0; i < list.length && out.length < 12; i++) {
          const c = list[i]
          const cls = String(c["class"] || "").slice(0, 80)
          if (!cls || seen[cls] || !c.mapped) continue
          if (cls.toLowerCase() === "quickshell" || cls.toLowerCase().indexOf("omarchy") === 0) continue   // the shell itself is never a game
          seen[cls] = true
          const t = String(c.title || "").slice(0, 40)
          out.push({ pid: Number(c.pid) || 0, cls: cls, name: ws.pretty(cls, t), sub: cls, title: t, ws: c.workspace ? (Number(c.workspace.id) || 0) : 0 })
        }
        ws.windows = out
        for (let k = 0; k < out.length; k++) if (!ws.winIcons[out[k].cls]) ws.iconQ = ws.iconQ.concat([{ cls: out[k].cls, pid: out[k].pid, title: out[k].title }])
        ws.nextIcon()
      }
    }
  }
}
