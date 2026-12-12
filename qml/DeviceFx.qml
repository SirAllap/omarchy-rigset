pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import qs.Commons
import "../js/modetone.js" as MT

// Animated backdrop of a non-PRO-X device, one look per real state. One component for the
// page background (DeviceFrame) and the tiles (BentoTile / BentoBig, params from AllHome.info().dfx).
//   kind   "ratchet" | "free"             MX Master 3 SmartShift: slow ticking rings / fast flowing streaks
//          "breathe"                      MX Keys Mini backlight: lit keys + glow, breathes (auto: slower, wider)
//          a Keychron effect name         "Off" "Solid" "Breathing" "Wave" "Spiral" "Cycle" ... (any of the 23)
//          "level"                        Yeti: waveform + ripple that follow `level`, a calm pulse while level < 0
//          "audio" (also "anc*")          Bluetooth headphones (every one, by kind): soft spectrum bars and sound waves leave the ear cups,
//                                         driven by the real output level of the headphone sink (FxState.sinkLevel); calm and low while nothing plays
//          "pixels"                       OLED monitor: a fine dot grid that is truly off (black); a slow soft glow drifts over it and lights single
//                                         dots, which fade back to black. One Canvas, ~20 fps; intensity follows `level` (the brightness)
//   level  0..1 (breathe: backlight level, Q3: brightness, level: input level; -1 = unknown)
//   speed  0..1,  hue / sat 0..255 (Q3 colour; hue -1 = use `tone`),  auto (backlight auto)
// Cheap: plain items, one 30 fps timer that runs only while visible, motion on and not paused;
// a static kind (Off, Solid, backlight 0) draws once and runs nothing.
Item {
  id: fx
  property string kind: ""
  property color tone: Th.c
  property real level: -1
  property real speed: 0.5
  property real hue: -1
  property real sat: 255
  property bool auto: false
  property real strength: 1
  property real cx: width / 2
  property real cy: height / 2
  property bool paused: false
  property bool flat: false       // microphone muted: no input, the waveform lies flat and nothing moves (resumes when false)
  // headphones: where the text sits (this item's coordinates). The spectrum bars never grow over it:
  // a bar that would reach the text is cut to the clear space, or, when the text is level with the cups, faded to a whisper
  property rect avoid: Qt.rect(0, 0, 0, 0)
  // headphones: the key of this device's sink (MT.sinkKey); the wave moves only while FxState says that sink is the
  // default one with a stream playing. Any other headphones: bars static and dimmed.
  property string sink: ""
  property bool keyGrid: true     // the dot grid of lit keys; off on tiles, where the photo covers its middle and the rest leaks around it
  clip: true

  readonly property bool motion: Style.duration(100) > 0
  readonly property string k: norm(kind)
  readonly property bool spin: /cycle|rainbow/i.test(kind)
  // keyboards: the photo covers the centre, so they also get a tile-wide sweep and an under-glow
  readonly property bool kb: k === "breathe" || k === "solid" || k === "breathing" || k === "cycle"
  readonly property real lvQ: level < 0 ? 0.55 : Math.max(0, Math.min(1, level))
  readonly property bool animated: motion && !paused && !flat && k !== "" && k !== "off"
  readonly property bool drawing: animated && visible && width > 0 && (Window.window ? Window.window.visible : true)
  readonly property bool audioLive: MT.audioOn(FxState.sinkActive, FxState.sinkName, sink)
  readonly property bool running: drawing && (k !== "audio" || audioLive)
  // a light card needs more ink than a dark card needs light: same visual weight in both themes
  readonly property real a: strength * (Th.light ? 1.7 : 1)
  readonly property real rad: Math.min(width, height) * 0.5
  readonly property real rate: 0.35 + 1.3 * Math.max(0, Math.min(1, speed))
  readonly property color base: hue >= 0 ? Qt.hsva((hue % 256) / 255, Math.max(0, Math.min(1, sat / 255)), Th.light ? 0.72 : 1, 1) : tone
  property real t: 0

  function norm(n) {
    const s = String(n || "").toLowerCase()
    if (s.indexOf("anc") === 0 || s === "audio") return "audio"
    if (s === "" || s === "off" || s === "pixels" || s === "solid" || s === "ratchet" || s === "free" || s === "breathe" || s === "level") return s
    if (s.indexOf("breath") >= 0) return "breathing"
    if (s.indexOf("rain") >= 0 && s.indexOf("rainbow") < 0) return "rain"
    if (/spiral|pinwheel|beacon|out-in/.test(s)) return "spiral"
    if (/cycle|rainbow/.test(s)) return "cycle"
    if (/reactive|splash|heatmap/.test(s)) return "ripple"
    return "wave"
  }
  function frac(i, s) { const v = Math.sin(i * 127.1 + s * 311.7) * 43758.5453; return v - Math.floor(v) }
  function hsv(off, v) { return Qt.hsva((fx.t * 0.05 + off) % 1, 0.62, Th.light ? 0.78 * v : v, 1) }
  // 0..1 in n steps: each step is a short ease, then a rest (the click of a ratchet)
  function tick(p, n) {
    const x = p * n
    const s = Math.floor(x)
    let f = Math.min(1, (x - s) * 3.5)
    f = f * f * (3 - 2 * f)
    return (s + f) / n
  }
  function edge(u) { return Math.max(0, Math.min(1, u * 6, (1 - u) * 6)) }

  property real lastMs: 0
  // headphones: ask FxState to read the sink level only while this backdrop is drawing
  readonly property bool wantsAudio: drawing && k === "audio"
  onWantsAudioChanged: FxState.audioUse(wantsAudio)
  Component.onDestruction: if (wantsAudio) FxState.audioUse(false)
  onRunningChanged: lastMs = Date.now()
  Timer {
    running: fx.running
    interval: fx.k === "pixels" ? 50 : 33; repeat: true
    onTriggered: { const n = Date.now(); fx.t += Math.min(0.2, (n - fx.lastMs) / 1000) * fx.rate; fx.lastMs = n }
  }
  onKChanged: fadeIn.restart()
  NumberAnimation { id: fadeIn; target: stage; property: "opacity"; from: 0; to: 1; duration: Style.duration(360); easing.type: Easing.OutCubic }

  Item {
    id: stage
    anchors.fill: parent

    // ---- ratchet: rings step outward, one click at a time; a ring of beads clicks round
    Repeater {
      model: fx.k === "ratchet" ? 3 : 0
      Rectangle {
        required property int index
        readonly property real p: fx.tick((fx.t * 0.3 + index / 3) % 1, 10)
        readonly property real r: fx.rad * (0.2 + 0.8 * p)
        x: fx.cx - r; y: fx.cy - r; width: 2 * r; height: 2 * r; radius: r
        color: "transparent"; border.width: 1
        border.color: Qt.alpha(fx.base, fx.a * 0.5 * Math.pow(1 - p, 1.3))
      }
    }
    Repeater {
      model: fx.k === "ratchet" ? 24 : 0
      Rectangle {
        required property int index
        readonly property real s: fx.t * 1.1
        readonly property real ang: (index * 15 + (Math.floor(s) + fx.tick(s - Math.floor(s), 1)) * 15) * Math.PI / 180
        x: fx.cx + fx.rad * 0.62 * Math.cos(ang) - 1.5; y: fx.cy + fx.rad * 0.62 * Math.sin(ang) - 1.5
        width: 3; height: 3; radius: 1.5
        color: fx.base; opacity: fx.a * (index % 6 === 0 ? 0.55 : 0.2)
      }
    }

    // ---- free-spin: streaks flow across, fast
    Repeater {
      model: fx.k === "free" ? 11 : 0
      Rectangle {
        required property int index
        readonly property real len: fx.rad * (0.7 + 0.9 * fx.frac(index, 5))
        readonly property real u: (fx.frac(index, 2) + fx.t * (0.12 + 0.2 * fx.frac(index, 3))) % 1
        x: u * (fx.width + len) - len; y: fx.height * (0.08 + 0.84 * fx.frac(index, 1))
        width: len; height: 1 + fx.frac(index, 6); radius: 1
        opacity: fx.a * (0.25 + 0.4 * fx.frac(index, 4)) * fx.edge(u)
        gradient: Gradient {
          orientation: Gradient.Horizontal
          GradientStop { position: 0; color: "transparent" }
          GradientStop { position: 0.8; color: fx.base }
          GradientStop { position: 1; color: "transparent" }
        }
      }
    }

    // ---- keyboards: a soft band of light sweeps slowly across the whole tile
    Rectangle {
      visible: fx.kb
      readonly property real p: (fx.t * 0.07) % 1
      width: fx.width * 0.3; height: fx.height * 1.8; y: -fx.height * 0.4; rotation: 18
      x: -width + p * (fx.width + width * 2)
      opacity: fx.a * 0.2 * Math.sin(3.1416 * p)
      gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: "transparent" }
        GradientStop { position: 0.5; color: fx.k === "cycle" ? fx.hsv(0, 1) : fx.base }
        GradientStop { position: 1; color: "transparent" }
      }
    }
    // ...and a wide light under the photo that breathes and drifts a little
    Glow {
      visible: fx.kb
      x: fx.cx - fx.rad * 2.2 + fx.rad * 0.25 * Math.sin(fx.t * 0.4); y: fx.cy + fx.rad * 0.2; width: fx.rad * 4.4; height: fx.rad * 1.2
      color: fx.k === "cycle" ? fx.hsv(0.5, 1) : fx.base
      strength: fx.a * (0.16 + 0.14 * (0.5 + 0.5 * Math.sin(fx.t * 0.9)))
    }

    // ---- backlight: a grid of keys lit by a slow swell, and a soft glow under them
    Glow {
      visible: fx.k === "breathe"
      x: fx.cx - fx.rad * 1.3; y: fx.cy - fx.rad * 0.9; width: fx.rad * 2.6; height: fx.rad * 1.8
      color: fx.base
      // never fully dark: even at level 0-1 the tile keeps a slow swell
      strength: fx.a * (0.12 + 0.3 * fx.lvQ) * (1 + 0.35 * Math.sin(fx.t * (fx.auto ? 0.8 : 1.3)))
    }
    Repeater {
      model: fx.k === "breathe" && fx.keyGrid ? 30 : 0
      Rectangle {
        required property int index
        readonly property int row: Math.floor(index / 10)
        readonly property int col: index % 10
        readonly property real sw: fx.auto ? 0.6 : 1.1
        x: fx.cx + (col - 4.5) * fx.rad * 0.2 - 4; y: fx.cy + (row - 1) * fx.rad * 0.2 - 4
        width: 8; height: 8; radius: 2.5
        color: fx.base
        opacity: fx.a * Math.max(0.35, fx.lvQ) * (0.1 + 0.4 * (0.5 + 0.5 * Math.sin(fx.t * sw - col * 0.42 - row * 0.9)))
      }
    }

    // ---- Keychron: Solid and Breathing are a glow; Cycle is a glow that walks the hues
    Glow {
      visible: fx.k === "solid" || fx.k === "breathing"
      // Solid drifts slowly side to side and swells a little, so the tile is never still
      x: fx.cx - fx.rad * 1.3 + (fx.k === "solid" ? fx.rad * 0.35 * Math.sin(fx.t * 0.35) : 0); y: fx.cy - fx.rad * 0.9; width: fx.rad * 2.6; height: fx.rad * 1.8
      color: fx.base
      strength: fx.k === "solid" ? fx.a * (0.12 + 0.3 * fx.lvQ) * (1 + 0.25 * Math.sin(fx.t * 0.6)) : fx.a * fx.lvQ * (0.04 + 0.4 * (0.5 + 0.5 * Math.sin(fx.t * 1.4)))
    }
    Repeater {
      model: fx.k === "cycle" ? 2 : 0
      Glow {
        required property int index
        x: fx.cx + fx.rad * 0.5 * Math.sin(fx.t * 0.45 + index * 3.1) - fx.rad * 1.0; y: fx.cy - fx.rad * 0.7 + fx.rad * 0.2 * Math.cos(fx.t * 0.3 + index)
        width: fx.rad * 2.0; height: fx.rad * 1.4
        color: fx.hsv(index * 0.33, 1)
        strength: fx.a * fx.lvQ * 0.3
      }
    }
    // Wave: soft columns of light travel across
    Repeater {
      model: fx.k === "wave" ? 20 : 0
      Rectangle {
        required property int index
        readonly property real ph: Math.sin(6.2832 * (index / 20 * 1.3 - fx.t * 0.22))
        x: index * fx.width / 20; y: fx.cy - fx.height * 0.3 + 9 * ph; width: fx.width / 20 + 0.5; height: fx.height * 0.6
        opacity: fx.a * fx.lvQ * 0.55 * Math.pow(0.5 + 0.5 * ph, 1.6)
        gradient: Gradient {
          GradientStop { position: 0; color: "transparent" }
          GradientStop { position: 0.5; color: fx.base }
          GradientStop { position: 1; color: "transparent" }
        }
      }
    }
    // Spiral: spokes turn round the centre; a name with cycle or rainbow also walks the hues
    Item {
      visible: fx.k === "spiral"
      x: fx.cx; y: fx.cy; rotation: fx.t * 34
      Repeater {
        model: fx.k === "spiral" ? 6 : 0
        Rectangle {
          required property int index
          width: fx.rad * (0.55 + 0.45 * fx.frac(index, 9)); height: 1.6; y: -0.8
          rotation: index * 60; transformOrigin: Item.Left
          opacity: fx.a * fx.lvQ * 0.6
          gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: fx.spin ? fx.hsv(index / 6, 1) : fx.base }
            GradientStop { position: 1; color: "transparent" }
          }
        }
      }
    }
    // Rain: drops fall (Raindrops, Pixel rain, Digital rain)
    Repeater {
      model: fx.k === "rain" ? 16 : 0
      Rectangle {
        required property int index
        readonly property real len: fx.rad * (0.3 + 0.5 * fx.frac(index, 5))
        readonly property real u: (fx.frac(index, 2) + fx.t * (0.1 + 0.16 * fx.frac(index, 3))) % 1
        x: fx.width * (0.05 + 0.9 * fx.frac(index, 1)); y: u * (fx.height + len) - len
        width: 1.5; height: len; radius: 1
        opacity: fx.a * fx.lvQ * (0.3 + 0.4 * fx.frac(index, 4)) * fx.edge(u)
        gradient: Gradient {
          GradientStop { position: 0; color: "transparent" }
          GradientStop { position: 0.9; color: fx.base }
          GradientStop { position: 1; color: "transparent" }
        }
      }
    }
    // Reactive, Splash: rings widen and fade
    Repeater {
      model: fx.k === "ripple" ? 3 : 0
      Rectangle {
        required property int index
        readonly property real p: (fx.t * 0.16 + index / 3) % 1
        readonly property real r: fx.rad * (0.1 + 0.9 * p)
        x: fx.cx - r; y: fx.cy - r; width: 2 * r; height: 2 * r; radius: r
        color: "transparent"; border.width: 1
        border.color: Qt.alpha(fx.base, fx.a * fx.lvQ * 0.6 * Math.pow(1 - p, 1.5))
      }
    }

    // ---- microphone: a waveform that follows the input level, and rings that leave it
    property real levelS: fx.level
    Behavior on levelS { enabled: fx.motion; NumberAnimation { duration: 110 } }
    readonly property real lvEff: fx.flat ? 0 : fx.level < 0 ? 0.14 + 0.06 * Math.sin(fx.t * 1.6) : Math.max(0, Math.min(1, levelS))
    Repeater {
      model: fx.k === "level" ? 28 : 0
      Rectangle {
        required property int index
        readonly property real env: Math.pow(Math.sin(Math.PI * (index + 0.5) / 28), 1.3)
        readonly property real amp: stage.lvEff * (0.55 + 0.45 * Math.sin(index * 0.8 + fx.t * 6 + Math.sin(index * 1.7 + fx.t * 2.5)))
        readonly property real bw: fx.width * 0.8 / 28
        height: 3 + amp * env * fx.height * 0.7; width: Math.max(2, bw * 0.45); radius: width / 2
        x: fx.cx - fx.width * 0.4 + index * bw + (bw - width) / 2; y: fx.cy - height / 2
        color: fx.base; opacity: fx.a * (0.2 + 0.55 * amp * env)
      }
    }
    Repeater {
      model: fx.k === "level" && !fx.flat ? 2 : 0
      Rectangle {
        required property int index
        readonly property real p: (fx.t * 0.28 + index * 0.5) % 1
        readonly property real r: fx.rad * (0.2 + 0.8 * p)
        x: fx.cx - r; y: fx.cy - r; width: 2 * r; height: 2 * r; radius: r
        color: "transparent"; border.width: 1
        border.color: Qt.alpha(fx.base, fx.a * 0.5 * Math.min(1, 0.3 + stage.lvEff * 1.6) * Math.pow(1 - p, 1.4))
      }
    }

    // ---- OLED monitor: pixels that make their own light. The grid is off (true black, drawn once); two soft glows drift slowly
    // and light single dots, each dot with its own slow phase so it swells and goes back to black. Only lit dots are
    // drawn, in 6 alpha steps (one path each). Repaints on every tick of fx.t (20 fps); reduced motion: one still frame.
    Canvas {
      id: off
      anchors.fill: parent
      visible: fx.k === "pixels"
      renderTarget: Canvas.Image
      readonly property real pitch: width > 500 ? 10 : 8
      onPitchChanged: requestPaint()
      onWidthChanged: requestPaint()
      onHeightChanged: requestPaint()
      onPaint: {
        const c = getContext("2d"); c.reset()
        if (fx.k !== "pixels" || width <= 0) return
        c.fillStyle = Th.light ? "rgba(0,0,0,0.10)" : "rgba(0,0,0,0.55)"
        c.beginPath()
        for (let y = pitch / 2; y < height; y += pitch) for (let x = pitch / 2; x < width; x += pitch) c.rect(x - 0.75, y - 0.75, 1.5, 1.5)
        c.fill()
      }
    }
    Canvas {
      id: lit
      anchors.fill: parent
      visible: fx.k === "pixels"
      renderTarget: Canvas.Image
      readonly property real lv: fx.level < 0 ? 0.55 : Math.max(0, Math.min(1, fx.level))
      readonly property real tt: fx.t
      onTtChanged: if (visible) requestPaint()
      onLvChanged: requestPaint()
      onVisibleChanged: if (visible) requestPaint()
      onWidthChanged: requestPaint()
      onHeightChanged: requestPaint()
      Connections { target: fx; function onBaseChanged() { lit.requestPaint() } function onAChanged() { lit.requestPaint() } }
      onPaint: {
        const c = getContext("2d"); c.reset()
        if (fx.k !== "pixels" || width <= 0) return
        const p = off.pitch, t = fx.motion ? fx.t : 2.3, W = width, H = height
        const amp = (0.12 + 0.88 * lv) * Math.min(1, fx.a)          // 70 % lights visibly more dots, and brighter, than 20 %
        const R = Math.min(W, H) * 0.55, R2 = R * R
        // two glows drifting on slow, unrelated paths
        const gx = [W * (0.5 + 0.38 * Math.sin(t * 0.11)), W * (0.5 + 0.34 * Math.sin(t * 0.07 + 2.1))]
        const gy = [H * (0.5 + 0.30 * Math.sin(t * 0.09 + 1.0)), H * (0.5 + 0.30 * Math.cos(t * 0.06))]
        const bk = [[], [], [], [], [], []]
        let i = 0
        for (let y = p / 2; y < H; y += p) for (let x = p / 2; x < W; x += p, i++) {
          let g = 0
          for (let k = 0; k < 2; k++) { const dx = x - gx[k], dy = y - gy[k]; g += Math.exp(-(dx * dx + dy * dy) / R2 * 2.2) }
          if (g < 0.04) continue
          const ph = fx.frac(i, 3.7)
          const sw = Math.sin(t * (0.5 + 0.5 * fx.frac(i, 8.1)) + ph * 6.2832)
          const v = Math.min(1, g) * Math.pow(Math.max(0, 0.5 + 0.5 * sw), 2.2) * amp
          if (v < 0.03) continue
          bk[Math.min(5, Math.floor(v * 6.5))].push(x, y)
        }
        const b = fx.base, r = Math.round(b.r * 255), gg = Math.round(b.g * 255), bl = Math.round(b.b * 255)
        for (let q = 0; q < 6; q++) {
          const a = bk[q]; if (a.length === 0) continue
          c.fillStyle = "rgba(" + r + "," + gg + "," + bl + "," + (0.12 + 0.88 * (q + 0.5) / 6).toFixed(2) + ")"
          c.beginPath()
          for (let j = 0; j < a.length; j += 2) c.rect(a[j] - 0.9, a[j + 1] - 0.9, 1.8, 1.8)
          c.fill()
        }
      }
    }

    // ---- headphones: music that plays. A mirrored row of soft spectrum bars rises from the ear cups' axis
    // (bass at the centre, treble outwards; heights follow the real bands of the sink), and two sound waves
    // per cup flow outwards, fading. While nothing plays (level 0 or no sink) it keeps a calm low swell.
    readonly property real hpRaw: FxState.sinkLevel
    property real hpS: hpRaw
    Behavior on hpS { enabled: fx.motion; NumberAnimation { duration: 140 } }
    readonly property bool hpPlays: fx.audioLive && hpRaw > 0.02
    readonly property real hpLv: fx.k !== "audio" ? 0 : Math.max(0, Math.min(1, hpS))
    Repeater {
      model: fx.k === "audio" ? 24 : 0
      Rectangle {
        required property int index
        readonly property int band: Math.min(7, Math.floor((index % 12) * 8 / 12))
        readonly property real side: index < 12 ? -1 : 1
        readonly property real pos: (index % 12 + 0.5) / 12            // 0 centre .. 1 outer edge
        readonly property real bv: FxState.sinkBands[band] || 0
        readonly property real idle: 0.18 + 0.12 * Math.sin(fx.t * 1.3 - pos * 5 + (side < 0 ? 0 : 1.7))
        readonly property real amp: stage.hpPlays ? Math.min(1, stage.hpLv * (0.25 + 0.95 * bv) * (0.85 + 0.15 * Math.sin(fx.t * 7 + index))) : idle * 0.5
        readonly property real bw: fx.width * 0.42 / 12
        readonly property real want: 3 + amp * fx.height * 0.62 * (1 - 0.35 * pos)
        readonly property bool hasAvoid: fx.avoid.width > 0 && fx.avoid.height > 0
        // the bar's column meets the text column
        readonly property bool under: hasAvoid && x + width > fx.avoid.x - 4 && x < fx.avoid.x + fx.avoid.width + 4
        // clear space from the axis to the text: above or below it; none when the text is level with the axis
        readonly property real clear: fx.cy < fx.avoid.y ? (fx.avoid.y - 4 - fx.cy) * 2 : (fx.cy > fx.avoid.y + fx.avoid.height ? (fx.cy - fx.avoid.y - fx.avoid.height - 4) * 2 : -1)
        width: Math.max(2, bw * 0.5); height: under && clear >= 0 ? Math.max(3, Math.min(want, clear)) : want; radius: width / 2
        x: fx.cx + side * (fx.rad * 0.55 + pos * fx.width * 0.4) - width / 2; y: fx.cy - height / 2
        color: fx.base
        opacity: (fx.audioLive ? 1 : 0.4) * fx.a * (0.16 + 0.5 * amp) * (1 - 0.55 * pos) * (under && clear < 0 && y < fx.avoid.y + fx.avoid.height && y + height > fx.avoid.y ? 0.1 : 1)
      }
    }
    Repeater {
      model: fx.k === "audio" && fx.audioLive ? 4 : 0
      Rectangle {
        required property int index
        readonly property real side: index < 2 ? -1 : 1
        readonly property real p: (fx.t * (stage.hpPlays ? 0.22 : 0.1) + (index % 2) * 0.5) % 1
        readonly property real r: fx.rad * (0.2 + 0.85 * p)
        // a ring cut to the outer half: only the part facing away from the cup is shown
        x: fx.cx + side * fx.rad * 0.5 - r; y: fx.cy - r; width: 2 * r; height: 2 * r; radius: r
        color: "transparent"; border.width: 1
        border.color: Qt.alpha(fx.base, fx.a * (stage.hpPlays ? 0.18 + 0.4 * stage.hpLv : 0.1) * Math.pow(1 - p, 1.5))
      }
    }
  }
}
