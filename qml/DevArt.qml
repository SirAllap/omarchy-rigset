import QtQuick
import QtQuick.Effects
import qs.Commons

// Device picture, same language as Hero: real photo cut out on alpha, soft
// accent wash behind, contact shadows and a faded floor reflection. Keyboards
// sit in a 3/4 tilt under a soft top light. No photo on disk: line-art icon.
Item {
  id: a
  property bool alert: false      // mic muted: the ring of the Yeti photo turns red
  // Yeti Device tab: the photo turns round to the back, where the PATTERN light of the pattern in use is lit
  property bool back: false
  property string pattern: ""
  // Device tab: front photo cross-fades to the back photo (same size and colour); the back one stays fully opaque underneath
  // only the Yeti Nano turns (Device tab: the back with the PATTERN lights); the XM4 is always the same front drawing
  readonly property var turnFrames: ["yeti-art.png", "yeti-back-art.png"]
  property real t: 0                 // 0 = front ... turnFrames.length - 1 = back
  Behavior on t { enabled: a.motion; NumberAnimation { duration: 320; easing.type: Easing.InOutSine } }
  readonly property int view: Math.round(t)
  readonly property int lo: Math.floor(t)
  readonly property real frac: t - lo
  readonly property bool showBack: t > turnFrames.length - 1.01
  onBackChanged: t = back ? turnFrames.length - 1 : 0
  // warm the image cache so no frame is blank the first time it shows
  Repeater { model: a.turn ? a.turnFrames : []
    DevicePhoto { required property string modelData; visible: false; asynchronous: true; source: Th.asset("art/" + modelData); tint: a.artTone } }
  property var e: ({})
  readonly property bool turn: e.kind === "mic" && /Yeti Nano/i.test(e.name || "")
  DevicePhoto { id: frontRef; visible: false; asynchronous: true; source: a.turn ? Th.asset("art/" + a.turnFrames[0]) : "" }
  property color tone: Th.c
  // BCORNE in Gaming: the art and its glass body are a moving rainbow, never one colour (the page and the tiles say so through FxState.bcGame)
  property bool rainbow: /^DH747 BCORNE$/i.test(e.name || "") && FxState.bcGame
  readonly property color artTone: Th.artTone(tone)   // the drawing and its glass body
  property bool lift: false
  property real tx: 0   // pointer position over the card, -1..1
  property real ty: 0
  readonly property bool motion: Style.duration(100) > 0
  // hover progress: soft spring, transforms and opacity only
  property real hv: lift ? 1 : 0
  Behavior on hv { enabled: a.motion; SpringAnimation { spring: 2.6; damping: 0.32; epsilon: 0.005 } }
  property real tiltX: lift && motion ? tx : 0
  property real tiltY: lift && motion ? ty : 0
  Behavior on tiltX { enabled: a.motion; NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }
  Behavior on tiltY { enabled: a.motion; NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }
  // hero: sit in the PRO X photo box (Hero.qml): floor at the bottom of the item, Hero glow, reflection and shadows
  property bool hero: false
  property Item backdrop: null   // the page layer the glass body blurs (DeviceFrame.backdrop); null = an opaque tint body
  // filled silhouette of the art, same frame: the mask of the glass body
  readonly property url silSrc: e.id === "prox" ? Th.asset("sil/prox-sil.png") : (/-art\.png$/.test(String(src)) ? String(src).replace(/art\/([^\/]*)-art\.png$/, "sil/$1-sil.png") : "")
  readonly property bool wide: e.kind === "keyboard"
  readonly property rect picRect: Qt.rect(pic.x, pic.y, pic.width, pic.height)
  readonly property string src: {
    if (e.id === "prox") return proxDrawn ? proxArt : Th.localArt("hero.png")
    if (/Q3/i.test(e.name || "")) return Th.asset("art/q3-art.png")
    if (/MX Keys/i.test(e.name || "")) return Th.asset("art/mxkeys-art.png")
    if (/MX Master 3/i.test(e.name || "")) return Th.asset("art/mx-art.png")
    if (e.kind === "mic" && /Yeti Nano/i.test(e.name || "")) return Th.asset("art/" + turnFrames[lo])
    if (e.kind === "headphones" && /WH-1000XM/i.test(e.name || "")) return Th.asset("art/xm4-art.png")
    if (e.kind === "headphones" && /ATH-M50x/i.test(e.name || "")) return Th.asset("art/ath-art.png")
    if (e.kind === "headphones" && /^HUAWEI FreeBuds Pro$/i.test(e.name || "")) return Th.asset("art/huawei-art.png")
    if (e.kind === "keyboard" && /^DH747 BCORNE$/i.test(e.name || "")) return Th.asset("art/bcorne-art.png")
    if (e.kind === "monitor") return Th.asset("art/monitor-art.png")   // the icon shows if the file is missing
    return ""
  }
  // every picture but the PRO X hero is a stipple drawing, drawn in the device's mode colour (DevicePhoto tint)
  // no private photo (every public user): the PRO X is the stipple drawing itself, laid out and tinted like every other device drawing
  readonly property url proxArt: Th.asset("art/prox-art.png")
  readonly property bool proxDrawn: e.id === "prox" && Th.localArt("hero.png") === ""
  readonly property bool isArt: (e.id !== "prox" || proxDrawn) && src !== ""
  readonly property real floorY: hero ? height : height * 0.78
  // a squat drawing (wider than tall, like the FreeBuds case) is sized to the stage width and centred in the stage like the monitor; the shadow and
  // the reflection follow the drawing's foot (floatY = gap between the stage floor and the drawing's opaque bottom)
  readonly property bool squat: hero && !wide && e.kind === "headphones" && pic.opW * pic.rw > pic.opH * pic.rh
  readonly property real floatY: squat ? Math.max(0, a.floorY - (pic.y + pic.height * pic.opBox[3])) : 0
  readonly property bool photo: src !== "" && pic.status === Image.Ready
  // per photo tone, so each one sits right on the theme: the pale grey MX Master is
  // too bright on a dark page; the black PRO X reads as a hole on a light page
  readonly property real photoTone: e.kind === "monitor" ? 0 : /MX Master 3/i.test(e.name || "") && !Th.light ? -0.2 : /MX Keys/i.test(e.name || "") && !Th.light ? -0.3 : (e.id === "prox" && !proxDrawn && Th.light ? 0.14 : 0)   // the Keys tab paints the same photo big and uses the same tone
  Image { id: fadeRefl; visible: false; source: Th.asset("fade-refl.png") }

  Glow { visible: !a.hero; anchors.horizontalCenter: parent.horizontalCenter; y: -a.height * 0.05; width: a.width * 1.15; height: a.height * 1.1; color: a.tone; strength: (Th.light ? 0.07 : 0.27) * (1 + 0.45 * Math.max(0, Math.min(1.2, a.hv))) }
  // Hero glow: symmetric about the photo axis, well inside the item
  Glow { visible: a.hero; readonly property real hw: Math.min(a.width * 0.95, a.x + a.width / 2 - 26); x: a.width / 2 - hw; y: a.height * 0.06; width: 2 * hw; height: a.height * 0.9; color: a.tone; strength: Th.light ? 0 : 0.16 }
  Glow { visible: a.wide; anchors.horizontalCenter: parent.horizontalCenter; y: 0; width: a.width * 0.7; height: a.height * 0.45; color: "white"; strength: Th.light ? 0 : 0.05 }

  // reflection
  MultiEffect {
    visible: a.photo
    y: a.floorY + (a.hero ? 5 : 4) - 2 * a.floatY; width: a.width; height: a.floorY
    source: reflSrc
    blurEnabled: true; blurMax: 8; blur: 0.25
    maskEnabled: true; maskSource: fadeRefl
    opacity: a.hero ? (Th.light ? 0.30 : 0.42) : (Th.light ? 0.28 : 0.38)
    transform: Scale { origin.y: a.floorY / 2; yScale: -1 }
  }
  ShaderEffectSource { id: reflSrc; sourceItem: grp; live: false; visible: false }
  Timer { id: reflUpdate; interval: 340; onTriggered: reflSrc.scheduleUpdate() }
  Connections { target: pic; function onStatusChanged() { reflUpdate.restart() } }
  onArtToneChanged: reflUpdate.restart()   // the drawing's colour follows the mode; so does its reflection (as Hero.qml)
  Connections { target: a; function onWidthChanged() { reflUpdate.restart() } function onHeightChanged() { reflUpdate.restart() } }
  Component.onCompleted: reflUpdate.restart()

  // contact shadows
  // widens and softens as the device lifts
  Image { x: a.width * (a.wide ? 0.12 : (a.hero ? 0.18 : 0.28)); y: a.floorY - a.floatY - (a.hero ? 22 : 16); width: a.width * (a.wide ? 0.76 : (a.hero ? 0.64 : 0.44)); height: a.hero ? 44 : 40; source: Th.asset("shadow.png"); opacity: (Th.light ? 0.55 : 1) * (1 - 0.3 * a.hv)
    transformOrigin: Item.Center; scale: 1 + 0.14 * a.hv }
  Image { x: a.hero && !a.wide ? -a.width * 0.05 : a.width * 0.05; y: a.floorY - a.floatY - (a.hero ? 44 : 32); width: a.hero && !a.wide ? a.width * 1.1 : a.width * 0.9; height: a.hero ? 90 : 84; source: Th.asset("shadow.png"); opacity: a.hero ? (Th.light ? 0.28 : 0.55) : (Th.light ? 0.25 : 0.5) * (1 - 0.25 * a.hv)
    transformOrigin: Item.Center; scale: 1 + 0.08 * a.hv }

  Item {
    id: grp
    width: a.width; height: a.floorY
    y: -8 * a.hv
    transformOrigin: Item.Bottom
    scale: 1 + 0.03 * a.hv
    transform: [
      Rotation { origin.x: grp.width / 2; origin.y: grp.height / 2; axis { x: 1; y: 0; z: 0 } angle: -a.tiltY * 4 },
      Rotation { origin.x: grp.width / 2; origin.y: grp.height / 2; axis { x: 0; y: 1; z: 0 } angle: a.tiltX * 4 } ]
    // frosted glass body under every art: the page blurred inside the art's filled silhouette (<name>-sil.png, scripts/dev/art_silhouettes.py; the PRO X uses hero.png), under a 75 % tint
    Image { id: sil; asynchronous: true; visible: false; source: a.silSrc; sourceSize: Qt.size(Th.decodePx(pic.width), Th.decodePx(pic.height)); smooth: true; mipmap: true /* devicephoto-ok: silhouette mask only */ }
    FrostedBody { id: body; x: pic.x; y: pic.y; width: pic.width; height: pic.height; mask: sil; backdrop: a.backdrop; tone: a.artTone; track: true; live: a.visible }
    RainbowFill { visible: a.rainbow; x: pic.x; y: pic.y; width: pic.width; height: pic.height; mask: sil; opacity: Th.light ? 0.3 : 0.24; alt: 0.5 }
    DevicePhoto {
      id: pic
      visible: a.photo && !gr.ready
      tone: a.photoTone
      tint: a.isArt ? a.artTone : "transparent"
      rainbow: a.rainbow
      source: a.src
      asynchronous: true   // the file decodes off the GUI thread: a tab switch must not wait for a 1300 px drawing
      sourceWidth: a.wide ? 1500 : 0
      // Yeti photos at full size (1300 px): the Device tab shows them taller than 720 px, which looked soft
      sourceHeight: a.wide || /yeti/i.test(String(a.src)) ? 0 : 720
      // keyboards fit inside a box (width and height), scaled by their real size: a Mini sits smaller than a TKL
      readonly property real kbW: a.width * (/MX Keys/i.test(a.e.name || "") ? 0.72 : 0.86)
      readonly property real kbFit: Math.min(kbW / Math.max(1, implicitWidth), grp.height * 0.8 / Math.max(1, implicitHeight))
      // hero: the photo is as tall as the stage, like the PRO X; a wider mouse may use up to 1.35x the stage width so it is not shorter
      // the opaque object (not the file) is capped: at most 1.45 stage widths wide on the hero (a monitor stays inside the frame: 0.96), and at most the Q3 tile's
      // share of the frame (0.86, measured with tests/proportion_render.py) on a monitor tile
      // turn devices (Yeti, XM4): every frame is laid out in the box of the FRONT drawing, so the turn never jumps or clips; a
      // wider back drawing is fitted inside that box (PreserveAspectFit)
      readonly property real rw: a.turn && frontRef.implicitWidth > 0 ? frontRef.implicitWidth : implicitWidth
      readonly property real rh: a.turn && frontRef.implicitHeight > 0 ? frontRef.implicitHeight : implicitHeight
      readonly property real ropW: a.turn && frontRef.implicitWidth > 0 ? frontRef.opW : pic.opW
      readonly property real boxH: a.hero ? Math.min(grp.height, a.width * (a.e.kind === "monitor" ? 0.96 : (a.squat ? 1.0 : 1.45)) * rh / Math.max(1, rw * ropW))
        : Math.min(grp.height * 0.94, a.width * (a.e.kind === "monitor" ? 0.86 : 0.94) * rh / Math.max(1, rw * ropW))   // never wider than its box (a square cut-out in a small card), room for the hover lift
      width: a.wide ? implicitWidth * kbFit : (a.e.id === "prox" ? height * 440 / 852 : rw * height / Math.max(1, rh))   // PRO X art frame is 440x852
      height: a.wide ? implicitHeight * kbFit : boxH
      x: (grp.width - width) / 2
      // a monitor hero is centred in its frame (its opaque box is the whole file); the others stand on the bottom edge
      // the opaque bottom of the drawing stands on the floor line, so the contact shadow sits right under it even when the file has empty margin
      y: a.hero && a.e.kind === "monitor" ? (grp.height - height) / 2 : (a.squat ? (grp.height - height * (opBox[1] + opBox[3])) / 2 : (a.wide ? grp.height - height - 6 : grp.height - height * opBox[3]))
      // Yeti muted: the knob ring turns red, like the real one. Drawn over the OUTER ring of the knob of the front drawing, same centre
      // and radii, measured in assets/art/yeti-art.png (578x1300): centre 279.5,541.5, radius 52.0 x 50.0 (the art is a touch wider than tall),
      // line 2.6; scaled with the art; red like the old ring, never the theme colour
      YetiRing { visible: /yeti-art\.png$/i.test(String(a.src)); anchors.fill: parent; on: a.alert }
      // PATTERN lights on the back photo (577x1300): left = cardioid, right = omni
      Repeater {
        model: [ { k: "cardioid", x: 235.9 }, { k: "omni", x: 347.3 } ]
        Item {
          required property var modelData
          readonly property bool lit: a.showBack && a.pattern === modelData.k
          visible: /yeti-back/i.test(String(a.src))
          x: pic.width * modelData.x / 577; y: pic.height * 472.6 / 1300
          Rectangle { anchors.centerIn: parent; width: pic.width * 34 / 577; height: width; radius: width / 2
            color: Th.mix(a.artTone, "white", 0.25); opacity: parent.lit ? 0.3 : 0; Behavior on opacity { NumberAnimation { duration: 260 } } }
          Rectangle { anchors.centerIn: parent; width: pic.width * 12 / 577; height: width; radius: width / 2
            color: Th.mix(a.artTone, "white", 0.8); opacity: parent.lit ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 200 } } }
        }
      }
    }
    // PRO X: the grain + line art (same frame as the photo) drawn exactly like every other card art: DevicePhoto tint path, full-size texture + mipmap (a decode to a small sourceSize skipped most dots = sparse blotches)
    DevicePhoto { id: gr; readonly property bool ready: status === Image.Ready; visible: ready; x: pic.x; y: pic.y; width: pic.width; height: pic.height
      source: a.e.id === "prox" && !a.proxDrawn ? a.proxArt : ""; tint: a.artTone; opacity: Th.light ? 0.9 : 1 }
    // upper turn frame (the next one) fades in over pic; pic stays fully opaque, so nothing shows through
    DevicePhoto {
      visible: a.photo && a.frac > 0.001 && a.turn
      x: pic.x; y: pic.y; width: pic.width; height: pic.height
      source: Th.asset("art/" + a.turnFrames[Math.min(a.lo + 1, a.turnFrames.length - 1)])
      tint: a.artTone
      tone: a.photoTone
      opacity: a.frac
    }
  }
  Icon {
    visible: !a.photo
    anchors.horizontalCenter: parent.horizontalCenter; y: a.floorY - height - 10
    name: a.wide ? "kbd" : (e.kind === "mic" ? "mic" : (e.kind === "system" ? "speaker" : (e.kind === "monitor" ? "monitor" : "mouse"))); size: a.wide ? 150 : 120; weight: 0.9
    color: Th.mix(Th.mu, Th.bg1, 0.3)
  }
  // monitor with no photo file yet: say so under the line-art, never a broken image
  PText {
    visible: !a.photo && e.kind === "monitor"
    anchors.horizontalCenter: parent.horizontalCenter; y: a.floorY + 4
    text: Th.t("Photo missing — add one"); px: 11; color: Th.mu
  }
}
