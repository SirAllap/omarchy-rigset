import QtQuick
import QtQuick.Shapes
import QtQuick.Effects
import qs.Commons

// The toast's visual (Toast.qml only wraps it in a layer-shell window): a
// liquid bubble. A smoked-glass disc holding the profile icon spawns a droplet
// that travels out, stays joined by a metaball neck and settles into a capsule
// that carries the text; on exit the capsule drains back into the disc, which
// pops. The outline is one SVG path rebuilt every frame (disc + travelling end
// circle joined by a bezier neck), so the shape, stroke, rim, gloss and text
// clip all follow the same geometry. No box, no drop shadow. Enter and exit
// times go through Style.duration(); with reduced motion the bubble does not
// morph, it fades. The 1.3 s hold is fixed, so the toast still shows.
Item {
  id: root
  property int dpi: 800
  property string hz: "1000 Hz"
  property int prof: 1
  property string kind: "manual"   // app | stage | manual
  property string appLine: ""
  property int stageN: 0
  property string leadText: ""    // replaces the profile name before the text
  property bool showDpi: true     // false: no DPI figure (devices without one)
  property string iconName: ""    // replaces the profile icon
  property color fixedAcc: "transparent"   // alpha > 0: this accent for the bubble and icon, never a profile colour
  readonly property bool hasFixed: fixedAcc.a > 0
  readonly property bool active: live

  // design constants (ms and px of the approved mockup)
  readonly property real enterMs: 450
  readonly property real exitMs: 300
  readonly property real discR: 32
  readonly property real discH: 64
  readonly property real textX: 72
  readonly property real padR: 30
  readonly property real maxW: width - 40

  // animation state
  property bool live: false
  property real tEnter: 0            // enter clock, 0..450 (design ms)
  property real tLeave: 0           // exit clock, 0..300 (design ms); 0 = not leaving
  property real kick: 0         // small bump when a toast re-triggers while visible
  property real fadeP: 1        // reduced-motion fade
  property real accK: 1         // accent morph old -> new
  property real iconX: 1        // icon cross-fade old -> new
  property color accFrom: Th.acc(1)
  property int prevProf: 1
  property int lastProf: -1
  property int shownDpi: dpi
  property int lastDpi: 0
  property real wCur: 262       // capsule width, eased when the text changes
  property bool wEase: false
  readonly property bool reduced: Style.duration(100) === 0

  // mic bubble (showMic): disc of green liquid = live, empty disc and slashed mic = muted
  property bool micMode: false
  property bool micWant: false        // muted, as last asked
  property bool shownMuted: false     // muted, as the text reads: flips while the capsule is closed
  property real micK: 1               // 0 muted .. 1 live: liquid level and accent
  property real slashP: 0             // the mic slash, drawn 0..1
  property string micSubMuted: ""
  property string micSubLive: ""
  property var micBars: []            // measured levels 0..1; empty = no source, no meter
  readonly property bool meter: micMode && !shownMuted && micBars.length > 0
  readonly property real liquid: 0.55 * micK
  readonly property color micAcc: micK < 0.5 ? Th.mix("#f7768e", "#d7a07a", micK * 2) : Th.mix("#d7a07a", "#9ece6a", micK * 2 - 1)
  property real phase: 0
  NumberAnimation on phase { from: 0; to: 2 * Math.PI; duration: 1600; loops: Animation.Infinite; running: root.micMode && root.live && !root.reduced && root.liquid > 0 }
  // the liquid inside the disc (radius 29 about 32,32), with a wave on top
  function liquidPath(level, ph, amp) {
    const top = [], bottom = []
    for (let x = 3; x <= 61; x += 2) {
      const h = Math.sqrt(29 * 29 - (x - 32) * (x - 32))
      const y = 64 - 64 * level + amp * Math.sin(2 * Math.PI * x / 24 + ph)
      const t = Math.min(32 + h, Math.max(32 - h, y))
      top.push(x + " " + t.toFixed(2)); bottom.unshift(x + " " + (32 + h).toFixed(2))
    }
    return "M" + top.concat(bottom).join("L") + "Z"
  }

  // icon cross-fade when iconName changes (mic-off <-> mic)
  property string iconFrom: iconName
  property string iconCur: iconName
  onIconNameChanged: { iconFrom = iconCur; iconCur = iconName; iconX = 0; iconAnim.restart() }
  readonly property color accNow: micMode ? micAcc : (hasFixed ? fixedAcc : Th.mix(accFrom, Th.acc(prof), accK))
  // accent-tinted white: the DPI value, the icon
  readonly property color accTint: Th.mix(accNow, "#ffffff", 0.5)
  function iconCol(p) { return Th.mix(hasFixed ? fixedAcc : Th.acc(p), "#ffffff", 0.45) }

  readonly property string line1: micMode ? (shownMuted ? Th.t("Mic muted") : Th.t("Mic live")) : kind === "app" ? appLine : (Th.names[prof] || "")
  readonly property string lead: micMode ? (shownMuted ? micSubMuted : micSubLive) : kind === "app" ? (leadText !== "" ? leadText : (Th.names[prof] || "")) : (kind === "stage" ? Th.t("Stage %1").arg(stageN) : "")
  readonly property real wTarget: Math.min(maxW, Math.max(discH + 24, textX + col.implicitWidth + padR + (meter ? 40 : 0)))
  onWTargetChanged: wCur = wTarget
  Behavior on wCur { enabled: root.wEase; NumberAnimation { duration: Style.duration(260); easing.type: Easing.OutCubic } }

  readonly property real bx: Math.round((width - wCur) / 2)
  readonly property real by: Math.round((height - discH) / 2)

  // ---- geometry (ported from the approved mockup) ----
  function clamp(x, a, b) { return Math.min(b === undefined ? 1 : b, Math.max(a === undefined ? 0 : a, x)) }
  function sm(a, b, x) { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x) }
  function lerp(a, b, t) { return a + (b - a) * t }
  function spring(t, z, wn) {
    if (t <= 0) return 0
    const wd = wn * Math.sqrt(1 - z * z)
    return 1 - Math.exp(-z * wn * t) * (Math.cos(wd * t) + z * wn / wd * Math.sin(wd * t))
  }
  function stateAt(tEnter, tLeave, W, kick) {
    const R = discR
    const s = { sd: 0, sx: 1, sy: 1, c2x: 0, r2: 0, v: 1, xe: 0, tOp: 0, tX: -10, blob: false }
    if (tLeave <= 0) {
      s.sd = spring(tEnter, 0.67, 0.05)
      const vel = (spring(tEnter + 1, 0.67, 0.05) - spring(tEnter - 1, 0.67, 0.05)) / 2
      const q = clamp(vel * 2.4, -0.06, 0.06)
      s.sx = 1 + q; s.sy = 1 - q
      s.sd *= 1 + 0.05 * Math.sin(Math.PI * kick)
      const p = spring(tEnter - 70, 0.7, 0.021)
      if (tEnter > 70) {
        s.r2 = 13 + 19 * sm(0.3, 0.85, p)
        const ov = Math.max(0, p - 1)
        s.r2 *= 1 - 0.35 * ov
        const xe = R + (W - R) * p
        s.c2x = xe - s.r2; s.xe = xe; s.blob = true
        s.v = lerp(0.5, 1, sm(0.3, 0.92, p)) - 0.08 * Math.sin(clamp(p / 0.5) * Math.PI) * (p < 0.5 ? 1 : 0)
      }
      // text starts at 150 ms: the capsule is wide from ~140 ms, so later left an empty pill
      s.tOp = sm(150, 250, tEnter); s.tX = -10 * (1 - sm(150, 270, tEnter))
    } else {
      const u = clamp((tLeave - 25) / 175), p = 1 - Math.pow(u, 2.2)
      const sd = tLeave < 200 ? 1 : tLeave < 232 ? 1 + 0.04 * (1 - Math.pow(1 - (tLeave - 200) / 32, 2)) : 1.04 * (1 - Math.pow(clamp((tLeave - 232) / 68), 2.2))
      s.sd = sd
      const bump = tLeave > 195 && tLeave < 260 ? Math.sin(clamp((tLeave - 195) / 45) * Math.PI) * 0.035 : 0
      s.sx = 1 + bump; s.sy = 1 - bump * 0.6
      if (tLeave >= 300) s.sd = 0
      if (p > 0.001 && tLeave < 230) {
        s.r2 = 9 + 23 * Math.pow(p, 0.7)
        const xe = R + (W - R) * p
        s.c2x = xe - s.r2; s.xe = xe; s.blob = true
        s.v = 0.3 + 0.7 * sm(0.3, 0.9, p)
      }
      s.tOp = 1 - sm(0, 85, tLeave); s.tX = -7 * sm(0, 85, tLeave)
    }
    return s
  }
  function circ(cx, r) {
    const CY = discR
    return "M" + (cx - r) + " " + CY + "A" + r + " " + r + " 0 1 1 " + (cx + r) + " " + CY + "A" + r + " " + r + " 0 1 1 " + (cx - r) + " " + CY + "Z"
  }
  function meta(c1, r1, c2, r2, v) {
    const CY = discR, PI = Math.PI
    const d = c2 - c1
    if (r2 < 0.5 || d <= Math.abs(r1 - r2)) return circ(r1 >= r2 ? c1 : c2, Math.max(r1, r2))
    let u1 = 0, u2 = 0
    if (d < r1 + r2) {
      u1 = Math.acos(clamp((r1 * r1 + d * d - r2 * r2) / (2 * r1 * d), -1, 1))
      u2 = Math.acos(clamp((r2 * r2 + d * d - r1 * r1) / (2 * r2 * d), -1, 1))
    }
    const ms = Math.acos(clamp((r1 - r2) / d, -1, 1))
    const a1 = u1 + (ms - u1) * v, a2 = PI - u2 - (PI - u2 - ms) * v
    const P = (cx, r, a) => [cx + r * Math.cos(a), CY - r * Math.sin(a)]
    const Tn = a => [Math.sin(a), Math.cos(a)]
    const p1a = P(c1, r1, a1), p1b = P(c1, r1, -a1), p2a = P(c2, r2, a2), p2b = P(c2, r2, -a2)
    const dist = Math.hypot(p1a[0] - p2a[0], p1a[1] - p2a[1])
    const d2 = Math.min(v * 2.4, dist / (r1 + r2)) * Math.min(1, d * 2 / (r1 + r2))
    let h1 = r1 * d2, h2 = r2 * d2
    const k = Math.min(1, 0.9 * dist / (h1 + h2)); h1 *= k; h2 *= k
    const t1a = Tn(a1), t2a = Tn(a2), t2b = Tn(-a2), t1b = Tn(-a1)
    const f = n => n.toFixed(2)
    const c1a = [p1a[0] + h1 * t1a[0], p1a[1] + h1 * t1a[1]], c2a = [p2a[0] - h2 * t2a[0], p2a[1] - h2 * t2a[1]]
    const c2b = [p2b[0] + h2 * t2b[0], p2b[1] + h2 * t2b[1]], c1b = [p1b[0] - h1 * t1b[0], p1b[1] - h1 * t1b[1]]
    return "M" + f(p1a[0]) + " " + f(p1a[1]) + "C" + f(c1a[0]) + " " + f(c1a[1]) + " " + f(c2a[0]) + " " + f(c2a[1]) + " " + f(p2a[0]) + " " + f(p2a[1])
      + "A" + r2 + " " + r2 + " 0 " + (a2 > PI / 2 ? 1 : 0) + " 1 " + f(p2b[0]) + " " + f(p2b[1])
      + "C" + f(c2b[0]) + " " + f(c2b[1]) + " " + f(c1b[0]) + " " + f(c1b[1]) + " " + f(p1b[0]) + " " + f(p1b[1])
      + "A" + r1 + " " + r1 + " 0 " + (a1 < PI / 2 ? 1 : 0) + " 1 " + f(p1a[0]) + " " + f(p1a[1]) + "Z"
  }

  readonly property var st: stateAt(tEnter, tLeave, wCur, kick)
  readonly property bool drawn: st.sd > 0.015
  readonly property string d: drawn ? (st.blob ? meta(discR, discR * st.sd, st.c2x, st.r2, st.v) : circ(discR, discR * st.sd)) : ""
  readonly property real edge: st.blob ? Math.max(st.xe, discR + discR * st.sd) : discR + discR * st.sd

  // ---- triggers ----
  function show(p, text) {
    const fresh = !live
    const cur = accNow
    if (!fresh && p !== prof) { accFrom = cur; accK = 0 }
    if (fresh) {
      prevProf = lastProf < 0 ? p : lastProf
      accFrom = Th.acc(prevProf)
      accK = prevProf === p ? 1 : 0
    }
    iconX = (fresh ? prevProf : prof) === p ? 1 : 0
    if (!fresh && iconX < 1) prevProf = prof
    if (fresh || p !== prof) lastProf = p
    prof = p
    if (text.indexOf("stage") === 0) { kind = "stage"; stageN = Number(text.slice(6)); appLine = "" }
    else if (text !== "") { kind = "app"; appLine = text; stageN = 0 }
    else { kind = "manual"; appLine = ""; stageN = 0 }
    // the number rolls from the last one shown to the current one
    shownDpi = lastDpi > 0 ? lastDpi : dpi
    rollT.restart()
    accAnim.restart()
    iconAnim.restart()

    exitAnim.stop()
    fadeOut.stop()
    if (fresh) {
      wEase = false
      wCur = wTarget
      tEnter = 0; tLeave = 0; kick = 0
      live = true
      if (reduced) { tEnter = enterMs; fadeP = 0; fadeIn.restart() }
      else { fadeP = 1; enterAnim.restart() }
      wEase = true
      holdT.interval = 1300 + Style.duration(enterMs)
    } else {
      // caught while leaving: one slow, soft unfold, no bump
      if (tLeave > 0) { backAnim.duration = Style.duration(520) } else { backAnim.duration = 140; kickAnim.restart() }
      if (reduced) { tEnter = enterMs; tLeave = 0; fadeP = 1 }
      else if (tLeave > 0) backAnim.restart()
      holdT.interval = 1300 + (tEnter < enterMs ? Style.duration(enterMs) * (1 - tEnter / enterMs) : 0)
    }
    holdT.restart()
  }
  // mute: the liquid drains (green, amber, red) while the droplet comes home, then the slash draws.
  // Unmute: the disc fills from below, then the droplet leaves.
  function showMic(muted) {
    const fresh = !live
    enterAnim.stop(); exitAnim.stop(); backAnim.stop(); holdT.stop(); fadeIn.stop(); fadeOut.stop(); micAnim.stop()
    micMode = true; micWant = muted
    if (fresh) {
      wEase = false
      shownMuted = muted; wCur = wTarget
      tEnter = 0; tLeave = 0; kick = 0
      micK = muted ? 1 : 0; slashP = muted ? 0 : 1
      live = true
      wEase = true
    }
    if (reduced) {
      tEnter = enterMs; tLeave = 0; shownMuted = muted; micK = muted ? 0 : 1; slashP = muted ? 1 : 0
      if (fresh) { fadeP = 0; fadeIn.restart() } else fadeP = 1
      holdT.interval = 1300; holdT.restart()
      return
    }
    fadeP = 1
    // droplet already out: bring it home first. Still a disc: hold it there until the colour has turned
    const out = tLeave > 0 || tEnter > 70
    if (out) { tEnter = enterMs; if (tLeave <= 0) tLeave = 0.001 }
    micAnim.enterTo = out ? enterMs : 70
    micAnim.leaveTo = out ? 226 : 0
    micAnim.homeMs = out ? 200 : 70
    micAnim.openMs = out ? 300 : 380
    micAnim.restart()
  }
  SequentialAnimation {
    id: micAnim
    property real enterTo: 70
    property real leaveTo: 0
    property int homeMs: 70
    property int openMs: 380
    ParallelAnimation {
      NumberAnimation { target: root; property: "tEnter"; to: micAnim.enterTo; duration: Style.duration(micAnim.homeMs) }
      NumberAnimation { target: root; property: "tLeave"; to: micAnim.leaveTo; duration: Style.duration(micAnim.homeMs) }
      NumberAnimation { target: root; property: "micK"; to: root.micWant ? 0 : 1; duration: Style.duration(root.micWant ? 220 : 280); easing.type: Easing.InOutQuad }
      NumberAnimation { target: root; property: "slashP"; to: root.micWant ? root.slashP : 0; duration: Style.duration(150) }
    }
    ScriptAction { script: root.shownMuted = root.micWant }
    NumberAnimation { target: root; property: "slashP"; to: root.micWant ? 1 : 0; duration: Style.duration(root.micWant ? 150 : 0) }
    ParallelAnimation {
      NumberAnimation { target: root; property: "tEnter"; to: root.enterMs; duration: Style.duration(micAnim.openMs) }
      NumberAnimation { target: root; property: "tLeave"; to: 0; duration: Style.duration(micAnim.openMs) }
    }
    onFinished: { holdT.interval = 1300; holdT.restart() }
  }
  // exposed for the render harness only: freeze the clocks at a design time
  function seek(enter, leave) {
    enterAnim.stop(); exitAnim.stop(); holdT.stop(); backAnim.stop(); kickAnim.stop(); fadeIn.stop(); fadeOut.stop(); accAnim.stop(); iconAnim.stop(); micAnim.stop()
    live = true; tEnter = enter; tLeave = leave; accK = 1; iconX = 1; kick = 0; fadeP = 1
  }
  // the number settles a moment after the select, so follow it while shown
  onDpiChanged: if (live && !rollT.running) { shownDpi = dpi; lastDpi = dpi }
  Timer { id: rollT; interval: Style.duration(280); onTriggered: { root.shownDpi = root.dpi; root.lastDpi = root.dpi } }

  NumberAnimation { id: enterAnim; target: root; property: "tEnter"; from: 0; to: root.enterMs; duration: Style.duration(root.enterMs) }
  NumberAnimation { id: backAnim; target: root; property: "tLeave"; to: 0; duration: 140; easing.type: Easing.InOutCubic }
  NumberAnimation { id: kickAnim; target: root; property: "kick"; from: 0; to: 1; duration: Style.duration(280); easing.type: Easing.OutQuad }
  NumberAnimation { id: accAnim; target: root; property: "accK"; to: 1; duration: Style.duration(420); easing.type: Easing.OutCubic }
  NumberAnimation { id: iconAnim; target: root; property: "iconX"; to: 1; duration: Style.duration(260); easing.type: Easing.OutCubic }
  // fixed hold, not scaled: the toast still shows with animations off
  Timer { id: holdT; onTriggered: { if (root.reduced) fadeOut.restart(); else exitAnim.restart() } }
  NumberAnimation { id: exitAnim; target: root; property: "tLeave"; from: 0.001; to: root.exitMs; duration: Style.duration(root.exitMs); onFinished: { root.live = false; root.tLeave = 0 } }
  NumberAnimation { id: fadeIn; target: root; property: "fadeP"; to: 1; duration: 140; easing.type: Easing.OutCubic }
  NumberAnimation { id: fadeOut; target: root; property: "fadeP"; to: 0; duration: 140; easing.type: Easing.InCubic; onFinished: { root.live = false } }

  // ---- drawing ----
  // dim middle dot with 7 px each side
  component Sep: Item {
    property bool on: true
    width: on ? dot.implicitWidth + 14 : 0; height: 19; opacity: on ? 1 : 0
    PText { id: dot; x: 7; text: "\u00b7"; color: Qt.rgba(1, 1, 1, 0.35); px: 13.5; height: 19; verticalAlignment: Text.AlignVCenter }
  }

  readonly property color glass: Qt.rgba(15 / 255, 13 / 255, 22 / 255, 0.94)
  readonly property color subColor: "#9aa0bd"

  // masks (alpha only), hidden layers
  Item {
    id: fillMask
    anchors.fill: parent
    visible: false
    layer.enabled: true
    BubbleShape { d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy; fillColor: "white" }
  }
  // text mask: the capsule, fading out at its right edge while it grows
  Item {
    id: textMask
    anchors.fill: parent
    visible: false
    layer.enabled: true
    BubbleShape {
      d: root.d; ox: root.bx; oy: root.by
      fillGradient: LinearGradient {
        x1: root.edge - 34; y1: 0; x2: root.edge - 8; y2: 0
        GradientStop { position: 0; color: "white" }
        GradientStop { position: 1; color: "transparent" }
      }
    }
  }
  // gloss line fades out towards the middle of the capsule
  Item {
    id: glossFade
    anchors.fill: parent
    visible: false
    layer.enabled: true
    Rectangle {
      x: 0; y: root.by - 2; width: parent.width; height: 34
      gradient: Gradient {
        GradientStop { position: 0; color: "white" }
        GradientStop { position: 1; color: "transparent" }
      }
    }
  }
  // inner rim: accent stroke, then blurred
  Item {
    id: rimSrc
    anchors.fill: parent
    visible: false
    layer.enabled: true
    BubbleShape { d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy; strokeColor: Qt.alpha(root.accNow, 0.5); strokeWidth: 6 }
  }
  // specular line: the outline shifted down a little, white
  Item {
    id: glossSrc
    anchors.fill: parent
    visible: false
    layer.enabled: true
    BubbleShape { d: root.d; ox: root.bx; oy: root.by + 1.7; sx: root.st.sx; sy: root.st.sy; strokeColor: Qt.rgba(1, 1, 1, 0.85); strokeWidth: 1.5 }
  }
  Item {
    id: innerSrc
    anchors.fill: parent
    visible: false
    layer.enabled: true
    // soft top sheen
    BubbleShape {
      d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy
      fillGradient: LinearGradient {
        x1: 0; y1: 0; x2: 0; y2: 36
        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.17) }
        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
      }
    }
    MultiEffect { anchors.fill: parent; source: rimSrc; blurEnabled: true; blurMax: 32; blur: 0.1 }
    MultiEffect { anchors.fill: parent; source: glossSrc; maskEnabled: true; maskSource: glossFade }
  }
  Item {
    id: textSrc
    anchors.fill: parent
    visible: false
    layer.enabled: true
    Column {
      id: col
      x: root.bx + root.textX + root.st.tX
      y: root.by + Math.round((root.discH - implicitHeight) / 2)
      opacity: root.st.tOp
      spacing: 0
      // a long line wraps to a second line (never "…"): the capsule is 64 high, 2 x 22 + the 19 sub line fits
      PText {
        id: line1Full   // the one-line width of the text, to size the wrapped one
        visible: false; text: root.line1
        px: 17; font.weight: Font.Bold; font.letterSpacing: -0.1
      }
      PText {
        text: root.line1
        color: "#ffffff"
        px: 17; font.weight: Font.Bold; font.letterSpacing: -0.1
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideNone
        width: Math.min(line1Full.implicitWidth, root.maxW - root.textX - root.padR)
        height: Math.max(22, implicitHeight)
      }
      Row {
        height: 19
        PText { text: root.lead; color: root.subColor; px: 13.5; height: 19; verticalAlignment: Text.AlignVCenter; elide: Text.ElideNone }
        Sep { on: root.lead !== "" && root.showDpi }
        // plain text: a rolling odometer at small sizes dropped leading digits inside the masked text layer
        PText { id: odo; visible: root.showDpi; text: String(root.shownDpi); color: root.accTint; px: 13.5; font.weight: Font.Bold; font.features: ({ "tnum": 1 }); height: 19; verticalAlignment: Text.AlignVCenter; elide: Text.ElideNone }
        PText { visible: root.showDpi; text: " DPI"; color: root.subColor; px: 13.5; height: 19; verticalAlignment: Text.AlignVCenter; elide: Text.ElideNone }
        Sep { on: root.hz !== "" && root.showDpi }
        PText { visible: root.showDpi; text: root.hz; color: root.subColor; px: 13.5; height: 19; verticalAlignment: Text.AlignVCenter; elide: Text.ElideNone }
      }
    }
    // five level bars at the right end of the capsule
    Row {
      visible: root.meter
      x: root.bx + root.wCur - 54 + root.st.tX
      y: root.by + 22
      opacity: root.st.tOp
      spacing: 2.4
      Repeater {
        model: 5
        Item {
          required property int index
          readonly property real v: root.micBars[index] || 0
          width: 3.6; height: 22
          Rectangle { anchors.bottom: parent.bottom; width: 3.6; height: Math.max(6, 22 * parent.v); radius: 1.8; color: root.accNow; opacity: 0.45 + 0.55 * parent.v }
        }
      }
    }
  }

  // soft accent glow behind the outline
  Item {
    id: glowSrc
    anchors.fill: parent
    visible: false
    layer.enabled: true
    BubbleShape { d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy; fillColor: root.accNow }
  }

  Item {
    id: bubble
    anchors.fill: parent
    opacity: root.fadeP
    visible: root.live && root.drawn

    MultiEffect { anchors.fill: parent; source: glowSrc; blurEnabled: true; blurMax: 32; blur: 0.6; opacity: 0.38 }
    BubbleShape { d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy; fillColor: root.glass }
    MultiEffect { anchors.fill: parent; source: innerSrc; maskEnabled: true; maskSource: fillMask }
    BubbleShape { d: root.d; ox: root.bx; oy: root.by; sx: root.st.sx; sy: root.st.sy; strokeColor: Qt.alpha(root.accNow, 0.95); strokeWidth: 2 }

    // icon on the disc: faint accent bloom + the profile icon (cross-fades on a profile change)
    Item {
      x: root.bx; y: root.by; width: root.discH; height: root.discH
      transform: Scale { origin.x: 32; origin.y: 32; xScale: root.st.sd * root.st.sx; yScale: root.st.sd * root.st.sy }
      Shape {
        x: 4; y: 4; width: 56; height: 56
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
          strokeWidth: -1
          fillGradient: RadialGradient {
            centerX: 28; centerY: 24; centerRadius: 27; focalX: 28; focalY: 24
            GradientStop { position: 0; color: Qt.alpha(root.accNow, 0.2) }
            GradientStop { position: 1; color: Qt.alpha(root.accNow, 0) }
          }
          PathRectangle { x: 0; y: 0; width: 56; height: 56 }
        }
      }
      Icon { anchors.centerIn: parent; name: root.iconName !== "" ? root.iconFrom : (Th.icons[root.prevProf] || "mouse"); size: 26; color: root.iconCol(root.prevProf); weight: 1.7; opacity: 1 - root.iconX; visible: !root.micMode && root.iconX < 1 }
      Icon { anchors.centerIn: parent; name: root.iconName !== "" ? root.iconName : (Th.icons[root.prof] || "mouse"); size: 26; color: root.iconCol(root.prof); weight: 1.7; opacity: root.iconX; visible: !root.micMode }
      Shape {
        visible: root.micMode && root.liquid > 0.01
        width: 64; height: 64
        opacity: 0.9
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
          strokeWidth: -1
          fillGradient: LinearGradient {
            x1: 0; y1: 64 - 64 * root.liquid; x2: 0; y2: 64
            GradientStop { position: 0; color: Qt.alpha(root.accNow, 0.95) }
            GradientStop { position: 1; color: Qt.alpha(root.accNow, 0.35) }
          }
          PathSvg { path: root.micMode ? root.liquidPath(root.liquid, root.phase, root.reduced ? 0 : 2.5) : "" }
        }
      }
      Repeater {
        model: [{ x: 22, y: 14, r: 2.2, a: 0.35 }, { x: 40, y: 24, r: 1.6, a: 0.3 }]
        Rectangle {
          required property var modelData
          visible: root.micMode && !root.reduced && root.liquid > 0.4
          x: modelData.x - modelData.r; y: 64 - 64 * root.liquid + modelData.y - modelData.r
          width: 2 * modelData.r; height: width; radius: modelData.r; color: Qt.rgba(1, 1, 1, modelData.a)
        }
      }
      // the slash draws over the open mic, then the finished mic-off icon takes its place
      Icon { id: micGlyph; anchors.centerIn: parent; visible: root.micMode; name: root.slashP >= 1 ? "mic-off" : "mic"; size: 26; weight: 1.7; color: root.liquid > 0.45 ? "#ffffff" : root.accNow }
      Shape {
        visible: root.micMode && root.slashP > 0 && root.slashP < 1
        x: micGlyph.x; y: micGlyph.y; width: 24; height: 24
        scale: micGlyph.size / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
          strokeColor: micGlyph.color; strokeWidth: 1.7; capStyle: ShapePath.RoundCap; fillColor: "transparent"
          startX: 2; startY: 2
          PathLine { x: 2 + 20 * root.slashP; y: 2 + 20 * root.slashP }
        }
      }
    }

    // text, clipped inside the capsule and revealed by its right edge
    MultiEffect { anchors.fill: parent; source: textSrc; maskEnabled: true; maskSource: textMask; visible: root.st.tOp > 0.003 }
  }
}