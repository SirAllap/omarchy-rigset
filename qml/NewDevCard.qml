import QtQuick
import QtQuick.Shapes
import Quickshell.Io
import qs.Commons

// "New device" tile of the All bento (AllHome gives it its slot). Read only: `rigset-ctl newdev` lists devices Rigset
// does not know. Main action: "Request support" opens the device-request issue of the Rigset repo with the name and the USB ID filled in.
// Look: ONE centred view: icon with a soft accent glow, name, type · connection, a short "does not know" line, then at once one
// full-width button; the ⋯ menu sits top-right.
// The quiet "⋯" button holds "Not now" (hides it until the device reconnects) and "Not a device for Rigset" (hides it for good;
// Settings, section Ignored, lists them, "Show again" there). When the registry gains the device, the card goes and `wired` fires.
Surf {
  id: c
  property bool active: false
  property int scanSeq: 0                 // AllHome bumps it on every device scan (RigsetPanel.scanSeq)
  readonly property string helper: Th.helper("rigset-ctl")
  property var found: []
  property var registered: []
  property var unsupported: []            // [{id, name, kind, link, vid, pid}] input/audio devices with no page (read from the same scan)
  property string issueUrl: ""            // the device-request issue template of the upstream repo; empty = no link
  property var ignored: []                // [{id, name}] "Not a device for Rigset", kept in state
  property bool shown: true               // Settings > New devices: off = no card
  property var tracked: null              // {id, name} of a device being wired: when the registry gains it, `wired` fires
  readonly property var dev: found.find(d => d.offer) || null
  readonly property var kindNames: ({ headphones: "Headphones", speaker: "Speaker", keyboard: "Keyboard", mouse: "Mouse", mic: "Microphone", gamepad: "Gamepad", dongle: "2.4G receiver", other: "Device" })
  readonly property var kindIcons: ({ headphones: "headphones", speaker: "speaker", keyboard: "kbd", mouse: "mouse", mic: "mic", gamepad: "gamepad", dongle: "usb", other: "plug" })
  readonly property bool isDongle: !!dev && dev.kind === "dongle"
  readonly property var linkNames: ({ bluetooth: "Bluetooth", usb: "USB" })
  signal wired(string name)
  property bool menuOpen: false           // the ⋯ menu
  objectName: "newdevCard"
  visible: !!dev && active && shown
  readonly property real iconSize: Math.max(48, Math.min(120, c.width * 0.4))        // width only: the height may depend on it (needH)
  readonly property real bigSize: Math.max(iconSize, Math.min(c.width * 0.6, c.height * 0.3))   // a tall card gets a larger icon; needH uses iconSize only, so no height loop
  readonly property real needH: col.implicitHeight + 8 + actions.height + 32       // height the content needs; AllHome gives the tile a taller slot when the slot is shorter
  fillAlpha: 1
  clip: true
  function refresh() { if (active && !scan.running) scan.running = true }
  onActiveChanged: refresh()
  onScanSeqChanged: refresh()
  readonly property string devId: dev ? dev.id : ""     // a rescan makes new objects for the same device: only another device resets the card
  onDevIdChanged: menuOpen = false
  Timer { running: c.active; interval: 120000; repeat: true; onTriggered: c.refresh() }
  function json(t) { try { return JSON.parse(t) } catch (e) { return ({}) } }
  function onScan(r) {
    if (!r.ok) return
    found = r.devices || []
    registered = r.registered || []
    ignored = r.ignored || []
    unsupported = r.unsupported || []
    issueUrl = r.issue_url || ""
    shown = r.newdev !== false
    if (tracked && registered.indexOf(tracked.id) >= 0) { const n = tracked.name; tracked = null; wired(n) }
  }
  Process {
    id: scan
    command: ["python3", "-I", c.helper, "newdev"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: c.onScan(c.json(text)) }
  }
  Process {
    id: requestP
    command: ["python3", "-I", c.helper, "newdev-request", c.dev ? c.dev.id : ""]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: { const r = c.json(text); if (r.ok && r.url) { Qt.openUrlExternally(r.url); c.tracked = c.dev ? { id: c.dev.id, name: c.dev.name } : c.tracked } } }
  }
  Process {
    id: dismissP
    command: ["python3", "-I", c.helper, "newdev-dismiss", c.dev ? c.dev.id : ""]
    onExited: { c.menuOpen = false; c.refresh() }
  }
  Process {
    id: ignoreP
    command: ["python3", "-I", c.helper, "newdev-ignore", c.dev ? c.dev.id : "", c.dev ? c.dev.name : ""]
    onExited: { c.menuOpen = false; c.refresh() }
  }
  readonly property string typeLine: !dev ? "" : isDongle ? Th.t("2.4G receiver") + " · " + Th.t("keyboard + mouse")
        : Th.t(kindNames[dev.kind] || "Device") + " · " + Th.t(linkNames[dev.link] || dev.link)
  readonly property string iconName: dev ? (kindIcons[dev.kind] || "plug") : "plug"
  Column {
    id: col
    x: 16; width: c.width - 32; spacing: 12
    // the block sits in the middle of the room above the actions
    y: Math.max(16, 16 + (c.height - 32 - actions.height - 8 - implicitHeight) / 2)

    Column {
      width: parent.width; spacing: 8
      Item {
        width: parent.width; height: Math.max(32, c.menuOpen ? c.iconSize * 0.5 : c.bigSize)
        Shape {
          id: glow   // soft accent glow: a radial gradient from the profile accent to nothing
          anchors.centerIn: parent; width: parent.height * 2.6; height: width
          ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
              centerX: glow.width / 2; centerY: glow.height / 2; centerRadius: glow.width / 2; focalX: centerX; focalY: centerY
              GradientStop { position: 0; color: Qt.alpha(Th.c, Th.light ? 0.2 : 0.4) }
              GradientStop { position: 0.45; color: Qt.alpha(Th.c, Th.light ? 0.07 : 0.15) }
              GradientStop { position: 1; color: Qt.alpha(Th.c, 0) }
            }
            PathRectangle { x: 0; y: 0; width: glow.width; height: glow.height }
          }
        }
        Icon { objectName: "bigIcon"; anchors.centerIn: parent; name: c.iconName; size: parent.height; weight: 1.2; color: Th.fg; opacity: 0.85 }
      }
      PText { width: parent.width; text: c.dev ? c.dev.name : ""; px: 18; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      PText { width: parent.width; text: c.typeLine; px: 12; color: Th.mu; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      PText {
        width: parent.width
        text: c.isDongle ? Th.t("A wireless dongle — which device uses it?") : Th.t("Rigset does not know this device yet")
        px: 12; color: c.isDongle ? Th.fg : Th.mu; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; elide: Text.ElideNone
      }
    }
    // ---- the ⋯ menu: in the card's flow, so it never covers anything
    Column {
      id: menu
      objectName: "menu"
      visible: c.menuOpen
      width: parent.width; spacing: 6
      Btn { width: parent.width; text: Th.t("Not now"); h: 28; px: 12; onClicked: dismissP.running = true }
      Btn { width: parent.width; text: Th.t("Not a device for Rigset"); h: 28; px: 12; onClicked: ignoreP.running = true }
    }
  }

  // ---- the actions, pinned at the card bottom: the request button (the ⋯ never moves)
  Column {
    id: actions
    objectName: "actions"
    x: 16; width: c.width - 32; spacing: 8
    anchors.bottom: parent.bottom; anchors.bottomMargin: 16
    Btn {
      objectName: "requestBtn"
      visible: c.issueUrl !== ""
      width: parent.width; h: 34
      text: Th.t("Request support")
      primary: true; enabledState: !requestP.running
      onClicked: requestP.running = true
    }
  }

  // the ⋯ menu button sits in the top-right corner, 16 px from both edges; it never moves
  Btn {
    objectName: "moreBtn"
    x: c.width - 16 - width; y: 16
    text: "⋯"; px: 16; h: 28
    onClicked: c.menuOpen = !c.menuOpen
  }
}
