import QtQuick
import QtQuick.Effects
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// The large panel. Grows from the bar icon, takes keyboard focus: 1-4 profile,
// arrows stage, Ctrl+Tab section, Tab / Shift+Tab walk the controls (Enter or Space press, Esc hands the keys back), ? shortcuts, Esc close.
Panel {
  id: root
  moduleName: "io.github.sirallap.rigset"
  ipcTarget: "io.github.sirallap.rigset"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  property var store: null
  readonly property var barIdentity: hostWidget || root

  function mkBorder() {
    const s = Border.surfaceSpec("popups", "border", Th.border, 1)
    s.color = Th.border
    return s
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    padding: 0
    margin: 12
    centerOnBar: false
    borderSpec: root.mkBorder()
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(1130)
    contentHeight: panel.fittedContentHeight(806)

    content: PanelKeyCatcher {
      id: keys
      anchors.fill: parent
      implicitHeight: 804
      readonly property var cardView: card
      readonly property var pageView: (root.isSys ? syspage.item : (root.isQ3 ? q3page.item : (root.isYeti ? yetipage.item : (root.isXm4 ? xm4page.item : (root.isAtm ? atmpage.item : (root.isFbp ? fbppage.item : (root.isBc ? bcpage.item : (root.isMon ? monpage.item : (root.isSet ? setpage.item : page))))))))) || page
      readonly property bool gp: root.dev === "prox"
      // a focused control (Tab put it there) owns Enter, Space and the arrows until Esc gives the keys back to the panel
      readonly property Item focusedControl: Window.activeFocusItem
      readonly property bool controlFocused: !!focusedControl && focusedControl !== keys && focusedControl.activeFocusOnTab === true
      blocked: controlFocused || (gp ? card.blockKeys : (root.isQ3 && !!q3page.item && q3page.item.blockKeys))
      // BENTO: on the All screen arrows move between tiles (a horizontal arrow past the edge still steps the rail),
      // Enter opens the focused tile, E toggles Edit layout, Esc leaves edit mode before closing
      onMoveRequested: function(dx, dy) { if (gp) card.move(dx, dy); else if (root.dev === "all") { if (!allHome.move(dx, dy) && dx) root.stepDev(dx) } else if (dx) root.stepDev(dx) }
      onActivateRequested: if (gp) card.activate(); else if (root.dev === "all") allHome.activate()
      onReturnRequested: if (gp) card.activate(); else if (root.dev === "all") allHome.activate()
      onCloseRequested: if (root.dev === "all" ? !allHome.esc() : (gp ? !card.esc() : !(typeof keys.pageView.esc === "function" && keys.pageView.esc()))) root.close()
      // Tab / Shift+Tab walk the controls (focus order = reading order, ring on the focused one); Ctrl+Tab still steps the page sections
      onTabRequested: function(direction) {
        if (Qt.application.keyboardModifiers & Qt.ControlModifier) { if (gp) card.tabStep(direction); else if (root.dev !== "all") keys.pageView.tabStep(direction) }
        else { const n = keys.nextItemInFocusChain(direction > 0); if (n && n !== keys) n.forceActiveFocus(Qt.TabFocusReason) }
      }
      onTextKey: function(t, modifiers) { if (gp) card.key(t); else if (root.dev === "all") allHome.key(t); else keys.pageView.key(t) }
      Rectangle { width: 1128; height: 804; radius: Math.max(0, Style.cornerRadius - 1); color: Th.bg1 }
      DevRail { id: rail; z: 2; open: root.opened; width: 1128; devs: root.deviceList; cur: root.dev; st: root.store || ({}); onPick: function(id) { root.dev = id } }
      AllHome {
        id: allHome; y: 56; visible: root.dev === "all"; opened: root.opened; scanSeq: root.scanSeq; st: root.store || ({}); devs: root.deviceList
        onOpenIgnored: { root.dev = "settings"; setpage.item.showSection("ignored") }
        onPick: function(id) { root.dev = id }
      }
      PageSlot { id: q3page; y: 56; want: root.isQ3; warm: root.warmN > 1 && root.deviceList.some(x => /Q3/i.test(x.name || "")); page: Component { Q3Page { active: visible && root.opened && root.settled; e: root.curDev; onTabChanged: if (root.opened) root.remember()  } } }
      // ---- Yeti Nano routing (pattern: isQ3 -> Q3Page). Remove this block, the isYeti line below and the "// yeti" marks to undo.
      PageSlot { id: yetipage; y: 56; want: root.isYeti; warm: root.warmN > 2 && root.deviceList.some(x => x.kind === "mic"); page: Component { YetiPage { store: root.store; active: visible && root.opened && root.settled; e: root.curDev; onTabChanged: if (root.opened) root.remember()  } } }
      // ---- end Yeti routing
      // ---- Sony WH-1000XM4 routing (pattern: isYeti -> YetiPage). Remove this line, isXm4 below and its pageView/visible terms to undo.
      PageSlot { id: xm4page; y: 56; want: root.isXm4; warm: !!root.xm4Dev.address; page: Component { Xm4Page { active: root.opened && !!root.xm4Dev.address; e: root.xm4Dev; onTabChanged: if (root.opened) root.remember()  } } }
      // System audio (the far right of the rail, not a physical device)
      // Audio-Technica ATH-M50xBT2: read-only page (no control channel). Remove this line and isAtm to undo.
      PageSlot { id: atmpage; y: 56; want: root.isAtm; warm: root.warmN > 3 && root.deviceList.some(x => x.kind === "headphones" && /ATH-M50x/i.test(x.name || "")); page: Component { Atm50Page { active: visible && root.opened && root.settled; e: root.curDev; onOpenSound: { root.dev = "sysaudio"; syspage.item.setTab(1) } onTabChanged: if (root.opened) root.remember()  } } }
      // MSI MPG 321UX OLED: brightness, contrast, colour preset and display mode over DDC/CI. Remove this line and isMon to undo.
      PageSlot { id: monpage; y: 56; want: root.isMon; warm: root.warmN > 4 && root.deviceList.some(x => x.kind === "monitor"); page: Component { MonitorPage { active: visible && root.opened && root.settled; e: root.curDev; onTabChanged: if (root.opened) root.remember()  } } }
      PageSlot { id: setpage; y: 56; want: root.isSet; warm: false; page: Component { SettingsPage { active: visible && root.opened && root.settled  } } }
      PageSlot { id: syspage; y: 56; want: root.isSys; warm: root.warmN > 5; page: Component { SystemAudioPage { active: visible && root.opened && root.settled; xm4Id: root.xm4Dev.id || ""; onOpenDevice: function(id) { root.dev = id }; onTabChanged: if (root.opened) root.remember()  } } }
      // HUAWEI FreeBuds Pro (headphones-anc kit). Remove this line, isFbp below and its pageView/visible terms to undo.
      PageSlot { id: fbppage; y: 56; want: root.isFbp; warm: root.warmN > 6 && root.deviceList.some(x => x.id === "huawei-freebuds-pro"); page: Component { HuaweiFreeBudsProPage { active: visible && root.opened && root.settled; e: root.curDev; onTabChanged: if (root.opened) root.remember()  } } }
      // DH747 BCORNE (keyboard-mechanical kit). Remove this line, isBc below and its pageView/visible terms to undo.
      PageSlot { id: bcpage; y: 56; want: root.isBc; warm: root.warmN > 7 && root.deviceList.some(x => x.id === "dh747-bcorne"); page: Component { Dh747BcornePage { active: visible && root.opened && root.settled; e: root.curDev; onTabChanged: if (root.opened) root.remember()  } } }
      DevRoute { id: page; y: 56; visible: root.dev !== "all" && root.dev !== "prox" && !root.isQ3 && !root.isYeti && !root.isXm4 && !root.isAtm && !root.isFbp && !root.isBc && !root.isMon && !root.isSys && !root.isSet; active: visible && root.settled; e: root.deviceList.find(x => x.id === root.dev) || ({}); onTabChanged: if (root.opened) root.remember() }
      // text never sits in a layer at rest: only the background stack inside
      // CardView is clipped to the rounded corners
      CardView { id: card; y: 56; visible: root.dev === "prox"; width: 1128; height: 748; st: root.store }
      // the empty state of a page whose device went away: the page stays, nothing jumps
      Rectangle { y: 56; z: 3; width: 1128; height: 748; visible: root.devGone; color: Th.bg1
        StateCard { z: 1; icon: "moon"; title: Th.t("Not connected"); body: Th.t("Switch it on or plug it in: this page comes back by itself.") } }
      // what this device still needs on the host (udev rule, package, group): one strip, one button, the answer on the button
      SetupNote {
        id: setupNote; z: 4; active: root.opened && root.setupKey !== ""
        info: root.setupKey !== "" ? (devs.setup[root.setupKey] || null) : null
        detected: root.setupDetected
        onChanged: devs.scan()
      }
      Connections { target: card; function onTabChanged() { if (root.opened) root.remember() } }
      // the IPC "tab N" (Store.tabRequest) also drives the other device pages
      Connections { target: root.store; ignoreUnknownSignals: true; function onTabRequest(i) { if (root.dev !== "prox" && root.dev !== "all" && keys.pageView && "setTab" in keys.pageView) keys.pageView.setTab(i) } }
    }
  }

  // last device and tab are restored on open; "all" when that device is gone
  property string dev: "all"
  readonly property var deviceList: devs.live || []
  readonly property var curDev: deviceList.find(x => x.id === dev) || ({})
  // the Keychron Q3 has its own page; every other mouse, keyboard or mic uses DevPage
  readonly property bool isQ3: dev !== "all" && dev !== "prox" && /Q3/i.test(curDev.name || "")
  readonly property bool isYeti: dev !== "all" && dev !== "prox" && !isQ3 && curDev.kind === "mic"  // yeti: the Blue Yeti Nano has its own page
  readonly property var xm4Dev: deviceList.find(x => x.kind === "headphones" && !/ATH-M50x/i.test(x.name || "") && x.id !== "huawei-freebuds-pro") || ({})  // the watcher stays up while the panel is open, on any tab
  readonly property bool isAtm: dev !== "all" && dev !== "prox" && curDev.kind === "headphones" && /ATH-M50x/i.test(curDev.name || "")  // Audio-Technica: read-only page
  readonly property bool isFbp: dev !== "all" && dev !== "prox" && curDev.id === "huawei-freebuds-pro"  // HUAWEI FreeBuds Pro: its own page
  readonly property bool isXm4: dev !== "all" && dev !== "prox" && curDev.kind === "headphones" && !isAtm && !isFbp  // xm4: Sony headphones have their own page
  readonly property bool isBc: dev !== "all" && dev !== "prox" && curDev.id === "dh747-bcorne"  // DH747 BCORNE: its own page
  readonly property bool isMon: dev !== "all" && dev !== "prox" && curDev.kind === "monitor"  // monitor: DDC page
  readonly property bool isSys: dev === "sysaudio"  // sysaudio: always present, never in the device scan
  readonly property bool isSet: dev === "settings"  // settings: the gear at the far right, never in the device scan
  readonly property string setupKey: dev === "all" || dev === "settings" ? "" : devs.setupKey(dev === "sysaudio" || dev === "prox" ? { id: dev } : curDev)
  readonly property var setupDetected: ["sysaudio"].concat(deviceList.map(e => devs.setupKey(e)).filter(k => k !== "")).concat(root.store && root.store.shown ? ["prox"] : [])
  property bool scannedOnce: false
  property int scanSeq: 0  // bumped on every device scan; the New device tile (inside AllHome) re-reads on it
  Devices { id: devs; watch: root.opened; proxOn: !!root.store && root.store.shown; proxName: root.store && root.store.spec && root.store.spec.model ? "Logitech " + root.store.spec.model : "Logitech PRO X"; onScanned: { root.scannedOnce = true; root.scanSeq++; root.leaveIfGone(); root.pickPending = false }
    onListChanged: root.leaveIfGone() }
  // a device that went away (switched off, unplugged) has no tab: back to All at once
  // The panel never changes page on its own once the page was drawn: if the device of the page goes (switched off,
  // unplugged), the page stays and shows its empty state. Only the page restored at open, before the first scan after
  // it, may fall back to All (an old id, a stale IPC call): nobody has seen that page yet.
  readonly property bool devGone: dev !== "all" && dev !== "sysaudio" && dev !== "settings" && scannedOnce && !deviceList.some(e => e.id === dev && e.detected)
  property bool pickPending: false
  // a tab switch shows its first frame first; the page reads its device after it (pages take `active` from this)
  property bool settled: false
  property int warmN: 0  // idle warm-up: one more present device page built per tick, after the open frame
  Timer { id: settleT; interval: 90; onTriggered: root.settled = true }
  Timer { interval: 250; repeat: true; running: root.opened && root.warmN < 9; onTriggered: root.warmN++ }
  function leaveIfGone() { if (pickPending && devGone) dev = "all" }
  function stepDev(d) {
    const ids = ["all"].concat(root.deviceList.map(e => e.id)).concat(["sysaudio"])
    root.dev = ids[(Math.max(0, ids.indexOf(root.dev)) + d + ids.length) % ids.length]
  }
  function remember() {
    const c = panel.loadedContent
    if (!store || restoring || !c) return
    store.setLast(dev, dev === "prox" ? c.cardView.tab : (dev === "all" ? 0 : c.pageView.tab))
  }
  property bool restoring: false
  function restoreTab() {
    const c = panel.loadedContent
    if (c && store) { if (dev === "prox") c.cardView.setTab(store.lastTab); else if (dev !== "all") c.pageView.setTab(store.lastTab) }
    restoring = false
  }
  onDevChanged: {
    settled = false; settleT.restart()
    // a device that is not connected (an old id, a stale IPC call) has no page: show All instead of an empty one.
    if (pickPending && devGone) { dev = "all"; return }
    if (opened && !restoring) remember()
  }

  onOpenedChanged: {
    if (opened) {
      settled = false; settleT.restart()
      restoring = true
      pickPending = true
      dev = store ? store.lastDev : "all"
      devs.scan()
      Qt.callLater(restoreTab)
    }
    if (store) { store.popupOpen = opened; if (opened) { store.checkNow(); store.refreshAll() } }
    if (opened && panel.loadedContent && panel.loadedContent.cardView) panel.loadedContent.cardView.replay()
  }
}
