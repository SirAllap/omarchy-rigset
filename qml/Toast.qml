import QtQuick
import qs.Commons
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland

// On-screen toast on a profile change. A layer-shell
// window of its own: never takes focus and lets every click through, so it
// cannot steal the game's input. The look and motion live in ToastBadge.qml
// (liquid bubble: disc, droplet, capsule, rolling DPI; fixed 1.3 s hold, then exit).
PanelWindow {
  id: win
  required property var store
  // the panel's own toast is inside it; a second Overlay surface mapping while it is open can take the pointer/focus and close it
  property bool panelOpen: false
  readonly property var focusedScreen: {
    const n = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : ""
    const list = Quickshell.screens
    for (let i = 0; i < list.length; i++) if (list[i].name === n) return list[i]
    return list.length ? list[0] : null
  }
  screen: focusedScreen
  visible: badge.active
  color: "transparent"
  exclusionMode: ExclusionMode.Ignore
  implicitWidth: 640
  implicitHeight: 112
  anchors.bottom: true
  margins.bottom: 84
  mask: Region {}

  WlrLayershell.namespace: "sirallap-rigset-toast"
  WlrLayershell.layer: WlrLayer.Overlay
  WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

  function show(p, text) {
    if (panelOpen || store.popupOpen) return
    badge.showDpi = true; badge.leadText = ""
    badge.dpi = store.dpi
    badge.show(p, text)
  }
  // the one notice of a game gaining or losing focus: "Gaming" / "Back to Desktop" and what changed, no DPI figure
  function showGame(on, title, detail) {
    if (panelOpen || store.popupOpen) return
    badge.showDpi = false; badge.leadText = detail
    badge.show(on ? 1 : 0, title)
  }
  GameNote { id: gameNote; store: win.store; stateDir: Th.stateDir; tr: Th.t; onNote: (on, title, detail) => win.showGame(on, title, detail) }
  Connections { target: win.store; function onToast(p, t) { win.show(p, t) } }
  Connections { target: win.store; function onDpiChanged() { badge.dpi = win.store.dpi } }

  ToastBadge {
    id: badge
    anchors.fill: parent
    hz: win.store.rate > 0 ? String(Math.round(1000 / win.store.rate)) + " Hz" : ""
  }
}
