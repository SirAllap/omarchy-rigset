import QtQuick
import qs.Commons

// The 5-band equaliser box of System audio and the Audio-Technica page: response curve, one draggable handle per band,
// frequency and gain labels, on/off switch. It holds no state: the page owns the gains and answers the signals.
Rectangle {
  id: eb
  property color tone: Th.c
  property var bands: []        // [{ f, q, t }] t: "ls" | "pk" | "hs"
  property var gains: [0, 0, 0, 0, 0]
  property bool eqOn: true
  property bool header: true    // false: the page draws its own title and switch above the box
  property var resp: function(f) { return 0 }   // dB of what is heard at f (the page adds what it wants, e.g. the bass shelf)
  property string sig: ""       // changes whenever resp would answer differently
  property string applyState: ""   // from an ApplyState: the box shows applying / saved / failed (ring, no badge)
  property string applyMsg: ""
  property string toggleState: ""   // the header switch's own mark
  signal retry()
  signal bandEdited(int i, real v)
  signal toggled()
  signal released()
  property int curveH: 52       // height of the curve; the box is this + 80
  width: 600; height: curveH + 80; radius: 14
  color: "transparent"; border.width: 1; border.color: Th.fa(0.1)
  PText { visible: eb.header; x: 20; y: 11; text: Th.t("EQUALISER"); color: Th.dim; mono: true; px: 12; font.letterSpacing: 2.6; font.weight: Font.Normal }
  Tog { accName: Th.t("EQUALISER"); visible: eb.header; anchors.right: parent.right; anchors.rightMargin: 18; y: 8; on: eb.eqOn; tone: eb.tone; applyState: eb.toggleState; onRetry: eb.retry(); onToggled: eb.toggled() }
  ApplyMark { tone: eb.tone; state: eb.applyState; message: eb.applyMsg; radius: eb.radius; badge: false; onRetry: eb.retry() }
  Canvas {
    id: eqc
    x: 20; y: eb.header ? 32 : 20; width: eb.width - 40; height: eb.height - 80
    onHeightChanged: requestPaint()
    renderTarget: Canvas.Image
    readonly property var bands: eb.bands
    readonly property real range: 15
    readonly property string csig: eb.sig + "|" + eb.tone + "|" + Th.fg
    onCsigChanged: requestPaint()
    function fx(f) { return width * Math.log(f / 20) / Math.log(1000) }
    function gy(g) { return height / 2 - g / range * height / 2 }
    // a shelf reaches its gain away from its corner: its handle sits on the plateau, where the line has that gain
    function hf(i) { const b = bands[i]; return b.t === "ls" ? b.f / 2.6 : (b.t === "hs" ? Math.min(19000, b.f * 1.9) : b.f) }
    onPaint: {
      const c = getContext("2d")
      c.clearRect(0, 0, width, height)
      const ln = "" + Th.fa(0.1), strong = "" + Th.fa(0.22)
      c.lineWidth = 1
      c.strokeStyle = ln
      for (const g of [-12, -6, 6, 12]) { c.beginPath(); c.moveTo(0, gy(g)); c.lineTo(width, gy(g)); c.stroke() }
      for (const f of [100, 1000, 10000]) { c.beginPath(); c.moveTo(fx(f), 0); c.lineTo(fx(f), height); c.stroke() }
      c.strokeStyle = strong
      c.beginPath(); c.moveTo(0, gy(0)); c.lineTo(width, gy(0)); c.stroke()
      c.beginPath()
      for (let x = 0; x <= width; x += 2) {
        const f = 20 * Math.pow(1000, x / width)
        const y = Math.max(0, Math.min(height, gy(eb.resp(f))))
        if (x === 0) c.moveTo(x, y); else c.lineTo(x, y)
      }
      c.lineWidth = 2; c.strokeStyle = "" + eb.tone; c.stroke()
    }
    Component.onCompleted: requestPaint()
  }
  Repeater {
    model: 5
    Item {
      id: strip
      required property int index
      x: eqc.x + eqc.fx(eqc.hf(index)) - 22; y: eqc.y; width: 44; height: eqc.height
      opacity: eb.eqOn ? 1 : 0.4
      // on the EQ line at the handle's frequency (eqc.csig makes it follow every change)
      readonly property real ly: eqc.csig, eqc.gy(Math.max(-eqc.range, Math.min(eqc.range, eb.resp(eqc.hf(index)))))
      Rectangle { x: 15; y: strip.ly - 7; width: 14; height: 14; radius: 7; color: "#ffffff"; border.width: Th.knobBw; border.color: Th.knobEdge
        Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: "transparent"; border.width: 1; border.color: Qt.alpha(eb.tone, 0.45) } }
      Hit { name: Th.t("EQ band %1").arg(strip.index + 1); description: String(eb.gains[strip.index]); role: Accessible.Slider
onStepped: function(d) { eb.bandEdited(strip.index, Math.max(-12, Math.min(12, Number(eb.gains[strip.index]) + d * 0.5))); eb.released() }

        anchors.fill: parent; cursorShape: Qt.SizeVerCursor
        function at(my) { return Math.max(-12, Math.min(12, Math.round((eqc.range * (1 - 2 * my / height)) * 2) / 2)) }
        onPressed: function(m) { eb.bandEdited(strip.index, at(m.y)) }
        onPositionChanged: function(m) { if (pressed) eb.bandEdited(strip.index, at(m.y)) }
        onReleased: eb.released()
      }
    }
  }
  // frequency on one line, gain under it on its own: no two labels touch and the edges stay inside the box
  Repeater {
    model: 5
    Item {
      required property int index
      readonly property real g: Number(eb.gains[index])
      width: 64; height: 34
      x: Math.max(8, Math.min(eb.width - 8 - width, eqc.x + eqc.fx(eqc.hf(index)) - width / 2)); y: eqc.y + eqc.height + 6
      PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; y: 0; text: eqc.bands[index].f >= 1000 ? (eqc.bands[index].f / 1000) + " kHz" : eqc.bands[index].f + " Hz"; color: Th.dim; mono: true; px: 11; font.weight: Font.Normal }
      PText { width: parent.width; horizontalAlignment: Text.AlignHCenter; y: 16; text: (g > 0 ? "+" : "") + g.toFixed(1) + " dB"; color: g === 0 ? Th.dim : Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
    }
  }
}
