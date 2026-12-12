import QtQuick
import Quickshell.Io
import "../js/modetone.js" as MT

// Passive device list: reads /proc/bus/input/devices once per scan (panel open),
// never opens a hidraw node. Interfaces of one physical device are grouped by
// name without the interface suffix. Receiver-paired Logitech devices are
// hidden: they cannot be told online from switched off without talking to them.
// A device is in the list only while it is there NOW: USB present, Bluetooth connected, or (the receiver mouse, whose
// input node stays when it is switched off) answering the HID++ ping: that one comes from the Store through proxOn.
// Nothing is listed because it is built in or was seen before.
Item {
  id: d
  property var list: []
  property bool proxOn: false
  property string proxName: "Logitech PRO X"
  property string lastText: ""
  onProxOnChanged: { const nl = d.parseDevices(lastText); if (JSON.stringify(nl) !== JSON.stringify(d.list)) d.list = nl }
  readonly property var live: list   // the list only ever holds what is there now (kept for the callers that read .live)
  signal scanned()
  // the one device table (helpers/devices.json), the same file the Python helpers read
  property var table: ({})
  FileView {
    path: Th.helper("devices.json")
    printErrors: false
    onLoaded: { try { d.table = JSON.parse(text()); if (d.watch) d.scan() } catch (e) {} }
  }
  readonly property string logiVid: String((table.logitech || {}).vid || "").toLowerCase()
  readonly property string q3Vid: String((table.keychron_q3 || {}).vid || "").toLowerCase()
  readonly property var q3Pids: ((table.keychron_q3 || {}).pids || []).map(p => String(p).toLowerCase())
  readonly property var q3NameRe: new RegExp((table.keychron_q3 || {}).name_re || "(?!)", "i")

  function slug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") }

  function parseDevices(text) {
    const parts = String(text).split("\n@@@\n")
    text = parts[0]
    const audio = parts.length > 1 ? parts[1] : null
    // power.sh: kernel power_supply + UPower cache, read only (never the device)
    const bats = []
    for (const l of String(parts.length > 2 ? parts[2] : "").split("\n")) {
      const f = l.split("|")
      if (f.length < 5 || f[0] !== "PS" || !f[1]) continue
      const st = f[2].toLowerCase()
      bats.push({ model: f[1].trim(), pct: f[3] === "" ? -1 : parseInt(f[3]), level: f[4].trim(),
                  state: /^charging$/.test(st) ? "charging" : (/^(full|fully-charged|not charging)$/.test(st) ? "full" : "battery") })
    }
    function batFor(n) { for (const b of bats) if (n.indexOf(b.model) >= 0 || b.model.indexOf(n) >= 0) return b; return null }
    const groups = {}
    const order = []
    for (const blk of String(text).split(/\n\s*\n/)) {
      const vm = /Vendor=([0-9a-f]{4})/i.exec(blk)
      if (!vm) continue
      const v = vm[1].toLowerCase()
      if (v !== logiVid && v !== q3Vid) continue
      const nm = /^N: Name="(.*)"$/m.exec(blk)
      if (!nm || /receiver/i.test(nm[1])) continue
      const name = nm[1].replace(/\s+(Mouse|Keyboard|System Control|Consumer Control)$/i, "").replace(/^(\w+) \1\b/, "$1")
      const ph = /^P: Phys=(.*)$/m.exec(blk)
      const g = groups[name] || (groups[name] = { name: name, vendor: v, pid: "", n: 0, mouse: false, receiver: false, bt: false })
      g.n++
      if (/Bus=0005/.test(blk)) g.bt = true
      const pm = /Product=([0-9a-f]{4})/i.exec(blk)
      if (pm) g.pid = pm[1].toLowerCase()
      if (!order.includes(name)) order.push(name)
      if (/Handlers=.*\bmouse\d+/.test(blk)) g.mouse = true
      if (ph && /\/input\d+:\d+$/.test(ph[1])) g.receiver = true
    }
    // A Logitech BLE mouse that no hid-logitech driver claimed (hid-generic) has a hidraw node but no input device, and
    // its HID_ID is 0005:00000000:00000000: it is only listed by the hidraw uevent name (part 7, read only)
    for (const blk of String(parts.length > 6 ? parts[6] : "").split(/\n\s*\n/)) {
      const hm = /^HID_ID=0*5:0*(?:46d)?:/im.exec(blk)
      const hn = /^HID_NAME=(MX (?:Master|Keys|Anywhere).*?)\s*$/m.exec(blk)
      if (!hm || !hn || groups[hn[1]]) continue
      const mouse = /^MX (Master|Anywhere)/.test(hn[1])
      groups[hn[1]] = { name: hn[1], vendor: logiVid, pid: mouse ? String((table.logitech.master || {}).pid || "").toLowerCase() : "", n: 1, mouse: mouse, receiver: false, bt: true }
      order.push(hn[1])
    }
    const out = []
    for (const n of order) {
      const g = groups[n]
      // paired through a receiver: hidden. The G PRO is added below, only while the Store says it answers
      if (g.receiver || /PRO X/i.test(n)) continue
      const mic = /microphone|yeti|\bmic\b/i.test(n)
      // Keychron Q3 with the knob (QMK keychron/q3 ansi_encoder 0x0121, iso_encoder 0x0123)
      const knob = g.vendor === q3Vid && q3Pids.indexOf(g.pid) >= 0 && q3NameRe.test(n)
      const short = (knob ? n + " Knob" : n).replace(/^(Logitech|Keychron|Blue Microphones) /i, "").replace(/^MX Keys M Mac$/i, "MX Keys Mini").replace(/^Wireless Mouse /i, "")
      let isDefault = false, viaVoice = false
      if (mic && audio !== null) {
        // a USB microphone counts only while PipeWire exposes it as an input source
        const src = sourceSection(audio).filter(l => l.indexOf(short) >= 0 && /\[vol:/.test(l))
        if (!src.length) continue
        isDefault = src.some(l => /^[\s\u2502\u251c\u2514\u2500]*\*/.test(l))
        // the Yeti reaches apps through the Rigset Voice filter: that node being the default means the Yeti is in use
        if (!isDefault && /yeti/i.test(n)) viaVoice = /DEFSRC=rigset_voice/.test(audio)
      }
      const kbd = !mic && (/keychron|\bK\d{3}\b|keys/i.test(n) || !g.mouse)
      const bat = batFor(n)
      out.push({ id: slug(n), name: (knob ? n + " Knob" : n).replace(/MX Keys M Mac$/i, "MX Keys Mini").replace(/Wireless Mouse /i, ""), short: short, vendor: g.vendor,
                 kind: mic ? "mic" : (kbd ? "keyboard" : "mouse"), link: g.receiver ? "receiver" : (g.bt ? "bluetooth" : "usb"), detected: true, isDefault: isDefault, viaVoice: viaVoice, vid: g.vendor, pid: g.pid, nIf: g.n,
                 power: bat })
    }
    // Sony headphones over Bluetooth: xm4-ctl detect (BlueZ only, the channel stays closed). A connect or disconnect
    // raises a bluetooth udev event, which rescans (see the monitor below)
    let hp = []
    try { hp = (JSON.parse(String(parts.length > 3 ? parts[3] : "{}").trim() || "{}").devices) || [] } catch (x) { hp = [] }
    for (const h of hp) {
      const xm = /WH-1000XM4/i.test(h.name)
      out.push({ id: xm ? "xm4" : slug(h.name), name: h.name, short: xm ? "XM4" : h.name.replace(/^WH-/, ""), kind: "headphones", link: "bluetooth", detected: true, address: h.address,
                 power: h.battery >= 0 ? { model: h.name, pct: h.battery, level: "", state: "battery" } : null })
    }
    // HUAWEI FreeBuds Pro: huawei-freebuds-pro-ctl detect (BlueZ only, the channel stays closed). Off = no entry = no tile, no page.
    let fbp = null
    try { fbp = JSON.parse(String(parts.length > 7 ? parts[7] : "{}").trim() || "{}") } catch (x) { fbp = null }
    if (fbp && fbp.found) out.push({ id: "huawei-freebuds-pro", name: "HUAWEI FreeBuds Pro", short: "FreeBuds Pro", kind: "headphones", link: "bluetooth", detected: true, address: fbp.address,
                                     power: fbp.battery >= 0 ? { model: "HUAWEI FreeBuds Pro", pct: fbp.battery, level: "", state: "battery" } : null })
    // DH747 BCORNE (Vial split keyboard): dh747-bcorne-ctl detect (sysfs only, the keyboard is never opened). Off = no entry = no tile, no page.
    let bc = null
    try { bc = JSON.parse(String(parts.length > 9 ? parts[9] : "{}").trim() || "{}") } catch (x) { bc = null }
    if (bc && bc.found) out.push({ id: "dh747-bcorne", name: "DH747 BCORNE", short: "BCORNE", kind: "keyboard", link: "usb", detected: true, vid: "6401", pid: "45d4" })
    // headphones the registry knows (read only, no Sony channel): rigset-ctl registry live
    let rg = []
    try { rg = (JSON.parse(String(parts.length > 4 ? parts[4] : "{}").trim() || "{}").devices) || [] } catch (x) { rg = [] }
    for (const h of rg) {
      if (out.some(e => e.address === h.address)) continue
      out.push({ id: h.id, name: MT.cleanName(h.name, d.table), short: h.name.replace(/^LE_/, "").replace(/^ATH-/, ""), kind: "headphones", link: "bluetooth", detected: true, address: h.address,
                 power: h.battery >= 0 ? { model: h.name, pct: h.battery, level: "", state: "battery" } : null })
    }
    // the MSI monitor on the DDC bus (monitor-ctl detect, read only)
    let mo = null
    try { mo = JSON.parse(String(parts.length > 5 ? parts[5] : "{}").trim() || "{}") } catch (x) { mo = null }
    if (mo && mo.found) out.push({ id: "monitor", name: String(mo.model || "MPG321UX OLED").replace(/^MPG/, "MSI MPG "), short: "MPG 321UX", kind: "monitor", link: "display", detected: true, bus: mo.bus, brightness: mo.brightness === undefined ? -2 : mo.brightness, usb: !!mo.usb })
    if (proxOn) out.push({ id: "prox", name: proxName, short: /PRO X/i.test(proxName) ? "PRO X" : proxName.replace(/^Logitech /i, ""), kind: "mouse", link: "receiver", detected: true })
    const rank = { mouse: 0, keyboard: 1, mic: 2, headphones: 3, monitor: 4 }
    out.sort(function(a, b) { return (rank[a.kind] - rank[b.kind]) || (a.id === "prox" ? -1 : (b.id === "prox" ? 1 : 0)) })
    return out
  }

  // lines of the Audio > Sources block of wpctl status
  function sourceSection(audio) {
    const out = []
    let on = false
    for (const l of audio.split("\n")) {
      if (/Sources:/.test(l)) { on = true; continue }
      if (/Filters:|Streams:|Sinks:|Devices:/.test(l)) on = false
      if (on) out.push(l)
    }
    return out
  }

  // `rigset-setup check`: what each device still needs on this host (read only), by setup id
  property var setup: ({})
  function takeSetup(text) {
    const parts = String(text).split("\n@@@\n")
    let m = ({})
    try { for (const e of (JSON.parse(String(parts.length > 8 ? parts[8] : "{}").trim() || "{}").devices || [])) m[e.device] = e } catch (x) { m = ({}) }
    if (JSON.stringify(m) !== JSON.stringify(d.setup)) d.setup = m
  }
  function setupKey(e) {
    if (!e) return ""
    if (e.id === "sysaudio" || e.id === "prox") return e.id
    if (e.kind === "mic" && /yeti/i.test(e.name || "")) return "yeti"   // the mic's id is the slug of its input name, never "yeti"
    if (e.kind === "headphones" && /WH-1000XM4/i.test(e.name || "")) return "xm4"
    if (e.kind === "monitor") return "monitor"
    if (/MX Master/i.test(e.name || "")) return "mx-master"
    if (e.id === "huawei-freebuds-pro") return "huawei-freebuds-pro"
    if (e.id === "dh747-bcorne") return "dh747-bcorne"
    if (e.kind === "headphones") return /ATH-M50x/i.test(e.name || "") ? "ath-m50x" : "xm4"
    return /Keychron Q3|\bQ3$/i.test(e.name || "") ? "keychron-q3" : ""
  }
  function scan() { if (!proc.running) proc.running = true; else again = true }
  property bool again: false
  property string lastErr: ""
  // while the panel is open: a device that wakes up, pairs or is plugged in shows up at once (kernel input events),
  // a rare re-scan (120 s) catches what sends no event (battery, default mic)
  property bool watch: false
  Process {
    running: d.watch
    command: ["udevadm", "monitor", "--udev", "--subsystem-match=input", "--subsystem-match=bluetooth"]
    stdout: SplitParser { onRead: function(line) { if (/\b(add|remove)\b/.test(line)) hotT.restart() } }
  }
  Timer { id: hotT; interval: 700; onTriggered: d.scan() }
  Timer { running: d.watch; interval: 120000; repeat: true; onTriggered: d.scan() }
  Process {
    id: proc
    command: ["sh", "-c", "cat /proc/bus/input/devices; printf '\\n@@@\\n'; wpctl status 2>/dev/null; echo DEFSRC=$(pactl get-default-source 2>/dev/null); printf '\\n@@@\\n'; sh \"$0\"; printf '\\n@@@\\n'; python3 -I \"$1\" detect; printf '\\n@@@\\n'; python3 -I \"$2\" registry live; printf '\\n@@@\\n'; timeout 20 python3 -I \"$3\" detect; printf '\\n@@@\\n'; for f in /sys/class/hidraw/*/device/uevent; do cat \"$f\" 2>/dev/null; echo; done; printf '\\n@@@\\n'; timeout 20 python3 -I \"$4\" detect; printf '\\n@@@\\n'; timeout 20 python3 -I \"$5\" check; printf '\\n@@@\\n'; timeout 20 python3 -I \"$6\" detect", Th.helper("power.sh"), Th.helper("xm4-ctl"), Th.helper("rigset-ctl"), Th.helper("monitor-ctl"), Th.helper("huawei-freebuds-pro-ctl"), Th.helper("rigset-setup"), Th.helper("dh747-bcorne-ctl")]
    // the helpers' stderr is kept, not dropped: one helper failing leaves its own section empty and says why; the others still fill theirs
    stderr: StdioCollector { waitForEnd: true; onStreamFinished: { d.lastErr = text; if (text.trim()) console.warn("Devices scan, helper stderr: " + text.trim().slice(0, 400)) } }
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      // assign only when something changed: a new list rebuilds every tile
      d.lastText = text
      d.takeSetup(text)
      const nl = d.parseDevices(text)
      if (JSON.stringify(nl) !== JSON.stringify(d.list)) d.list = nl
      d.scanned()
      if (d.again) { d.again = false; proc.running = true }
    } }
  }
}
