import QtQuick
import Quickshell.Io
import qs.Commons
import "../js/q3keys.js" as QK
import "../js/q3rects.js" as QR

// Keychron Q3 page, same 1128 x 748 card as the G PRO: stage on the left (photo,
// or the key map on Keys), tabs and a big headline on the right. Everything is
// real: the keymap, lighting and device facts come from q3-ctl (VIA over raw
// HID), read once when the page becomes active; nothing polls. Every helper
// call is async and goes through one queue, so the UI never blocks and the
// keyboard only ever sees one request at a time.
Item {
  id: pg
  property var e: ({})
  property bool active: false
  property int tab: 0
  width: 1128; height: 748
  // follows the keyboard's live backlight (white / off -> theme accent), see Th.backlightTone
  readonly property color lightTone: Th.backlightTone(pg.light.effect, pg.light.brightness, pg.light.hue, pg.light.sat)   // the real backlight colour (key tint on the art)
  readonly property color tone: Th.mode(pg.lyr)   // the layer in view: its colour is the chip's, the art's and the page's (the backlight shows in the backdrop)
  readonly property var tabs: [
    { ic: "kbd", n: "Keys" }, { ic: "layers", n: "Layers" }, { ic: "bolt", n: "Lighting" }, { ic: "chip", n: "Device" },
    { ic: "play", n: "Macros" }   // MACROS
  ]
  readonly property int infoTab: 3
  readonly property int macrosTab: 4   // MACROS
  function tabStep(d) { tab = (tab + d + tabs.length) % tabs.length }
  function setTab(i) { if (i >= 0 && i < tabs.length) tab = i }
  // 1-4 pick the layer shown; Esc and Tab stay with the panel while the search box has the keys
  readonly property bool blockKeys: search.activeFocus || macros.typing   // MACROS: typing
  function key(k) { if (k >= "1" && k <= "4") pg.lyr = parseInt(k) - 1 }
  readonly property string helper: Th.helper("q3-ctl")

  // ---- state, read when the page opens
  property var info: null
  property var keymap: null
  // KC_TRNS keys of the layer shown (drawn faint)
  readonly property var transIds: keymap ? QK.KEYS.filter(k => keymap[lyr][k.r][k.c] === 1).map(k => k.r + "," + k.c) : []
  property var backup: null
  property var light: ({ brightness: -1, effect: -1, speed: -1, hue: 0, sat: 0 })
  property bool lightDirty: false
  property bool loaded: false
  property string err: ""
  property string fw: ""
  property int lyr: 0
  // a key is always selected (the first one, then the last one picked) so the picker is never an empty area; selecting writes nothing
  property int selR: QK.KEYS[0].r
  property int selC: QK.KEYS[0].c
  property string cat: "basic"
  property string query: ""
  property int mods: 8

  readonly property int curCode: keymap && selR >= 0 ? (keymap[lyr][selR][selC] ?? -1) : -1
  readonly property int wasCode: backup && selR >= 0 ? (backup[lyr][selR][selC] ?? curCode) : curCode
  readonly property var changes: QK.changedList(keymap, backup)
  readonly property int changedHere: changes.filter(c => c.l === lyr).length
  readonly property int knobCode: keymap ? keymap[lyr][QK.KNOB.r][QK.KNOB.c] : -1
  readonly property string effectText: light.effect < 0 ? "–" : QK.effectName(light.brightness === 0 ? 0 : light.effect)
  readonly property var pickItems: query !== "" ? QK.search(query) : QK.itemsOf(cat, mods)

  onActiveChanged: { if (active) refresh(); else clearPick() }
  onTabChanged: clearPick()
  function clearPick() { cat = "basic"; query = ""; search.text = ""; search.focus = false }
  onEidChanged: if (active) refresh()
  readonly property string eid: e.id || ""
  function refresh() { readAll(); readSys() }

  // ---- helper: one lane per helper file (HelperLanes), one request in flight
  HelperQueue { id: hq; helper: pg.helper }
  function run(args, done, opts) { hq.run(args, done, opts) }

  // a failed write: remember the error (the status chip) and hand the full text to the clicked control
  function fail(r) { pg.err = Th.err(r); return pg.err }

  // ---- writes: the picture changes at the click, the control shows applying, the answer says saved or puts it back
  ApplyState { id: ap }
  property alias applyStore: ap
  property var keyPend: ({})     // "l,r,c" -> { n: writes waiting or running, base: what the keyboard holds, code: asked last }
  property var lightPend: ({})   // field -> { n, base, v }
  property var srcSeq: ({})      // ApplyState key -> newest write of that control
  property string keySrc: "pick" // pick | reset: which control asked for the key
  property string swAsk: ""      // the swatch that was clicked: "hue,sat"
  property var askedCode: ({})   // "l,r,c" -> the code last asked there
  readonly property string selId: lyr + "," + selR + "," + selC
  function putCell(l, r, c, code) {
    if (!keymap) return
    const km = JSON.parse(JSON.stringify(keymap))
    km[l][r][c] = code
    keymap = km
  }
  // what a read brings is the truth, except where a write of ours is still waiting
  function reapply() {
    for (const id in keyPend) { const p = keyPend[id], q = id.split(","); if (p.n > 0) putCell(+q[0], +q[1], +q[2], p.code) }
    if (Object.keys(lightPend).length) { const nl = Object.assign({}, light); for (const f in lightPend) nl[f] = lightPend[f].v; light = nl }
  }
  function begin(key, retryFn) { srcSeq[key] = (srcSeq[key] || 0) + 1; ap.begin(key, retryFn); return srcSeq[key] }
  function readAll() {
    run(["read"], function(r) {
      if (!r.ok) { pg.err = Th.err(r); pg.loaded = true; return }
      pg.err = ""; pg.info = r; pg.keymap = r.keymap; pg.backup = r.keymap_backup; pg.light = r.lighting
      pg.reapply()
      pg.loaded = true
    })
  }
  function setKey(l, r, c, code, src) {
    const id = l + "," + r + "," + c, k = "key:" + id
    const p = keyPend[id] || (keyPend[id] = { n: 0, base: keymap ? keymap[l][r][c] : code, code: code })
    p.n++; p.code = code
    keySrc = src || "pick"
    askedCode = Object.assign({}, askedCode, { [id]: code })
    putCell(l, r, c, code)
    const mine = begin(k, function() { pg.setKey(l, r, c, code, src) })
    run(["key", l, r, c, code], function(res) {
      const good = !!res.ok && !!res.match
      p.n--
      if (good) p.base = code
      if (p.n === 0) { delete keyPend[id]; putCell(l, r, c, good ? code : p.base) }
      if (good) pg.err = ""
      if (srcSeq[k] === mine) { if (good) ap.ok(k); else ap.fail(k, pg.fail(res)) }
      if (good && res.backup_created) pg.readAll()
    }, { write: true })
  }
  function assign(code) { if (selR >= 0 && code !== curCode) setKey(lyr, selR, selC, code, "pick") }
  function resetKey() { if (selR >= 0 && wasCode !== curCode) setKey(lyr, selR, selC, wasCode, "reset") }
  property int lastBright: 255
  // src: the control that asked (its ApplyState key); a light write changes light fields at once, the answer is the keyboard's own read-back
  function setLight(kind, vals, src) {
    const f = kind === "color" ? { hue: vals[0], sat: vals[1] } : { [kind]: vals[0] }
    src = src || kind
    for (const fld in f) { const p = lightPend[fld] || (lightPend[fld] = { n: 0, base: light[fld], v: 0 }); p.n++; p.v = f[fld] }
    light = Object.assign({}, light, f)
    const mine = begin(src, function() { pg.setLight(kind, vals, src) })
    run(["light"].concat(vals.length ? [kind].concat(vals) : [kind]), function(res) {
      const real = res.lighting ? res.lighting : null
      const ok = !!res.ok && res.match !== false
      const nl = Object.assign({}, real || light)
      for (const fld in lightPend) {
        const p = lightPend[fld]
        if (fld in f) { p.n--; if (real && real[fld] !== undefined) p.base = real[fld]; else if (ok) p.base = f[fld] }
        nl[fld] = p.n > 0 ? p.v : p.base
        if (p.n <= 0) delete lightPend[fld]
      }
      pg.light = nl
      if (ok) { pg.lightDirty = true; pg.err = "" }
      if (srcSeq[src] === mine) { if (ok) ap.ok(src); else ap.fail(src, pg.fail(res.ok ? { error: Th.t("The keyboard did not accept this value") } : res)) }
    }, { write: true })
  }
  // theme colour: Q3Theme owns the write (same warm lane); the page shows it on the control that asked
  property var themeKeys: []
  property int themeSatBefore: 255
  function themeAsk(key, retryFn) { begin(key, retryFn); themeKeys = themeKeys.concat([key]) }
  function setFollow(on) {
    if (!on) { Q3Theme.setFollow(false); return }
    themeAsk("follow", function() { pg.setFollow(true) })
    Q3Theme.setFollow(true)
  }
  function setThemeSat(x) {
    themeSatBefore = Q3Theme.sat
    themeAsk("sat", function() { pg.setThemeSat(x) })
    Q3Theme.setSat(x)
  }
  Connections {
    target: Q3Theme
    function onApplied(l) {
      if (l) { const nl = Object.assign({}, l); for (const f in pg.lightPend) nl[f] = pg.lightPend[f].v; pg.light = nl; pg.lightDirty = true }
      if (!Q3Theme.again) { pg.themeKeys.forEach(k => ap.ok(k)); pg.themeKeys = [] }
    }
    function onFailed(msg) {
      const ks = pg.themeKeys
      pg.themeKeys = []
      for (const k of ks) { if (k === "follow") { Q3Theme.follow = false; Q3Theme.store() } else Q3Theme.sat = pg.themeSatBefore; ap.fail(k, msg) }
    }
  }
  function saveLight() {
    const mine = begin("save", function() { pg.saveLight() })
    run(["light-save"], function(res) {
      if (!res.ok) { const why = pg.fail(res); if (srcSeq.save === mine) ap.fail("save", why); return }
      pg.light = res.lighting; pg.reapply(); pg.lightDirty = false
      if (srcSeq.save === mine) ap.ok("save")
    }, { write: true })
  }
  function restoreAll() {
    // the keymap goes back to the backup at once; a failed restore puts the old one back
    const before = keymap
    restoreArm.reset()
    if (backup) keymap = JSON.parse(JSON.stringify(backup))
    begin("restore", function() { pg.restoreAll() })
    run(["restore-keymap"], function(res) {
      if (!res.ok) { pg.keymap = before; ap.fail("restore", pg.fail(res)); return }
      ap.ok("restore")
      pg.readAll()
    }, { write: true })
  }
  function stepEffect(d, src) {
    const n = QK.EFFECT_MAX
    let v = light.effect < 2 ? (d > 0 ? 2 : n) : light.effect + d
    if (v > n) v = 2
    if (v < 2) v = n
    setLight("effect", [v], src)
  }
  function uptimeText(ms) {
    const m = Math.floor(ms / 60000)
    return m >= 60 ? Math.floor(m / 60) + " h " + (m % 60) + " min" : m + " min"
  }

  // ---- passive sysfs read (USB product, bcd, version)
  function readSys() {
    if (!e.vid || sysProc.running) return
    sysProc.command = ["sh", "-c", "for d in /sys/bus/usb/devices/*/; do if [ -f $d/idVendor ] && [ \"$(cat $d/idVendor)\" = " + e.vid + " ] && [ \"$(cat $d/idProduct)\" = " + e.pid + " ]; then echo \"$(cat $d/product 2>/dev/null) · bcd $(cat $d/bcdDevice 2>/dev/null) · USB $(cat $d/version 2>/dev/null | tr -d ' ')\"; break; fi; done"]
    sysProc.running = true
  }
  Process { id: sysProc; stdout: StdioCollector { waitForEnd: true; onStreamFinished: pg.fw = String(text).trim() } }

  // ---- the shared device frame: photo, switcher, tabs, status, headline, hints
  DeviceFrame {
    id: fr
    modeName: QK.LAYER_NAMES[pg.lyr]
    e: pg.e; tone: pg.tone; tabs: pg.tabs; tab: pg.tab
    keysMode: pg.tab === 0; keysBoxH: 326
    // backdrop plays the keyboard's own RGB effect, in its colour and speed
    fxKind: pg.light.effect < 0 ? "" : QK.effectName(pg.light.brightness === 0 ? 0 : pg.light.effect)
    fxShown: pg.tab !== 0 && pg.tab !== 4   // Keys and Macros fill the page
    fxLevel: pg.light.brightness < 0 ? 0.7 : pg.light.brightness / 255
    fxSpeed: pg.light.speed < 0 ? 0.5 : pg.light.speed / 255
    fxHue: pg.light.effect < 0 ? -1 : pg.light.hue
    fxSat: pg.light.sat
    cap1: "KEYCHRON Q3"
    cap2: "TKL · US · KNOB"
    glance: [
      { k: Th.t("Layer"), v: "L" + pg.lyr + " · " + Th.t(QK.LAYER_NAMES[pg.lyr]) },
      { k: Th.t("Keys changed"), v: pg.changes.length, tone: pg.changes.length ? pg.tone : "" },
      { k: Th.t("Lighting"), v: pg.effectText + (pg.light.brightness >= 0 ? " · " + Math.round(pg.light.brightness / 2.55) + " %" : "") },
      { k: Th.t("Knob"), v: Th.t("Volume (firmware)") },
      { k: Th.t("Connection"), v: pg.err !== "" ? Th.t("Not reachable") : "USB · VIA", tone: pg.err !== "" ? Th.urgent : Th.good }
    ]
    // the photo stays on the stage on every tab (same as the MX Keys); on Keys the key map sits in the headline
    switcher: [0, 1, 2, 3].map(i => ({ tc: Th.mode(i), ic: ["command", "command-fn", "terminal", "terminal-fn"][i], n: Th.t(QK.LAYER_NAMES[i]), s: Th.t(["Mac", "Mac Fn", "Linux", "Linux Fn"][i]), num: i + 1, on: i === pg.lyr }))
    onSwitchPick: function(i) { pg.lyr = i }
    onTabPick: function(i) { pg.setTab(i) }
    statusKind: "chip"
    statusIcon: pg.err !== "" ? "warn" : "usb"
    statusText: pg.err !== "" ? Th.t("Not reachable") : "USB"
    statusTone: pg.err !== "" ? Th.urgent : Th.good
    hints: pg.tab === pg.macrosTab ? [ { k: "Tab", t: "focus" } ] : [ { k: "1-4", t: "layer" }, { k: "click", t: "key" }, { k: "Tab", t: "focus" } ]

    // headline
    listMode: pg.tab === pg.infoTab
    eyebrow: pg.tab === pg.infoTab ? Th.t("DEVICE") : (pg.tab === 0 ? "LAYER " + pg.lyr : (pg.tab === 1 ? "LAYERS" : "LIGHTING"))
    eyebrowMeta: pg.tab === pg.infoTab ? Th.t("Read from the keyboard over VIA")
      : (pg.tab === 0 ? Th.t(QK.LAYER_NAMES[pg.lyr]) + " · US · " + Th.t("click a key to remap")
      : (pg.tab === 1 ? (pg.info ? pg.info.layers : 4) + " " + Th.t("layers in the keyboard") + " · VIA " + Th.t("protocol") + " " + (pg.info ? pg.info.protocol : "–")
      : Th.t("Live until saved · same on every layer")))
    numText: pg.tab === 0 ? "" : (pg.tab === 1 ? "L" + pg.lyr : pg.effectText)
    unit: pg.tab === 1 ? Th.t(QK.LAYER_NAMES[pg.lyr]).toUpperCase() : ""

  // Keys tab: the photo is big (DeviceFrame keysMode) with a hit-box on every key; the key details and the action picker sit under it
    // the picture is layer-aware on every tab: on a Fn layer each key shows its legend (the Keys tab hit-boxes feed the hover)
    // one view on every tab: the stipple art (shared FrostedBody) with each key's legend for THIS layer from q3.keys.json (KeyOverlay);
    // transparent keys faint; on the Layers tab keys that differ from L0 carry a dot. Keys tab: big and clickable; other tabs: the photo rect, no pointer.
    stage: [ KeyOverlay {
        art: "q3"
        box: pg.tab === 0 ? fr.keysRect : fr.photoRect
        ids: QK.KEYS.map(k => k.r + "," + k.c)
        interactive: pg.tab === 0
        focusable: pg.tab === 0
        legend: function(id) {
          if (!pg.keymap) return ""
          const p = id.split(",")
          const l = QK.legend(pg.keymap[pg.lyr][parseInt(p[0])][parseInt(p[1])])
          return l.k === "none" ? "" : l.t
        }
        faint: pg.transIds
        selColor: pg.tone
        marked: pg.tab === 1 && pg.keymap && pg.lyr > 0 ? QK.diffIds(pg.keymap, pg.lyr, 0) : []
        backlight: pg.tab === 0 && pg.light.effect >= 1 && pg.light.brightness !== 0 && pg.light.sat >= 40 && pg.light.hue >= 0 ? pg.lightTone : "transparent"
        selId: pg.tab === 0 && pg.selR >= 0 ? pg.selR + "," + pg.selC : ""
        hovId: pg.tab === 0 ? keysArea.hovKey : ""
        onHovered: function(id) { keysArea.hovKey = id }
        onPicked: function(id) { const p = id.split(","); pg.selR = parseInt(p[0]); pg.selC = parseInt(p[1]); search.focus = false }
        describe: function(id) {
          if (!pg.keymap) return ({ active: false })
          const p = id.split(","), r = parseInt(p[0]), c = parseInt(p[1])
          const code = pg.keymap[pg.lyr][r][c] ?? -1
          const was = pg.backup ? (pg.backup[pg.lyr][r][c] ?? code) : code
          const now = code >= 0 ? QK.describe(code) : ({ s: "", l: "" })
          return ({ active: pg.tab === 0, changed: was !== code, chip: pg.lyr % 2 ? QK.legend(code).full : was !== code ? QK.describe(was).s + " → " + now.l : now.l })
        }
      }, PText {
        visible: pg.tab === 1 && pg.lyr > 0
        x: fr.photoRect.x; y: fr.photoRect.y + fr.photoRect.height + 6; width: fr.photoRect.width; horizontalAlignment: Text.AlignHCenter
        text: "● " + Th.t("dot = different from L0"); color: Th.dim; px: 11.5; font.weight: Font.Normal
      }, Item {
      id: keysArea
      anchors.fill: parent
      visible: pg.tab === 0
      readonly property real topY: fr.keysRect.y + fr.keysRect.height + 22
      readonly property real h: 700 - topY
      property string hovKey: ""

      // selected key, left
      Surf {
        x: 34; y: keysArea.topY; width: 318; height: keysArea.h - 6
        tone: pg.tone
        PText { x: 18; y: 16; text: Th.t("Selected key").toUpperCase(); color: Th.dim; px: 11; font.weight: Font.DemiBold; font.letterSpacing: 2 }
        PText { visible: pg.selR < 0; x: 18; y: 44; width: 282; text: Th.t("Click a key on the photo"); color: Th.dim; px: 13; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Row {
          visible: pg.selR >= 0
          x: 18; y: 40; spacing: 8
          Chip { visible: pg.wasCode !== pg.curCode; text: QK.describe(pg.wasCode).l; tone: Th.fg2; h: 28 }
          Icon { visible: pg.wasCode !== pg.curCode; name: "play"; size: 12; color: Th.mu; y: 8 }
          Chip { text: pg.curCode >= 0 ? QK.describe(pg.curCode).l : ""; tone: pg.tone; tinted: true; h: 28
            ApplyMark { state: ap.state("key:" + pg.selId); message: ap.msg("key:" + pg.selId); tone: pg.tone; radius: 9; onRetry: ap.retry("key:" + pg.selId) } }
        }
        PText { visible: pg.selR >= 0; x: 18; y: 78; text: "L" + pg.lyr + " · " + pg.selR + "," + pg.selC; mono: true; px: 11; color: Th.dim; font.weight: Font.Normal }
        Btn { visible: pg.selR >= 0; x: 18; y: 102; text: Th.t("Reset key"); icon: "undo"; enabledState: pg.wasCode !== pg.curCode
          applyState: pg.keySrc === "reset" ? ap.state("key:" + pg.selId) : ""; onClicked: pg.resetKey() }
        // what is changed from the factory map (backup)
        Item {
          x: 18; y: 148; width: 282; height: parent.height - 148 - 12
          PText { visible: pg.changes.length > 0; text: Th.t("Changed") + " · " + pg.changes.length + " (" + pg.changedHere + " " + Th.t("on this layer") + ")"; color: Th.mu; px: 12.5; font.weight: Font.Normal }
          Flow {
            visible: pg.changes.length > 0
            y: 26; width: parent.width; spacing: 6
            Repeater {
              model: pg.changes.slice(0, 3)
              Chip {
                required property var modelData
                h: 26; px: 11.5
                text: "L" + modelData.l + " " + QK.describe(modelData.was).s + " → " + QK.describe(modelData.now).s
                tone: pg.tone; tinted: true
                Hit { name: parent.text; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { pg.lyr = parent.modelData.l; pg.selR = parent.modelData.r; pg.selC = parent.modelData.c } }
              }
            }
            PText { visible: pg.changes.length > 3; text: "+" + (pg.changes.length - 3); color: Th.dim; px: 12.5; font.weight: Font.Normal }
          }
          PText { visible: pg.changes.length === 0 && pg.loaded; width: parent.width; text: Th.t("Factory keymap · the first change saves a backup"); color: Th.dim; px: 12; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        }
      }

      // action picker, right
      Surf {
        id: picker
        x: 366; y: keysArea.topY; width: 728; height: keysArea.h - 6
        tone: pg.tone
        opacity: pg.selR >= 0 ? 1 : 0.45
        Behavior on opacity { NumberAnimation { duration: Style.duration(140) } }
        // categories
        Column {
          x: 8; y: 8; width: 164; spacing: 1
          Repeater {
            model: QK.CATEGORIES
            Rectangle {
              required property var modelData
              readonly property bool on: pg.cat === modelData.id && pg.query === ""
              width: 164; height: 28; radius: 8
              color: on ? Qt.alpha(pg.tone, 0.15) : (cmo.containsMouse ? Th.fa(0.04) : "transparent")
              Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 14; color: on ? pg.tone : Th.fg2 }
              PText { x: 33; anchors.verticalCenter: parent.verticalCenter; width: 124; text: Th.t(modelData.label); px: 12.5; font.weight: Font.Normal; color: on ? Th.fg : Th.fg2 }
              Hit { name: Th.t(modelData.label); role: Accessible.RadioButton; checked: parent.on; id: cmo; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: { pg.cat = modelData.id; pg.query = ""; search.text = ""; search.focus = false } }
            }
          }
        }
        // search
        Rectangle {
          x: 180; y: 8; width: 540; height: 34; radius: 10; color: Th.fa(0.05)
          Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 15; color: Th.mu }
          TextInput {
            id: search
            x: 38; anchors.verticalCenter: parent.verticalCenter; width: 340
            text: pg.query; color: Th.fg; font.family: Th.sans; font.pixelSize: 13; clip: true
            selectByMouse: true; enabled: pg.selR >= 0
            onTextEdited: pg.query = text
            Keys.onEscapePressed: function(e) { focus = false; e.accepted = true }
            PText { visible: search.text === "" && !search.activeFocus; text: Th.t("Search actions"); color: Th.mu; font.weight: Font.Normal }
          }
          PText { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
            text: pg.selR >= 0 ? (pg.curCode >= 0 ? QK.describe(pg.curCode).s : "") + " · L" + pg.lyr + " · " + pg.selR + "," + pg.selC : "";
            mono: true; color: Th.dim; px: 11; font.weight: Font.Normal; font.capitalization: Font.AllUppercase }
        }
        // modifiers of the combo composer
        Row {
          visible: pg.cat === "combo" && pg.query === ""
          x: 180; y: 48; spacing: 4
          Repeater {
            model: [ { n: "Ctrl", m: 1 }, { n: "Shift", m: 2 }, { n: "Alt", m: 4 }, { n: "Super", m: 8 }, { n: "Hyper", m: 15 }, { n: "Meh", m: 7 } ]
            Chip {
              required property var modelData
              readonly property bool on: modelData.m > 7 && modelData.m !== 8 ? pg.mods === modelData.m : ((pg.mods & modelData.m) === modelData.m && (modelData.m !== 7 || pg.mods === 7))
              text: Th.t(modelData.n); tone: on ? pg.tone : Th.fg2; tinted: on; h: 26; px: 12
              Hit { name: Th.t(modelData.n); role: Accessible.CheckBox; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                onClicked: { if (parent.modelData.m === 15 || parent.modelData.m === 7) pg.mods = parent.modelData.m; else pg.mods = (pg.mods === 15 || pg.mods === 7 ? 0 : pg.mods) ^ parent.modelData.m } }
            }
          }
        }
        // actions, two columns
        GridView {
          id: plist
          readonly property real topPad: pg.cat === "combo" && pg.query === "" ? 82 : 48
          x: 180; y: topPad; width: 540; height: parent.height - topPad - 8
          cellWidth: 270; cellHeight: 34
          clip: true; boundsBehavior: Flickable.StopAtBounds
          model: pg.pickItems
          onModelChanged: positionViewAtBeginning()
          delegate: Rectangle {
            id: item
            required property var modelData
            readonly property bool current: modelData.code === pg.curCode
            width: 266; height: 32; radius: 8
            color: current ? Qt.alpha(pg.tone, 0.12) : (im.containsMouse ? Th.fa(0.06) : "transparent")
            PText { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 176; text: item.modelData.label; px: 13; font.weight: item.current ? Font.Medium : Font.Normal; color: item.current ? pg.tone : Th.fg }
            Icon { visible: item.current; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 14; color: pg.tone }
            Key { visible: !item.current; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: item.modelData.short; tone: Th.dim }
            ApplyMark { state: pg.keySrc === "pick" && pg.askedCode[pg.selId] === item.modelData.code ? ap.state("key:" + pg.selId) : ""; message: ap.msg("key:" + pg.selId); tone: pg.tone; radius: 8; badge: false; onRetry: ap.retry("key:" + pg.selId) }
            Hit { name: item.modelData.label; role: Accessible.RadioButton; checked: item.current; id: im; anchors.fill: parent; hoverEnabled: true; enabled: pg.selR >= 0; cursorShape: Qt.PointingHandCursor; onClicked: pg.assign(item.modelData.code) }
          }
          PText { visible: plist.count === 0; x: 10; y: 10; text: pg.cat === "combo" ? Th.t("Pick modifiers above") : Th.t("No match"); color: Th.dim; px: 12.5; font.weight: Font.Normal }
        }
        ScrollCue { target: plist }
      }
    } ]

    // ================= Layers =================
    Item {
      visible: pg.tab === 1; width: 600; height: FrameMetrics.row(0) + 113 + 14 + 3 * 50 + 40
      Row {
        y: FrameMetrics.row(0); spacing: 9
        Repeater {
          model: 4
          Rectangle {
            id: card
            required property int index
            readonly property bool on: index === pg.lyr
            readonly property int own: pg.keymap ? QK.ownKeys(pg.keymap, index) : 0
            readonly property int diff: pg.keymap && index > 0 ? QK.diffLayer(pg.keymap, index, 0) : 0
            readonly property int chg: pg.keymap && pg.backup ? QK.diffKeys(pg.keymap, pg.backup, index) : 0
            width: 143; height: 113; radius: 14
            color: on ? Qt.alpha(pg.tone, 0.12) : (cm.containsMouse ? Th.fa(0.06) : Th.fa(0.035))
            border.width: 1; border.color: on ? Qt.alpha(pg.tone, 0.45) : Th.fa(0.08)
            Behavior on color { ColorAnimation { duration: Style.duration(160) } }
            PText { x: 14; y: 14; text: "L" + card.index; mono: true; px: 11; font.letterSpacing: 1.5; color: card.on ? pg.tone : Th.mu; font.weight: Font.DemiBold }
            Icon { visible: card.on; x: parent.width - 28; y: 12; name: "check"; size: 14; color: pg.tone }
            PText { x: 14; y: 34; text: Th.t(QK.LAYER_NAMES[card.index]); px: 18; font.weight: Font.Normal; color: Th.fg }
            PText { x: 14; y: 62; width: 118; text: Th.t(QK.LAYER_NOTES[card.index]); px: 11.5; font.weight: Font.Normal; color: Th.dim }
            PText { x: 14; y: 84; width: 118; px: 11.5; font.weight: Font.Normal; color: card.chg > 0 || card.index > 0 ? pg.tone : Th.mu
              text: !pg.keymap ? "–" : card.own + " " + Th.t("keys") + (card.index > 0 ? " · " + card.diff + " ≠ L0" : (card.chg > 0 ? " · " + card.chg + " " + Th.t("changed") : "")) }
            Hit { name: Th.t(QK.LAYER_NAMES[card.index]); role: Accessible.RadioButton; checked: card.on; id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.lyr = card.index }
          }
        }
      }
      Item {
        y: FrameMetrics.row(0) + 113 + 14; width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Default layer"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal; elide: Text.ElideNone }
        PText { x: FrameMetrics.ctlX; y: 8; text: Th.t("Set by the Mac / Win switch on the keyboard"); color: Th.fg2; px: 13; font.weight: Font.Normal }
      }
      Item {
        y: FrameMetrics.row(0) + 113 + 14 + 50; width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Switch with"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal; elide: Text.ElideNone }
        PText { x: FrameMetrics.ctlX; y: 8; width: 600 - FrameMetrics.ctlX - 130; color: Th.fg2; px: 13; font.weight: Font.Normal
          text: {
            if (!pg.keymap) return "–"
            const seen = []
            for (let l = 0; l < pg.keymap.length; l++) for (const k of QK.KEYS) { const c = pg.keymap[l][k.r][k.c]; if (c >= 0x5010 && c < 0x5900) { const d = QK.describe(c).s; if (seen.indexOf(d) < 0) seen.push(d) } }
            return seen.length ? seen.join(" · ") : Th.t("No layer keys")
          } }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Th.t("Change in Keys"); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
      }
      Item {
        y: FrameMetrics.row(0) + 113 + 14 + 100; width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Knob turn"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal; elide: Text.ElideNone }
        PText { x: FrameMetrics.ctlX; y: 8; text: Th.t("Volume (firmware)"); color: Th.fg2; px: 13; font.weight: Font.Normal }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Th.t("Press") + ": " + (pg.knobCode >= 0 ? QK.describe(pg.knobCode).l : "–"); color: Th.dim; px: 12; font.weight: Font.Normal }
      }
      PText { y: FrameMetrics.row(0) + 113 + 14 + 150; x: FrameMetrics.ctlX; width: 500; wrapMode: Text.WordWrap; text: Th.t("Turning the knob is fixed in the firmware; VIA cannot remap it. Pressing it is a normal key."); color: Th.dim; px: 12; font.weight: Font.Normal }
    }


    // ================= Lighting =================
    Item {
      visible: pg.tab === 2; width: 600; height: FrameMetrics.row(6) + 38 + 8
      opacity: pg.light.effect >= 0 ? 1 : 0.5
      // effect
      Item {
        y: FrameMetrics.row(1); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; elide: Text.ElideNone; text: Th.t("Effect"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        // the Q3 firmware refuses effect 0 over VIA: Off is brightness 0, and Solid brings the last brightness back
        Seg { accName: Th.t("Effect"); x: FrameMetrics.ctlX; model: [Th.t("Off"), Th.t("Solid"), pg.light.effect > 1 ? Th.t(QK.effectName(pg.light.effect)) : Th.t("Other")]; index: pg.light.brightness === 0 ? 0 : Math.min(2, Math.max(1, pg.light.effect)); tone: Th.fg
          applyState: ap.state("eff"); applyMsg: ap.msg("eff"); onRetry: ap.retry("eff")
          onPicked: function(i) {
            if (i === 0) { if (pg.light.brightness > 0) { pg.lastBright = pg.light.brightness; pg.setLight("brightness", [0], "eff") } }
            else if (pg.light.brightness === 0) pg.setLight("brightness", [pg.lastBright], "eff")
            else if (i === 1) { if (pg.light.effect !== 1) pg.setLight("effect", [1], "eff") }
            else if (pg.light.effect < 2) pg.stepEffect(1, "eff")
          } }
        Row { anchors.right: parent.right; spacing: 6
          Btn { accName: Th.t("Previous effect"); icon: "minus"; applyState: ap.state("minus"); applyMsg: ap.msg("minus"); onRetry: ap.retry("minus"); onClicked: pg.stepEffect(-1, "minus") }
          Btn { accName: Th.t("Next effect"); icon: "plus"; applyState: ap.state("plus"); applyMsg: ap.msg("plus"); onRetry: ap.retry("plus"); onClicked: pg.stepEffect(1, "plus") } }
      }
      // colour: locked while the colour follows the theme
      Item {
        y: FrameMetrics.row(2); width: 600; height: FrameMetrics.rowH
        enabled: !Q3Theme.follow; opacity: Q3Theme.follow ? 0.38 : 1
        PText { y: 8; width: FrameMetrics.labelW; elide: Text.ElideNone; text: Th.t("Colour"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Row {
          x: FrameMetrics.ctlX; y: 3; spacing: 8
          Repeater {
            model: QK.SWATCHES
            Rectangle {
              required property var modelData
              readonly property bool on: Math.abs(pg.light.hue - modelData.h) < 6 && Math.abs(pg.light.sat - modelData.s) < 24
              width: 28; height: 28; radius: 14; color: QK.hsvHex(modelData.h, modelData.s, 1)
              border.width: on ? 2 : 0; border.color: Th.fg
              ApplyMark { state: pg.swAsk === parent.modelData.h + "," + parent.modelData.s ? ap.state("swatch") : ""; message: ap.msg("swatch"); radius: 14; onRetry: ap.retry("swatch") }
              Hit { name: Th.t("Colour %1").arg(QK.hsvHex(parent.modelData.h, parent.modelData.s, 1)); role: Accessible.RadioButton; checked: parent.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { pg.swAsk = parent.modelData.h + "," + parent.modelData.s; pg.setLight("color", [parent.modelData.h, parent.modelData.s], "swatch") } }
            }
          }
        }
        Item {
          x: 332; y: 0; width: 240; height: 34
          property real drag: -1
          readonly property real shown: drag >= 0 ? drag : pg.light.hue
          Rectangle { y: 14; width: parent.width; height: 6; radius: 3
            gradient: Gradient { orientation: Gradient.Horizontal
              GradientStop { position: 0.0; color: "#ff0000" } GradientStop { position: 0.17; color: "#ffff00" } GradientStop { position: 0.33; color: "#00ff00" }
              GradientStop { position: 0.5; color: "#00ffff" } GradientStop { position: 0.67; color: "#0000ff" } GradientStop { position: 0.83; color: "#ff00ff" } GradientStop { position: 1.0; color: "#ff0000" } } }
          Rectangle { x: parent.shown / 255 * (parent.width - 18); y: 8; width: 18; height: 18; radius: 9; color: QK.hsvHex(parent.shown, 255, 1); border.width: 2; border.color: "#ffffff"
            ApplyMark { state: ap.state("hue"); message: ap.msg("hue"); radius: 9; onRetry: ap.retry("hue") } }
          Hit { name: Th.t("Hue"); description: String(Math.round(parent.shown)); role: Accessible.Slider
onStepped: function(d) { pg.setLight("color", [Math.max(0, Math.min(255, Math.round(pg.light.hue + d * 8))), pg.light.sat < 40 ? 200 : pg.light.sat], "hue") }

            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
            function hue(mx) { return Math.max(0, Math.min(255, Math.round((mx - 9) / (width - 18) * 255))) }
            onPressed: function(m) { parent.drag = hue(m.x) }
            onPositionChanged: function(m) { if (pressed) parent.drag = hue(m.x) }
            onReleased: { const h = parent.drag; parent.drag = -1; if (h >= 0) pg.setLight("color", [h, pg.light.sat < 40 ? 200 : pg.light.sat], "hue") }
            onCanceled: parent.drag = -1
          }
        }
      }
      // brightness and speed
      Repeater {
        model: [ { y: FrameMetrics.row(3), n: "Brightness", k: "brightness" }, { y: FrameMetrics.row(4), n: "Speed", k: "speed" } ]
        Item {
          id: sr
          required property var modelData
          y: modelData.y; width: 600; height: 34
          property real drag: -1
          readonly property real val: modelData.k === "brightness" ? pg.light.brightness : pg.light.speed
          readonly property real shown: drag >= 0 ? drag : Math.max(0, val)
          PText { y: 8; width: FrameMetrics.labelW; elide: Text.ElideNone; text: Th.t(sr.modelData.n); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
          Item {
            x: FrameMetrics.ctlX; width: 400; height: 34
            Rectangle { y: 15; width: 400; height: 4; radius: 2; color: Th.fa(0.1) }
            Rectangle { y: 15; width: 400 * sr.shown / 255; height: 4; radius: 2
              gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(pg.tone, 0.15) } GradientStop { position: 1; color: pg.tone } } }
            Rectangle { x: 400 * sr.shown / 255 - 9; y: 8; width: 18; height: 18; radius: 9; color: "#ffffff"
              ApplyMark { state: ap.state(sr.modelData.k); message: ap.msg(sr.modelData.k); tone: pg.tone; radius: 9; onRetry: ap.retry(sr.modelData.k) } }
            Hit { name: Th.t(sr.modelData.n); description: String(Math.round(sr.shown)); role: Accessible.Slider
onStepped: function(d) { pg.setLight(sr.modelData.k, [Math.max(0, Math.min(255, Math.round(sr.shown + d * 8)))], sr.modelData.k) }

              x: -9; width: 418; height: parent.height; cursorShape: Qt.PointingHandCursor  // 9 px each side: the handle overhangs the track
              function v(mx) { const x = mx - 9; return x <= 4 ? 0 : (x >= 396 ? 255 : Math.round(x / 400 * 255)) }
              onPressed: function(m) { sr.drag = v(m.x) }
              onPositionChanged: function(m) { if (pressed) sr.drag = v(m.x) }
              onReleased: { const x = sr.drag; sr.drag = -1; if (x >= 0) pg.setLight(sr.modelData.k, [x], sr.modelData.k) }
              onCanceled: sr.drag = -1
            }
          }
          PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: sr.val < 0 ? "–" : Math.round(sr.shown / 255 * 100) + " %"; color: Th.dim; px: 12; font.weight: Font.Normal }
        }
      }
      // saturation: how much colour against white (0 = white, 100 % = the full hue)
      Item {
        id: satRow
        y: FrameMetrics.row(5); width: 600; height: 34
        property real drag: -1
        readonly property real shown: drag >= 0 ? drag : (Q3Theme.follow ? Q3Theme.sat : Math.max(0, pg.light.sat))
        PText { y: 8; width: FrameMetrics.labelW; elide: Text.ElideNone; text: Th.t("Saturation"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Item {
          x: FrameMetrics.ctlX; width: 400; height: 34
          Rectangle { y: 14; width: 400; height: 6; radius: 3
            gradient: Gradient { orientation: Gradient.Horizontal
              GradientStop { position: 0; color: "#ffffff" } GradientStop { position: 1; color: QK.hsvHex(pg.light.hue, 255, 1) } } }
          Rectangle { x: 400 * satRow.shown / 255 - 9; y: 8; width: 18; height: 18; radius: 9; color: QK.hsvHex(pg.light.hue, satRow.shown, 1); border.width: 2; border.color: "#ffffff"
            ApplyMark { state: ap.state("sat"); message: ap.msg("sat"); radius: 9; onRetry: ap.retry("sat") } }
          Hit { name: Th.t("Saturation"); description: String(Math.round(satRow.shown)); role: Accessible.Slider
onStepped: function(d) { const x = Math.max(0, Math.min(255, Math.round(satRow.shown + d * 8))); if (Q3Theme.follow) pg.setThemeSat(x); else pg.setLight("color", [pg.light.hue, x], "sat") }

            x: -9; width: 418; height: parent.height; cursorShape: Qt.PointingHandCursor  // 9 px each side: the handle overhangs the track
            function v(mx) { const x = mx - 9; return x <= 4 ? 0 : (x >= 396 ? 255 : Math.round(x / 400 * 255)) }
            onPressed: function(m) { satRow.drag = v(m.x) }
            onPositionChanged: function(m) { if (pressed) satRow.drag = v(m.x) }
            onReleased: { const x = satRow.drag; satRow.drag = -1; if (x >= 0) { if (Q3Theme.follow) pg.setThemeSat(x); else pg.setLight("color", [pg.light.hue, x], "sat") } }
            onCanceled: satRow.drag = -1
          }
        }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Math.round(satRow.shown / 255 * 100) + " %"; color: Th.dim; px: 12; font.weight: Font.Normal }
      }
      // colour source, first: Theme locks the colour to the Omarchy accent (re-applied on every theme change, saturation stays yours)
      Item {
        y: FrameMetrics.row(0); width: 600; height: FrameMetrics.rowH
        PText { y: 8; width: FrameMetrics.labelW; elide: Text.ElideNone; text: Th.t("Colour from"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
        Seg { accName: Th.t("Colour from"); x: FrameMetrics.ctlX; model: [Th.t("Theme"), Th.t("Manual")]; index: Q3Theme.follow ? 0 : 1; tone: Th.fg
          applyState: ap.state("follow"); applyMsg: ap.msg("follow"); onRetry: ap.retry("follow")
          onPicked: function(i) { pg.setFollow(i === 0) } }
        PText { anchors.right: parent.right; y: FrameMetrics.hintY; text: Q3Theme.follow ? Th.t("Follows every theme change") : Th.t("You pick the colour"); color: Th.dim; px: 12; font.weight: Font.Normal }
      }
      // persist
      Item {
        y: FrameMetrics.row(6); width: 600; height: 38
        Rectangle {
          x: FrameMetrics.ctlX; width: sv.implicitWidth + 28; height: 36; radius: 11
          color: svm.containsMouse ? Qt.lighter(pg.tone, 1.1) : pg.tone
          scale: svm.pressed ? 0.96 : 1
          Behavior on scale { NumberAnimation { duration: Style.duration(70) } }
          ApplyMark { state: ap.state("save"); message: ap.msg("save"); radius: 11; onRetry: ap.retry("save") }
          Row { id: sv; anchors.centerIn: parent; spacing: 8
            Icon { name: "check"; size: 15; color: Th.on; anchors.verticalCenter: parent.verticalCenter }
            PText { text: Th.t("Save to keyboard"); color: Th.on; px: 13; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
          Hit { name: Th.t("Save to keyboard"); id: svm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pg.saveLight() }
        }
        PText { anchors.right: parent.right; y: 11; px: 12; font.weight: Font.Normal; color: pg.lightDirty ? pg.tone : Th.dim
          text: pg.lightDirty ? Th.t("Changed, not saved yet") : Th.t("Saved in the keyboard memory") }
      }
    }


    // ================= Device =================
    Column {
      visible: pg.tab === pg.infoTab
      y: FrameMetrics.listRow(0); width: 600
      Repeater {
        model: [
          [Th.t("Model"), "Keychron Q3 Knob · QMK " + Th.t("firmware")],
          [Th.t("Layout"), "TKL · " + QK.KEYS.length + " " + Th.t("keys") + " US · " + Th.t("rotary knob")],
          [Th.t("Protocol"), pg.info ? "VIA " + pg.info.protocol + " · " + Th.t("not Vial") : "–"],
          [Th.t("Memory"), pg.info ? pg.info.layers + " " + Th.t("layers") + " · " + Th.t("keymap stored in the keyboard") : "–"],
          [Th.t("Macros"), pg.info ? pg.info.macro_count + " " + Th.t("slots") + " · " + pg.info.macro_size + " B " + Th.t("buffer") : "–"],
          [Th.t("Connection"), "USB-C · " + Th.t("wired")],
          [Th.t("USB"), (pg.e.vid || "–") + ":" + (pg.e.pid || "–") + " · " + (pg.fw || "–")],
          [Th.t("Uptime"), pg.info ? pg.uptimeText(pg.info.uptime_ms) : "–"]
        ]
        Item {
          required property var modelData
          width: 600; height: 38
          Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
          PText { width: FrameMetrics.listLabelW; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Th.mu; px: 13; font.weight: Font.Normal }
          PText { x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; width: 440; text: modelData[1]; px: 13.5 }
        }
      }
      KbLayoutRow { match: "keychron-q3"; tone: pg.tone }
      Item { width: 600; height: 16 }
      PText { width: 600; text: Th.t("Offline") + " · " + Th.t("No account") + " · " + Th.t("No telemetry") + " · " + Th.t("Never resets or flashes the keyboard"); color: Th.dim; px: 12; font.weight: Font.Normal }
      Item { width: 600; height: 16 }
      Surf {
        width: 600; height: 108
        tone: pg.tone
        PText { x: 18; y: 14; text: Th.t("Backups of the factory settings"); color: Th.mu; px: 12; font.weight: Font.Normal }
        PText { x: 18; y: 40; width: 560; text: "~/.local/state/io.github.sirallap.rigset/q3-keymap-backup.json"; mono: true; px: 11.5; color: Th.fg2; font.weight: Font.Normal }
        PText { x: 18; y: 60; width: 560; text: "~/.local/state/io.github.sirallap.rigset/q3-backup.json"; mono: true; px: 11.5; color: Th.fg2; font.weight: Font.Normal }
        Btn { x: 600 - width - 14; y: 64; text: restoreArm.armed ? Th.t("Click again to confirm") : Th.t("Restore keymap")
          icon: "undo"; enabledState: pg.changes.length > 0
          applyState: ap.state("restore"); applyMsg: ap.msg("restore"); onRetry: ap.retry("restore")
          onClicked: restoreArm.press() }
        ConfirmArm { id: restoreArm; onConfirmed: pg.restoreAll() }
      }
    }
  }
  // MACROS: whole tab = Q3Macros (Q3Macros.qml, self-contained). The backdrop hides the stage and the right column body, not the footer hints.
  // Only the right column is covered: photo, caption, At a glance and layer pills stay like on every other tab (F21).
  // Q3Macros is 700 wide; it is scaled to the 600 px column.
  Rectangle { visible: pg.tab === pg.macrosTab; x: FrameMetrics.colX; y: 70; width: FrameMetrics.colW; height: parent.height - 70 - 100; color: Th.bg1 }
  Q3Macros { id: macros; visible: pg.tab === pg.macrosTab; active: pg.active && pg.tab === pg.macrosTab; x: FrameMetrics.colX; y: 96; scale: FrameMetrics.colW / 700; transformOrigin: Item.TopLeft; tone: pg.tone }
}
