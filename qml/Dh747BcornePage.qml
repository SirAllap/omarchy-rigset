import QtQuick
import qs.Commons
import qs.Commons as Commons
import "../js/kitflow.js" as KF
import "../js/vialkeys.js" as VK
import "../js/modetone.js" as MT
import "../js/q3keys.js" as QK

// DH747 BCORNE: split keyboard on Vial firmware (VIA protocol 9 + Vial), from the keyboard-mechanical kit (templates/keyboard-mechanical),
// grown to what Vial itself offers: key map of every layer and both knobs, every lighting effect, macros, tap dance, combos,
// key overrides, alt repeat and the QMK timing settings. Same frame, same kit rows, same applying / saved / failed states as every page.
// Rules kept: opening only reads; every write is one user action through put() / run(), read back by helpers/dh747-bcorne-ctl;
// the page exists only while the board answers (present); keys that reboot or wipe the board are never offered nor written.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  property string helper: Th.helper("dh747-bcorne-ctl")
  width: FrameMetrics.cardW; height: FrameMetrics.cardH

  readonly property var tabs: [ { ic: "kbd", n: "Keys" }, { ic: "bolt", n: "Lighting" }, { ic: "play", n: "Macros" }, { ic: "layers", n: "Behavior" }, { ic: "swords", n: "Games" }, { ic: "chip", n: "Device" } ]
  function tabStep(dl) { tab = (tab + dl + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // digits pick the layer on the Keys tab
  function key(k) { if (tab === 0 && /^[0-9]$/.test(k) && parseInt(k) < layerCount) { gameView = false; lyr = parseInt(k) } }
  // the page takes the colour of the board's own lighting, like the Q3 (neutral while the lights are off or unread)
  // two modes, fixed PRO X colours: Normal = Desktop blue, Gaming = Gaming purple (the mode on show; layers 0-5 have no colour of their own)
  // Normal = the colour the board's LEDs have (the theme accent while "follow theme" is on); Gaming = rainbow (moving hue, Th.rainbowNow)
  readonly property bool gamingShown: gameView || FxState.bcGame
  readonly property color tone: Th.bcTone(gamingShown)
  Binding { target: Th; property: "rainbowPeek"; value: pg.gamingShown && pg.active }
  readonly property string linkText: e.link === "bluetooth" ? "Bluetooth" : (e.link === "display" ? Th.t("Display") : "USB")
  readonly property string linkIcon: e.link === "bluetooth" ? "bt" : (e.link === "display" ? "monitor" : "usb")

  // ---- state: the last answer of read. present = the board answered; when it stops answering the page is not shown.
  property var d: ({})
  property bool loaded: false
  property string error: ""
  readonly property bool present: loaded
  function has(f) { return present && !!d.features && d.features.indexOf(f) >= 0 }
  property double openedAt: 0
  readonly property var meta: ["ok", "set", "error", "code", "features"]
  HelperQueue { id: hq; helper: pg.helper; timeout: 20000 }
  ApplyState { id: apState }
  readonly property var ap: apState
  onActiveChanged: if (active) { openedAt = Date.now(); read(); readGames() } else { gv = 0; gDel = false; gamesList.pickOpen = false }
  function read() {
    hq.run(["read"], function(r) {
      if (r.ok) { d = r; loaded = true; error = "" }
      else { loaded = false; d = ({}); error = Th.err(r) }
    })
  }
  function merge(r) {
    const n = Object.assign({}, d); for (const k in r) if (meta.indexOf(k) < 0) n[k] = r[k]; d = n
    Dh747Theme.noteBoard(r.effect_id, r.hue, r.sat)      // the Normal colour of the UI is the colour the LEDs really have
  }
  // the ONLY ways a write leaves the page: put() for a named setting, run() for a key, a macro, an entry or a timing.
  // Both are ignored in the first 500 ms and for a board that is not there; the helper answers what it read back.
  function writable() { return active && present && Date.now() - openedAt >= 500 }
  function put(name, v, done) {
    if (!writable()) return false
    hq.run(["set", name, String(v)], function(r) { if (r.ok) { merge(r); if (done) done(true, "") } else if (done) done(false, Th.err(r)) }, { write: true })
    return true
  }
  function run(args, done) {
    if (!writable()) return false
    hq.run(args, function(r) { if (r.ok) { merge(r); if (done) done(true, "") } else if (done) done(false, Th.err(r)) }, { write: true })
    return true
  }
  // the template's user action (the kit tests drive it): one named setting, same guards as put()
  function ask(name, v) { return put(name, v, null) }
  function send(key, args) { return KF.send(ap, key, function(val, done) { return pg.run(args, done) }, null) }

  // ---- Keys
  property int lyr: 0
  property int sel: -1
  readonly property int layerCount: present ? (d.layer_count || 0) : 0
  readonly property var layout: present && d.layout ? d.layout : []
  // Gaming chip (after the layer chips): the one Gaming layout every game gets, editable like a layer. gameSel -1 = the generic layout,
  // 0+ = that game's own keys on top of it (apps.json rule "keys"). The map is computed by the helper (profile-preview); an edit goes to
  // gaming-key, never to the board.
  property bool gameView: false
  property int gameSel: -1
  property var gamePrev: ({ codes: [], changed: [], own: [] })
  readonly property var gameRule: gameSel >= 0 && gm.rules[gameSel] ? gm.rules[gameSel] : null
  function readPreview() {
    const r0 = gameSel >= 0 ? gm.rules[gameSel] : null      // not gameRule: its binding may not have followed gameSel yet
    hq.run(r0 ? ["profile-preview", JSON.stringify(r0.keys || {})] : ["profile-preview"], function(r) { if (r.ok && r.preview) gamePrev = r.preview })
  }
  onGameViewChanged: { sel = -1; if (gameView) readPreview() }
  onGameSelChanged: { sel = -1; if (gameView) readPreview() }
  function openGameKeys(i) { gameSel = i; gameView = true; setTab(0) }
  readonly property var codes: gameView ? gamePrev.codes : (present && d.map && d.map[lyr] ? d.map[lyr] : [])
  readonly property var gameDots: gameView ? layout.map((k, i) => (gameRule ? gamePrev.own : gamePrev.changed).indexOf(i) >= 0) : []     // a game: its own keys; the Gaming layout: keys changed from Normal
  readonly property string keyState: gameView ? "gkey:" + sel : "key:" + lyr + ":" + sel
  readonly property bool selOwn: gameView && gameRule !== null && gamePrev.own.indexOf(sel) >= 0
  readonly property int curCode: sel >= 0 && sel < codes.length ? codes[sel] : -1
  readonly property var pickCats: VK.cats.map(c => ({ id: c.id, name: c.name, codes: c.codes.filter(x => !VK.isBlocked(x)) }))
  function legend(code) { return code === undefined || code < 0 ? "" : VK.describe(code).s }
  function keyName(code) { return code < 0 ? "" : VK.describe(code).l }
  // one key of the Gaming layout or of one game; code "reset" drops it (back to the default, or to the Gaming key)
  function assignGame(code) {
    if (sel < 0 || !layout[sel] || layout[sel].enc >= 0 || (code !== "reset" && (code === curCode || VK.isBlocked(code)))) return
    const pos = layout[sel].row + "." + layout[sel].col
    KF.send(ap, "gkey:" + sel, function(val, done) {
      if (!writable()) return false
      hq.run(["gaming-key", gameSel < 0 ? "-" : String(gameSel), pos, String(code)], function(r) {
        if (r.ok) { gm = r.games; readPreview(); done(true, "") } else done(false, Th.err(r))
      }, { write: true })
      return true
    }, null)
  }
  function assign(code) {
    if (gameView) { assignGame(code); return }
    if (sel < 0 || code === curCode || VK.isBlocked(code)) return
    send("key:" + lyr + ":" + sel, ["key", String(lyr), String(sel), String(code)])
  }
  // art keys: matrix id "row,col" -> layout index; the knob directions (enc >= 0) have no cap in the art, grouped per knob
  readonly property var idxOf: { const m = ({}); layout.forEach((k, i) => { if (k.enc < 0) m[k.row + "," + k.col] = i }); return m }
  readonly property var matrixIds: Object.keys(idxOf)
  readonly property var encGroups: { const g = []; layout.forEach((k, i) => { if (k.enc >= 0) { (g[k.enc] = g[k.enc] || []).push(i) } }); return g.filter(x => x) }
  readonly property var keyMarks: layout.map((k, i) => ap.state("key:" + lyr + ":" + i))

  // ---- Lighting
  // Lighting: the effects in four families; the gallery shows the family of the running effect until another is picked
  readonly property var families: [ { n: "Static", ids: [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12] }, { n: "Breathing", ids: [6, 26, 27, 28] },
                                    { n: "Rainbow", ids: [13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25] }, { n: "Reactive", ids: [29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44] } ]
  readonly property int famIdx: { const id = present ? d.effect_id : -1; if (id === 0) return 0; for (let i = 0; i < families.length; i++) if (families[i].ids.indexOf(id) >= 0) return i + 1; return 0 }
  property int famPick: -1
  property string swAsk: ""
  // "Theme" swatch: Dh747Theme owns the write (it also follows later theme changes); the page shows its mark
  function setFollow(on) {
    if (!writable()) return
    if (!on) { Dh747Theme.setFollow(false); return }
    ap.begin("follow", function() { pg.setFollow(true) })
    Dh747Theme.setFollow(true)
  }
  Connections {
    target: Dh747Theme
    function onApplied(r) { pg.merge(r); pg.ap.ok("follow") }
    function onFailed(msg) { Dh747Theme.follow = false; Dh747Theme.store(); pg.ap.fail("follow", msg) }
  }
  onFamIdxChanged: famPick = -1
  function famIds(i) { return i > 0 ? families[i - 1].ids.filter(x => effectIds.indexOf(x) >= 0) : [] }
  // a live preview of an effect on a tiny split keyboard. x 0..12 (two halves of 6), y 0..3 (row 3 = thumbs), t seconds.
  property real fxT: 0
  // previews move only while the Lighting tab is on screen and motion is allowed (Style.duration 0 = reduced motion)
  Timer { running: pg.active && pg.tab === 1 && Style.duration(100) > 0; interval: 40; repeat: true
    // the previews run at the board's own speed (0 = barely moving, 255 = about 2x)
    onTriggered: pg.fxT += 0.04 * (0.08 + 1.9 * (pg.present && pg.d.speed !== undefined ? pg.d.speed : 128) / 255) }
  function rnd(n) { const s = Math.sin(n * 12.9898) * 43758.5453; return s - Math.floor(s) }
  function keyCol(id, x, y, t, hue, sat) {
    const H = (hue || 0) / 255, S = Math.max(0.35, (sat === undefined ? 255 : sat) / 255), cx = 5.5, cy = 1.5
    const dx = x - cx, dy = y - cy, dist = Math.sqrt(dx * dx + dy * dy), ang = Math.atan2(dy, dx) / (2 * Math.PI)
    const f = v => v - Math.floor(v), c = (h, s, v) => Qt.hsva(f(h), s, v, 1)
    switch (id) {
    case 0: return Qt.rgba(0, 0, 0, 0)
    case 1: case 2: return c(H, S, 1)
    case 3: return c(x === 0 || x === 11 || y === 3 ? H + 0.5 : H, S, 1)
    case 4: return c(H + y * 0.08, S, 1)
    case 5: return c(H + x * 0.04, S, 1)
    case 6: return c(H, S, 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(t * 2.2)))
    case 7: case 9: case 11: return c(H, Math.max(0, S - f(x / 12 - t * 0.3 + (id > 7 ? ang : 0)) * 0.9), 1)
    case 8: case 10: case 12: return c(H, S, 0.2 + 0.8 * f(x / 12 - t * 0.3 + (id > 8 ? ang : 0)))
    case 13: return c(t * 0.15, 1, 1)
    case 14: return c(x / 12 - t * 0.25, 1, 1)
    case 15: return c(y / 4 - t * 0.25, 1, 1)
    case 16: return c(x / 12 + Math.abs(dy) * 0.08 - t * 0.25, 1, 1)
    case 17: case 18: return c(dist / 7 - t * 0.25, 1, 1)
    case 19: case 22: case 23: return c(ang + t * 0.25, 1, 1)
    case 20: return c(ang + dist / 7 - t * 0.25, 1, 1)
    case 21: return c(H + Math.cos(ang * 6.28 + t) * 0.1, S, 1)
    case 24: case 25: { const k = Math.floor(t * 3), on = rnd(x * 7 + y * 13 + k) > 0.6; return on ? c(id === 25 ? rnd(x + y * 5 + k) : H + rnd(x + k) * 0.15, S, 1) : c(H, S, 0.25) }
    case 26: return c(H + 0.05 * Math.sin(t * 2), S, 0.6 + 0.4 * Math.sin(t * 2))
    case 27: return c(H + 0.08 * Math.sin(t * 1.5), S, 1)
    case 28: return c(H + 0.08 * Math.sin(x / 2 - t * 2), S, 1)
    case 29: { const h = rnd(x * 3 + y * 11 + Math.floor(t * 2)); return c(0.66 - h * 0.66, 1, 0.3 + 0.7 * h) }
    case 30: { const head = f(t * 0.6 + rnd(x) ) * 5; const d = head - y; return d >= 0 && d < 2 ? Qt.hsva(0.33, 1, 1 - d * 0.45, 1) : Qt.hsva(0.33, 1, 0.08, 1) }
    case 43: case 44: return rnd(x * 5 + y * 17 + Math.floor(t * 4)) > 0.55 ? c(id === 43 ? rnd(x * 3 + y + Math.floor(t * 4)) : H, S, 1) : c(H, S, 0.15)
    default: {   // reactive and splash: key presses at wandering spots (two at once for the multi kinds), lit around them, fading
      const multi = id === 34 || id === 36 || id === 38 || id === 40 || id === 42
      let lit = 0, tint = 0
      for (let n = 0; n < (multi ? 2 : 1); n++) {
        const tt = t * 1.2 + n * 0.5, k = Math.floor(tt), px = rnd(k + n * 7) * 11, py = rnd(k + 0.5 + n * 7) * 3, age = f(tt)
        const ax = Math.abs(x - px), ay = Math.abs(y - py), dd = Math.sqrt(ax * ax + ay * ay)
        let v
        if (id >= 39) v = Math.max(0, 1 - Math.abs(dd - age * 6) * 1.1)                                   // splash: a ring that grows
        else if (id >= 35 && id <= 38) v = (ax < 0.6 || ay < 0.6) ? Math.max(0, 1 - (id >= 37 ? Math.abs(dd - age * 5) : dd * 0.25)) * (1 - age * 0.7) : 0   // cross / nexus: its row and column
        else v = Math.max(0, 1 - dd / (id <= 32 ? 0.9 : 2.6)) * (1 - age)                                 // the key (and its neighbours for wide)
        if (v > lit) { lit = v; tint = age }
      }
      return c(H + (id === 39 || id === 40 ? tint * 0.35 : 0), S, 0.3 + 0.7 * lit)
    } }
  }
  readonly property int famShown: famPick >= 0 ? famPick : famIdx
  readonly property var effectValues: ["off", "solid", "breathe", "rainbow"]
  readonly property var fxNames: ["Off","Direct","Solid color","Alphas mods","Gradient up/down","Gradient left/right","Breathing","Band saturation","Band value","Band pinwheel saturation","Band pinwheel value","Band spiral saturation","Band spiral value","Cycle all","Cycle left/right","Cycle up/down","Rainbow moving chevron","Cycle out/in","Cycle out/in dual","Cycle pinwheel","Cycle spiral","Dual beacon","Rainbow beacon","Rainbow pinwheels","Raindrops","Jellybean raindrops","Hue breathing","Hue pendulum","Hue wave","Typing heatmap","Digital rain","Reactive simple","Reactive","Reactive wide","Reactive multiwide","Reactive cross","Reactive multicross","Reactive nexus","Reactive multinexus","Splash","Multisplash","Solid splash","Solid multisplash","Pixel rain","Pixel fractal"]
  function fxName(id) { return id >= 0 && id < fxNames.length ? Th.t(fxNames[id]) : Th.t("Effect %1").arg(id) }
  readonly property var effectIds: present && d.effects ? d.effects : []
  readonly property bool lightOn: present && d.effect_id !== undefined && d.effect_id !== 0
  // the backdrop and the All tile play the board's own effect: moving rainbows spin, the rest glow or breathe
  function fxKindOf(id) { return MT.bcFx(id) }
  function knobName(v) { const i = ["volume", "scroll", "zoom"].indexOf(v); return i < 0 ? Th.t("Custom") : [Th.t("Volume"), Th.t("Scroll"), Th.t("Zoom")][i] }

  // ---- Macros
  property int mSel: 0
  readonly property var macroActs: present && d.macro_actions ? d.macro_actions : []
  function actText(a) {
    if (a.t === "text") return "“" + a.v + "”"
    if (a.t === "delay") return Th.t("wait %1 ms").arg(a.ms)
    return (a.t === "tap" ? "" : (a.t === "down" ? "↓ " : "↑ ")) + VK.describe(a.k).l
  }
  function macroLine(acts) { return acts === null ? Th.t("Not readable") : (acts.length === 0 ? Th.t("Empty") : acts.map(actText).join("  ·  ")) }
  property string mText: ""
  function saveText(i) { if (mText.length > 0) send("macro:" + i, ["macro", String(i), JSON.stringify([{ t: "text", v: mText }])]) }
  function clearMacro(i) { send("macro:" + i, ["macro", String(i), "[]"]) }

  // ---- Combos (tap dance, combos, key overrides, alt repeat)
  property int dynKind: 0
  readonly property var dynKinds: ["tapdance", "combos", "overrides", "altrepeat"]
  readonly property var dynFields: ({ tapdance: ["tap", "hold", "double", "taphold"], combos: ["k1", "k2", "k3", "k4", "out"], overrides: ["trigger", "replacement"], altrepeat: ["key", "alt"] })
  readonly property var dynLabels: ({ tapdance: ["On tap", "On hold", "On double tap", "On tap + hold"], combos: ["Key 1", "Key 2", "Key 3", "Key 4", "Output"],
                                      overrides: ["Trigger", "Replacement"], altrepeat: ["Key", "Alternate"] })
  property int dSel: 0
  property int dField: 0
  readonly property string dk: dynKinds[Math.min(dynKind, 3)]
  readonly property var dList: present && d[dk] ? d[dk] : []
  readonly property var dEntry: dSel < dList.length ? dList[dSel] : null
  function dynLine(k, en) {
    if (!en) return ""
    const f = dynFields[k].filter(x => en[x] > 0)
    if (!f.length) return Th.t("Empty")
    return dynFields[k].map(x => en[x] > 0 ? VK.describe(en[x]).l : "").filter(s => s !== "").join(k === "combos" ? " + " : "  ·  ")
  }
  function setDyn(code) {
    if (!dEntry || VK.isBlocked(code)) return
    const n = Object.assign({}, dEntry); n[dynFields[dk][dField]] = code
    // a key override or alt repeat counts only when enabled (options bit 7); filling it turns it on, emptying both turns it off
    if (dk === "overrides" || dk === "altrepeat") {
      const filled = dynFields[dk].every(x => n[x] > 0)
      n.options = filled ? (n.options | 0x80) : (n.options & 0x7F)
    }
    send(dk + ":" + dSel, ["dyn", dk, String(dSel), JSON.stringify(n)])
  }


  // ---- Games: the PRO X "Apps & Games" list. One row per game; the watcher (rigset-appwatch) does the switching, the page only edits the list
  // (apps.json "bcorne", through games-set) and shows what the watcher reports (bcorne-game.json, through games). Both are plain reads
  // of the helper: opening the page writes nothing. Every game gets the Gaming layout; a game can change single keys on top of it.
  property var gm: ({ rules: [], after: "previous", all_games: false })
  property var gs: ({ rev: 0, applied: false, app: null, since: null, lastError: null, alive: false })
  property int seenRev: -1
  property int gv: 0                 // 0 the list, 1 "When the game closes", 2 one game
  property int gSel: -1
  property bool gDel: false          // the delete asks in place
  readonly property int maxGameRules: 12
  readonly property Item gamesPanel: gcol
  readonly property var gameRules: gm.rules
  readonly property int liveGame: gs.applied ? gm.rules.findIndex(r => r.name === gs.app) : -1
  readonly property bool watching: gm.all_games || gm.rules.some(r => r.enabled)
  HelperQueue { id: hqUnit; helper: Th.helper("logi-ctl"); prefix: ["apps"]; timeout: 20000 }
  WindowScan { id: scan }
  function readGames() {
    hq.run(["games"], function(r) {
      if (!r.ok) return
      gm = r.games; gs = r.state
      if (seenRev >= 0 && r.state.rev !== seenRev) read()         // the watcher switched the board: show the keymap as it is now
      seenRev = r.state.rev
    })
  }
  Timer { running: pg.active; interval: 2000; repeat: true; onTriggered: pg.readGames() }
  function ruleSummary(r) {
    const a = []
    const n = Object.keys(r.keys || {}).length
    return n > 0 ? Th.t("Gaming") + " + " + Th.tn(n, "%1 key", "%1 keys") : Th.t("Gaming")
  }
  function afterText() { return Th.t("When the game closes") + " · " + (gm.after === "stay" ? Th.t("stay") : Th.t("go back")) }
  function saveGames(cfg) {
    return KF.send(ap, "games", function(v, done) {
      if (!active || Date.now() - openedAt < 500) return false
      hq.run(["games-set", JSON.stringify(cfg)], function(r) {
        if (r.ok) {
          gm = r.games; gs = r.state
          if (r.games.all_games || r.games.rules.some(x => x.enabled)) hqUnit.run(["on"], function() {})      // the watcher unit runs while a game can switch the layout
          done(true, "")
        } else done(false, Th.err(r))
      }, { write: true })
      return true
    }, null)
  }
  function gamesWith(patch) { return Object.assign({ rules: gm.rules, after: gm.after, all_games: gm.all_games }, patch) }
  function escRe(t) { return String(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") }
  function addPicked() {
    const w = scan.windows[gamesList.pickSel]
    if (!w) { gamesList.rescan(); return }
    gamesList.pickOpen = false
    const byTitle = /^steam_(proton|app)/i.test(String(w.cls)) && !!w.name
    const m = (byTitle ? String(w.name) : String(w.cls)).toLowerCase().trim()
    if (!m || gm.rules.length >= maxGameRules || gm.rules.some(r => String(r.match).toLowerCase() === escRe(m))) return
    saveGames(gamesWith({ rules: gm.rules.concat([{ name: w.name, match: escRe(m), by: byTitle ? "title" : "class", enabled: true, icon: scan.winIcons[w.cls] || "", keys: ({}) }]) }))
  }
  function setGame(i, patch) { const a = gm.rules.slice(); a[i] = Object.assign({}, a[i], patch); saveGames(gamesWith({ rules: a })) }
  function dropGame(i) { const a = gm.rules.slice(); a.splice(i, 1); gv = 0; gDel = false; if (gameSel === i) { gameSel = -1; gameView = false } else if (gameSel > i) gameSel--; saveGames(gamesWith({ rules: a })) }
  // true when it consumed Esc
  function esc() {
    if (gamesList.pickOpen) { gamesList.pickOpen = false; return true }
    if (gDel) { gDel = false; return true }
    if (gv > 0) { gv = 0; return true }
    return false
  }

  // ---- Timing (QMK settings)
  readonly property var qsIds: present && d.qmk ? Object.keys(d.qmk).map(Number).sort((a, b) => a - b) : []
  function putQs(name, v, done) { return pg.run(["qs", name.slice(3), String(Math.round(v))], done) }

  DeviceFrame {
    id: fr
    modeName: pg.gamingShown ? "Gaming" : "Normal"
    e: pg.e; tone: pg.tone; rainbow: pg.gamingShown; tabs: pg.tabs; tab: pg.tab; error: pg.loaded ? "" : pg.error
    onTabPick: function(i) { pg.setTab(i) }
    onRetry: pg.read()
    keysMode: pg.tab === 0; keysBoxH: 330
    // the mode chips, like the PRO X profile chips; editing one game's keys adds its own chip. Layers 0-5 sit beside them in Normal.
    switcher: pg.tab === 0 && pg.present ? [ { ic: "kbd", n: Th.t("Normal"), tc: Th.bcNormal, on: !pg.gameView, enabled: true },
        { ic: "swords", n: Th.t("Gaming"), tc: Th.rainbowNow, on: pg.gameView && !pg.gameRule, enabled: true } ]
      .concat(pg.gameView && pg.gameRule ? [ { ic: "play", n: Th.t("Game: %1").arg(pg.gameRule.name), tc: Th.rainbowNow, on: true, enabled: true } ] : []) : []
    onSwitchPick: function(i) { if (i === 0) pg.gameView = false; else if (i === 1) { pg.gameSel = -1; pg.gameView = true } }
    // Normal always shows its layers right after the chip (number + short name, like the Q3 layer chips); Gaming has none
    switcherExtra: Component {
      Item {
        width: pills.visible ? pills.width : 0; height: pills.height
        ModePills {
          id: pills
          visible: pg.tab === 0 && !pg.gameView && pg.layerCount > 0
          avail: 130
          iconless: true
          tone: pg.tone
          model: Array.from({ length: pg.layerCount }, (_, i) => ({ ic: i === 0 ? "kbd" : "layers", n: i === 0 ? Th.t("Base") : Th.t("Layer"), k: i, on: pg.lyr === i, enabled: true }))
          onPicked: function(i) { pg.lyr = i }
        }
      }
    }
    fxKind: !pg.present || pg.d.effect_id === undefined ? "" : pg.fxKindOf(pg.d.effect_id)
    fxShown: pg.tab !== 0   // the Keys map fills the page (as on the Q3); the tinted glow stays
    fxLevel: pg.present && pg.d.brightness !== undefined ? pg.d.brightness / 100 : 0.7
    fxSpeed: pg.present && pg.d.speed !== undefined ? pg.d.speed / 255 : 0.5
    fxHue: -1                        // the glow takes the mode colour, never the board's LED colour
    modeIdx: pg.gs.applied ? 1 : 0   // the tile shows the mode the board is in
    cap1: String(pg.e.name || "DH747 BCORNE").toUpperCase()
    cap2: (Th.t("Split") + " · Vial · " + pg.linkText).toUpperCase()
    statusKind: "chip"
    statusIcon: pg.linkIcon
    statusText: pg.linkText
    statusTone: pg.present ? Th.good : Th.mu
    hints: pg.tab === 0 ? [ { k: "0-" + Math.max(0, pg.layerCount - 1), t: "layer" }, { k: "click", t: "key" }, { k: "Tab", t: "focus" } ] : [ { k: "Tab", t: "focus" } ]
    glance: [ { k: Th.t("Layout"), v: pg.present && pg.d.keys !== undefined ? Th.tn(pg.d.keys, "%1 key", "%1 keys") : "–" }, { k: Th.t("Layers"), v: pg.present ? String(pg.layerCount) : "–" } ]
    listMode: true
    eyebrow: [ "", Th.t("LIGHTING"), Th.t("MACROS"), Th.t("BEHAVIOR"), [ Th.t("APPS & GAMES"), Th.t("AFTER THE GAME"), Th.t("GAME") ][pg.gv], Th.t("DEVICE") ][pg.tab]
    eyebrowMeta: [ "", pg.lightOn ? pg.fxName(pg.d.effect_id) : Th.t("Lighting effect of the keys"), Th.t("Macros stored in the keyboard"),
                   pg.dynKind === 4 ? Th.t("How long a tap or a hold lasts") : Th.t("Stored in the keyboard"),
                   [ Th.t("Follows the focused window"), Th.t("What the keyboard does when the game closes"), pg.gv === 2 && pg.gm.rules[pg.gSel] ? pg.gm.rules[pg.gSel].name : "" ][pg.gv], Th.t("Read from the device") ][pg.tab]

    // ---- tab 0: Keys. The map fills the card (keysMode); the selected key sits left, the key picker right.
    stage: [ Item {
      anchors.fill: parent
      visible: pg.tab === 0
      // first open: the map waits for the board's answer (about a second); later opens show the last map at once
      PText { visible: !pg.present; x: fr.keysRect.x; y: fr.keysRect.y + fr.keysRect.height / 2 - 10; width: fr.keysRect.width; horizontalAlignment: Text.AlignHCenter
        text: pg.error !== "" ? pg.error : Th.t("Reading the keyboard…"); color: Th.mu; px: 14; font.weight: Font.Normal }
      // the stipple art (DeviceFrame, frosted body, mode colour) carries the caps; KeyOverlay puts legend, hover, selection and hit-box on
      // every matrix key from assets/art/bcorne.keys.json (id "row,col"). Nothing here writes: a pick only sets pg.sel.
      KeyOverlay {
        id: kov
        art: "bcorne"
        box: fr.keysRect
        ids: pg.matrixIds
        focusable: true
        legend: function(id) {
          const i = pg.idxOf[id]
          if (i === undefined) return ""
          // a transparent key shows the layer-0 key it passes through, very faint (the faint list below), never a glyph
          const c = pg.codes[i] === 1 && pg.d.map && pg.d.map[0] ? pg.d.map[0][i] : pg.codes[i]
          return c === 1 ? "" : String(pg.legend(c))
        }
        // layers 1+: transparent keys faint (no Layers tab here: no differs-from-L0 mark)
        faint: pg.lyr > 0 && !pg.gameView ? pg.matrixIds.filter(id => pg.codes[pg.idxOf[id]] === 1) : []
        backlight: pg.lightOn ? pg.tone : "transparent"
        selColor: pg.tone
        dotColor: pg.tone
        selId: pg.sel >= 0 && pg.layout[pg.sel] && pg.layout[pg.sel].enc < 0 ? pg.layout[pg.sel].row + "," + pg.layout[pg.sel].col : ""
        describe: function(id) { const i = pg.idxOf[id]; return ({ active: i !== undefined, changed: i !== undefined && pg.gameDots[i] === true }) }
        onPicked: function(id) { const i = pg.idxOf[id]; if (i !== undefined) pg.sel = i }
      }
      // the knobs turn, they have no cap in the art: each knob's two directions are small round keys in the free corner under its half
      Repeater {
        model: pg.encGroups
        KitKeymap {
          required property var modelData
          required property int index
          readonly property var ix: modelData
          x: fr.keysRect.x + (index === 0 ? fr.keysRect.width * 0.02 : fr.keysRect.width * 0.98 - width); y: fr.keysRect.y + fr.keysRect.height * 0.72
          width: fr.keysRect.width * 0.17; height: fr.keysRect.height * 0.28
          keys: ix.map(i => pg.layout[i])
          labels: ix.map(i => pg.legend(pg.codes[i]))
          selected: ix.indexOf(pg.sel)
          marks: pg.gameView ? [] : ix.map(i => pg.keyMarks[i])    // the knobs are not part of the Gaming layout
          dotColor: pg.tone
          dots: ix.map(i => pg.gameDots[i] === true)
          onPicked: function(j) { if (!pg.gameView) pg.sel = ix[j] }
        }
      }
      readonly property real topY: fr.keysRect.y + fr.keysRect.height + 22
      PText { visible: pg.gameView; x: 34; y: parent.topY - 20; width: FrameMetrics.cardW - 68; px: 11.5; font.weight: Font.Normal; color: pg.tone; elide: Text.ElideRight
        text: pg.gameRule ? Th.t("Gaming + %1: keys you change here are only for this game. A dot marks a key only this game changes.").arg(pg.gameRule.name)
                          : Th.t("Gaming layout: the keys every game gets. Edit a key like any layer. A dot marks a key changed from layer 0.") }
      PText { visible: pg.gs.applied && !pg.gameView; x: 34; y: parent.topY - 20; width: FrameMetrics.cardW - 68; px: 11.5; font.weight: Font.Normal; color: Th.warn; elide: Text.ElideRight
        text: Th.t("Game layout on the board now. Key edits go to your normal layout.") }
      Surf {
        x: 34; y: parent.topY; width: 318; height: 700 - parent.topY - 6
        PText { x: 18; y: 16; text: Th.t("Selected key").toUpperCase(); color: Th.dim; px: 11; font.weight: Font.DemiBold; font.letterSpacing: 2 }
        PText { visible: pg.sel < 0; x: 18; y: 44; width: 282; text: Th.t("Click a key on the map"); color: Th.dim; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Chip { visible: pg.sel >= 0; x: 18; y: 40; text: pg.keyName(pg.curCode); tone: pg.tone; tinted: true; h: 28
          ApplyMark { state: pg.ap.state(pg.keyState); message: pg.ap.msg(pg.keyState); tone: Th.c; radius: 9; onRetry: pg.ap.retry(pg.keyState) } }
        PText { visible: pg.sel >= 0; x: 18; y: 78; mono: true; px: 11; color: Th.dim; font.weight: Font.Normal
          text: { if (pg.sel < 0 || !pg.layout[pg.sel]) return ""; const k = pg.layout[pg.sel]; return (pg.gameView ? Th.t("Gaming") + (pg.gameRule ? " + " + pg.gameRule.name : "") : Th.t("Layer %1").arg(pg.lyr)) + " · " + (k.enc >= 0 ? Th.t("Knob %1").arg(k.enc + 1) + (k.dir ? " ↻" : " ↺") : k.row + "," + k.col) } }
        Btn { visible: pg.sel >= 0 && !pg.gameView && pg.lyr > 0; x: 18; y: 102; text: Th.t("Pass through"); icon: "undo"; enabledState: pg.curCode !== 1; onClicked: pg.assign(1) }
        Btn { visible: pg.sel >= 0 && pg.gameView && pg.gameRule !== null; x: 18; y: 102; text: Th.t("Use the Gaming key"); icon: "undo"; enabledState: pg.selOwn; onClicked: pg.assignGame("reset") }
        PText { visible: pg.sel >= 0; x: 18; y: 148; width: 282; px: 12; color: Th.mu; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone
          text: pg.gameView ? Th.t("A Gaming change is saved here and reaches the keyboard the next time a game gets focus. Nothing is written to the keyboard now.")
                            : Th.t("A change is written to the keyboard at once and read back. Keys that restart or wipe the keyboard are not offered.") }
      }
      KitKeyPicker {
        x: 370; y: parent.topY; width: FrameMetrics.cardW - 370 - 34; height: 700 - parent.topY - 6
        cats: pg.pickCats
        describe: function(c) { return VK.describe(c) }
        current: pg.curCode
        enabled: pg.sel >= 0
        opacity: pg.sel >= 0 ? 1 : 0.45
        onChosen: function(c) { pg.assign(c) }
      }
    },
    Item {
      id: gcol
      anchors.fill: parent
      visible: pg.tab === 4
      // the list: the same component as PRO X > Profiles & Games
      Item {
        x: FrameMetrics.colX; width: 600; height: parent.height
        visible: pg.gv === 0
        AppsGamesList {
          id: gamesList
          y: FrameMetrics.listFirst
          showHeader: false
          apps: pg.gm.rules
          viewH: 460
          topRow: ({ name: Th.t("All detected games"), sub: Th.t("Steam, Proton and Wine games"), on: pg.gm.all_games, live: pg.gs.applied && pg.liveGame < 0 })
          onTopToggled: pg.saveGames(pg.gamesWith({ all_games: !pg.gm.all_games }))
          summaries: pg.gm.rules.map(r => pg.ruleSummary(r))
          live: pg.liveGame
          tone: pg.tone
          windows: scan.windows
          winIcons: scan.winIcons
          scope: gcol
          footText: Th.t("Then choose what its keys change")
          bottomY: 640 - FrameMetrics.listFirst
          onToggled: function(i, on) { pg.setGame(i, { enabled: on }) }
          onOpened: function(i) { pg.gSel = i; pg.gDel = false; pg.gv = 2 }
          onScanRequested: scan.scan()
          onAddRequested: pg.addPicked()
        }
        Btn { anchors.right: parent.right; y: 78; h: 26; text: pg.afterText(); onClicked: pg.gv = 1 }
        Btn { x: 0; y: 584; h: 26; text: Th.t("Edit Gaming keys"); onClicked: pg.openGameKeys(-1) }
        PText { visible: pg.ap.state("games") === "failed"; x: 2; y: 612; width: 596; px: 11.5; font.weight: Font.Normal; color: Th.err; elide: Text.ElideRight; text: pg.ap.msg("games") }
        PText { visible: pg.gs.lastError !== null && pg.gs.lastError !== undefined && pg.gs.lastError !== ""; x: 2; y: 630; width: 596; px: 11.5; font.weight: Font.Normal; color: Th.err; elide: Text.ElideRight; text: String(pg.gs.lastError || "") }
        PText { visible: !pg.gs.alive && pg.watching; x: 2; y: 648; width: 596; px: 11.5; font.weight: Font.Normal; color: Th.warn; elide: Text.ElideRight; text: Th.t("Watcher not running") }
        PText { x: 2; y: 666; width: 596; px: 11.5; font.weight: Font.Normal; color: Th.dim; wrapMode: Text.WordWrap; elide: Text.ElideNone
          text: Th.t("Every game gets the Gaming layout: letters and numbers stay, no key waits to be held. Open a game to change single keys only for it.") }
      }
      // "When the game closes"
      Item {
        x: FrameMetrics.colX; width: 600; height: parent.height
        visible: pg.gv === 1
        Btn { anchors.right: parent.right; y: 78; h: 26; text: Th.t("Back to apps"); onClicked: pg.gv = 0 }
        RadioRows {
          y: FrameMetrics.listFirst
          value: pg.gm.after
          model: [
            { id: "previous", t: "Return to the normal layout", d: "The keys you had before the game" },
            { id: "stay", t: "Stay on the game layout", d: "Until a game is switched off or removed" }
          ]
          onPicked: function(id) { pg.saveGames(pg.gamesWith({ after: id })) }
        }
      }
      // one game: what its layout changes
      Item {
        id: ge
        x: FrameMetrics.colX; width: 600; height: parent.height
        visible: pg.gv === 2 && !!pg.gm.rules[pg.gSel]
        readonly property var r: pg.gm.rules[pg.gSel] || ({})
        Btn { anchors.right: parent.right; y: 78; h: 26; text: Th.t("Back to apps"); onClicked: { pg.gv = 0; pg.gDel = false } }
        PText { x: 2; y: FrameMetrics.listFirst; width: 596; mono: true; px: 11; color: Th.dim; font.weight: Font.Normal; elide: Text.ElideRight
          text: (ge.r.by === "title" ? Th.t("window title") + " \u00b7 " : "") + (ge.r.match || "") }
        Rectangle {
          y: FrameMetrics.listFirst + 24; width: 600; height: 58; radius: 14; color: Th.fa(0.03); border.width: 1; border.color: Th.fa(0.06)
          Column { x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 1
            PText { text: pg.ruleSummary(ge.r); px: 14; font.weight: Font.DemiBold }
            PText { text: Th.t("Keys changed only for this game, on top of the Gaming layout"); color: Th.dim; px: 12; font.weight: Font.Normal } }
          Btn { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Edit keys"); onClicked: pg.openGameKeys(pg.gSel) }
        }
        PText { x: 2; y: FrameMetrics.listFirst + 24 + 64; width: 596; px: 11.5; font.weight: Font.Normal; color: Th.dim; wrapMode: Text.WordWrap; elide: Text.ElideNone
          text: Th.t("Only layer 0 is changed. Combos, tap dance and Auto Shift still delay keys.") }
        Btn { visible: !pg.gDel; x: 0; y: FrameMetrics.listFirst + 24 + 64 + 56; text: Th.t("Delete"); onClicked: pg.gDel = true }
        Row { visible: pg.gDel; x: 0; y: FrameMetrics.listFirst + 24 + 64 + 56; spacing: 8
          PText { anchors.verticalCenter: parent.verticalCenter; text: Th.t("Delete this game?"); px: 13; font.weight: Font.Normal; color: Th.mu }
          Btn { text: Th.t("Delete"); onClicked: pg.dropGame(pg.gSel) }
          Btn { text: Th.t("Cancel"); onClicked: pg.gDel = false } }
      }
    } ]

    // ---- tab 1: Lighting. Families, then a gallery: every effect is a live tiny keyboard; click one to run it.
    // Colour, brightness and speed below (the board ignores them while the lighting is off, so they wait).
    Item {
      id: mc
      visible: pg.tab === 1; width: 600; height: FrameMetrics.row(9)
      Item { y: FrameMetrics.row(0); width: 600; height: FrameMetrics.rowH
        Seg { accName: Th.t("Effect"); tone: Th.fg; locked: !pg.present; model: [Th.t("Off")].concat(pg.families.map(f => Th.t(f.n))); index: pg.famShown
          applyState: pg.ap.state("effect_off"); applyMsg: pg.ap.msg("effect_off"); onRetry: pg.ap.retry("effect_off")
          onPicked: function(i) {
            if (i === 0) { if (pg.d.effect_id !== 0) KF.send(pg.ap, "effect_off", function(v, done) { return pg.put("effect_id", 0, done) }, 0) }
            else pg.famPick = i
          } }
        PText { anchors.right: parent.right; y: 6; text: pg.famShown > 0 ? Th.tn(pg.famIds(pg.famShown).length, "%1 effect", "%1 effects") : ""; color: Th.dim; px: 12; font.weight: Font.Normal }
      }
      PText { visible: pg.famShown === 0; y: FrameMetrics.row(1) + 40; width: 600; horizontalAlignment: Text.AlignHCenter
        text: Th.t("The lighting is off. Pick a family above to see its effects."); color: Th.mu; px: 13; font.weight: Font.Normal }
      Flickable {
        id: galFl
        y: FrameMetrics.row(1) - 4; width: 600; height: 3 * 98 + 2 * 10 + 8; clip: true; contentHeight: gal.height + 8
        boundsBehavior: Flickable.StopAtBounds; interactive: contentHeight > height
        Grid {
          id: gal
          y: 4; columns: 4; spacing: 10
          Repeater {
            model: pg.famIds(pg.famShown)
            Rectangle {
              id: card
              required property var modelData
              readonly property bool on: pg.d.effect_id === modelData
              readonly property string k: "fx:" + modelData
              width: (600 - 3 * 10) / 4; height: 98; radius: 14
              // the same quiet surface as every kit choice (theme ink at low alpha): only the little keys carry colour
              color: on ? Qt.alpha(pg.tone, Th.light ? 0.08 : 0.14) : (cma.containsMouse ? Th.fa(0.07) : Th.fa(0.035))
              border.width: on ? 1.5 : 1; border.color: on ? pg.tone : Th.fa(0.08)
              scale: cma.pressed ? 0.97 : 1
              Behavior on scale { NumberAnimation { duration: Style.duration(90) } }
              Item {
                x: (card.width - 124) / 2; y: 16; width: 124; height: 44
                Repeater {
                  model: 42
                  Rectangle {
                    required property int index
                    readonly property int half: index >= 21 ? 1 : 0
                    readonly property int i: index % 21
                    readonly property int col: i < 18 ? i % 6 : (half ? i - 18 : 3 + i - 18)
                    readonly property int row: i < 18 ? Math.floor(i / 6) : 3
                    readonly property int gx: half ? 6 + col : col
                    x: half ? 66 + col * 10 : col * 10; y: row * 10 + (row === 3 ? 3 : 0) + (col === 2 || col === 3 ? -1 : 0)
                    width: 8; height: 8; radius: 2
                    color: { let c = pg.keyCol(card.modelData, gx, row, pg.fxT, pg.d.hue, pg.d.sat); if (c.a === 0) return Th.fa(0.1)
                      // at the board's brightness (never fully dark, so a dim setting still reads)
                      const br = 0.6 + 0.4 * (pg.present && pg.d.brightness !== undefined ? pg.d.brightness : 100) / 100
                      c = Qt.hsva(c.hsvHue < 0 ? 0 : c.hsvHue, c.hsvSaturation, c.hsvValue * br, 1)
                      // a dim key is dark on a dark panel, faint (not black) on a light one
                      return Th.light ? Th.mix(Th.bg2, c, Math.max(0.12, c.hsvValue)) : c }
                  }
                }
              }
              PText { x: 10; y: 70; width: parent.width - 20; text: pg.fxName(card.modelData); px: 11.5; color: card.on ? Th.fg : Th.fg2; font.weight: card.on ? Font.DemiBold : Font.Normal; elide: Text.ElideRight; horizontalAlignment: Text.AlignHCenter }
              ApplyMark { state: pg.ap.state(card.k); message: pg.ap.msg(card.k); tone: pg.tone; radius: 14; onRetry: pg.ap.retry(card.k) }
              Hit { name: pg.fxName(card.modelData); role: Accessible.RadioButton; checked: card.on; id: cma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; enabled: pg.present
                onClicked: if (!card.on) KF.send(pg.ap, card.k, function(v, done) { return pg.put("effect_id", v, done) }, card.modelData) }
            }
          }
        }
      }
      // colour: swatches and a hue strip on one line
      Item {
        id: colRow
        y: galFl.y + galFl.height + 18; width: 600; height: 34
        enabled: pg.lightOn; opacity: pg.lightOn ? 1 : 0.4
        Row { spacing: 9
          // "Theme": the colour follows the Omarchy accent (Dh747Theme), the swatches and hue wait
          Rectangle {
            width: 30; height: 30; radius: 15; color: Commons.Color.accent; border.width: Dh747Theme.follow ? 2 : 0; border.color: Th.fg
            Icon { anchors.centerIn: parent; name: "star"; size: 13; color: "#ffffff" }
            ApplyMark { state: pg.ap.state("follow"); message: pg.ap.msg("follow"); radius: 15; onRetry: pg.ap.retry("follow") }
            Hit { name: Th.t("Theme"); role: Accessible.CheckBox; checked: Dh747Theme.follow; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: pg.setFollow(!Dh747Theme.follow) }
          }
          Repeater { model: QK.SWATCHES
            Rectangle { required property var modelData; readonly property bool on: Math.abs(pg.d.hue - modelData.h) < 6 && Math.abs(pg.d.sat - modelData.s) < 24
              width: 30; height: 30; radius: 15; opacity: Dh747Theme.follow ? 0.35 : 1; color: QK.hsvHex(modelData.h, modelData.s, 1); border.width: on && !Dh747Theme.follow ? 2 : (modelData.s === 0 ? 1 : 0); border.color: on ? Th.fg : Th.fa(0.18)
              ApplyMark { state: pg.swAsk === parent.modelData.h + "," + parent.modelData.s ? pg.ap.state("color") : ""; message: pg.ap.msg("color"); radius: 15; onRetry: pg.ap.retry("color") }
              Hit { name: Th.t("Colour %1").arg(QK.hsvHex(parent.modelData.h, parent.modelData.s, 1)); role: Accessible.RadioButton; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                enabled: !Dh747Theme.follow
                onClicked: { const v = parent.modelData.h + "," + parent.modelData.s; pg.swAsk = v; KF.send(pg.ap, "color", function(x, done) { return pg.put("color", x, done) }, v) } } } } }
        Item {
          x: 7 * 39 + 16; width: 600 - x; height: 34
          enabled: !Dh747Theme.follow; opacity: Dh747Theme.follow ? 0.35 : 1
          property real drag: -1
          readonly property real shown: drag >= 0 ? drag : (pg.d.hue || 0)
          Rectangle { y: 12; width: parent.width; height: 8; radius: 4
            gradient: Gradient { orientation: Gradient.Horizontal
              GradientStop { position: 0.0; color: "#ff0000" } GradientStop { position: 0.17; color: "#ffff00" } GradientStop { position: 0.33; color: "#00ff00" }
              GradientStop { position: 0.5; color: "#00ffff" } GradientStop { position: 0.67; color: "#0000ff" } GradientStop { position: 0.83; color: "#ff00ff" } GradientStop { position: 1.0; color: "#ff0000" } } }
          Rectangle { x: parent.shown / 255 * (parent.width - 22); y: 5; width: 22; height: 22; radius: 11; color: QK.hsvHex(parent.shown, 255, 1); border.width: 3; border.color: "#ffffff"
            ApplyMark { state: pg.ap.state("hue"); message: pg.ap.msg("hue"); radius: 11; onRetry: pg.ap.retry("hue") } }
          Hit { name: Th.t("Hue"); description: String(Math.round(parent.shown)); role: Accessible.Slider
onStepped: function(d) { KF.send(pg.ap, "hue", function(x, done) { return pg.put("hue", x, done) }, Math.max(0, Math.min(255, Math.round((pg.d.hue || 0) + d * 8)))) }

            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
            function hue(mx) { return Math.max(0, Math.min(255, Math.round((mx - 11) / (width - 22) * 255))) }
            onPressed: function(m) { parent.drag = hue(m.x) }
            onPositionChanged: function(m) { if (pressed) parent.drag = hue(m.x) }
            onReleased: { const h = parent.drag; parent.drag = -1; if (h >= 0) KF.send(pg.ap, "hue", function(x, done) { return pg.put("hue", x, done) }, h) }
            onCanceled: parent.drag = -1
          }
        }
      }
      KitSliderRow { y: colRow.y + 34 + 18; readout: true; label: Th.t("Brightness"); unit: "%"; key: "brightness"; ap: pg.ap; write: pg.put; disabled: !pg.lightOn
        from: 0; to: 100; step: 2; tone: pg.tone; value: pg.d.brightness }
      KitSliderRow { y: colRow.y + 34 + 18 + 52; readout: true; label: Th.t("Speed"); unit: "%"; key: "speed"; ap: pg.ap; disabled: !pg.lightOn
        write: function(n, v, done) { return pg.put("speed", Math.round(v * 2.55), done) }
        from: 0; to: 100; step: 1; tone: pg.tone; value: Math.round((pg.d.speed || 0) / 2.55) }
    }

    // ---- tab 2: Macros. The list of slots; the picked one shows its steps and can be set to a typed text or emptied.
    Item {
      visible: pg.tab === 2; width: 600; height: FrameMetrics.listRow(9)
      KitPickList { y: FrameMetrics.listRow(0); width: 600; key: "macro-pick"; columns: 4; cellH: 30; boxH: 4 * 36 - 6
        model: pg.macroActs.map((a, i) => Th.t("Macro %1").arg(i) + (a && a.length ? " ●" : "")); values: pg.macroActs.map((a, i) => i); value: pg.mSel
        write: function(n, v, done) { pg.mSel = v; done(true, ""); return true }; ap: pg.ap }
      Surf {
        y: FrameMetrics.listRow(0) + 4 * 36 + 10; width: 600; height: 200
        PText { x: 18; y: 14; text: Th.t("Macro %1").arg(pg.mSel).toUpperCase(); color: Th.dim; px: 11; font.weight: Font.DemiBold; font.letterSpacing: 2 }
        PText { x: 18; y: 40; width: 564; height: 60; px: 13; wrapMode: Text.WordWrap; elide: Text.ElideRight; font.weight: Font.Normal
          text: pg.mSel < pg.macroActs.length ? pg.macroLine(pg.macroActs[pg.mSel]) : "" }
        Rectangle {
          x: 18; y: 110; width: 380; height: 34; radius: 9; color: Th.fa(0.05); border.color: Th.fa(0.1)
          TextInput { id: mIn; anchors.fill: parent; anchors.margins: 9; color: Th.fg; font.family: Th.sans; font.pixelSize: 13; clip: true
            onTextChanged: pg.mText = text.replace(/[^\x20-\x7e]/g, ""); onAccepted: pg.saveText(pg.mSel) }
          PText { visible: mIn.text === ""; x: 10; anchors.verticalCenter: parent.verticalCenter; text: Th.t("Text this macro types"); color: Th.dim; px: 13; font.weight: Font.Normal }
        }
        Btn { x: 408; y: 110; text: Th.t("Save"); icon: "check"; enabledState: pg.mText.length > 0 && pg.present
          applyState: pg.ap.state("macro:" + pg.mSel); onClicked: pg.saveText(pg.mSel) }
        Btn { x: 500; y: 110; text: Th.t("Empty"); icon: "x"; enabledState: pg.present && pg.mSel < pg.macroActs.length && (pg.macroActs[pg.mSel] || []).length > 0
          onClicked: pg.clearMacro(pg.mSel) }
        PText { x: 18; y: 156; width: 564; px: 11.5; color: Th.dim; font.weight: Font.Normal; wrapMode: Text.WordWrap
          text: Th.t("%1 of %2 bytes used. The whole macro memory is backed up before every change.").arg(pg.d.macro_used || 0).arg(pg.d.macro_size || 0) }
        ApplyNote { y: 180; width: 600; state: pg.ap.state("macro:" + pg.mSel); message: pg.ap.msg("macro:" + pg.mSel); onRetry: pg.ap.retry("macro:" + pg.mSel) }
      }
    }

    // ---- tab 3: Combos. Kind, slot, the slot's keys (click one, then pick its key below)
    Item {
      visible: pg.tab === 3; width: 600; height: FrameMetrics.listRow(9)
      KitSegRow { y: FrameMetrics.listRow(0); wide: true; key: "dyn-kind"; ap: pg.ap
        model: [Th.t("Tap dance"), Th.t("Combos"), Th.t("Overrides"), Th.t("Alt repeat"), Th.t("Timing")]; values: [0, 1, 2, 3, 4]; value: pg.dynKind
        write: function(n, v, done) { pg.dynKind = v; pg.dSel = 0; pg.dField = 0; done(true, ""); return true }
        absent: !pg.has("tapdance") }
      KitPickList { visible: pg.dynKind < 4; y: FrameMetrics.listRow(1); width: 600; key: "dyn-pick"; ap: pg.ap; columns: 4; cellH: 30; boxH: 4 * 36 - 6
        model: pg.dList.map((en, i) => String(i) + (pg.dynLine(pg.dk, en) !== Th.t("Empty") ? " ●" : "")); values: pg.dList.map((en, i) => i); value: pg.dSel
        write: function(n, v, done) { pg.dSel = v; pg.dField = 0; done(true, ""); return true } }
      Surf {
        visible: pg.dynKind < 4
        y: FrameMetrics.listRow(1) + 4 * 36 + 8; width: 600; height: 64
        Row {
          x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 8
          Repeater {
            model: pg.dynFields[pg.dk]
            Rectangle {
              required property var modelData
              required property int index
              readonly property bool on: pg.dField === index
              width: (576 - 8 * (pg.dynFields[pg.dk].length - 1)) / pg.dynFields[pg.dk].length; height: 44; radius: 9
              color: on ? Th.fa(0.11) : Th.fa(0.04); border.width: on ? 1 : 0; border.color: Th.fa(0.18)
              PText { x: 8; y: 5; width: parent.width - 16; text: Th.t(pg.dynLabels[pg.dk][parent.index]); px: 10.5; color: Th.dim; font.weight: Font.Normal; elide: Text.ElideRight }
              PText { x: 8; y: 21; width: parent.width - 16; px: 12.5; elide: Text.ElideRight
                text: pg.dEntry && pg.dEntry[parent.modelData] > 0 ? VK.describe(pg.dEntry[parent.modelData]).l : "–" }
              ApplyMark { visible: parent.on; state: pg.ap.state(pg.dk + ":" + pg.dSel); message: pg.ap.msg(pg.dk + ":" + pg.dSel); tone: Th.c; radius: 9; onRetry: pg.ap.retry(pg.dk + ":" + pg.dSel) }
              Hit { name: Th.t(pg.dynLabels[pg.dk][parent.index]); role: Accessible.RadioButton; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: pg.dField = parent.index }
            }
          }
        }
      }
      KitKeyPicker {
        visible: pg.dynKind < 4
        y: FrameMetrics.listRow(1) + 4 * 36 + 8 + 64 + 12; width: 600; height: 700 - y - FrameMetrics.listTop
        cats: pg.pickCats
        describe: function(c) { return VK.describe(c) }
        current: pg.dEntry ? (pg.dEntry[pg.dynFields[pg.dk][pg.dField]] || -1) : -1
        onChosen: function(c) { pg.setDyn(c) }
      }

      // Timing: the QMK settings the board reports; each one read back after the write
      Column {
        id: colT
        visible: pg.dynKind === 4
        y: FrameMetrics.listRow(1) + 14; width: 600; spacing: 14
        Repeater {
          model: pg.qsIds
          KitSliderRow {
            required property var modelData
            label: Th.t(pg.d.qmk_names[String(modelData)]); key: "qs:" + modelData; ap: pg.ap; write: pg.putQs; disabled: !pg.present; readout: true
            from: pg.d.qmk_range[String(modelData)][0]; to: pg.d.qmk_range[String(modelData)][1]; step: pg.d.qmk_range[String(modelData)][1] > 20 ? 5 : 1
            unit: pg.d.qmk_range[String(modelData)][1] > 20 ? "ms" : ""; tone: pg.tone; value: pg.d.qmk[String(modelData)]
          }
        }
      }
    }

    // ---- tab 4: Games (in frame coordinates: the column sits where the PRO X tabs sit)
    // ---- tab 5: Device (read only)
    Item {
      visible: pg.tab === 5; width: 600; height: FrameMetrics.listRow(8)
      InfoRows {
        y: FrameMetrics.listRow(0)
        rows: [
          [Th.t("Model"), pg.e.name || "–"],
          [Th.t("Connection"), pg.linkText],
          [Th.t("Layout"), pg.present && pg.d.keys !== undefined ? Th.t("Split") + ", " + Th.tn(pg.d.keys, "%1 key", "%1 keys") : "–"],
          [Th.t("Left knob"), pg.present ? pg.knobName(pg.d.knob) : "–"],
          [Th.t("Protocol"), pg.present && pg.d.proto !== undefined ? String(pg.d.proto) : "–"],
          [Th.t("Firmware"), pg.present && pg.d.fw !== undefined ? String(pg.d.fw) : "–"],
          [Th.t("Macro memory"), pg.present && pg.d.macro_size !== undefined ? Th.t("%1 of %2 bytes used").arg(pg.d.macro_used).arg(pg.d.macro_size) : "–"],
          [Th.t("Vendor : product"), (pg.e.vid || "–") + " : " + (pg.e.pid || "–")]
        ]
      }
    }
  }
}
