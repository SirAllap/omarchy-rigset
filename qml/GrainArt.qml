import QtQuick
import qs.Commons

// PRO X grain + line art (white on alpha, 440x852 frame of hero.png) coloured by `mode` and drawn into the item it fills.
// A Canvas composite colours it without a shader, so it also draws on the software renderer used by the offscreen tests.
//   "color"    each dot/line takes the photo colour under it (hero-grain-color.png)
//   "gradient" smooth ramp tone -> second hue -> third hue across the device
//   "tint"     the single tone, the default
// Painted in logical units (width x height): Qt backs the Canvas with width*dpr x height*dpr pixels itself, so the art fills exactly the item at any DPR.
Item {
  id: g
  property color tone: Th.pc
  property string mode: "tint"
  property bool on: true   // false: load nothing (a device that has no grain art)
  readonly property url art: g.on ? Th.localArt("") : ""
  readonly property bool ready: grainImg.status === Image.Ready
  readonly property real dpr: Math.max(1, Screen.devicePixelRatio)
  // decoded straight to the on-screen device-pixel size, in 16 px steps so a width animation does not reload it every frame
  readonly property size px: Qt.size(Math.max(16, Math.ceil(g.width * g.dpr / 16) * 16), Math.max(16, Math.ceil(g.height * g.dpr / 16) * 16))
  Image { id: grainImg; visible: false; /* devicephoto-ok: canvas source */ asynchronous: false; source: g.on ? Th.asset("art/prox-art.png") : ""; sourceSize: g.px; smooth: true; mipmap: true }
  Image { id: grainCol; visible: false; asynchronous: false; source: g.art != "" ? g.art + "hero-grain-color.png" : ""; sourceSize: g.px; smooth: true; mipmap: true }
  Canvas {
    id: cv
    anchors.fill: parent
    renderTarget: Canvas.Image
    smooth: true
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    // an Image item is only drawable by the canvas a moment after it reports Ready: paint again once it has settled
    Timer { id: settle; interval: 80; onTriggered: cv.requestPaint() }
    Connections { target: grainImg; function onStatusChanged() { settle.restart() } }
    Connections { target: grainCol; function onStatusChanged() { settle.restart() } }
    Connections { target: g; function onToneChanged() { cv.requestPaint() } function onModeChanged() { cv.requestPaint() } }
    onPaint: {
      // whole logical pixels only: destination-in only touches the drawn rect, so a fractional edge (height is 561.46 at hero width 290, or a fractional DPR) kept the solid tone as a hairline under or beside the mouse
      var c = getContext("2d"), tone = g.tone, width = Math.floor(cv.width), height = Math.floor(cv.height)
      c.clearRect(0, 0, cv.width + 2, cv.height + 2)
      if (grainImg.status !== Image.Ready) return
      c.globalCompositeOperation = "source-over"
      if (g.mode === "color" && grainCol.status === Image.Ready) c.drawImage(grainCol, 0, 0, width, height)
      else if (g.mode === "gradient") {
        var gr = c.createLinearGradient(width * 0.15, 0, width * 0.85, height)
        gr.addColorStop(0, Qt.hsla(tone.hslHue, Math.max(0.55, tone.hslSaturation), Math.max(0.55, tone.hslLightness), 1))
        gr.addColorStop(0.5, Qt.hsla((tone.hslHue + 0.17) % 1, Math.max(0.55, tone.hslSaturation), Math.max(0.55, tone.hslLightness), 1))
        gr.addColorStop(1, Qt.hsla((tone.hslHue + 0.34) % 1, Math.max(0.55, tone.hslSaturation), Math.max(0.55, tone.hslLightness), 1))
        c.fillStyle = gr
        c.fillRect(0, 0, width, height)
      } else { c.fillStyle = tone; c.fillRect(0, 0, width, height) }
      c.globalCompositeOperation = "destination-in"
      c.drawImage(grainImg, 0, 0, width, height)
      // the last 2 logical px are art-free in hero-grain.png: wipe them so the half-covered device pixel of a fractional DPR (1.25, 1.5...) never keeps a solid column / row
      c.clearRect(width - 2, 0, 6, cv.height + 4)
      c.clearRect(0, height - 2, cv.width + 4, 6)
    }
  }
}
