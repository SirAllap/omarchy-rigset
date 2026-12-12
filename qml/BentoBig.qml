pragma ComponentBehavior: Bound
import QtQuick
import qs.Commons

// One of the three fixed tiles of the All screen: "In your hand", "Live", "Needs you".
// m: { slot, e, inf, label, name, big, unit, sub, tone, calm, icon, mark }
Item {
  id: b
  required property var m
  property bool focused: false
  property bool hot: false
  property bool near: true
  property bool editing: false    // the round menu button (x w-38..w-10, y 10..38) is on the tile: text and chip keep clear of it
  property bool embedded: false   // inside a BentoTile: the tile owns hover lift, press and click
  signal open()
  signal hovered()
  readonly property bool motion: Style.duration(100) > 0
  readonly property string slot: m.slot
  readonly property var inf: m.inf || ({})
  property color tone: m.tone || Th.neutral
  Behavior on tone { enabled: !(FxState.bcGame && /BCORNE/i.test((b.m.e && b.m.e.name) || "")); ColorAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }
  readonly property bool hand: slot === "hand"
  readonly property bool live: slot === "live"
  readonly property bool needs: slot === "needs"
  readonly property bool canOpen: !!m.e
  readonly property bool narrow: !needs && width < 340 && height > 300
  // short tiles (Wide, S): smaller numeral, no mode chip; small ones (S) also drop the connection chip
  readonly property bool short: height < 240
  readonly property bool small: width < 340 && short
  // in Small, Wide and Full a smart tile uses the plain tile's boxes (BentoTile sizes), so same-size tiles line up
  readonly property var pm: needs || narrow ? null
    : !short ? { ax: 12, ay: 12, aw: Math.min(width * 0.46, 300), ah: height - 24, tx: Math.min(width * 0.46, 300) + 30, ty: hand && inf.mode ? 56 : 34, lab: 12.5, big: hand ? 84 : 60, sub: 15, chip: 28, cpx: 12.5, bottom: 24 }
    : small ? { ax: 4, ay: 14, aw: 100, ah: height - 28, tx: 108, ty: 14, lab: 10.5, big: 30, sub: 11, chip: 20, cpx: 10.5 }
    : width > 700 ? { ax: 24, ay: 14, aw: 420, ah: height - 28, tx: 470, ty: 34, lab: 12, big: 52, sub: 14, chip: 26, cpx: 12 }
    : { ax: 10, ay: 14, aw: 200, ah: height - 28, tx: 224, ty: 14, lab: 11, big: 36, sub: 13, chip: 20, cpx: 11 }
  // the photo needs the same room in a wide Live tile as in a wide In-your-hand tile, or it spills out of the left edge
  readonly property real artW: pm ? pm.aw : (hand || (live && !!m.e) ? Math.min(width * 0.46, 300) : 104)
  // text block centred on taller tiles (designed for 252 px)
  readonly property real vy: Math.max(0, (height - 252) / 2)
  // Small: the same boxes as a plain Small tile (BentoTile sizes.S)
  readonly property real tx: needs ? 26 : (pm ? pm.tx : artW + (hand ? 14 : 4))
  readonly property real tw: width - tx - (needs ? 26 : 24)
  // where the title sits, and the width the text column gives up to the handle while editing
  readonly property real labY: narrow ? height - 160 : pm ? pm.ty : vy + (short ? 18 : (hand ? 54 : (live ? 34 : 30)))
  readonly property real handleCut: editing && !narrow && labY < 42 ? Math.max(0, tx + tw - (width - 46)) : 0
  readonly property real valueTop: labY + (pm ? pm.lab : 12) * 1.4 + 2
  readonly property real valueBottom: valueTop + (pm ? pm.big * 1.18 : (short ? 60 : (hand ? 96 : (needs ? 84 : 54)))) + 20

  scale: ma.pressed && canOpen ? 0.985 : 1
  Behavior on scale { NumberAnimation { duration: Style.duration(100); easing.type: Easing.OutCubic } }
  property real lift: hot && canOpen && !embedded ? 1 : 0
  Behavior on lift { enabled: b.motion; SpringAnimation { spring: 2.6; damping: 0.32; epsilon: 0.005 } }
  transform: Translate { y: -3 * b.lift }

  Rectangle {
    id: card
    anchors.fill: parent; radius: b.embedded ? 18 : 22; clip: true
    gradient: Gradient {
      GradientStop { position: 0; color: Qt.alpha(Th.mix(Th.bg2, b.tone, b.hot && b.canOpen ? 0.2 : (b.needs && !b.m.calm ? 0.16 : 0.12)), 0.95)
        Behavior on color { enabled: b.motion; ColorAnimation { duration: Style.duration(200) } } }
      GradientStop { position: 1; color: Qt.alpha(Th.bg2, 0.85) }
    }
    border.width: b.focused ? 2 : 1
    border.color: b.focused ? Th.fg : Th.mix(Th.bg2, b.tone, b.hot && b.canOpen ? 0.7 : (b.needs && !b.m.calm ? 0.5 : 0.4))
    Behavior on border.color { ColorAnimation { duration: Style.duration(160) } }

    // an app profile: the app's icon, card height, low opacity behind the mouse. No GPU effect: a Canvas draws the icon, then cuts it with a
    // radial alpha fade (destination-in), so no square edge is left; the accent tints the icon (source-atop) and glows under it
    Item {
      id: appBack
      visible: !!b.inf.app && b.inf.app.img !== ""
      readonly property real sz: b.height
      readonly property string src: b.inf.app ? b.inf.app.img : ""
      readonly property color acc: b.inf.app ? b.inf.app.accent : b.tone
      x: b.narrow ? (b.width - sz) / 2 : 12 + (b.artW - sz) / 2; y: 0; width: sz; height: sz
      onSrcChanged: if (src !== "") cv.loadImage(src)
      onAccChanged: cv.requestPaint()
      Canvas {
        id: cv
        anchors.fill: parent; opacity: 0.18; renderStrategy: Canvas.Cooperative
        Component.onCompleted: if (appBack.src !== "") loadImage(appBack.src)
        onImageLoaded: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
          const ctx = getContext("2d"), w = width, h = height
          ctx.clearRect(0, 0, w, h)
          if (appBack.src === "" || !isImageLoaded(appBack.src) || w < 2) return
          ctx.globalCompositeOperation = "source-over"
          ctx.drawImage(appBack.src, 0, 0, w, h)
          // the accent tints the icon
          ctx.globalCompositeOperation = "source-atop"
          ctx.fillStyle = Qt.alpha(appBack.acc, 0.35); ctx.fillRect(0, 0, w, h)
          // soft radial fade to nothing before the edge
          ctx.globalCompositeOperation = "destination-in"
          const g = ctx.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2)
          g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(0.35, "rgba(0,0,0,0.85)"); g.addColorStop(0.8, "rgba(0,0,0,0.12)"); g.addColorStop(1, "rgba(0,0,0,0)")
          ctx.fillStyle = g; ctx.fillRect(0, 0, w, h)
        }
      }
    }
    BentoFx { visible: !!b.inf.fx; anchors.fill: parent; kind: b.inf.cur >= 0 ? b.inf.cur : 0; tone: b.tone; cx: b.narrow ? b.width / 2 : 12 + b.artW / 2 }

    DeviceFx {
      readonly property var d: b.inf.dfx || ({})
      visible: !!b.inf.dfx && !b.needs && b.near
      anchors.fill: parent
      kind: d.kind || ""; flat: !!b.inf.muted; tone: b.tone; level: d.level === undefined ? -1 : d.level; speed: d.speed === undefined ? 0.5 : d.speed
      hue: d.hue === undefined ? -1 : d.hue; sat: d.sat === undefined ? 255 : d.sat; auto: !!d.auto; sink: d.sink || ""
      cx: b.narrow ? b.width / 2 : 12 + b.artW / 2; cy: b.height / 2
      strength: b.hot ? 0.95 : 0.75
    }

    DevArt {
      id: art
      visible: !!b.m.e && b.near && (!b.needs || art.src !== "")
      opacity: b.inf.dim ? 0.5 : 1
      // the photo stays inside the tile, with room for the hover lift
      // narrow and tall (a Tall tile): photo on top, text below
      // Tall: the same boxes as a plain Tall tile (BentoTile sizes.T), so two Tall tiles line up exactly
      x: b.narrow ? 10 : (b.pm ? b.pm.ax : (b.hand ? 8 : 4)); y: b.narrow ? 20 : (b.pm ? b.pm.ay : (b.hand ? 16 : 14)); width: b.narrow ? b.width - 20 : b.artW; height: b.narrow ? b.height - 200 : (b.pm ? b.pm.ah : (b.hand ? b.height - 26 : b.height - 22))
      e: b.m.e || ({}); tone: b.tone; alert: !!b.inf.muted; lift: b.hot && b.canOpen
    }
    // nothing to show: a soft icon
    Icon {
      visible: !b.m.e && !b.needs && !b.m.calm
      x: 12 + b.artW / 2 - width / 2; y: b.height / 2 - height / 2 - 10
      name: b.m.icon || "mouse"; size: 84; weight: 0.9; color: Th.mix(Th.mu, Th.bg1, 0.45)
    }
    // the initial of a device without a photo, outlined (also the Needs you watermark)
    PText {
      visible: b.needs && !!b.m.mark && !(b.m.e && art.src !== "")
      x: b.width - width - 20; y: b.height - height - 10
      text: b.m.mark || ""; px: 64; font.weight: Font.Thin
      color: Qt.alpha(b.tone, 0.45)
    }
    Icon {
      visible: b.needs && b.m.calm
      x: b.width - width - 26; y: b.height - height - 24
      name: "check"; size: 76; weight: 1.2; color: Qt.alpha(Th.good, 0.35)
    }

    Item {
      x: b.narrow ? 22 : b.tx; y: b.narrow ? b.height - 160 : 0; width: (b.narrow ? b.width - 36 : b.tw) - b.handleCut; height: b.height
      readonly property int al: b.needs || b.narrow ? Text.AlignLeft : Text.AlignRight
      PText {
        id: lab
        y: b.narrow ? 0 : b.pm ? b.pm.ty : b.vy + (b.short ? 18 : (b.hand ? 54 : (b.live ? 34 : 30))); width: parent.width; horizontalAlignment: parent.al
        // a small tile has no room for "In your hand · PRO X": the device name alone
        text: b.small && b.m.e ? String(b.m.e.short || b.m.e.name).toUpperCase() : (b.m.label || ""); px: b.pm ? b.pm.lab : (b.hand && !b.narrow ? 12 : 11); color: b.tone; font.weight: Font.DemiBold; font.letterSpacing: b.narrow || b.pm ? 1.1 : (text.length > 24 ? 0.8 : (b.hand ? 1.4 : 1.1))
      }
      PText {
        id: big
        y: lab.y + lab.height + (b.narrow || b.pm ? 2 : 6); width: parent.width; height: b.pm ? b.pm.big * 1.18 : b.narrow ? 38 * 1.18 : (b.short ? 60 : (b.hand ? 96 : (b.needs ? 84 : 54)))
        horizontalAlignment: parent.al; verticalAlignment: Text.AlignVCenter
        text: b.m.big || ""; px: b.pm ? b.pm.big : b.narrow ? 38 : b.short ? (b.hand ? 52 : 34) : (b.hand ? 84 : (b.needs ? 72 : 38))
        font.family: "Inter Display"; font.weight: Font.Normal; font.features: { "tnum": 1 }; font.letterSpacing: -0.02 * px
        color: b.needs && !b.m.calm ? Th.mix(b.tone, Th.fg, 0.45) : (b.inf.app ? Th.mix(b.tone, Th.fg, 0.35) : Th.fg)
        fontSizeMode: Text.Fit; minimumPointSize: 14
      }
      PText {
        y: big.y + big.height + (b.narrow || b.pm ? 0 : 2); width: b.needs ? parent.width * 0.62 : parent.width; horizontalAlignment: parent.al
        text: b.m.sub || ""; px: b.pm ? b.pm.sub : (b.hand && !b.narrow ? 15 : 13); color: b.needs && !b.m.calm ? b.tone : Th.mu; font.weight: Font.Normal
        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
      }
    }

    Chip {
      visible: b.hand && !!b.inf.mode && !b.short && !b.narrow
      x: b.width - (b.editing ? 46 : 24) - width; y: 16; h: 28; px: 12.5; icon: b.inf.mode ? b.inf.mode.icon : ""; iconSrc: b.inf.mode && b.inf.mode.img ? b.inf.mode.img : ""; text: b.inf.mode ? b.inf.mode.text : ""; tone: b.tone; tinted: true
    }
    // footer: bottom-right, the same chip as BentoTile at every size
    Row {
      visible: !!b.m.e && !b.needs
      spacing: 8
      x: b.width - 24 - width; y: b.height - 14 - 22
      Row {
        visible: !!b.inf.fx && b.inf.cur >= 0 && !b.small && !b.inf.app
        spacing: 5; height: 22
        Repeater {
          model: 4
          Rectangle {
            required property int index
            y: 7.5
            width: index === b.inf.cur ? 17 : 7; height: 7; radius: 3.5
            color: index === b.inf.cur ? b.tone : Th.fa(0.16)
          }
        }
      }
      Chip { visible: !!b.inf.p && !b.inf.statIsPower; h: 22; px: 11; icon: b.inf.p ? b.inf.p.icon : ""; text: b.inf.p ? b.inf.p.text : ""; tone: b.inf.p ? b.inf.p.tone : Th.fg2; tinted: !!b.inf.p && b.inf.p.tone === Th.good }
      Chip { visible: !!b.inf.connText && b.inf.connText !== b.m.big; h: 22; px: 11; icon: b.inf.connIcon || ""; text: b.inf.connText || ""; tone: b.inf.on ? Th.good : Th.fg2; tinted: !!b.inf.on }
    }
  }

  Hit { name: b.m && b.m.e && b.m.e.name ? String(b.m.e.name) : Th.t("Device");
    id: ma
    enabled: !b.embedded
    anchors.fill: parent; hoverEnabled: true
    cursorShape: b.canOpen ? Qt.PointingHandCursor : Qt.ArrowCursor
    onEntered: { b.hot = true; b.hovered() }
    onExited: b.hot = false
    onClicked: if (b.canOpen) b.open()
  }
}
