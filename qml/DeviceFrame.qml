import QtQuick
import "../js/modetone.js" as MT
import QtQuick.Effects
import QtQuick.Controls
import qs.Commons

// One layout for every device page, copied from the G PRO card (CardView): the
// same font, tab row, switcher, photo stage, engraved caption, status, big
// numeral, control rows and footer hints sit in the same places on every device.
// A page only fills slots:
//   identity   e, tone, cap1, cap2
//   top left   switcher [{ ic, n, num, on, enabled }]  -> switchPick(i)
//   tabs       tabs [{ ic, n, on }], tab                -> tabPick(i)
//   top right  statusKind "battery" | "chip" | "none"
//   headline   eyebrow + eyebrowMeta, then numValue (Odo 188) or numText (a word) + unit
//              listMode: no numeral (Buttons / Profiles / Device style pages)
//   body       default slot, 600 wide, y 0 = FrameMetrics.bodyTop (or listTop in listMode);
//              rows use FrameMetrics.row(i) / listRow(i). It scrolls; nothing else does.
//   stage      extra items over the photo (key map, markers), in frame coordinates
//   hints      footer key hints
Item {
  id: fr
  width: FrameMetrics.cardW; height: FrameMetrics.cardH

  property var e: ({})
  property color tone: Th.neutral
  // index of the mode in use (Th.mode); the All tile of this device takes the same colour from it (js/modetone.js)
  property int modeIdx: -1
  // untranslated name of the mode in use ("gaming", "anc", "Normal"): the backdrop look follows its meaning, else the hue of tone
  property string modeName: ""
  readonly property bool bdStill: fxFlat      // calm / frozen backdrop while the mic is muted
  readonly property color bdTone: Th.artTone(toneNow)
  readonly property string bdKind: MT.backdropKind(modeName, bdTone.r, bdTone.g, bdTone.b)
  property bool modeClears: false   // a page whose "no mode" is a real state (ATH, Output off) publishes -1 instead of keeping the old index
  // tone with a short fade: the pills, kicker and glow follow the active mode's colour smoothly (tone itself stays instant for FxState)
  property color toneNow: tone
  Behavior on toneNow { enabled: !fr.rainbow; ColorAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic } }
  property string cap1: ""
  property string cap2: ""
  // keyboards: a short "at a glance" list under the photo, [{ k, v, tone }] (a keyboard is wide, the left column is tall)
  property var glance: []

  // tabs
  property var tabs: []
  property int tab: 0
  property int tabPad: FrameMetrics.tabPad     // a page with many tabs can tighten it
  signal tabPick(int i)

  // top-left switcher
  property var switcher: []
  // optional control beside the switcher (the Yeti: hear yourself live while you switch profiles)
  property Component switcherExtra: null
  // read-only switcher (Easy-Switch hosts: the keyboard or mouse owns the change): drawn as labels, no hover, no key hints
  property bool switchReadOnly: false
  signal switchPick(int i)

  // top-right status
  property string statusKind: "none"
  property int batteryPct: -1
  property string batteryWord: ""
  property bool batteryCharging: false
  property string statusText: ""
  property string statusIcon: ""
  property color statusTone: Th.good

  // headline
  property bool listMode: false
  property string eyebrow: ""
  property string eyebrowMeta: ""
  property int numValue: -1
  property string numText: ""
  property string unit: ""
  property color numColor: Th.fg
  property color glowColor: fr.toneNow

  // animated backdrop (DeviceFx), set by the page from the device's real state: see DeviceFx for the kinds
  property string fxKind: ""
  // false on tabs with no headline (a full-width keymap or editor): the backdrop would peek through a small gap
  property bool fxShown: true
  property real fxLevel: -1
  property real fxSpeed: 0.5
  property real fxHue: -1
  property real fxSat: 255
  property bool fxAuto: false
  property bool fxFlat: false     // the mic is muted: the level backdrop lies flat
  property real fxStrength: 0.55
  // the tiles of the All screen show the same look: publish it (a live input level is not stored)
  function publishFx() {
    if (!e.id || fxKind === "") return
    FxState.put(e.id, { kind: fxKind, level: e.kind === "mic" ? -1 : fxLevel, speed: fxSpeed, hue: fxHue, sat: fxSat, auto: fxAuto, mode: modeIdx >= 0 || modeClears ? modeIdx : ((FxState.get(e.id) || {}).mode) })
  }
  // the All tile takes the colour of the mode in use (profile / layer), as the PRO X tile does
  onModeIdxChanged: publishFx()
  onFxKindChanged: publishFx()
  onFxLevelChanged: publishFx()
  onFxSpeedChanged: publishFx()
  onFxHueChanged: publishFx()
  onFxSatChanged: publishFx()
  onFxAutoChanged: publishFx()

  // photo stage
  property bool photoVisible: true
  // Keys tab of a keyboard: the photo grows to fill the page (both columns) and the page lays its key hit-boxes
  // (KeyOverlay) over it, in frame coordinates, inside the stage slot. The page sets keysBoxH (room for the photo);
  // the left "at a glance" card, caption, headline and body slot step aside.
  property bool keysMode: false
  // false: the page draws its own key map in keysRect (a board whose photo has no key positions); the photo leaves the stage instead of growing
  property bool keysPhoto: true
  // 0 = the photo sits in the stage, 1 = it fills the Keys tab; one image moves between the two
  property real kp: keysMode ? 1 : 0
  Behavior on kp { NumberAnimation { duration: Style.duration(380); easing.type: Easing.InOutCubic } }
  // the other tab's content waits until the photo has landed, then fades in: nothing is drawn over the flying photo
  // landed = the photo is where the current tab wants it (not merely at rest: at the first frame of a shrink it
  // still sits big, and the small-tab content must not show yet)
  readonly property bool kLanded: keysMode ? kp > 0.999 : kp < 0.001
  // tied to the flight itself (no separate timer that could start early): 0 until the last 15 % of the trip
  readonly property real restOp: keysMode ? Math.max(0, Math.min(1, (kp - 0.85) / 0.15)) : Math.max(0, Math.min(1, (0.15 - kp) / 0.15))
  // under the switcher pill (bottom ~66) with a clear 22 px gap; the cards below keep the same gap
  property real keysBoxH: 316
  readonly property real keysTop: FrameMetrics.swY + 42 + 32   // the photo stays where it was (switcher used to be 42 high)
  readonly property real keysBoxW: FrameMetrics.cardW - 2 * 34
  readonly property real keysScale: bigPic.implicitWidth > 0 ? Math.min(keysBoxW / bigPic.implicitWidth, keysBoxH / bigPic.implicitHeight) : 0
  // where the big photo is really painted, in frame coordinates
  readonly property rect keysRect: Qt.rect(34 + (keysBoxW - bigPic.implicitWidth * keysScale) / 2, keysTop, bigPic.implicitWidth * keysScale, bigPic.implicitHeight * keysScale)
  property bool stageCompact: tab !== 0
  property real stageW: stageCompact ? FrameMetrics.heroWTab : FrameMetrics.heroWPerf
  property real stageTop: stageCompact ? FrameMetrics.heroTopTab : FrameMetrics.heroTopPerf
  Behavior on stageW { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
  Behavior on stageTop { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
  readonly property bool wide: e.kind === "keyboard"
  readonly property real stageH: stageW * FrameMetrics.heroRatio
  // where the photo really is, in frame coordinates (for markers on top of it)
  readonly property rect photoRect: Qt.rect(stageArt.x + stageArt.picRect.x, stageArt.y + stageArt.picRect.y, stageArt.picRect.width, stageArt.picRect.height)
  property alias stage: stageSlot.data
  property alias headExtra: extra.data

  property var hints: [ { k: "Tab", t: "focus" } ]
  property string error: ""
  property bool loading: false       // before the first good read: the shared reading state, never placeholder values as data
  signal retry()

  // body
  default property alias body: bodyItem.data
  property real bodyHeight: -1       // -1: measured from the visible children
  property real bodyTopY: -1         // >= 0: the body viewport starts here instead of the default top (a page with a short hero)
  readonly property alias bodyView: bodyFlick
  readonly property alias bodyBar: bodyScroll
  // A hero with no numeral (the title and sub line come from headExtra): the body follows the real bottom of that
  // text with the house gap, so no empty band is left. Numeral pages keep the fixed bodyTop.
  readonly property real heroGap: 24
  property real heroBottom: 0
  readonly property bool heroFits: !listMode && !keysMode && numValue < 0 && numText === "" && heroBottom > 0
  function measureHero() {
    let m = 0
    for (const c of extra.children) if (c.visible && c.height > 0) m = Math.max(m, c.y + c.height)
    heroBottom = m
  }
  readonly property real bodyY: bodyTopY >= 0 ? bodyTopY : (heroFits ? Math.min(FrameMetrics.bodyTop, FrameMetrics.numY + heroBottom + heroGap) : (listMode ? FrameMetrics.listTop : FrameMetrics.bodyTop))

  // ---------------------------------------------------------------- background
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
    Glow { x: 700 - 340; y: 300 - 300; width: 680; height: 600; color: fr.toneNow; strength: Th.light ? 0.16 : 0.09 }
    // behind the headline: soft, and it stays inside its box (every part fades out before the edge)
    DeviceFx {
      visible: fr.fxKind !== "" && fr.error === "" && fr.fxShown
      x: 470; y: 30; width: 640; height: 380
      kind: fr.fxKind; flat: fr.fxFlat; tone: fr.toneNow; level: fr.fxLevel; speed: fr.fxSpeed; hue: fr.fxHue; sat: fr.fxSat; auto: fr.fxAuto; sink: MT.sinkKey(fr.e)
      strength: fr.fxStrength
      // eyebrow + numeral column (frame coordinates minus this box's origin): the headphones bars stay out of it
      avoid: Qt.rect(FrameMetrics.colX - 470 - 6, FrameMetrics.eyebrowY - 30 - 4, FrameMetrics.colW + 12, FrameMetrics.numY + FrameMetrics.numH - FrameMetrics.eyebrowY + 8)
      // anything drawn to the edge of the box would end in a straight line: the effect is multiplied by a
      // radial sprite whose alpha is 0 on every side, so the box never shows
      layer.enabled: visible
      layer.effect: ShaderEffect { property var maskSource: fxMask; fragmentShader: Th.shader("fxmask.frag.qsb") }
    }
    Item {
      id: fxMask
      visible: false; layer.enabled: true
      x: 470; y: 30; width: 640; height: 380
      // radial falloff (the shipped soft sprite): the effect fades out on every side, the box never shows
      Image { anchors.fill: parent; source: Th.asset("glow.png"); smooth: true; sourceSize: Qt.size(256, 256) }
    }
  }
  Rectangle {
    id: cornerMask
    visible: false
    layer.enabled: true
    width: fr.width; height: fr.height
    radius: Math.max(0, Style.cornerRadius - 1)
  }
  // the PRO X animated backdrop behind the art, on every device page: one shader, one clock, built only while this
  // page is the one on screen (a hidden page keeps nothing), its clock runs only while the panel is open
  Loader {
    id: bdLoader
    objectName: "modeBackdrop"
    active: fr.visible
    anchors.fill: parent
    sourceComponent: ModeBackdrop {
      kind: fr.bdKind; tone: fr.bdTone; still: fr.bdStill
      cx: fr.keysMode ? fr.keysRect.x + fr.keysRect.width / 2 : (fr.topPhoto ? fr.width / 2 : FrameMetrics.heroCx)
      spread: fr.keysMode ? Math.max(1, fr.keysRect.width / 464) : (fr.topPhoto ? 1.6 : 1)
      Behavior on cx { NumberAnimation { duration: Style.duration(380); easing.type: Easing.InOutCubic } }
      Behavior on spread { NumberAnimation { duration: Style.duration(380); easing.type: Easing.InOutCubic } }
    }
  }

  // --------------------------------------------------------------------- stage
  property bool artAlert: false
  property bool artBack: false
  // wide device (a monitor): the photo stands across the top, centred in the card; the body slot sits under it and is
  // the full card width (set bodyTopY). Header row, tabs, switcher and status keep their places. No numeral / eyebrow.
  property bool topPhoto: false
  readonly property real topPhotoW: 520
  readonly property real topPhotoH: 276
  readonly property real topPhotoY: 60
  property string artPattern: ""
  property bool rainbow: /^DH747 BCORNE$/i.test((e && e.name) || "") && FxState.bcGame   // Gaming: the art, its body and the chip's tone are a rainbow
  readonly property Item backdrop: bgStack
  DevArt {
    id: stageArt
    backdrop: bgStack
    alert: fr.artAlert
    back: fr.artBack
    pattern: fr.artPattern
    hero: true
    x: fr.topPhoto ? (fr.width - fr.topPhotoW) / 2 : (fr.wide ? 14 : FrameMetrics.heroCx - fr.stageW / 2)
    y: fr.topPhoto ? fr.topPhotoY : (fr.wide ? 84 : fr.stageTop)
    width: fr.topPhoto ? fr.topPhotoW : (fr.wide ? 456 : fr.stageW)
    // a keyboard stands near the top of the column; the glance card fills the space under it
    height: fr.topPhoto ? fr.topPhotoH : (fr.wide ? 250 : fr.stageH)
    e: fr.e; tone: fr.toneNow; rainbow: fr.rainbow
    // hidden at once while the big copy flies: both are the same photo in the same place at kp 0
    opacity: fr.photoVisible && !fr.keysMode && fr.kp < 0.001 ? 1 : 0
    Behavior on opacity { enabled: !fr.keysMode && fr.kp < 0.001; NumberAnimation { duration: Style.duration(180) } }
  }
  // the big photo of the Keys tab (same file as the stage photo)
  Glow { visible: fr.keysMode; x: fr.keysRect.x - 60; y: fr.keysRect.y - 30; width: fr.keysRect.width + 120; height: fr.keysRect.height + 60; color: fr.toneNow; strength: Th.light ? 0.06 : 0.2 }
  Image {
    visible: fr.keysMode; x: fr.keysRect.x + fr.keysRect.width * 0.04; y: fr.keysRect.y + fr.keysRect.height - 26; width: fr.keysRect.width * 0.92; height: 64
    source: Th.asset("shadow.png"); opacity: Th.light ? 0.5 : 0.9
  }
  Image { id: bigSil; asynchronous: true; visible: false; source: stageArt.silSrc; sourceSize: Qt.size(Th.decodePx(bigPic.width), Th.decodePx(bigPic.height)); smooth: true; mipmap: true /* devicephoto-ok: silhouette mask only */ }
  FrostedBody { visible: bigPic.visible; x: bigPic.x; y: bigPic.y; width: bigPic.width; height: bigPic.height; mask: bigSil; backdrop: bgStack; tone: stageArt.artTone; track: true; live: bigPic.visible }
  RainbowFill { visible: bigPic.visible && fr.rainbow; x: bigPic.x; y: bigPic.y; width: bigPic.width; height: bigPic.height; mask: bigSil; opacity: Th.light ? 0.3 : 0.24; alt: 0.5 }
  DevicePhoto {
    id: bigPic
    visible: (fr.keysMode || fr.kp > 0.001 || stageArt.opacity < 0.999) && fr.wide && status === Image.Ready && (fr.keysPhoto || (!fr.keysMode && fr.kp < 0.001))
    source: stageArt.src
    // from the stage photo to the Keys rect and back
    x: fr.photoRect.x + (fr.keysRect.x - fr.photoRect.x) * fr.kp
    y: fr.photoRect.y + (fr.keysRect.y - fr.photoRect.y) * fr.kp
    width: fr.photoRect.width + (fr.keysRect.width - fr.photoRect.width) * fr.kp
    height: fr.photoRect.height + (fr.keysRect.height - fr.photoRect.height) * fr.kp
    tone: stageArt.photoTone   // the item already has the photo's aspect ratio
    tint: stageArt.isArt ? stageArt.artTone : "transparent"
    rainbow: fr.rainbow
  }
  Item { id: stageSlot; anchors.fill: parent; opacity: fr.restOp }

  // engraved caption: the same two lines and the same emboss as the PRO X
  // at a glance (keyboards): label left, value right, under the photo
  Rectangle {
    visible: fr.wide && fr.glance.length > 0 && fr.photoVisible && !fr.keysMode
    opacity: fr.restOp
    x: 34; y: 372; width: 416; radius: 16
    height: 46 + fr.glance.length * 40
    color: Qt.alpha(Th.bg2, 0.55); border.width: 1; border.color: Th.fa(0.08)
    PText { x: 20; y: 16; text: Th.t("At a glance").toUpperCase(); color: Th.dim; px: 11; font.weight: Font.DemiBold; font.letterSpacing: 2 }
    Repeater {
      model: fr.glance
      Item {
        required property var modelData
        required property int index
        x: 20; y: 42 + index * 40; width: 376; height: 40
        Rectangle { visible: index > 0; width: parent.width; height: 1; color: Th.fa(0.06) }
        PText { anchors.verticalCenter: parent.verticalCenter; text: modelData.k; color: Th.mu; px: 13; font.weight: Font.Normal }
        PText { anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right; text: String(modelData.v); color: modelData.tone || Th.fg; px: 13.5 }
      }
    }
  }

  Repeater {
    model: fr.keysMode ? [] : [
      { y: FrameMetrics.capY1, px: FrameMetrics.capPx1, sp: FrameMetrics.capSp1, t: fr.cap1, a: FrameMetrics.capA1 },
      { y: FrameMetrics.capY2, px: FrameMetrics.capPx2, sp: FrameMetrics.capSp2, t: fr.cap2, a: FrameMetrics.capA2 }
    ]
    Item {
      id: ln
      opacity: fr.restOp
      required property var modelData
      x: (fr.topPhoto ? fr.width / 2 : FrameMetrics.heroCx) - FrameMetrics.capW / 2; y: fr.topPhoto ? modelData.y - FrameMetrics.capY1 + fr.topPhotoY + fr.topPhotoH + 2 : modelData.y; width: FrameMetrics.capW; height: 16
      Repeater {
        model: Th.light ? [ { dy: 1, c: Qt.rgba(1, 1, 1, 0.7) } ] : [ { dy: 1, c: Qt.rgba(1, 1, 1, 0.06) }, { dy: -1, c: Qt.rgba(0, 0, 0, 0.7) } ]
        PText { required property var modelData; width: FrameMetrics.capW; y: modelData.dy; horizontalAlignment: Text.AlignHCenter; text: ln.modelData.t; mono: true; px: ln.modelData.px; font.letterSpacing: ln.modelData.px * ln.modelData.sp; color: modelData.c; font.weight: Font.Normal }
      }
      PText { width: FrameMetrics.capW; horizontalAlignment: Text.AlignHCenter; text: ln.modelData.t; mono: true; px: ln.modelData.px; font.letterSpacing: ln.modelData.px * ln.modelData.sp; color: Qt.alpha(Th.engr, ln.modelData.a); font.weight: Font.Normal }
    }
  }

  // ------------------------------------------------------------ top-left switcher
  // compact pattern on every page: the active pill shows icon + full label + number, the others icon + number
  // (label as a tooltip). The box grows smoothly on select and never reaches the tabs (colX - 8); when the
  // full label of the active pill would not fit, its short label (s) is used.
  readonly property real swExtraW: extraLoader.item ? extraLoader.item.width + 8 : 0
  readonly property real swAvail: FrameMetrics.colX - 8 - FrameMetrics.swX - swExtraW - 8 - 8
  Loader {
    id: extraLoader
    active: fr.switcherExtra !== null && fr.switcher.length > 0
    sourceComponent: fr.switcherExtra
    x: swBox.x + swBox.width + 8; y: FrameMetrics.swY; height: FrameMetrics.swH
  }
  ModePills {
    id: swBox
    x: FrameMetrics.swX; y: FrameMetrics.swY
    model: fr.switcher; tone: fr.toneNow; readOnly: fr.switchReadOnly; avail: fr.swAvail
    onPicked: function(i) { fr.switchPick(i) }
  }

  // --------------------------------------------------------------- right column
  Item {
    id: column
    x: FrameMetrics.colX; width: FrameMetrics.colW; height: FrameMetrics.cardH

    // tabs
    Item {
      id: tabBox
      y: FrameMetrics.tabY; height: FrameMetrics.tabH; width: FrameMetrics.tabW
      // room for the tabs: the column minus the status chip on the right. When every label does not fit, unselected tabs show their icon only.
      readonly property real room: FrameMetrics.colW - (fr.statusKind === "chip" && fr.statusText !== "" ? statusChip.width + 16 : 0)
      property real fullW: 0
      function refit() {
        let w = 0, n = 0
        for (let i = 0; i < tabRow.children.length; i++) { const c = tabRow.children[i]; if (c.fullTabW !== undefined) { w += c.fullTabW; n++ } }
        fullW = w + Math.max(0, n - 1) * FrameMetrics.tabSpacing
      }
      readonly property bool compact: fullW > room
      Rectangle {
        y: 0; height: FrameMetrics.tabH; radius: FrameMetrics.tabRadius; color: Th.fa(0.07)
        readonly property Item cell: tabRow.children[fr.tab]
        x: cell ? cell.x : 0
        width: cell ? cell.width : 0
        Behavior on x { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
        Behavior on width { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
      }
      Row {
        id: tabRow
        spacing: FrameMetrics.tabSpacing
        Repeater {
          model: fr.tabs
          Item {
            id: tb
            required property int index
            required property var modelData
            readonly property bool on: index === fr.tab
            readonly property bool avail: modelData.on === undefined || !!modelData.on
            readonly property bool showLabel: tb.on || !tabBox.compact
            readonly property real fullTabW: trFull.implicitWidth + fr.tabPad
            Component.onCompleted: tabBox.refit()
            onFullTabWChanged: tabBox.refit()
            Row { id: trFull; visible: false; spacing: 8
              Item { width: FrameMetrics.tabIcon; height: 1 }
              PText { text: Th.t(tb.modelData.n); px: FrameMetrics.tabPx } }
            width: (tb.showLabel ? tr.implicitWidth : FrameMetrics.tabIcon) + fr.tabPad; height: FrameMetrics.tabH
            Behavior on width { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
            opacity: avail ? 1 : 0.38
            Row {
              id: tr
              anchors.centerIn: parent; spacing: 8
              Icon { name: tb.modelData.ic; size: FrameMetrics.tabIcon; color: tb.on ? fr.toneNow : Th.mu; anchors.verticalCenter: parent.verticalCenter }
              PText { visible: tb.showLabel; text: Th.t(tb.modelData.n); px: FrameMetrics.tabPx; color: tb.on ? Th.fg : Th.mu; anchors.verticalCenter: parent.verticalCenter }
            }
            Hit { name: Th.t(tb.modelData.n); role: Accessible.PageTab; checked: tb.on; anchors.fill: parent; enabled: tb.avail; cursorShape: Qt.PointingHandCursor; onClicked: fr.tabPick(tb.index) }
          }
        }
      }
    }

    // status, top right: the PRO X battery readout, or a chip on the same centre line
    Battery { anchors.right: parent.right; y: FrameMetrics.statusY; visible: fr.statusKind === "battery" && fr.batteryPct >= 0; pct: Math.max(0, fr.batteryPct); word: fr.batteryWord; charging: fr.batteryCharging }
    Chip { id: statusChip; anchors.right: parent.right; y: FrameMetrics.chipY; h: FrameMetrics.chipH; radius: FrameMetrics.ctlRadius; visible: fr.statusKind === "chip" && fr.statusText !== ""; icon: fr.statusIcon; text: fr.statusText; tone: fr.statusTone; tinted: true }

    // eyebrow: accent label and meta line
    Row {
      visible: !fr.keysMode && !fr.topPhoto; opacity: fr.restOp
      x: FrameMetrics.eyebrowX; y: FrameMetrics.eyebrowY
      spacing: fr.listMode ? 12 : 10
      PText { text: fr.eyebrow; color: fr.toneNow; px: FrameMetrics.eyebrowPx; font.weight: Font.DemiBold; font.letterSpacing: FrameMetrics.eyebrowLs }
      PText { text: fr.eyebrowMeta; color: Th.dim; px: FrameMetrics.eyebrowPx; font.letterSpacing: FrameMetrics.eyebrowLs }
    }

    // numeral and unit: Odo at 188 Medium for numbers; a word is fitted to the column on the same baseline
    Item {
      id: numItem
      visible: !fr.listMode && !fr.keysMode; opacity: fr.restOp
      x: FrameMetrics.numX; y: FrameMetrics.numY; width: FrameMetrics.colW; height: FrameMetrics.numH
      readonly property bool isNum: fr.numValue >= 0 && fr.numText === ""
      readonly property bool isWord: fr.numText !== ""
      readonly property real numW: isNum ? odo.width : (isWord ? word.implicitWidth : 0)
      readonly property real baseY: FrameMetrics.numOdoY + FrameMetrics.numPx * FrameMetrics.numBase
      TextMetrics { id: wordM; font.family: Th.sans; font.pixelSize: FrameMetrics.numPx; font.weight: Font.Medium; font.letterSpacing: -0.05 * FrameMetrics.numPx; text: fr.numText }
      TextMetrics { id: unitM; font.family: Th.sans; font.pixelSize: FrameMetrics.unitPx; font.weight: Font.DemiBold; font.letterSpacing: FrameMetrics.unitLs; text: fr.unit }
      readonly property real wordPx: Math.max(48, Math.min(FrameMetrics.numPx, FrameMetrics.numPx * (570 - (fr.unit !== "" ? unitM.advanceWidth + FrameMetrics.unitGap : 0)) / Math.max(1, wordM.advanceWidth)))
      Glow { z: -1; x: -60; y: -30; width: Math.max(numItem.numW, 460) + 160; height: 250; color: fr.glowColor; strength: Th.light ? 0.16 : 0.3 }
      Odo { id: odo; visible: numItem.isNum; px: FrameMetrics.numPx; value: Math.max(0, fr.numValue); color: fr.numColor; y: FrameMetrics.numOdoY }
      PText {
        id: word
        visible: numItem.isWord
        text: fr.numText; px: numItem.wordPx; color: fr.numColor
        font.letterSpacing: -0.05 * numItem.wordPx
        elide: Text.ElideNone
        height: Math.round(numItem.wordPx * 1.1); verticalAlignment: Text.AlignVCenter
        y: FrameMetrics.numOdoY + FrameMetrics.numBase * (FrameMetrics.numPx - numItem.wordPx)
      }
      PText {
        visible: fr.unit !== "" && (numItem.isNum || numItem.isWord)
        x: numItem.numW + FrameMetrics.unitGap; y: FrameMetrics.unitY
        text: fr.unit; color: fr.toneNow; px: FrameMetrics.unitPx; font.weight: Font.DemiBold; font.letterSpacing: FrameMetrics.unitLs
      }
      // beside the numeral, above the unit (Yeti: verdict and advice)
      Item { id: extra; x: numItem.numW + FrameMetrics.unitGap; width: FrameMetrics.colW - 10 - x; height: 110 }
    }

    // body slot: the one part that scrolls
    Flickable {
      id: bodyFlick
      visible: !fr.keysMode; opacity: fr.restOp
      y: fr.bodyY
      x: fr.topPhoto ? (fr.width - bodyW) / 2 - FrameMetrics.colX : 0
      readonly property real bodyW: fr.topPhoto ? 1060 : FrameMetrics.colW
      width: bodyW; height: FrameMetrics.bodyBottom - y
      clip: true
      contentWidth: width
      contentHeight: Math.max(height, fr.bodyHeight >= 0 ? fr.bodyHeight : fr.measured)
      boundsBehavior: Flickable.StopAtBounds
      // moves and shows its bar only when the content really is taller than the viewport
      interactive: contentHeight > height + 1
      Item { id: bodyItem; width: bodyFlick.bodyW; height: bodyFlick.contentHeight }
    }
    // outside the column, so it never covers right-aligned values; only when the content overflows
    ScrollBar {
      id: bodyScroll
      readonly property bool overflow: !fr.keysMode && bodyFlick.contentHeight > bodyFlick.height + 1
      policy: ScrollBar.AsNeeded
      orientation: Qt.Vertical
      visible: overflow
      active: overflow
      interactive: overflow
      x: FrameMetrics.colW + 8; y: bodyFlick.y; width: 6; height: bodyFlick.height
      size: bodyFlick.visibleArea.heightRatio
      position: bodyFlick.visibleArea.yPosition
      onPositionChanged: if (pressed) bodyFlick.contentY = position * bodyFlick.contentHeight
      contentItem: Rectangle { implicitWidth: 3; radius: 1.5; color: Th.fa(0.25) }
      background: null
    }
  }
  // bottom of the visible body children, used as the scroll height
  property real measured: 0
  function measure() {
    let m = 0
    for (const c of bodyItem.children) if (c.visible && c.width > 0) m = Math.max(m, c.y + c.height)
    measured = m
  }
  Connections { target: bodyItem; function onChildrenRectChanged() { fr.measure() } }
  // Body and hero follow the real bottom of their children through bindings (visible, y, height): a line that
  // appears, hides or grows moves the body at once. childrenRect alone does not fire when only `visible` flips
  // (the status lands after the first paint), which left the body on top of the hero title.
  Repeater {
    model: bodyItem.children
    delegate: Item {
      required property var modelData
      readonly property real bodyEnd: modelData.visible && modelData.width > 0 ? modelData.y + modelData.height : 0
      onBodyEndChanged: fr.measure()
      Component.onCompleted: fr.measure()
    }
  }
  Repeater {
    model: extra.children
    delegate: Item {
      required property var modelData
      readonly property real heroEnd: modelData.visible && modelData.height > 0 ? modelData.y + modelData.height : 0
      onHeroEndChanged: fr.measureHero()
      Component.onCompleted: fr.measureHero()
    }
  }
  onTabChanged: { bodyFlick.contentY = 0; Qt.callLater(measure) }
  onListModeChanged: { bodyFlick.contentY = 0; Qt.callLater(measure) }
  Component.onCompleted: { Qt.callLater(measure); Qt.callLater(measureHero); publishFx() }

  // helper not answering: say why, offer a retry. One cover for the whole body (down to its bottom edge, so no row stays bright under it).
  // Before the first good read the same cover shows the reading state instead.
  Rectangle {
    // the controls column only; when the photo fills the page (Keys tab, top photo) the cover spans the page evenly, never half the photo
    readonly property bool full: fr.keysMode || fr.topPhoto
    x: full ? 0 : FrameMetrics.colX
    visible: fr.error !== "" || fr.loading
    y: 90; width: full ? fr.width : FrameMetrics.colW; height: FrameMetrics.bodyBottom - 90; radius: 14; color: Qt.alpha(Th.bg1, 0.94)
    Column {
      x: parent.full ? (parent.width - 560) / 2 : 0; y: 200; spacing: 12
      Row { spacing: 8
        visible: fr.error !== ""
        Icon { name: "warn"; size: 18; color: Th.warn; anchors.verticalCenter: parent.verticalCenter }
        PText { text: Th.t("Cannot read the device"); px: 15; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
      PText { visible: fr.error !== ""; width: 560; text: fr.error; color: Th.mu; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone }
      Btn { visible: fr.error !== ""; icon: "undo"; text: Th.t("Retry"); onClicked: fr.retry() }
      Row { spacing: 10
        visible: fr.error === "" && fr.loading
        Item {
          width: 22; height: 22; anchors.verticalCenter: parent.verticalCenter
          RotationAnimation on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: parent.visible && Style.duration(100) > 0 }
          Rectangle { anchors.fill: parent; radius: 11; color: "transparent"; border.width: 3; border.color: Th.fa(0.15) }
          Rectangle { width: 11; height: 3; radius: 1.5; x: 11; y: 0; color: Th.c }
          Rectangle { width: 3; height: 11; radius: 1.5; x: 19; y: 3; color: Th.c }
        }
        PText { text: Th.t("Reading the device…"); color: Th.mu; px: 14; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
    }
  }


  // footer hints
  Row {
    anchors.right: parent.right; anchors.rightMargin: FrameMetrics.hintsRight; y: FrameMetrics.hintsY
    spacing: FrameMetrics.hintsSpacing
    Repeater {
      model: fr.hints
      Row { required property var modelData; spacing: 6
        Key { text: modelData.k; anchors.verticalCenter: parent.verticalCenter }
        PText { text: Th.t(modelData.t); color: Th.dim; px: FrameMetrics.hintsPx; font.weight: Font.Normal; anchors.verticalCenter: parent.verticalCenter } }
    }
  }

  // dither: breaks gradient banding
  Image { anchors.fill: parent; source: Th.asset("dither.png"); fillMode: Image.Tile; opacity: 0.4; smooth: false }
}
