pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import "../js/bento.js" as Bento
import "../js/modetone.js" as MT

// "All" home, a bento the user arranges. Fixed top row: In your hand, Live, Needs
// you. Below it a grid with one tile per other connected device; only the grid
// scrolls. Edit layout: drag to reorder (snaps to the grid), pick S / Wide / Tall /
// Large, hide, bring back from the Hidden tray, Done saves to
// ~/.local/state/io.github.sirallap.rigset/bento.json. Nothing polls: it reads what Store and
// Devices already hold.
Item {
  id: home
  required property var st
  required property var devs
  property bool opened: false
  property int scanSeq: 0
  property string wiredName: ""   // set when the registry gains a device: a bubble says "<name> is wired"
  signal pick(string id)
  signal openIgnored()
  width: 1128; height: 748
  readonly property var list: devs || []
  // the current mode of every device is read at startup, not when its page opens (tiles take its colour)
  ModeProbe { devices: home.list }
  readonly property bool motion: Style.duration(100) > 0
  // tiles of devices that appear while the panel is open pop in; the first tiles of an open do not
  property var seen: ({})
  property bool seenReady: false
  property real born: 0
  Component.onCompleted: born = Date.now()
  function isNew(id) { return seenReady && motion && !seen[id] }
  function markSeen() { const s = {}; for (const t of tiles) s[t.id] = true; seen = s; if (Date.now() - born > 1500) seenReady = true }
  onTilesChanged: Qt.callLater(markSeen)
  Timer { running: true; interval: 1600; onTriggered: home.markSeen() }

  // ---- geometry
  readonly property real pad: 24
  readonly property int cols: 4
  readonly property real gap: 12
  readonly property real cw: (width - 2 * pad - (cols - 1) * gap) / cols
  // one grid for every tile, smart ones too; 3 rows fill the screen, more rows scroll
  readonly property real headY: 12
  readonly property real gridY: 56
  // edit mode: the Hidden bar (52 px + 12 px margin + 8 px air) takes the bottom, so the rows shrink to stay whole above it
  readonly property real trayRoom: editing ? 72 : 0
  // the quiet "Detected, not supported yet" row takes the bottom (30 px) while some device has no page and the grid is not being edited
  readonly property var unsup: ndc.shown ? ndc.unsupported : []
  readonly property real footRoom: unsup.length > 0 && !editing && !empty ? 34 : 0
  readonly property real ch: Math.max(124, (height - gridY - trayRoom - footRoom - 8 - (editing ? 8 : 28) - 2 * gap) / 3)   // 8 top + 28 bottom: the flick content padding, so 3 rows never scroll

  // ---- power (every case; kept from the previous All screen)
  // No battery (wired-only: Q3, Yeti): no chip. Plugged in and charged: plug + "Charged".
  // Charging: bolt + %. On battery: % or, for devices that report only a level (MX Master 3),
  // the level word. Low/critical tint. The live G PRO reads the Store; the rest read power.sh via Devices.
  readonly property var levels: ({ "Full": 100, "High": 80, "Normal": 50, "Low": 15, "Critical": 5 })
  function powerOf(e, live) {
    let p
    if (live) p = home.st.battery < 0 ? null : { pct: home.st.battery, level: "", state: home.st.charging ? "charging" : "battery" }
    else p = e.power || null
    if (!p || (p.pct < 0 && !levels[p.level])) return null
    return { pct: p.pct, level: p.level, state: p.state, v: p.pct >= 0 ? p.pct : levels[p.level] }
  }
  function pw(e, live) {
    const p = powerOf(e, live)
    if (!p) return null
    const txt = p.pct >= 0 ? p.pct + "%" : Th.t("Battery " + p.level.toLowerCase())
    if (p.state === "full") return { icon: "plug", text: Th.t("Charged · cable"), tone: Th.good }
    if (p.state === "charging") return { icon: "bolt", text: txt + " · " + Th.t("Charging"), tone: Th.good }
    return { icon: "bat", text: txt, tone: p.v <= 5 ? Th.urgent : (p.v <= 15 ? Th.warn : Th.fg2) }
  }
  // short connection word for the footer chip: Receiver, Bluetooth or USB (never "Wired", never the big value)
  function connText(e) {
    if (e.id === "prox") return home.st.hasData || e.detected ? Th.t("Receiver") : ""
    return e.link === "usb" ? Th.t("USB") : (e.link === "bluetooth" ? Th.t("Bluetooth") : (e.link === "display" ? Th.t("Display cable") : Th.t("Receiver")))
  }
  function connIcon(e) { return e.link === "usb" ? "usb" : (e.link === "bluetooth" ? "bt" : (e.link === "display" ? "monitor" : "wifi")) }

  // ---- per-device look and key stat
  function toneOf(e) {
    if (e.id === "prox") return home.st.hasData && home.st.cur >= 0 ? Th.acc(home.st.cur) : Th.neutral
    return Th.deviceTone(e, FxState.get(e.id))
  }
  // the chosen sound output (default sink): its tile gets the "Sound here" chip and a full-strength border, the other audio tiles a quiet one
  readonly property string outId: MT.outputOwner(FxState.outSink, home.devs)
  function hz() { return Math.round(1000 / Math.max(1, home.st.rate || 1)) }
  // Backdrop of a non-PRO-X tile (DeviceFx params): the last look its page published, else a calm default.
  function dfxOf(e) { return MT.decoration(e, FxState.get(e.id)) }
  // the chip text of a device whose app rule is live: the app's icon (else a glyph) and its name
  function appMode(name, icon) { return { icon: "layers", img: icon ? "file://" + icon : "", text: name } }
  // MX Master: the rule rigset-appwatch applies now (its status file) with the icon stored in the rules file; null when none
  property var awStatus: null
  property var awRules: ({})
  readonly property var mxRule: {
    const d = home.awStatus && home.awStatus.devices ? home.awStatus.devices["mx-master"] : null
    if (!d || !d.rule) return null
    const l = home.awRules["mx-master"] || []
    const r = l.find(x => (x.name || x.match) === d.rule)
    return { name: d.rule, icon: r && r.icon ? r.icon : "" }
  }
  function jparse(t) { try { return JSON.parse(String(t)) } catch (e) { return null } }
  FileView { path: home.stateDir + "/appwatch-status.json"; watchChanges: true; printErrors: false; onFileChanged: reload(); onLoaded: home.awStatus = home.jparse(text()) }
  FileView { path: home.stateDir + "/apps.json"; watchChanges: true; printErrors: false; onFileChanged: reload(); onLoaded: home.awRules = home.jparse(text()) || ({}) }
  // sz: S W T L (the text that fits grows with the tile)
  function info(e, sz) {
    const live = e.id === "prox"
    const p = pw(e, live)
    const pr = powerOf(e, live)
    const r = { tone: toneOf(e), big: "", sub: "", connText: connText(e), connIcon: connIcon(e), on: live && home.st.connected,
                p: p, statIsPower: false, bar: -1, cur: -1, fx: false, dfx: live ? null : dfxOf(e), mode: null, app: null, outHere: e.id === home.outId, audioTile: e.kind === "headphones" || e.kind === "mic" || e.kind === "monitor", dim: false, low: !!pr && pr.state === "battery" && pr.v <= 20 }
    if (!live && home.mxRule && /MX Master/i.test(e.name || "")) r.mode = home.appMode(home.mxRule.name, home.mxRule.icon)
    if (live) {
      const c = home.st.cur
      r.cur = home.st.hasData && c >= 0 ? c : -1
      r.fx = r.cur >= 0
      const name = r.cur >= 0 ? (home.st.profileName(c) || Th.names[c]) : ""
      r.mode = r.cur >= 0 ? { icon: Th.icons[c], text: name } : null
      // an app profile is live (a game focused): its icon and name take the chip where the mode was
      const la = home.st.autoLive && home.st.liveApp >= 0 ? (home.st.apps || [])[home.st.liveApp] : null
      if (la && la.name) {
        // an app profile looks like a profile: its accent (from its icon) tints the card, its icon is the backdrop, the chip names it
        r.mode = home.appMode(la.name, la.icon)
        const ac = home.st.accentOf(home.st.liveApp)
        if (ac) r.tone = ac
        r.app = { img: la.icon ? "file://" + la.icon : "", accent: ac || r.tone }
      }
      const ld = home.st.lastDpi(), lh = home.st.lastHz()
      if (!home.st.connected) {
        // only the one-time setup can show the mouse without a reading; a mouse that is off is not in the list at all
        r.big = Th.t("Setup"); r.sub = Th.t("Allow device access")
      } else {
        r.big = ld > 0 ? String(ld) : Th.t("Reading…")
        r.sub = ld > 0 ? "DPI" + (sz === "S" || sz === "T" ? (name ? " · " + name : "") : (lh > 0 ? " · " + hz() + " Hz" : "")) : ""
      }
    } else if (e.kind === "mic") {
      // in use = apps hear it, directly or through Rigset Voice; otherwise it is plugged in but no app takes it by default
      r.big = e.isDefault || e.viaVoice ? Th.t("In use") : Th.t("Not in use")
      r.sub = e.viaVoice ? Th.t("Through Rigset Voice") : (e.isDefault ? Th.t("Default input") : Th.t("Not the default input"))
      // the Yeti mute reads the same everywhere: muted = red "Muted", otherwise the mic is live
      if (/yeti/i.test(e.name || "") && home.st && home.st.micMuted) { r.big = Th.t("Muted"); r.sub = Th.t("Muted") + " · " + r.sub; r.tone = Th.urgent; r.muted = true }
    } else if (e.kind === "monitor") {
      // brightness is the key number of the monitor (read over DDC at scan time)
      r.big = e.brightness >= 0 ? e.brightness + "%" : (e.brightness === -2 ? Th.t("Reading…") : Th.t("No DDC")); r.sub = Th.t("Brightness")   // -2 pending, -1 the DDC read failed
    } else if (/Q3/i.test(e.name || "") || e.id === "dh747-bcorne") {
      // same slots as a battery keyboard: the power state in the big line, its source below (wired keyboards: Q3, DH747 BCORNE)
      r.big = Th.t("Wired"); r.sub = Th.t("USB power")
      if (e.id === "dh747-bcorne") r.mode = FxState.bcGame ? { icon: "swords", text: Th.t("Gaming") } : { icon: "kbd", text: Th.t("Normal") }
    } else if (pr) {
      r.statIsPower = true
      r.big = pr.pct >= 0 ? pr.pct + "%" : Th.t(pr.level)
      r.sub = pr.state === "charging" ? Th.t("Charging") : (pr.state === "full" ? Th.t("Charged · cable") : Th.t("Battery"))
      r.bar = pr.v / 100
    } else {
      r.big = e.short || e.name; r.sub = r.connText
    }
    return r
  }

  // ---- the three fixed tiles
  function mkTop(slot, e, label) {
    const inf = info(e, "L")
    return { slot: slot, e: e, inf: inf, label: (Th.t(inf.muted ? "Microphone" : label) + " · " + (e.short || e.name)).toUpperCase(), big: inf.big, sub: inf.sub, tone: inf.tone, calm: false, icon: "", mark: "" }
  }
  function buildTop() {
    const ds = home.list.filter(e => e.detected !== false)
    const gp = ds.find(e => e.id === "prox")
    const hE = gp && home.st.connected ? gp : (ds.find(e => e.kind === "mouse" && e.id !== "prox") || null)
    // "In your hand" exists only while a mouse answers: no placeholder tile for an absent one
    const hand = hE ? mkTop("hand", hE, "In your hand") : null

    const mics = ds.filter(e => e.kind === "mic")
    const lm = mics.find(e => e.isDefault) || mics[0] || null
    // app profiles (Auto DPI) are internal to the PRO X: they show in its card chip, never as a tile of their own
    const live = lm ? mkTop("live", lm, "Live") : null

    let low = null
    for (const e of ds) {
      const p = powerOf(e, e.id === "prox")
      if (p && p.state === "battery" && p.v <= 20 && (!low || p.v < low.p.v)) low = { e: e, p: p }
    }
    let needs
    const urgent = (v) => v <= 10 ? Th.urgent : Th.mix(Th.urgent, Th.warn, 0.4)
    const need = (e, big, sub, tone, mark, inf) => ({ slot: "needs", e: e, inf: inf, label: (Th.t("Needs you") + " · " + (e.short || e.name)).toUpperCase(), big: big, sub: sub, tone: tone, calm: false, icon: "", mark: mark })
    if (low) {
      const inf = info(low.e, "L")
      needs = need(low.e, inf.big, low.p.v <= 10 ? Th.t("Charge now") : Th.t("Charge today"), urgent(low.p.v), String(low.e.short || low.e.name).replace(/\s+/g, "").slice(0, 2).toUpperCase(), inf)
    } else if (gp && gp.detected && home.st.perm && home.st.perm !== "ok") {
      needs = need(gp, Th.t("Setup"), Th.t("Allow device access"), Th.warn, "PX", {})
    } else {
      needs = { slot: "needs", e: null, inf: {}, label: Th.t("Needs you").toUpperCase(), big: Th.t("All good"), sub: Th.t("Nothing needs you"), tone: Th.good, calm: true, icon: "", mark: "" }
    }
    return { hand: hand, live: live, needs: needs }
  }
  readonly property var topM: buildTop()
  readonly property var topList: (topM.needs.calm ? [topM.hand, topM.live] : [topM.hand, topM.live, topM.needs]).filter(x => !!x)
  readonly property var featured: topList.filter(x => !!x.e).map(x => x.e.id)

  // ---- the layout: saved order, sizes, hidden (ids of every device ever seen)
  property var lay: ({ order: [], sizes: ({}), hidden: [], auto: true })
  readonly property bool auto: home.lay.auto !== false
  property bool editing: false
  property bool dirty: false
  property string dragId: ""
  property var dragIds: null
  property string menuId: ""
  property string focusId: ""
  property bool kbd: false

  readonly property var gridDevs: home.list.filter(e => e.detected !== false && home.featured.indexOf(e.id) < 0)
  // the smart tiles (In your hand, Live, Needs you) live in the same grid: they move, resize and hide like a device
  readonly property var smartNames: ({ hand: "In your hand", live: "Live", needs: "Needs you" })
  readonly property var smartTiles: topList.map(m => ({ id: "top:" + m.slot, top: m, name: Th.t(home.smartNames[m.slot] || m.slot), short: Th.t(home.smartNames[m.slot] || m.slot) }))
  // a device that goes away (sleep, off, unplugged) keeps its place for a moment and shrinks out; then the rest reflow
  property var prevGrid: []
  property var leavingGrid: null
  onGridDevsChanged: {
    const gone = prevGrid.filter(p => !gridDevs.some(g => g.id === p.id))
    if (gone.length && seenReady && motion) {
      leavingGrid = prevGrid.map(p => gridDevs.find(g => g.id === p.id) || Object.assign({}, p, { leaving: true }))
        .concat(gridDevs.filter(g => !prevGrid.some(p => p.id === g.id)))
      leaveT.restart()
    }
    prevGrid = gridDevs
  }
  Timer { id: leaveT; interval: 960; onTriggered: home.leavingGrid = null }
  // a device Rigset does not know is a real tile of the grid (NewDevCard draws it): it takes a slot in every layout
  readonly property var newDevTiles: ndc.dev ? [{ id: "newdev", name: ndc.dev.name, kind: "newdev" }] : []
  readonly property var tiles: smartTiles.concat(leavingGrid || gridDevs).concat(newDevTiles)
  // a fresh user: no supported device found and none offered. The page says so instead of drawing empty smart tiles.
  readonly property bool empty: home.list.filter(e => e.detected !== false).length === 0 && newDevTiles.length === 0
  readonly property var supported: ["Logitech PRO X", "Logitech MX Master / MX Keys", "Keychron Q3", "Blue Yeti Nano", "Sony WH-1000XM4", "Audio-Technica ATH-M50xBT2", "HUAWEI FreeBuds Pro", "DH747 BCORNE", "MSI MPG 321UX OLED"]
  readonly property var supportedRows: { const r = []; for (let i = 0; i < home.supported.length; i += 3) r.push(home.supported.slice(i, i + 3)); return r }
  readonly property bool menuKb: { const d = home.tiles.find(x => x.id === home.menuId); return !!d && d.kind === "keyboard" }
  function devOf(id) { if (id === "newdev") return ""; const s = home.smartTiles.find(x => x.id === id); return s ? (s.top.e ? s.top.e.id : "") : id }
  function defaultSize(e) { return e.id === "prox" || e.kind === "monitor" ? "W" : "S" }
  readonly property var effOrder: {
    const present = home.tiles.map(e => e.id)
    const out = []
    for (const id of home.lay.order) if (present.indexOf(id) >= 0 && out.indexOf(id) < 0) out.push(id)
    for (const id of present) if (out.indexOf(id) < 0) out.push(id)
    return out
  }
  // bento default: sizes that fill whole rows for the number of tiles shown (a size the user picked always wins)
  // Auto layout (default): every shown tile gets its size and place from Bento.autoSizes, in a fixed priority
  // order (hero first), so the first view has no holes. Custom: the saved order and sizes (Edit layout).
  readonly property var kindRank: ({ mouse: 0, keyboard: 1, headphones: 2, mic: 3, monitor: 4 })
  function prio(t) {
    if (t.kind === "newdev") return 3
    if (t.top) return t.top.slot === "hand" ? 0 : (t.top.slot === "needs" ? 1 : 2)
    return 10 + (home.kindRank[t.kind] === undefined ? 5 : home.kindRank[t.kind])
  }
  readonly property var autoTiles: home.tiles.filter(t => home.lay.hidden.indexOf(t.id) < 0).slice().sort((a, b) => {
    const d = home.prio(a) - home.prio(b)
    if (d !== 0) return d
    const an = String(a.name || a.id), bn = String(b.name || b.id)
    return an < bn ? -1 : (an > bn ? 1 : (a.id < b.id ? -1 : 1))
  })
  readonly property var autoPlan: Bento.autoSizes(home.autoTiles.map(t => ({ id: t.id, kb: t.kind === "keyboard" || t.kind === "monitor" })), home.cols, 3)   // a monitor is as wide as a keyboard: never S or T
  readonly property var customShown: home.effOrder.filter(id => home.lay.hidden.indexOf(id) < 0)
  readonly property var shownIds: home.auto ? home.autoTiles.map(t => t.id) : home.customShown
  readonly property var sizesEff: {
    const s = {}
    for (const e of home.tiles) s[e.id] = home.lay.sizes[e.id] || (e.top ? "T" : home.defaultSize(e))
    for (const e of home.tiles) if (e.kind === "keyboard") s[e.id] = ({ S: "W", T: "L" })[s[e.id]] || s[e.id]
    if (home.auto) for (const id in home.autoPlan) s[id] = home.autoPlan[id]
    if (s["newdev"] && ndc.needH > home.ch) s["newdev"] = "T"      // the card's buttons wrap: it takes two rows rather than clip them
    return s
  }
  readonly property var hiddenDevs: home.tiles.filter(e => e.kind !== "newdev" && home.lay.hidden.indexOf(e.id) >= 0)
  readonly property var packed: Bento.pack(home.dragIds || home.shownIds, home.sizesEff, home.cols, home.editing ? null : function(id) { return id.indexOf("top:") === 0 })
  property var lastRects: ({})
  function slotOf(id) {
    const p = home.packed.pos[id]
    if (p) { const r = Bento.rect(p, home.cw, home.ch, home.gap); home.lastRects[id] = r; return r }
    return home.lastRects[id] || { x: 0, y: 0, w: home.cw, h: home.ch }
  }

  function mut(fn) {
    const l = { order: Bento.mergeOrder(home.lay.order, home.effOrder), sizes: Object.assign({}, home.lay.sizes), hidden: home.lay.hidden.slice(), auto: home.lay.auto }
    if (home.auto) home.pinAuto(l)       // a real change is what turns Auto off, never just entering Edit
    fn(l)
    home.lay = l
    home.dirty = true
  }
  function setSize(id, key) { home.mut(l => { l.sizes[id] = key }); home.menuId = "" }
  function hide(id) { home.mut(l => { if (l.hidden.indexOf(id) < 0) l.hidden.push(id) }); home.menuId = ""; if (home.focusId === id) home.focusId = "" }
  function unhide(id) { home.mut(l => { l.hidden = l.hidden.filter(x => x !== id) }) }

  // ---- drag to reorder
  property real ptrX: 0
  property real ptrY: 0
  function tileOf(id) { for (let i = 0; i < rep.count; i++) { const it = rep.itemAt(i) as BentoTile; if (it && it.e.id === id) return it } return null }
  function dragBegin(id, px, py) {
    home.menuId = ""
    home.dragIds = home.shownIds.slice()
    home.dragId = id
    home.ptrX = px; home.ptrY = py
  }
  function dragMove(px, py) {
    home.ptrX = px; home.ptrY = py
    home.dragIds = Bento.dropOrder(home.shownIds, home.dragId, home.sizesEff, home.cols, home.cw, home.ch, home.gap, px, py, home.dragIds)
  }
  function dragEnd() {
    const nv = home.dragIds || home.shownIds
    let k = 0
    const merged = home.effOrder.map(id => home.lay.hidden.indexOf(id) >= 0 ? id : nv[k++])
    home.mut(l => { l.order = Bento.mergeOrder(l.order, merged) })
    home.dragId = ""
    home.dragIds = null
  }
  Timer {
    // edge auto-scroll, alive only while a tile is being dragged near the top or bottom
    interval: 16; repeat: true; running: home.dragId !== "" && home.visible && Window.window !== null && Window.window.visible
    onTriggered: {
      const vy = home.ptrY - flick.contentY
      const zone = 56
      let d = 0
      if (vy < zone) d = -Math.ceil((zone - vy) / 5)
      else if (vy > flick.height - zone) d = Math.ceil((vy - (flick.height - zone)) / 5)
      if (d === 0) return
      const before = flick.contentY
      flick.contentY = Math.max(0, Math.min(flick.contentHeight - flick.height, before + d))
      const real = flick.contentY - before
      if (real === 0) return
      const t = home.tileOf(home.dragId)
      if (t) t.dragY += real
      home.dragMove(home.ptrX, home.ptrY + real)
    }
  }

  // ---- edit mode and persistence
  // Auto -> Custom starts from what Auto shows now (order and sizes), so Edit layout pins what the user sees.
  function pinAuto(l) {
    const ids = home.shownIds.slice(), sz = home.sizesEff
    l.auto = false
    l.order = Bento.mergeOrder(l.order, ids.concat(home.effOrder.filter(id => ids.indexOf(id) < 0)))
    l.sizes = {}
    for (const id of ids) l.sizes[id] = sz[id]
  }
  function setAuto(on) {
    if (on === home.auto) return
    home.mut(l => { l.auto = on })
    home.menuId = ""
    home.save()
  }
  function toggleEdit() { if (home.editing) home.done(); else { home.editing = true; home.menuId = "" } }
  function done() {
    home.editing = false; home.menuId = ""
    if (home.dirty) home.save()
  }
  readonly property string stateDir: Th.stateDir
  property string pending: ""
  function save() {
    home.dirty = false
    const l = { order: Bento.mergeOrder(home.lay.order, home.effOrder), sizes: home.lay.sizes, hidden: home.lay.hidden, auto: home.auto }
    home.pending = Bento.serialize(l)
    mk.running = true
  }
  Process { id: mk; command: ["mkdir", "-p", home.stateDir]; onExited: file.setText(home.pending) }
  FileView {
    id: file
    path: home.stateDir + "/bento.json"
    atomicWrites: true
    watchChanges: false
    printErrors: false
    onLoaded: home.lay = Bento.parse(file.text())
  }
  onVisibleChanged: { if (!visible) { if (editing) done(); focusId = ""; kbd = false; menuId = "" } }

  // ---- keyboard (routed from RigsetPanel): arrows move, Enter opens, E edits
  function navItems() {
    const out = []
    for (const id of home.shownIds) {
      const r = Bento.rect(home.packed.pos[id], home.cw, home.ch, home.gap)
      out.push({ id: id, dev: home.devOf(id), cx: home.pad + r.x + r.w / 2, cy: home.gridY + 8 + r.y + r.h / 2 - flick.contentY, grid: true, y: r.y, h: r.h })
    }
    return out
  }
  function move(dx, dy) {
    const items = home.navItems()
    if (!items.length) return false
    home.kbd = true
    const cur = items.find(i => i.id === home.focusId)
    if (!cur) { focusItem(items[0]); return true }
    let best = null, bs = 1e18
    for (const c of items) {
      if (c === cur) continue
      const pr = dx !== 0 ? (c.cx - cur.cx) * dx : (c.cy - cur.cy) * dy
      if (pr <= 4) continue
      const se = dx !== 0 ? Math.abs(c.cy - cur.cy) : Math.abs(c.cx - cur.cx)
      const s = pr + 2.5 * se
      if (s < bs) { bs = s; best = c }
    }
    if (best) { focusItem(best); return true }
    return dy !== 0
  }
  function focusItem(it) {
    home.focusId = it.id
    if (!it.grid) return
    const top = it.y, bot = it.y + it.h + 16
    if (top < flick.contentY) home.scrollTo(Math.max(0, top - 8))
    else if (bot > flick.contentY + flick.height) home.scrollTo(bot - flick.height)
  }
  function activate() {
    const it = home.navItems().find(i => i.id === home.focusId)
    if (it && it.dev && !home.editing) home.pick(it.dev)
  }
  function key(t) { if (t === "e" || t === "E") home.toggleEdit() }
  function esc() {
    if (home.menuId !== "") { home.menuId = ""; return true }
    if (home.editing) { home.done(); return true }
    return false
  }

  // ---- scrolling
  function scrollTo(y) {
    const to = Math.max(0, Math.min(flick.contentHeight - flick.height, y))
    scrollAnim.stop()
    if (!home.motion) { flick.contentY = to; return }
    scrollAnim.to = to
    scrollAnim.start()
  }
  function scrollBy(d, instant) {
    const base = scrollAnim.running ? scrollAnim.to : flick.contentY
    if (instant) { scrollAnim.stop(); flick.contentY = Math.max(0, Math.min(flick.contentHeight - flick.height, base + d)) }
    else home.scrollTo(base + d)
  }

  // ================================================================ view
  PText {
    visible: !home.empty
    x: home.pad + 4; y: home.headY + 8
    text: (Th.t("Your desk") + " · " + home.shownIds.length + (home.hiddenDevs.length ? " · " + home.hiddenDevs.length + " " + Th.t("hidden") : "")).toUpperCase()
    px: 11; color: Th.dim; font.weight: Font.DemiBold; font.letterSpacing: 2.2
  }
  Row {
    visible: !home.empty
    anchors.right: parent.right; anchors.rightMargin: home.pad
    y: home.headY; spacing: 14
    PText {
      visible: home.editing; anchors.verticalCenter: parent.verticalCenter
      text: Th.t("Drag to move · pick a size · hide what you never use"); px: 12.5; color: Th.mu; font.weight: Font.Normal
    }
    Rectangle {
      id: autoSw
      visible: home.tiles.length > 0 && !home.editing
      anchors.verticalCenter: parent.verticalCenter
      width: aRow.implicitWidth + 20; height: 32; radius: 10
      color: asMa.containsMouse ? Th.fa(0.06) : "transparent"; border.width: 1; border.color: Th.fa(0.1)
      Row {
        id: aRow
        anchors.centerIn: parent; spacing: 8
        Rectangle {
          anchors.verticalCenter: parent.verticalCenter; width: 26; height: 14; radius: 7
          color: home.auto ? Th.c : Th.fa(0.16)
          Rectangle { y: 2; x: home.auto ? 14 : 2; width: 10; height: 10; radius: 5; color: home.auto ? Th.on : Th.fg2
            Behavior on x { NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } } }
        }
        PText { anchors.verticalCenter: parent.verticalCenter; text: home.auto ? Th.t("Auto") : Th.t("Custom"); px: 12.5; color: home.auto ? Th.fg : Th.mu; font.weight: Font.Medium }
      }
      Hit { name: Th.t("Automatic layout"); description: home.auto ? Th.t("Auto") : Th.t("Custom"); role: Accessible.CheckBox; checked: home.auto; id: asMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: home.setAuto(!home.auto) }
    }
    Btn {
      visible: home.tiles.length > 0 || home.editing
      icon: home.editing ? "check" : "edit"; text: home.editing ? Th.t("Done") : Th.t("Edit layout")
      primary: home.editing; h: 32
      onClicked: home.toggleEdit()
    }
  }

  // a click on the header or any empty part of the page closes the size menu (the area inside the grid is below)
  MouseArea { /* a11y: closes the open size menu by a click outside it; Esc closes it from the keyboard */ anchors.fill: parent; z: -1; enabled: home.menuId !== ""; onClicked: home.menuId = "" }

  // "<name> is wired": shown for a few seconds after the registry gains a device (the real tile is in the grid by then)
  Rectangle {
    id: wiredBubble
    visible: home.wiredName !== ""
    z: 300
    anchors.horizontalCenter: parent.horizontalCenter
    y: 10
    width: wtxt.implicitWidth + 32; height: 34; radius: 17
    color: Th.mix(Th.bg1, Th.fg, 0.1); border.width: 1; border.color: Qt.alpha(Th.c, 0.6)
    PText { id: wtxt; anchors.centerIn: parent; text: Th.t("%1 is wired").arg(home.wiredName); px: 13; font.weight: Font.DemiBold }
    Hit { name: Th.t("Dismiss"); anchors.fill: parent; onClicked: home.wiredName = "" }
  }
  Timer { id: wiredT; interval: 6000; onTriggered: home.wiredName = "" }

  Flickable {
    id: flick
    visible: !home.empty
    x: 0; y: home.gridY; width: home.width
    // edit mode: the Hidden bar (52 px + 12 px margin + 8 px air) takes the bottom; the grid ends above it and scrolls
    height: home.height - home.gridY - home.trayRoom - home.footRoom
    clip: true
    // Shape icons (CurveRenderer) ignore a plain clip: render the viewport as one texture so they are cut too
    layer.enabled: true
    contentWidth: width
    contentHeight: Math.max(height, 8 + home.packed.rows * (home.ch + home.gap) - home.gap + (home.editing ? 8 : 28))
    flickableDirection: Flickable.VerticalFlick
    boundsBehavior: Flickable.StopAtBounds
    interactive: home.dragId === ""
    NumberAnimation { id: scrollAnim; target: flick; property: "contentY"; duration: Style.duration(220); easing.type: Easing.OutCubic }
    WheelHandler {
      acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
      onWheel: function(ev) {
        const px = ev.pixelDelta.y !== 0
        home.scrollBy(-(px ? ev.pixelDelta.y : ev.angleDelta.y * 0.9), px)
      }
    }
    onMovementStarted: scrollAnim.stop()

    Item {
      id: content
      width: flick.width; height: flick.contentHeight
      MouseArea { /* a11y: closes the open size menu by a click outside it; Esc closes it from the keyboard */
        // a click on the empty grid closes the size menu
        anchors.fill: parent; enabled: home.menuId !== ""; z: 90
        onClicked: home.menuId = ""
      }
      Item {
        id: gridItem
        // above the close-the-menu area, so the menu buttons get the click; empty grid falls through to it
        z: 95
        x: home.pad; y: 8
        width: home.width - 2 * home.pad; height: parent.height

        // where the dragged tile will land
        Rectangle {
          readonly property var r: home.dragId !== "" ? home.slotOf(home.dragId) : ({ x: 0, y: 0, w: 0, h: 0 })
          visible: home.dragId !== ""
          x: r.x; y: r.y; width: r.w; height: r.h; radius: 18
          color: Qt.alpha(Th.c, 0.06); border.width: 1; border.color: Qt.alpha(Th.c, 0.5)
          Behavior on x { enabled: home.motion; SpringAnimation { spring: 4; damping: 0.4; epsilon: 0.1 } }
          Behavior on y { enabled: home.motion; SpringAnimation { spring: 4; damping: 0.4; epsilon: 0.1 } }
          Behavior on width { enabled: home.motion; SpringAnimation { spring: 4; damping: 0.4; epsilon: 0.1 } }
          Behavior on height { enabled: home.motion; SpringAnimation { spring: 4; damping: 0.4; epsilon: 0.1 } }
        }

        Repeater {
          id: rep
          model: home.tiles.filter(t => t.kind !== "newdev")
          BentoTile {
            required property var modelData
            required property int index
            e: modelData
            idx: index
            sz: home.sizesEff[modelData.id] || "S"
            smart: modelData.top || null
            inf: modelData.top ? ({}) : home.info(modelData, sz)
            slot: home.slotOf(modelData.id)
            shown: home.lay.hidden.indexOf(modelData.id) < 0
            editing: home.editing
            dragging: home.dragId === modelData.id
            focused: home.kbd && home.focusId === modelData.id
            near: y + height > flick.contentY - 120 && y < flick.contentY + flick.height + 120
            onOpen: { const d = home.devOf(modelData.id); if (d) home.pick(d) }
            onMenu: home.menuId = home.menuId === modelData.id ? "" : modelData.id
            onDragBegan: function(px, py) { home.dragBegin(modelData.id, px, py) }
            onDragMoved: function(px, py) { home.dragMove(px, py) }
            onDragEnded: home.dragEnd()
            onHovered: home.kbd = false
            SpringAnimation on pop { id: popIn; running: false; to: 1; spring: 3.2; damping: 0.28; epsilon: 0.002 }
            NumberAnimation on off { id: popOut; running: false; from: 0; to: 1; duration: 900; easing.type: Easing.InOutSine }
            Component.onCompleted: { if (modelData.leaving) popOut.start(); else if (home.isNew(modelData.id)) { pop = 0; popIn.start() } }
          }
        }

        NewDevCard {
          id: ndc
          readonly property var r: home.slotOf("newdev")
          active: home.visible && home.opened
          scanSeq: home.scanSeq
          visible: !!dev && active && home.lay.hidden.indexOf("newdev") < 0
          x: r.x; y: r.y; width: r.w; height: r.h
          onWired: function(name) { home.wiredName = name; wiredT.restart() }
        }

        // size menu of the tile whose handle was pressed: a popover under the handle (under the value too, when the value sits
        // there), with its own background and shadow, kept inside the grid view
        Rectangle {
          id: menu
          readonly property var r: home.menuId !== "" ? home.slotOf(home.menuId) : ({ x: 0, y: 0, w: 0, h: 0 })
          readonly property var tile: home.menuId !== "" ? home.tileOf(home.menuId) : null
          readonly property string cur: home.menuId !== "" ? (home.sizesEff[home.menuId] || "S") : ""
          // handle bottom is 38; clear of the value when the value starts above the popover's bottom edge
          readonly property real dy: tile && tile.valueTop < 44 + 46 + 4 ? Math.max(44, tile.valueBottom + 6) : 44
          visible: home.menuId !== ""
          z: 200
          width: mrow.implicitWidth + 16; height: 46; radius: 15
          x: Math.max(0, Math.min(gridItem.width - width, r.x + r.w - width))
          y: Math.max(flick.contentY - 8, Math.min(flick.contentY - 8 + flick.height - height - 8, r.y + dy))
          color: Th.mix(Th.bg1, Th.fg, 0.1); border.width: 1; border.color: Th.fa(0.2)
          // soft drop shadow: two dark rings behind the popover
          Rectangle { z: -1; anchors.fill: parent; anchors.margins: -3; radius: parent.radius + 3; color: "transparent"; border.width: 6; border.color: Qt.alpha("black", 0.10) }
          Rectangle { z: -1; anchors.fill: parent; anchors.topMargin: -1; anchors.leftMargin: -9; anchors.rightMargin: -9; anchors.bottomMargin: -14; radius: parent.radius + 9; color: Qt.alpha("black", 0.28) }
          Row {
            id: mrow
            anchors.centerIn: parent; spacing: 4
            Repeater {
              model: [{ k: "S", n: "S", w: 10, h: 10 }, { k: "W", n: "Wide", w: 15, h: 9 }, { k: "T", n: "Tall", w: 9, h: 15 }, { k: "L", n: "Large", w: 13, h: 13 }, { k: "F", n: "Full", w: 20, h: 8 }].filter(o => !(home.menuKb && (o.k === "S" || o.k === "T")))
              Rectangle {
                id: optBtn
                required property var modelData
                readonly property bool on: menu.cur === modelData.k
                width: opt.implicitWidth + 26; height: 34; radius: 10
                color: on ? Qt.alpha(Th.c, 0.2) : (oma.containsMouse ? Th.fa(0.07) : "transparent")
                Row {
                  id: opt
                  anchors.centerIn: parent; spacing: 7
                  Rectangle { anchors.verticalCenter: parent.verticalCenter; width: optBtn.modelData.w; height: optBtn.modelData.h; radius: 2; color: optBtn.modelData.k === "L" ? (optBtn.on ? Th.c : Th.mu) : "transparent"; border.width: 1.2; border.color: optBtn.on ? Th.c : Th.mu }
                  PText { anchors.verticalCenter: parent.verticalCenter; text: Th.t(optBtn.modelData.n); px: 12.5; color: optBtn.on ? Th.fg : Th.mu }
                }
                Hit { name: Th.t(optBtn.modelData.n); role: Accessible.RadioButton; checked: optBtn.on; id: oma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: home.setSize(home.menuId, optBtn.modelData.k) }
              }
            }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 1; height: 22; color: Th.fa(0.14) }
            Rectangle {
              width: hrow.implicitWidth + 26; height: 34; radius: 10
              color: hma.containsMouse ? Th.fa(0.07) : "transparent"
              Row {
                id: hrow
                anchors.centerIn: parent; spacing: 7
                Icon { anchors.verticalCenter: parent.verticalCenter; name: "eyeoff"; size: 15; color: Th.mu }
                PText { anchors.verticalCenter: parent.verticalCenter; text: Th.t("Hide"); px: 12.5; color: Th.mu }
              }
              Hit { name: Th.t("Hide"); id: hma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: home.hide(home.menuId) }
            }
          }
        }
      }
    }
  }

  PText {
    visible: home.shownIds.length === 0 && !home.editing && !home.empty
    x: home.pad; width: home.width - 2 * home.pad; y: home.gridY + 70
    horizontalAlignment: Text.AlignHCenter
    text: home.tiles.length === 0 ? Th.t("No device connected.") : Th.t("All tiles are hidden. Edit layout brings them back.")
    px: 13; color: Th.mu; font.weight: Font.Normal
  }

  // Fresh user: nothing found. Says what Rigset supports and how another device gets offered.
  Column {
    id: emptyCard
    visible: home.empty
    anchors.horizontalCenter: parent.horizontalCenter
    y: 150; width: 640; spacing: 14
    Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "plug"; size: 44; color: Th.mu }
    PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: Th.t("No supported devices yet"); px: 26; color: Th.fg; font.weight: Font.Medium }
    PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: Th.t("Plug in or pair one of these and it shows up here:"); px: 13.5; color: Th.mu; font.weight: Font.Normal }
    Column {
      width: parent.width; spacing: 8
      Repeater {
        model: home.supportedRows
        Row {
          id: chipRow
          required property var modelData
          anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
          Repeater {
            model: chipRow.modelData
            Rectangle {
              id: sup
              required property string modelData
              height: 30; width: sl.implicitWidth + 24; radius: 10
              color: Th.fa(0.05); border.width: 1; border.color: Th.fa(0.1)
              PText { id: sl; anchors.centerIn: parent; text: sup.modelData; px: 12.5; color: Th.fg2 }
            }
          }
        }
      }
    }
    PText { width: parent.width; topPadding: 8; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: Th.t("Any other mouse, keyboard, headphones or mic gets a New device card with a Request support button. System audio (top right) always works."); px: 13; color: Th.mu; font.weight: Font.Normal }
  }

  // Quiet row: input and audio devices Rigset sees and has no page for ("<name> VID:PID", exact ids, read from the New device scan).
  // Names come from the device, so PText (plain text) draws them. The link opens the device-request issue template.
  Item {
    id: unsupRow
    objectName: "unsupportedRow"
    visible: home.unsup.length > 0 && !home.editing
    x: home.pad + 4; width: home.width - 2 * home.pad - 8; height: 26
    y: home.empty ? home.height - 40 : home.height - 34
    readonly property string list: home.unsup.map(d => d.name + (d.vid && d.pid ? " " + String(d.vid).toUpperCase() + ":" + String(d.pid).toUpperCase() : "")).join(" · ")
    PText {
      id: unsupTxt
      anchors.verticalCenter: parent.verticalCenter
      width: parent.width - (reqLink.visible ? reqLink.width + 12 : 0)
      elide: Text.ElideRight; maximumLineCount: 1
      text: Th.t("Detected, not supported yet") + ": " + unsupRow.list
      px: 11.5; color: Th.dim; font.weight: Font.Normal
    }
    PText {
      id: reqLink
      visible: ndc.issueUrl !== ""
      anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right
      text: Th.t("Request support"); px: 11.5; color: rlMa.containsMouse ? Th.fg : Th.mu; font.weight: Font.Medium; font.underline: true
      Hit { name: Th.t("Request support"); id: rlMa; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Qt.openUrlExternally(home.unsup.length > 0 && home.unsup[0].issue_url ? home.unsup[0].issue_url : ndc.issueUrl) }
    }
  }

  // scroll bar: thin, brighter while moving
  Rectangle {
    id: bar
    readonly property real ratio: flick.height / Math.max(1, flick.contentHeight)
    visible: ratio < 0.999
    x: home.width - 9; width: 4; radius: 2
    y: home.gridY + 4 + (flick.height - 8) * (flick.contentY / Math.max(1, flick.contentHeight))
    height: Math.max(28, (flick.height - 8) * ratio)
    color: Th.fa(0.22)
    opacity: flick.moving || scrollAnim.running || home.dragId !== "" ? 1 : 0.45
    Behavior on opacity { NumberAnimation { duration: Style.duration(250) } }
  }

  // Hidden tray, only while editing
  Rectangle {
    id: tray
    visible: !home.empty && opacity > 0.01
    x: home.pad; width: home.width - 2 * home.pad; height: 52; radius: 16
    y: home.height - 12 - height + (home.editing ? 0 : 20)
    opacity: home.editing ? 1 : 0
    color: Qt.alpha(Th.mix(Th.bg1, Th.fg, 0.06), 0.96); border.width: 1; border.color: Th.fa(0.12)
    Behavior on opacity { NumberAnimation { duration: Style.duration(180) } }
    Behavior on y { enabled: home.motion; NumberAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }
    Row {
      anchors.verticalCenter: parent.verticalCenter; x: 18; spacing: 10
      PText { anchors.verticalCenter: parent.verticalCenter; text: Th.t("Hidden").toUpperCase(); px: 11; color: Th.dim; font.weight: Font.DemiBold; font.letterSpacing: 2.2 }
      PText { visible: home.hiddenDevs.length === 0; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Nothing hidden. Hide a tile from its handle."); px: 12.5; color: Th.mu; font.weight: Font.Normal }
      Repeater {
        model: home.hiddenDevs
        Rectangle {
          id: hid
          required property var modelData
          height: 32; width: hr.implicitWidth + 24; radius: 10
          anchors.verticalCenter: parent.verticalCenter
          color: tma.containsMouse ? Th.fa(0.1) : Th.fa(0.05); border.width: 1; border.color: Th.fa(0.1)
          Row {
            id: hr
            anchors.centerIn: parent; spacing: 7
            Icon { anchors.verticalCenter: parent.verticalCenter; name: "eye"; size: 15; color: hid.modelData.top ? (hid.modelData.top.tone || Th.c) : home.toneOf(hid.modelData) }
            PText { anchors.verticalCenter: parent.verticalCenter; text: hid.modelData.short || hid.modelData.name; px: 12.5; color: Th.fg2 }
          }
          Hit { name: Th.t("Show %1").arg(hid.modelData.short || hid.modelData.name); id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: home.unhide(hid.modelData.id) }
        }
      }
    }
  }
}
