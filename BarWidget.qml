import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "qml"

// Rigset in the bar: the app logo in the theme's foreground colour (it covers many devices, so no per-device tint).
// Click opens the panel. Right click and scroll do nothing: the bar never writes to a device.
BarWidget {
  id: root
  moduleName: "io.github.sirallap.rigset"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  readonly property bool opened: panelLoader.item ? panelLoader.item.opened === true : false
  readonly property bool popoutSwitchClosing: panelLoader.item ? panelLoader.item.popoutSwitchClosing === true : false
  readonly property int shownProf: mouse.cur >= 0 ? mouse.cur : 1
  readonly property color accent: Th.acc(shownProf)
  readonly property color fg: ("barForeground" in root) ? root.barForeground : (root.bar ? root.bar.barForeground : Commons.Color.foreground)
  readonly property int glyphSize: Math.round(Style.font.title)

  function open() { if (panelLoader.item) panelLoader.item.open() }
  function close() { if (panelLoader.item) panelLoader.item.close() }
  function togglePanel() { if (panelLoader.item) panelLoader.item.toggle() }
  function closeForPopoutSwitch() { if (panelLoader.item) panelLoader.item.closeForPopoutSwitch() }

  function injectPanel() {
    const target = panelLoader.item
    if (!target) return
    if ("bar" in target) target.bar = root.bar
    if ("settings" in target) target.settings = root.settings
    if ("anchorItem" in target) target.anchorItem = button
    if ("hostWidget" in target) target.hostWidget = root
    if ("store" in target) target.store = mouse
  }
  onBarChanged: injectPanel()
  onSettingsChanged: injectPanel()

  Store { id: mouse }
  // keeps the Q3 colour on the theme accent even with the panel closed
  readonly property bool q3FollowsTheme: Q3Theme.follow
  readonly property bool bcFollowsTheme: Dh747Theme.follow   // keeps the BCORNE theme follower alive with the bar
  // re-applies the chosen layout of each keyboard when the shell starts
  readonly property string kbGlobal: KbLayout.global
  // Animations and timers pause while a fullscreen window covers the bar.
  // RestoreNone: the default restore mode writes the old value (false) back to popupOpen when the Binding goes idle, with the panel still open
  Binding { target: mouse; property: "popupOpen"; value: root.opened; when: !root.underFullscreen; restoreMode: Binding.RestoreNone }

  Loader {
    id: panelLoader
    active: true
    source: Th.component("RigsetPanel.qml")
    visible: false
    onLoaded: { root.injectPanel(); Qt.callLater(root.injectPanel) }
  }
  // The one owner of the diverted-key listener (MX Master + MX Keys): runs while any host rule exists, systemd-free,
  // restarts if it dies, and a Process is never started twice. No rule = it is stopped and nobody diverts.
  property bool ruleMaster: false
  property bool ruleKeys: false
  function hasRule(txt) {
    try { const r = JSON.parse(txt); return Object.keys(r).some(k => r[k] && (r[k].kind === "key" || r[k].kind === "media")) } catch (e) { return false }
  }
  FileView {
    path: Th.stateDir + "/remap.json"
    watchChanges: true; printErrors: false
    onFileChanged: reload()
    onLoaded: root.ruleMaster = root.hasRule(text())
    onLoadFailed: root.ruleMaster = false
  }
  FileView {
    path: Th.stateDir + "/remap-keys.json"
    watchChanges: true; printErrors: false
    onFileChanged: reload()
    onLoaded: root.ruleKeys = root.hasRule(text())
    onLoadFailed: root.ruleKeys = false
  }
  Process {
    id: remapListener
    command: [Th.helper("rigset-remap"), "run"]
    running: root.ruleMaster || root.ruleKeys
    onRunningChanged: if (!running && (root.ruleMaster || root.ruleKeys)) restartTimer.restart()
  }
  // once per shell start (a plugin update reloads the shell): a running appwatch that holds older code is restarted; no board write here
  Process {
    command: [Th.helper("rigset-ctl"), "restart-appwatch"]
    running: true
  }
  Timer { id: restartTimer; interval: 3000; onTriggered: if (root.ruleMaster || root.ruleKeys) remapListener.running = true }
  Toast { store: mouse; panelOpen: root.opened }
  MicMute { id: mic; store: mouse }
  // the only device state the bar shows: the mic is muted (rigset covers many devices, so nothing else)
  readonly property bool micMuted: mic.muted
  readonly property string yetiHelper: Th.helper("yeti-ctl")

  ShellIpc {
    target: "io.github.sirallap.rigset"
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function hide(): void { root.close() }
    function toggle(): void { root.togglePanel() }
    function tab(n: int): void { root.open(); mouse.requestTab(n - 1) }
    // open the panel on one device page: "all", "prox", or a device id from Devices (e.g. keychron-q3)
    // the panel restores store.lastDev when it opens, so set it first; asleep or unknown ids fall back to All once the list is known
    // the panel restores store.lastDev on open, so set it first; RigsetPanel sends an asleep/unknown id back to All after its scan
    function device(id: string): void { if (mouse && "setLast" in mouse) mouse.setLast(id, 0); root.open(); if (panelLoader.item && "dev" in panelLoader.item) panelLoader.item.dev = id }
    function profile(n: int): void { mouse.selectProfile(Math.max(0, Math.min(3, n - 1))) }
  }

  readonly property string stateText: mouse.perm !== "ok" ? "setup" : (!mouse.connected ? "off" : "ok")

  // hover card: the connected devices (own popup, so the bar's text tooltip stays empty)
  Devices { id: tipDevs; proxOn: mouse.shown; proxName: mouse.spec.model ? "Logitech " + mouse.spec.model : "Logitech PRO X" }
  TipCard {
    target: button
    store: mouse
    devices: tipDevs.list
    micMuted: mic.muted
    position: root.bar ? root.bar.position : "top"
    want: button.tooltipHovered && !root.opened
    ready: tipReady
    onScanRequested: tipDevs.scan()
  }
  property bool tipReady: false
  Connections { target: tipDevs; function onScanned() { root.tipReady = true } }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    labelVisible: false
    hasVisualContent: true
    fixedWidth: root.vertical ? -1 : content.implicitWidth + (root.micMuted ? Style.spaceReal(18) : Style.spaceReal(2 * 8.5))
    fixedHeight: root.vertical ? Style.bar.iconSlot : -1
    onPressed: function(mouseButton) {
      if (mouseButton !== Qt.RightButton) root.togglePanel()
    }

    // mic muted: pink ring around the whole widget
    Rectangle {
      visible: root.micMuted
      anchors.fill: parent
      radius: Style.space(10); color: "transparent"; border.width: 1.5; border.color: "#ffb4c2"
    }
    Row {
      id: content
      anchors.centerIn: parent
      anchors.horizontalCenterOffset: root.micMuted && !root.vertical ? 1 : 0
      spacing: Style.space(9)
      Icon {
        anchors.verticalCenter: parent.verticalCenter
        size: root.glyphSize
        name: "rigset"
        color: root.fg
      }
      // muted mic chip: click unmutes (a mute on the mic's own knob can only be undone on the knob)
      WidgetButton {
        id: chip
        visible: root.micMuted && !root.vertical
        anchors.verticalCenter: parent.verticalCenter
        bar: root.bar
        labelVisible: false
        hasVisualContent: true
        fixedWidth: Style.space(26)
        fixedHeight: Math.min(Style.space(22), button.height - 6)
        tooltipText: mic.why === "pc" ? Th.t("Click to unmute") : Th.t("Muted on the mic: press its knob to unmute")
        onPressed: function(mouseButton) {
          if (mouseButton === Qt.RightButton) return
          if (mic.why === "pc") Quickshell.execDetached([root.yetiHelper, "mute", "off"])
          else if (root.bar) root.bar.showTooltip(chip, chip.tooltipText)
        }
        // register after the main button so the chip wins the click where they overlap
        Component.onCompleted: Qt.callLater(chip.syncClickRegistration)
        onBarChanged: Qt.callLater(chip.syncClickRegistration)
        Rectangle {
          anchors.fill: parent; radius: Style.space(6); color: "#f7768e"
          border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
          Icon { anchors.centerIn: parent; name: "mic-off"; size: Style.space(14); color: "#ffffff" }
        }
      }
    }
    // vertical bar: red dot at the icon's corner instead of the chip
    Rectangle {
      visible: root.micMuted && root.vertical
      width: Style.space(8); height: width; radius: width / 2; color: "#f7768e"
      x: content.x + content.width - width / 2; y: content.y - height / 2 + Style.space(2)
    }
  }
}
