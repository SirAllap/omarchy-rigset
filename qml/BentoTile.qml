pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

// One small tile of the All grid: picture, name, one key stat, connection and
// power chips. Sizes S, W (wide), T (tall), L (large). In edit mode it wiggles,
// shows a handle and can be dragged. The grid (AllHome) owns position and order.
Item {
  id: t
  required property var e
  property var smart: null          // a smart tile (In your hand, Live, Needs you): drawn by BentoBig inside this frame
  property var inf: ({})          // from AllHome.info(): tone, big, unit, sub, conn, p, ...
  property string sz: "S"
  property var slot: ({ x: 0, y: 0, w: 100, h: 100 })   // target rect in the grid
  property bool shown: true
  property bool editing: false
  property bool focused: false
  property bool dragging: false
  property real dragX: 0
  property real dragY: 0
  property int idx: 0
  property bool near: true        // inside (or just outside) the viewport
  property bool hot: false        // pointer over it
  readonly property bool canOpen: !smart || !!smart.e   // a smart tile without a device opens nothing: no lift, no pointer
  signal open()
  signal menu()
  signal dragBegan(real px, real py)
  signal dragMoved(real px, real py)
  signal dragEnded()
  signal hovered()

  readonly property bool motion: Style.duration(100) > 0
  readonly property real w: slot.w
  readonly property real h: slot.h
  // the colour of the device's current mode; fades when the real mode arrives after a neutral first paint
  property color tone: t.inf.tone || Th.neutral
  Behavior on tone { enabled: !(FxState.bcGame && /BCORNE/i.test((t.e && t.e.name) || "")); ColorAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }
  // every size but Tall reads right-aligned, the same as the smart tiles (BentoBig) of that size
  readonly property bool ralign: sz !== "T"
  readonly property bool compact: sz === "S"
  readonly property var sizes: ({
    S: { ax: 4, ay: 14, aw: 100, ah: h - 28, tx: 108, ty: 14, lab: 10.5, big: 30, sub: 11, chip: 20, cpx: 10.5 },
    W: { ax: 10, ay: 14, aw: 200, ah: h - 28, tx: 224, ty: 14, lab: 11, big: 36, sub: 13, chip: 20, cpx: 11 },
    T: { ax: 10, ay: 20, aw: w - 20, ah: h - 200, tx: 22, ty: h - 160, lab: 11, big: 38, sub: 13, chip: 26, cpx: 11.5 },
    F: { ax: 24, ay: 14, aw: 420, ah: h - 28, tx: 470, ty: 34, lab: 12, big: 52, sub: 14, chip: 26, cpx: 12 },
    L: { ax: 12, ay: 12, aw: 260, ah: h - 24, tx: 290, ty: inf.mode ? 56 : 34, lab: 12.5, big: t.inf.fx ? 84 : 60, sub: 15, chip: 28, cpx: 12.5 }
  })
  // keyboards are wide: their photo takes 60 % of the tile (never S or T, see AllHome.sizesEff)
  readonly property bool kb: e.kind === "keyboard"
  // keyboards are wide photos: beside the text in W and F; in L under the text, centred, so no empty corner
  readonly property var m: kb && sz === "L" ? Object.assign({}, sizes.L, { ax: 24, ay: h * 0.34, aw: w - 48, ah: h * 0.66 - 50, tx: 24 })
    : kb && sz !== "S" && sz !== "T" ? Object.assign({}, sizes[sz], { ax: 16, ay: 12, aw: w * 0.6, ah: h - 24, tx: w * 0.62 }) : (sizes[sz] || sizes.S)
  readonly property real tw: ralign ? w - m.tx - 24 : (sz === "T" ? w - 36 : w - m.tx - 14)
  readonly property real bigH: m.big * 1.18
  // where the value sits (tile coordinates): the size menu opens below the handle and, if the value is there, below the value
  readonly property real valueTop: smart && bigLoader.item ? bigLoader.item.valueTop : m.ty + m.lab * 1.4 + 2
  readonly property real valueBottom: smart && bigLoader.item ? bigLoader.item.valueBottom : valueTop + bigH + m.sub * 1.4

  x: dragging ? dragX : slot.x
  y: dragging ? dragY : slot.y
  width: w; height: h
  z: dragging ? 50 : 0
  // connect / disconnect while the panel is open (AllHome drives them):
  // pop 0->1 = the device powers on: grows in, a light sweeps the border and a signal ring goes out, chip "Connected"
  // off 0->1 = the device powers off: dims and greys out, chip "Disconnected", then folds shut like a screen turning off
  property real pop: 1
  property real ping: 1
  property real off: 0
  NumberAnimation on ping { id: pingAnim; running: false; from: 0; to: 1; duration: 1500; easing.type: Easing.OutCubic }
  onPopChanged: if (pop < 0.05 && !pingAnim.running) pingAnim.start()
  readonly property real fold: Math.max(0, Math.min(1, (off - 0.45) / 0.55))
  opacity: (shown ? 1 : 0) * Math.min(1, pop * 2) * (fold > 0.85 ? (1 - fold) / 0.15 : 1)
  visible: opacity > 0.01
  scale: (0.86 + 0.14 * pop) * (shown ? 1 : 0.92) * (dragging ? 1.03 : (ma.pressed && !editing ? 0.98 : 1))
  Behavior on x { enabled: t.motion && !t.dragging; SpringAnimation { spring: 3.4; damping: 0.3; epsilon: 0.1 } }
  Behavior on y { enabled: t.motion && !t.dragging; SpringAnimation { spring: 3.4; damping: 0.3; epsilon: 0.1 } }
  Behavior on width { enabled: t.motion && !t.dragging; SpringAnimation { spring: 3.4; damping: 0.3; epsilon: 0.1 } }
  Behavior on height { enabled: t.motion && !t.dragging; SpringAnimation { spring: 3.4; damping: 0.3; epsilon: 0.1 } }
  Behavior on opacity { NumberAnimation { duration: Style.duration(180) } }
  Behavior on scale { NumberAnimation { duration: Style.duration(110); easing.type: Easing.OutCubic } }

  // hover lift
  property real lift: hot && !editing && canOpen ? 1 : 0
  Behavior on lift { enabled: t.motion; SpringAnimation { spring: 2.6; damping: 0.32; epsilon: 0.005 } }
  transform: [ Translate { y: -3 * t.lift },
    Scale { origin.x: t.width / 2; origin.y: t.height / 2
      yScale: t.fold < 0.7 ? 1 - 0.98 * (t.fold / 0.7) : 0.02
      xScale: t.fold < 0.7 ? 1 : 1 - (t.fold - 0.7) / 0.3 } ]

  // wiggle while editing: a hair of rotation, each tile out of step
  SequentialAnimation on rotation {
    running: t.editing && !t.dragging && t.motion && t.visible && t.near
    loops: Animation.Infinite
    PauseAnimation { duration: (t.idx * 53) % 140 }
    NumberAnimation { from: 0; to: -0.45; duration: 110; easing.type: Easing.InOutSine }
    NumberAnimation { from: -0.45; to: 0.45; duration: 220; easing.type: Easing.InOutSine }
    NumberAnimation { from: 0.45; to: 0; duration: 110; easing.type: Easing.InOutSine }
    PauseAnimation { duration: 260 }
    onRunningChanged: if (!running) t.rotation = 0
  }

  Rectangle {
    id: card
    visible: !t.smart
    anchors.fill: parent; radius: 18; clip: true
    gradient: Gradient {
      GradientStop { position: 0; color: Qt.alpha(Th.mix(Th.bg2, t.tone, t.inf.outHere ? 0.26 : (t.hot ? 0.17 : 0.11)), 0.95)
        Behavior on color { enabled: t.motion; ColorAnimation { duration: Style.duration(200) } } }
      GradientStop { position: 1; color: Qt.alpha(Th.bg2, 0.85) }
    }
    border.width: t.focused ? 2 : 1
    // the sound output: its tone at full strength; every other audio tile is quiet
    border.color: t.focused ? Th.fg : Th.mix(Th.bg2, t.inf.low ? Th.urgent : t.tone, t.inf.outHere ? 1.0 : (t.hot ? 0.7 : (t.inf.low ? 0.5 : (t.inf.audioTile ? 0.2 : 0.36))))
    Behavior on border.color { ColorAnimation { duration: Style.duration(160) } }

    BentoFx { visible: !!t.inf.fx; anchors.fill: parent; kind: t.inf.cur >= 0 ? t.inf.cur : 0; tone: t.tone; cx: t.m.ax + t.m.aw / 2 }

    DeviceFx {
      id: dfx
      readonly property var d: t.inf.dfx || ({})
      visible: !!t.inf.dfx && t.near
      anchors.fill: parent
      kind: d.kind || ""; flat: !!t.inf.muted; tone: t.tone; level: d.level === undefined ? -1 : d.level; speed: d.speed === undefined ? 0.5 : d.speed
      hue: d.hue === undefined ? -1 : d.hue; sat: d.sat === undefined ? 255 : d.sat; auto: !!d.auto; sink: d.sink || ""
      cx: t.m.ax + t.m.aw / 2; cy: t.m.ay + t.m.ah / 2
      strength: t.hot ? 0.95 : 0.75
      keyGrid: false
      // the text block (name, value, label): the headphones bars stay out of it
      avoid: Qt.rect(t.m.tx - 6, t.m.ty - 4, t.tw + 12, t.m.lab * 1.4 + 2 + t.bigH + t.m.sub * 1.4 + 8)
      Behavior on strength { enabled: t.motion; NumberAnimation { duration: Style.duration(200) } }
    }

    DevArt { id: art; visible: t.near && src !== ""; opacity: t.inf.dim ? 0.5 : 1; x: t.m.ax; y: t.m.ay; width: t.m.aw; height: t.m.ah; e: t.e; tone: t.tone; alert: !!t.inf.muted; lift: t.hot && !t.editing }
    // no photo: a soft light and the initial, thin
    Glow { visible: art.src === ""; x: t.m.ax - t.m.aw * 0.1; y: t.m.ay; width: t.m.aw * 1.2; height: t.m.ah; color: t.tone; strength: 0.22 }
    PText {
      visible: art.src === ""
      x: t.m.ax; y: t.m.ay; width: t.m.aw; height: t.m.ah
      horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
      text: String(t.e.short || t.e.name || "?").replace(/\s+/g, "").slice(0, 2).toUpperCase()
      px: Math.min(46, t.m.ah * 0.42); font.weight: Font.Thin
      color: Qt.alpha(t.tone, 0.6)
    }

    Item {
      id: txt
      // edit mode: the round menu button (x w-38, y 10..38) sits over the top rows; the whole text column ends 8 px before it
      x: t.m.tx; y: t.m.ty; width: t.tw - (t.editing && t.m.ty < 42 ? Math.max(0, t.m.tx + t.tw - (t.w - 38 - 8)) : 0); height: t.h - t.m.ty
      PText {
        id: lab
        width: parent.width
        horizontalAlignment: t.ralign ? Text.AlignRight : Text.AlignLeft
        // the model name as sold, without the maker when it adds nothing (Logitech): "Keychron Q3 Knob", "MX Keys Mini"
        text: String(t.e.name || t.e.short).replace(/^Logitech (G )?/i, "").toUpperCase(); px: t.m.lab; color: t.tone
        font.weight: Font.DemiBold; font.letterSpacing: t.editing ? 0.5 : 1.1
        // never cut: a long name shrinks to the room it has (integer point sizes only: a real number breaks loading)
        fontSizeMode: Text.HorizontalFit; minimumPointSize: 5
      }
      PText {
        id: big
        y: lab.height + 2; width: parent.width; height: t.bigH
        horizontalAlignment: t.ralign ? Text.AlignRight : Text.AlignLeft; verticalAlignment: Text.AlignVCenter
        text: t.inf.big || ""; px: t.m.big
        // display cut for big type, firmer weight, digits of equal width (no jitter when a number changes)
        font.family: "Inter Display"; font.weight: Font.Normal; font.features: { "tnum": 1 }; font.letterSpacing: -0.02 * t.m.big
        fontSizeMode: Text.Fit; minimumPointSize: 12
      }
      PText {
        y: big.y + big.height
        width: parent.width; horizontalAlignment: t.ralign ? Text.AlignRight : Text.AlignLeft
        text: t.inf.sub || ""; px: t.m.sub; color: Th.mu; font.weight: Font.Normal
      }
    }

    // footer: one row, bottom-right, the same chip at every size (BentoBig uses the same box)
    Row {
      id: chips
      spacing: 8
      x: t.w - 24 - width
      y: t.h - 14 - 22
      Row {
        visible: t.inf.cur >= 0 && !!t.inf.fx && !t.compact
        spacing: 5; height: 22
        Repeater {
          model: 4
          Rectangle {
            required property int index
            y: 7.5
            width: index === t.inf.cur ? 17 : 7; height: 7; radius: 3.5
            color: index === t.inf.cur ? t.tone : Th.fa(0.16)
            Behavior on width { enabled: t.motion; NumberAnimation { duration: Style.duration(160); easing.type: Easing.OutCubic } }
          }
        }
      }
      Chip { visible: !!t.inf.p && !t.inf.statIsPower; h: 22; px: 11; icon: t.inf.p ? t.inf.p.icon : ""; text: t.inf.p ? t.inf.p.text : ""; tone: t.inf.p ? t.inf.p.tone : Th.fg2; tinted: !!t.inf.p && t.inf.p.tone === Th.good }
      Chip { visible: !!t.inf.connText && t.inf.connText !== t.inf.big; h: 22; px: 11; icon: t.inf.connIcon || ""; text: t.inf.connText || ""; tone: t.inf.on ? Th.good : Th.fg2; tinted: !!t.inf.on }
      Chip { visible: !!t.inf.outHere; h: 22; px: 11; icon: "speaker"; text: Th.t("Sound here"); tone: t.tone; tinted: true }
    }

    Chip {
      visible: t.sz === "L" && !!t.inf.mode
      // edit mode: the round menu button (x w-38..w-10, y 10..38) sits where this chip is: it steps left of it
      x: t.w - (t.editing ? 46 : 24) - width; y: 14; h: 26; px: 12; icon: t.inf.mode ? t.inf.mode.icon : ""; iconSrc: t.inf.mode && t.inf.mode.img ? t.inf.mode.img : ""; text: t.inf.mode ? t.inf.mode.text : ""; tone: t.tone; tinted: true
    }

    // battery bar, when the key stat is the battery: off; the big value already says it, and alone on
    // the chip row it read as a stray line
    Rectangle {
      visible: false
      // on the chip row, right of the chips, so it never touches the chip or the edge
      x: chips.x + chips.width + 10; width: Math.max(0, t.m.tx + t.tw - x); y: chips.y + t.m.chip / 2 - 1.5; height: 3; radius: 1.5; color: Th.fa(0.09)
      Rectangle { width: parent.width * Math.max(0, Math.min(1, t.inf.bar)); height: parent.height; radius: 1.5; color: t.inf.p ? t.inf.p.tone : t.tone
        Behavior on width { enabled: t.motion; NumberAnimation { duration: Style.duration(300); easing.type: Easing.OutCubic } } }
    }
  }

  Loader {
    id: bigLoader
    active: !!t.smart
    anchors.fill: parent
    sourceComponent: Component { BentoBig { m: t.smart; embedded: true; editing: t.editing; hot: t.hot; near: t.near; focused: t.focused } }
  }

  // edit mode: dashed outline and handle
  Shape {
    visible: t.editing
    anchors.fill: parent
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
      strokeColor: Qt.alpha(t.tone, t.dragging ? 0.9 : 0.4); strokeWidth: 1; fillColor: "transparent"
      strokeStyle: ShapePath.DashLine; dashPattern: [4, 4]
      PathRectangle { x: 0.5; y: 0.5; width: t.w - 1; height: t.h - 1; radius: 18 }
    }
  }

  Hit { name: String(t.e.name || t.e.short || Th.t("Device"));
    id: ma
    anchors.fill: parent
    hoverEnabled: true
    preventStealing: t.editing
    cursorShape: t.editing ? (t.dragging ? Qt.ClosedHandCursor : Qt.OpenHandCursor) : (t.canOpen ? Qt.PointingHandCursor : Qt.ArrowCursor)
    property real sx: 0
    property real sy: 0
    property real gx: 0
    property real gy: 0
    property bool moved: false
    onEntered: { t.hot = true; t.hovered() }
    onExited: t.hot = false
    onPressed: function(m) {
      moved = false
      sx = m.x; sy = m.y
    }
    onPositionChanged: function(m) {
      if (!t.editing || !pressed) return
      const p = ma.mapToItem(t.parent, m.x, m.y)
      if (!moved && Math.abs(m.x - sx) + Math.abs(m.y - sy) < 8) return
      if (!moved) { moved = true; t.dragBegan(p.x, p.y); gx = sx; gy = sy }
      t.dragX = p.x - gx; t.dragY = p.y - gy
      t.dragMoved(p.x, p.y)
    }
    onReleased: { if (moved) t.dragEnded(); moved = false }
    onCanceled: { if (moved) t.dragEnded(); moved = false }
    onClicked: if (!t.editing && t.canOpen) t.open()
  }

  Rectangle {
    id: handle
    visible: t.editing
    x: t.w - 38; y: 10; width: 28; height: 28; radius: 14
    color: hma.containsMouse ? Th.fa(0.14) : Qt.alpha(Th.bg1, 0.85)
    border.width: 1; border.color: Th.fa(0.16)
    Column {
      anchors.centerIn: parent; spacing: 2.5
      Repeater { model: 3; Rectangle { width: 3; height: 3; radius: 1.5; color: Th.fg2 } }
    }
    Hit { name: Th.t("Tile options"); id: hma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: t.menu() }
  }
  // power-on: border light and an outgoing signal ring
  Rectangle {
    visible: t.ping < 1
    anchors.centerIn: parent
    width: t.width + 36 * t.ping; height: t.height + 36 * t.ping; radius: 18 + 18 * t.ping
    color: "transparent"; border.width: 2; border.color: t.tone
    opacity: 0.8 * (1 - t.ping)
  }
  Rectangle {
    visible: t.ping < 1
    anchors.fill: parent; radius: 18
    color: Qt.alpha(t.tone, 0.16 * Math.max(0, 1 - t.ping * 2.2))
    border.width: 2; border.color: Qt.alpha(t.tone, Math.max(0, 1 - t.ping * 1.4))
  }
  // power-off: dim and grey, then the fold; a bright line at the end, like a screen switching off
  Rectangle {
    visible: t.off > 0
    anchors.fill: parent; radius: 18
    color: Qt.alpha(Th.bg1, 0.62 * Math.min(1, t.off / 0.4))
  }
  Rectangle {
    visible: t.fold > 0.5
    anchors.centerIn: parent; width: parent.width; height: 3; radius: 1.5
    color: Th.fg; opacity: Math.min(1, (t.fold - 0.5) * 4)
  }
  // status chip
  Rectangle {
    readonly property bool on: t.ping < 0.92 || (t.off > 0.02 && t.fold < 0.4)
    visible: opacity > 0.01
    opacity: on ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 160 } }
    x: 16; y: 16; height: 26; radius: 13
    width: chipRow.implicitWidth + 20
    color: Qt.alpha(Th.bg2, 0.92); border.width: 1; border.color: Qt.alpha(t.off > 0 ? Th.mu : t.tone, 0.7)
    Row {
      id: chipRow; anchors.centerIn: parent; spacing: 7
      Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 3.5; color: t.off > 0 ? Th.mu : t.tone }
      PText { anchors.verticalCenter: parent.verticalCenter; px: 11.5; text: t.off > 0 ? Th.t("Disconnected") : Th.t("Connected"); color: t.off > 0 ? Th.fg2 : Th.fg }
    }
  }
}
