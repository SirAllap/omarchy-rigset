import QtQuick
import Quickshell
import QtQuick.Effects
import Quickshell.Io
import qs.Commons

// Hover card of the bar widget: one row per connected device (photo, name, one status line, one big value).
// Look-only: the empty mask lets every click and the focus fall through to the bar.
// Bar tooltip hover opens it after a short delay; it never takes the focus.
Item {
  id: tip
  property Item target: null          // the bar button the card hangs from
  property var store: null            // the mouse Store
  property var devices: []            // Devices.list
  property bool micMuted: false       // from MicMute
  property bool want: false           // pointer is over the widget
  property string position: "top"     // bar side: top | bottom | left | right
  property bool playing: false        // headphones are the running audio sink
  property bool ready: false          // a device scan finished once
  property int q3Layer: -1            // default layer read from the keyboard (0-based), -1 = unknown
  signal scanRequested()

    readonly property var levels: ({ "Full": 100, "High": 80, "Normal": 50, "Low": 15, "Critical": 5 })
  readonly property bool horiz: position === "top" || position === "bottom"

  function powerOf(e) {
    const p = e.power
    if (!p || (p.pct < 0 && !levels[p.level])) return null
    return { v: p.pct >= 0 ? p.pct : levels[p.level], text: p.pct >= 0 ? p.pct + "%" : Th.t(p.level) }
  }
  function linkIcon(link) { return link === "usb" ? "plug" : (link === "bluetooth" ? "bt" : (link === "display" ? "monitor" : "wifi")) }
  function photo(e) {
    if (e.id === "prox") return Th.asset("art/prox-art.png")
    const n = e.name || ""
    if (/Q3/i.test(n)) return Th.asset("art/q3-art.png")
    if (/MX Keys/i.test(n)) return Th.asset("art/mxkeys-art.png")
    if (/MX Master 3/i.test(n)) return Th.asset("art/mx-art.png")
    if (e.kind === "mic" && /Yeti Nano/i.test(n)) return Th.asset("art/yeti-art.png")
    if (/WH-1000XM/i.test(n)) return Th.asset("art/xm4-art.png")
    if (e.kind === "headphones" && /ATH-M50x/i.test(n)) return Th.asset("art/ath-art.png")
    if (e.kind === "headphones" && /^HUAWEI FreeBuds Pro$/i.test(n)) return Th.asset("art/huawei-art.png")
    if (e.kind === "keyboard" && /^DH747 BCORNE$/i.test(n)) return Th.asset("art/bcorne-art.png")
    if (e.kind === "monitor") return Th.asset("art/monitor-art.png")
    return ""
  }
  // order of the card: mouse, mic, headphones, keyboard
  readonly property var rank: ({ mouse: 0, mic: 1, headphones: 2, keyboard: 3, monitor: 4 })

  readonly property var rows: {
    const out = []
    const st = tip.store
    if (st && st.connected) {
      const c = st.cur
      const prof = c >= 0 ? (st.profileName(c) || Th.names[c]) : ""
      const setup = st.perm !== "ok"
      const low = st.battery >= 0 && st.battery < 20 && !st.charging
      const line = setup ? Th.t("G PRO mouse needs a one-time setup")
        : (prof ? Th.t("Profile") + " " + prof + " · " + st.dpi + " DPI" : st.dpi + " DPI") + (st.autoLive ? " · " + Th.t("LIVE") : "")
      const la = st.autoLive && st.liveApp >= 0 ? (st.apps || [])[st.liveApp] : null
      const appAcc = la ? st.accentOf(st.liveApp) : null
      const pe = tip.devices.find(e => e.id === "prox")
      out.push({ id: "prox", kind: "mouse", photo: photo({ id: "prox" }), name: "PRO X", line: la && la.name && !setup ? la.name + " · " + st.dpi + " DPI · " + Th.t("LIVE") : line,
                 big: setup ? Th.t("Setup") : (st.battery >= 0 ? st.battery + "%" : "–"), bar: st.battery >= 0 && !setup ? st.battery : -1,
                 bolt: st.charging, link: pe && pe.detected !== false ? pe.link : "", tone: appAcc || Th.c, art: Th.artTone(appAcc || (c >= 0 ? Th.acc(c) : Th.neutral)), bad: low })
    }
    for (const e of tip.devices) {
      if (e.detected === false || e.id === "prox") continue
      const p = powerOf(e)
      const yeti = e.kind === "mic" && /yeti/i.test(e.name || "")
      const muted = yeti && tip.micMuted
      const row = { id: e.id, kind: e.kind, photo: photo(e), name: e.kind === "headphones" ? String(e.name).replace(/^LE_/, "") : (e.short || e.name), line: "", big: "", bar: -1, bolt: false,
                    link: e.link, tone: Th.good, art: Th.artTone(Th.deviceTone(e, FxState.get(e.id))), rainbow: /^DH747 BCORNE$/i.test(e.name || "") && FxState.bcGame, bad: false, icon: e.kind === "mic" ? (muted ? "mic-off" : "mic") : (e.kind === "headphones" ? "headphones" : (e.kind === "keyboard" ? "kbd" : (e.kind === "monitor" ? "monitor" : "mouse"))) }
      if (e.kind === "mic") {
        row.line = (muted ? Th.t("Muted") + " · " : "") + (e.viaVoice ? "Rigset Voice" : (e.isDefault ? Th.t("Default input") : Th.t("Not the default input")))
        row.big = muted ? Th.t("Mic state: muted") : Th.t("Mic state: on")
        row.bad = muted
        row.tone = muted ? Th.urgent : Th.good
      } else if (e.kind === "headphones") {
        row.line = tip.playing ? Th.t("Playing") : Th.t("Connected")
        row.tone = Th.warn
      } else if (e.kind === "monitor") {
        row.line = Th.t("Brightness"); row.big = e.brightness >= 0 ? e.brightness + "%" : (e.brightness === -2 ? Th.t("Reading…") : Th.t("No DDC")); row.tone = Th.c
      } else if (/Q3/i.test(e.name || "")) {
        row.line = tip.q3Layer >= 0 ? Th.t("Layer %1 · wired").arg(tip.q3Layer + 1) : Th.t("Wired"); row.big = "USB"
      } else {
        row.line = e.link === "bluetooth" ? "Bluetooth" : (e.link === "usb" ? Th.t("Wired") : Th.t("Paired"))
        row.tone = Th.c
      }
      if (p) { row.big = p.text; row.bar = p.v; row.bad = row.bad || p.v < 20 }
      if (row.big === "") row.big = "–"
      if (row.bad) row.tone = Th.urgent
      out.push(row)
    }
    out.sort((a, b) => (tip.rank[a.kind] - tip.rank[b.kind]) || (a.id === "prox" ? -1 : (b.id === "prox" ? 1 : 0)))
    return out
  }

  // ---- show: a short delay, like the bar's own tooltips; hidden as soon as the pointer leaves
  property bool shown: false
  onWantChanged: {
    if (want) showT.restart()
    else { showT.stop(); shown = false }
  }
  // work starts only once the card really opens (a pointer just passing over the icon starts nothing), and at most once per 5 s
  property double lastWork: 0
  Timer {
    id: showT; interval: 400
    onTriggered: {
      if (!tip.want) return
      const now = Date.now()
      if (now - tip.lastWork > 5000 || !tip.ready) {
        tip.lastWork = now
        tip.scanRequested(); sinkProc.running = true; layerProc.running = true
      }
      tip.shown = true
    }
  }
  // the Bluetooth sink is "RUNNING" while sound plays through the headphones
  Process {
    id: sinkProc
    command: ["sh", "-c", "pactl list short sinks 2>/dev/null | grep bluez | grep -c RUNNING"]
    stdout: SplitParser { onRead: function(l) { tip.playing = parseInt(l) > 0 } }
  }

  // default layer of the Q3 (read-only raw HID query, see q3-ctl layer); stays unknown when the firmware cannot tell
  Process {
    id: layerProc
    command: ["python3", "-I", Th.helper("q3-ctl"), "layer"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: {
      try { const j = JSON.parse(text); tip.q3Layer = j.ok === true && j.layer >= 0 && j.layer < 16 ? j.layer : -1 } catch (x) { tip.q3Layer = -1 }
    } }
  }

  PopupWindow {
    id: win
    visible: tip.shown && tip.ready && tip.target !== null
    color: "transparent"
    mask: Region {}
    implicitWidth: 420 + 2 * pad
    implicitHeight: card.implicitHeight + padTop + pad
    readonly property real pad: 0      // nothing draws outside the rounded card: no shadow, no glow (the PRO X drives nothing global)
    // top bar: a thin top margin, so the transparent window never covers the bar (and cannot be pushed off screen)
    readonly property real padTop: tip.position === "top" ? 12 : pad
    // like the bar's own tooltip: anchored to the bar window with mapped coordinates, and kept on screen
    readonly property var barWin: tip.target ? tip.target.QsWindow.window : null
    anchor {
      window: win.barWin
      adjustment: PopupAdjustment.Slide
      edges: Edges.Top | Edges.Left
      gravity: Edges.Bottom | Edges.Right
      rect.width: 1
      rect.height: 1
      onAnchoring: {
        const t = tip.target
        if (!t) return
        if (!win.barWin) return
        const w = win.implicitWidth, h = win.implicitHeight
        let lx, ly
        // horizontal bar: the arrow sits 65 px from the card's right edge and points at the widget's centre
        if (tip.position === "left") { lx = t.width + 6 - win.pad; ly = t.height / 2 - h / 2 }
        else if (tip.position === "right") { lx = -w - 6 + win.pad; ly = t.height / 2 - h / 2 }
        else {
          lx = t.width / 2 - (w - win.pad - 65)
          ly = tip.position === "bottom" ? -h - 6 + win.pad : t.height + 6 - win.padTop
        }
        const pt = win.barWin.contentItem.mapFromItem(t, lx, ly)
        anchor.rect.x = Math.round(pt.x)
        anchor.rect.y = Math.round(pt.y)
      }
    }

    Rectangle {
      id: card
      x: win.pad; y: win.padTop
      width: 420
      implicitHeight: body.implicitHeight + 28
      radius: 18
      color: Qt.alpha(Th.bg1, 0.96)
      border.width: 1; border.color: Th.fa(0.12)
      opacity: win.visible ? 1 : 0
      Behavior on opacity { NumberAnimation { duration: Style.duration(140) } }

      // arrow towards the widget: half a diamond with the card's own edge line, clipped at the card side
      Item {
        id: arrow
        readonly property bool atTop: tip.position === "top"
        readonly property bool atLeft: tip.position === "left"
        width: tip.horiz ? 20 : 11; height: tip.horiz ? 11 : 20
        clip: true
        x: tip.horiz ? card.width - 65 - 10 : (atLeft ? -10 : card.width - 1)
        y: tip.horiz ? (atTop ? -10 : card.height - 1) : card.height / 2 - 10
        Rectangle {
          width: 14; height: 14; rotation: 45
          x: tip.horiz ? 3 : (arrow.atLeft ? 10 - 7 : 1 - 7 + 0)
          y: tip.horiz ? (arrow.atTop ? 10 - 7 : 1 - 7) : 3
          color: card.color
          border.width: 1; border.color: Th.fa(0.12)
        }
      }

      Column {
        id: body
        x: 14; y: 14; width: parent.width - 28
        spacing: 0
        Item {
          width: parent.width; height: 34
          Row {
            anchors.left: parent.left; anchors.leftMargin: 4; anchors.top: parent.top; anchors.topMargin: 2
            spacing: 8
            Icon { name: "rigset"; size: 18; color: Th.c; anchors.verticalCenter: parent.verticalCenter }
            PText { text: "Rigset"; px: 15; font.weight: Font.Bold; color: Th.fg; anchors.verticalCenter: parent.verticalCenter }
          }
          PText {
            anchors.right: parent.right; anchors.rightMargin: 4; anchors.top: parent.top; anchors.topMargin: 5
            text: tip.rows.length === 1 ? Th.t("1 connected") : Th.t("%1 connected").arg(tip.rows.length)
            visible: tip.rows.length > 0
            px: 12; font.weight: Font.DemiBold; color: Th.mu
          }
        }
        PText {
          visible: tip.rows.length === 0
          width: parent.width; height: 44; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
          text: Th.t("Nothing connected"); px: 13; color: Th.mu
        }
        Column {
          width: parent.width; spacing: 6
          Repeater {
            model: tip.rows
            delegate: Rectangle {
              id: row
              required property var modelData
              width: parent.width; height: 64; radius: 12
              color: modelData.bad ? Qt.alpha(Th.urgent, 0.08) : Th.fa(0.04)
              border.width: 1; border.color: modelData.bad ? Qt.alpha(Th.urgent, 0.35) : Th.fa(0.07)
              Rectangle {
                x: 12; y: 10; width: 52; height: 44; radius: 10
                color: Qt.alpha(row.modelData.art || row.modelData.tone, 0.13)   // the device's mode colour, never a status colour
                // one fixed box for every art: its file aspect is kept (no stretch) and its opaque part fits the box, centred
                DevicePhoto {
                  id: pic
                  objectName: "tipArt"
                  readonly property real fit: implicitWidth > 0 && implicitHeight > 0 ? Math.min(44 / (implicitWidth * Math.max(0.01, opW)), 38 / (implicitHeight * Math.max(0.01, opH))) : 0
                  width: implicitWidth * fit; height: implicitHeight * fit
                  x: (parent.width - width * (opBox[0] + opBox[2])) / 2; y: (parent.height - height * (opBox[1] + opBox[3])) / 2
                  asynchronous: true
                  sourceHeight: 160
                  source: row.modelData.photo
                  tint: row.modelData.art
                  rainbow: !!row.modelData.rainbow
                  visible: status === Image.Ready
                }
                Icon { anchors.centerIn: parent; visible: !pic.visible; name: row.modelData.icon || row.modelData.kind; size: 22; color: Th.fg2 }
              }
              Column {
                x: 76; y: 12; width: parent.width - 76 - 96
                spacing: 3
                Row {
                  spacing: 6
                  Icon { name: row.modelData.icon || row.modelData.kind; size: 14; color: Th.fg2; anchors.verticalCenter: parent.verticalCenter }
                  PText { text: row.modelData.name; px: 14; font.weight: Font.DemiBold; color: Th.fg; anchors.verticalCenter: parent.verticalCenter }
                }
                PText { width: parent.width; text: row.modelData.line; px: 12.5; color: Th.mu }
              }
              Column {
                anchors.right: parent.right; anchors.rightMargin: 12; y: 12
                spacing: 4
                PText { anchors.right: parent.right; text: row.modelData.big; px: 15; font.weight: Font.Bold; color: row.modelData.tone }
                Row {
                  anchors.right: parent.right; spacing: 4
                  Icon { visible: row.modelData.bolt; name: "bolt"; size: 12; color: Th.good; anchors.verticalCenter: parent.verticalCenter }
                  Rectangle {
                    visible: row.modelData.bar >= 0
                    width: 26; height: 6; radius: 3; color: Th.fa(0.14); anchors.verticalCenter: parent.verticalCenter
                    Rectangle { width: parent.width * Math.max(0, Math.min(100, row.modelData.bar)) / 100; height: parent.height; radius: 3; color: row.modelData.tone }
                  }
                  Icon { visible: row.modelData.link !== ""; name: tip.linkIcon(row.modelData.link); size: 12; color: Th.mu; anchors.verticalCenter: parent.verticalCenter }
                }
              }
            }
          }
        }
        Item {
          width: parent.width; height: 34
          PText { anchors.left: parent.left; anchors.leftMargin: 4; anchors.bottom: parent.bottom; anchors.bottomMargin: 2; text: Th.t("Click: open rigset"); px: 12; color: Th.dim }
        }
      }
    }
  }
}
