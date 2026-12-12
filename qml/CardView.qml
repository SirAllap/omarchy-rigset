import QtQuick
import qs.Commons
import QtQuick.Effects

// The 1128 x 748 card: stage on the left (art, mouse, profile pills), column on
// the right (tabs, pages, battery), states and the shortcuts overlay. Layer
// order: card gradient, tint, art, mouse, ring, UI, state cards, dither.
Item {
  id: cv
  required property var st
  property int tab: 0
  property bool keysOverlay: false
  readonly property bool blockKeys: buttons.capturing || buttons.searching || profiles.editing || profiles.editorBusy
  readonly property int shown: st.cur >= 0 ? st.cur : 1
  property int prevProf: shown
  property bool switching: false
  readonly property bool reduced: Style.duration(100) === 0
  readonly property bool dimmed: st.perm !== "ok"
  readonly property bool softDim: dimmed
  readonly property bool modal: dimmed || keysOverlay
  readonly property var tabs: [
    { ic: "dpi", n: "Performance" }, { ic: "mouse", n: "Buttons" }, { ic: "layers", n: "Profiles & Games" }, { ic: "chip", n: "Device" }
  ]
  readonly property bool lite: Th.light
  readonly property bool awake: !dimmed
  property bool showRule: false

  Binding { target: Th; property: "prof"; value: cv.shown }
  Connections { target: cv.st; function onTabRequest(i) { cv.setTab(i) } }
  function setTab(i) { tab = Math.max(0, Math.min(3, i)) }
  function tabStep(d) { setTab((tab + d + 4) % 4) }
  function replay() { // on open: calm rest state, content rises in
    rise.restart()
  }

  onShownChanged: {
    if (!st.popupOpen || reduced) { prevProf = shown; return }
    oldArt.prof = prevProf
    switching = true
    ring.radius = 0
    ring.fade = 1
    switchAnim.restart()
    art.play()
    amb.play()
  }
  ParallelAnimation {
    id: switchAnim
    NumberAnimation { target: ring; property: "radius"; from: 0; to: 520; duration: 450; easing.type: Easing.OutCubic }
    SequentialAnimation { PauseAnimation { duration: 150 } NumberAnimation { target: ring; property: "fade"; to: 0; duration: 300 } }
    onFinished: { cv.switching = false; cv.prevProf = cv.shown; ring.radius = 0 }
  }

  // key routing from the panel's catcher
  function key(t) {
    if ((st.writing || st.busy) && (t === "1" || t === "2" || t === "3" || t === "4" || t === "r" || t === "R")) return
    if (t === "1" || t === "2" || t === "3" || t === "4") { st.selectProfile(parseInt(t) - 1); return }
    if (t === "?") { keysOverlay = !keysOverlay; return }
    if (t === "g" || t === "G") { setTab(2); profiles.after = false; return }
    if (tab === 2 && profiles.key(t)) return
    if (t === "r" || t === "R") { const ms = [8, 4, 2, 1]; st.setRate(ms[(ms.indexOf(st.rate) + 1) % 4]); return }
  }
  function move(dx, dy) {
    if (keysOverlay) return
    // the panel shows "Controls are locked until the mouse confirms" while a slot write runs: the keys obey it too,
    // or a stage key lands on a stage the next read-back then moves (a nudge would change the wrong stage)
    if (tab === 0) { if (st.writing || st.busy || !st.live) return; if (dx) st.setStage(st.stage + dx); if (dy) st.nudge(-dy * 50) }
    else if (tab === 1) buttons.move(dy)
    else if (tab === 2) profiles.move(dx, dy)
  }
  function activate() { if (tab === 1) buttons.activate(); else if (tab === 2) profiles.activate() }
  // true when it consumed Esc
  function esc() {
    if (keysOverlay) { keysOverlay = false; return true }
    if (tab === 1 && buttons.leave()) return true
    if (tab === 2 && profiles.leave()) return true
    if (showRule) { showRule = false; return true }
    return false
  }

  Item {
    id: body
    anchors.fill: parent
    layer.enabled: cv.modal
    layer.smooth: true
    layer.textureSize: Qt.size(Math.ceil(width * Screen.devicePixelRatio), Math.ceil(height * Screen.devicePixelRatio))
    layer.effect: MultiEffect {
      saturation: cv.keysOverlay ? -0.3 : -0.7
      brightness: cv.keysOverlay ? -0.62 : (cv.softDim ? 0 : -0.45)
      blurEnabled: cv.keysOverlay || cv.softDim
      blurMax: 32
      blur: cv.softDim ? 0.3 : 0.2
    }

    // background stack: the only part clipped to the panel's rounded corners
    Item {
      id: bgStack
      anchors.fill: parent
      layer.enabled: true
      layer.smooth: true
      layer.effect: MultiEffect { maskEnabled: true; maskSource: cornerMask; maskThresholdMin: 0.5; maskSpreadAtMin: 0.5 }
      Rectangle {
        anchors.fill: parent
        gradient: Gradient { GradientStop { position: 0; color: Th.bg1 } GradientStop { position: 1; color: Th.bg2 } }
      }
      Glow { x: 700 - 340; y: 300 - 300; width: 680; height: 600; color: Th.pc; strength: Th.light ? 0.06 : 0.09 }

      // art: new layer inside the ring, old layer outside it
      Item {
        id: artNew
        width: 1128; height: 748
        layer.enabled: cv.switching
        layer.effect: ShaderEffect {
          property vector2d center: Qt.vector2d(242, 380)
          property vector2d size: Qt.vector2d(1128, 748)
          property real radius: ring.radius
          property real invert: 0
          fragmentShader: Th.shader("reveal.frag.qsb")
        }
        Art { id: art; prof: cv.shown; heroW: hero.w; heroTop: hero.topY }
      }
      Item {
        id: artOld
        visible: cv.switching
        width: 1128; height: 748
        layer.enabled: cv.switching
        layer.effect: ShaderEffect {
          property vector2d center: Qt.vector2d(242, 380)
          property vector2d size: Qt.vector2d(1128, 748)
          property real radius: ring.radius
          property real invert: 1
          fragmentShader: Th.shader("reveal.frag.qsb")
        }
        property alias prof: oldArt.prof
        Art { id: oldArt; prof: cv.prevProf; heroW: hero.w; heroTop: hero.topY }
      }

    }
    Rectangle {
      id: cornerMask
      visible: false
      layer.enabled: true
      width: cv.width; height: cv.height
      radius: Math.max(0, Style.cornerRadius - 1)
    }

    Ring { id: ring; color: Th.pc }   // under the mouse: the wavefront never crosses the photo
    Ambient { id: amb; prof: cv.shown }
    Hero {
      id: hero
      backdrop: bgStack
      w: cv.tab === 0 ? 290 : 250
      topY: cv.tab === 0 ? 72 : 96
      nodes: cv.tab === 1 || profiles.editRule >= 0
      sel: profiles.editRule >= 0 ? profiles.editSel : buttons.sel
      onNodePicked: function(i) { if (profiles.editRule >= 0) profiles.pickButton(i) }
      awake: cv.awake
      shown: cv.st.popupOpen && !cv.modal
      rate: cv.st.rate
    }

    // ---------------------------------------------------------- left stage UI
    // the same pills as every other page (ModePills), one colour per profile
    ModePills {
      x: FrameMetrics.swX; y: FrameMetrics.swY
      tone: Th.pc
      // editing an app profile: its own chip is the active one, no named profile is
      readonly property var app: profiles.editRule >= 0 ? cv.st.apps[profiles.editRule] : null
      model: [0, 1, 2, 3].map(i => ({ ic: Th.icons[i], n: Th.names[i], tc: Th.mode(i), num: i + 1, on: !app && !(cv.st.autoLive && cv.st.liveApp >= 0) && i === cv.shown }))
        .concat(app ? [{ ic: "layers", img: app.icon || "", n: app.name, tc: Th.pc, num: 0, on: true }] : [])
      onPicked: function(i) { if (i < 4) cv.st.selectProfile(i) }
    }
    // engraved model name
    Repeater {
      model: [
        { y: 672, px: 11, sp: 0.32, t: (cv.st.spec.model || cv.st.deviceName || "PRO X SUPERLIGHT"), a: 0.62 },
        { y: 694, px: 10.5, sp: 0.2, t: cv.st.spec.sensor ? (String(cv.st.spec.sensor) + " \u00b7 " + cv.st.spec.weight + " g \u00b7 " + String(cv.st.spec.link)) : "", a: 0.55 }
      ]
      Item {
        required property var modelData
        id: ln
        readonly property var d: modelData || ({ t: "", px: 11, sp: 0, a: 0, y: 0 })
        x: 242 - 190; y: modelData.y; width: 380; height: 16
        opacity: hero.zoomed ? 0 : 1   // the zoomed mouse covers the engraving: fade it out
        Behavior on opacity { NumberAnimation { duration: Style.duration(260) } }
        Repeater {
          model: cv.lite ? [ { dy: 1, c: Qt.rgba(1, 1, 1, 0.7) } ] : [ { dy: 1, c: Qt.rgba(1, 1, 1, 0.06) }, { dy: -1, c: Qt.rgba(0, 0, 0, 0.7) } ]
          PText { required property var modelData; width: 380; y: modelData.dy; horizontalAlignment: Text.AlignHCenter; text: ln.d.t; mono: true; px: ln.d.px; font.letterSpacing: ln.d.px * ln.d.sp; color: modelData.c; font.weight: Font.Normal }
        }
        PText { width: 380; horizontalAlignment: Text.AlignHCenter; text: modelData.t; mono: true; px: modelData.px; font.letterSpacing: modelData.px * modelData.sp; color: Qt.alpha(Th.engr, modelData.a); font.weight: Font.Normal }
      }
    }

    // ----------------------------------------------------------- right column
    Item {
      id: column
      x: 484; width: 600; height: 748
      opacity: 1
      transform: Translate { id: riseT; y: 0 }
      NumberAnimation { id: rise; target: riseT; property: "y"; from: 10; to: 0; duration: Style.duration(150); easing.type: Easing.OutCubic }

      // tabs
      Item {
        id: tabBar
        y: 20; height: 34; width: 480
        Rectangle {
          id: tabPill
          y: 0; height: 34; radius: 10; color: Th.fa(0.07)
          readonly property Item cell: tabRow.children[cv.tab]
          x: cell ? cell.x : 0
          width: cell ? cell.width : 0
          Behavior on x { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
          Behavior on width { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
        }
        Row {
          id: tabRow
          spacing: 4
          Repeater {
            model: cv.tabs
            Item {
              id: tb
              required property int index
              required property var modelData
              readonly property bool on: index === cv.tab
              width: tr.implicitWidth + 28; height: 34
              Row {
                id: tr
                anchors.centerIn: parent; spacing: 8
                Icon { name: tb.modelData.ic; size: 15; color: tb.on ? Th.pc : Th.mu; anchors.verticalCenter: parent.verticalCenter }
                PText { text: Th.t(tb.modelData.n); px: 13.5; color: tb.on ? Th.fg : Th.mu; anchors.verticalCenter: parent.verticalCenter }
              }
              Hit { name: Th.t(tb.modelData.n); role: Accessible.PageTab; checked: tb.on; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: cv.setTab(tb.index) }
            }
          }
        }
      }
      Battery { anchors.right: parent.right; y: 20; pct: Math.max(0, cv.st.battery); charging: cv.st.charging; visible: cv.st.battery >= 0 }

      // pages: old leaves left, new arrives from the right
      component Holder: Item {
        id: holder
        required property int idx
        readonly property bool on: cv.tab === idx
        property real sh: on ? 1 : 0
        Behavior on sh { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
        width: 600; height: 748
        visible: sh > 0.001
        opacity: Math.pow(sh, 2)
        x: (1 - sh) * (on ? 8 : -14)
      }
      Holder { idx: 0; PerfPage { width: 600; height: 748; id: perf; st: cv.st; active: cv.tab === 0 } }
      Holder { idx: 1; ButtonsPage { width: 600; height: 748; id: buttons; st: cv.st; active: cv.tab === 1 } }
      Holder { idx: 2; ProfilesPage { width: 600; height: 748; id: profiles; st: cv.st; active: cv.tab === 2 } }
      Holder { idx: 3; DevicePage { width: 600; height: 748; st: cv.st; active: cv.tab === 3 } }

      // low battery banner
      Rectangle {
        visible: cv.st.lowBattery
        y: 62; width: 600; height: 30; radius: 10
        color: Qt.alpha(Th.urgent, 0.13); border.width: 1; border.color: Qt.alpha(Th.urgent, 0.4)
        Row { x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 10
          Icon { name: "warn"; size: 15; color: Th.urgent; anchors.verticalCenter: parent.verticalCenter }
          PText { text: Th.t("Battery is low. Plug in the cable to keep playing."); color: Th.urgent; px: 13; font.weight: 550; anchors.verticalCenter: parent.verticalCenter } }
      }
    }

    // hints
    Row {
      anchors.right: parent.right; anchors.rightMargin: 36; y: 748 - 22 - 17
      spacing: 18
      Repeater {
        model: [ { k: "1-4", t: "profile" }, { k: "\u2190 \u2192", t: "stage" }, { k: "Tab", t: "focus" }, { k: "?", t: "all keys" } ]
        Row { required property var modelData; spacing: 6
          Key { text: modelData.k; anchors.verticalCenter: parent.verticalCenter }
          PText { text: Th.t(modelData.t); color: Th.dim; px: 11; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
      }
    }
  }

  // dimming scrim: the photo stays visible under it
  Rectangle { anchors.fill: parent; visible: cv.softDim; color: Qt.alpha(Th.bg2, 0.5) }

  // ------------------------------------------------------------------ states
  StateCard {
    id: permCard
    visible: cv.st.perm !== "ok"
    cardW: 400
    icon: "shield"
    title: Th.t("One-time setup")
    body: cv.showRule ? cv.st.ruleText : Th.t("Linux needs permission to talk to your mouse. Enabling installs one udev rule; polkit asks for your password, this panel never sees it.")
    Row {
      anchors.horizontalCenter: parent.horizontalCenter; spacing: 8
      Btn { primary: true; tone: Th.pc; icon: "shield"; text: Th.t("Enable"); onClicked: cv.st.enablePermission() }
      Btn { text: cv.showRule ? Th.t("Hide the rule") : Th.t("Show the rule"); onClicked: cv.showRule = !cv.showRule }
    }
  }
  // asleep on the desk: it stays, with its last values; a write waits for it (shared wording, no overlay)
  Rectangle {
    visible: cv.st.waiting
    anchors.horizontalCenter: parent.horizontalCenter; y: 748 - 60
    width: waitText.implicitWidth + 28; height: 30; radius: 15; color: Th.fa(0.1); border.width: 1; border.color: Th.fa(0.18)
    PText { id: waitText; anchors.centerIn: parent; text: Th.t("Waiting for the mouse - move it"); px: 13; font.weight: Font.Normal }
  }
  // keyboard shortcuts
  Surf {
    visible: cv.keysOverlay
    x: 304; y: 228; width: 520; height: 292
    PText { x: 24; y: 22; text: Th.t("Keyboard shortcuts"); px: 17; font.weight: Font.DemiBold }
    Chip {
      id: cmdChip
      property bool copied: false
      anchors.right: parent.right; anchors.rightMargin: 24; y: 18; px: 12; tone: Th.fg2
      text: copied ? Th.t("Copied") : "omarchy-shell io.github.sirallap.rigset toggle"
      Timer { id: copiedT; interval: 1500; onTriggered: cmdChip.copied = false }
      Hit { name: Th.t("Copy command"); anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { cv.st.copyText("omarchy-shell io.github.sirallap.rigset toggle"); cmdChip.copied = true; copiedT.restart() } }
    }
    Grid {
      x: 24; y: 66; columns: 2; spacing: 8
      Repeater {
        model: [ ["Switch profile", "1 - 4"], ["Switch stage \u00b7 Performance", "\u2190 \u2192"], ["DPI +/- 50 \u00b7 Performance", "\u2191 \u2193"], ["Next section", "Ctrl+Tab"],
                 ["Add running window", "G"], ["Cycle report rate", "R"], ["Close, or leave a field", "Esc"] ]
        Rectangle {
          required property var modelData
          width: 234; height: 40; radius: 10; color: Th.fa(0.05)
          PText { x: 12; anchors.verticalCenter: parent.verticalCenter; text: Th.t(modelData[0]); color: Th.fg2; px: 13; font.weight: Font.Normal }
          Key { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; px: 11.5 }
        }
      }
    }
    PText { x: 24; y: 258; text: Th.t("Digits go to a field while one is focused."); color: Th.dim; px: 12; font.weight: Font.Normal }
  }
  MouseArea { /* a11y: closes the shortcuts sheet by a click outside it; Esc closes it from the keyboard */ anchors.fill: parent; enabled: cv.modal && !cv.dimmed; onClicked: cv.keysOverlay = false }

  // dither: breaks gradient banding
  Image { anchors.fill: parent; source: Th.asset("dither.png"); fillMode: Image.Tile; opacity: 0.4; smooth: false }
}
