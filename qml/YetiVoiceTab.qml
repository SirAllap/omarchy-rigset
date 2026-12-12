pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: ytab
  required property var pg
  visible: ytab.pg.tab === 2; width: 600; height: 90 + ytab.vy + 112 + 14 + 7 * 40
  // with the lsp-plugins warning on (two lines) everything below moves down 30 px; it still fits the 590 px slot
  readonly property real vy: ytab.pg.lv2Missing ? 30 : 0
  PText { visible: !ytab.pg.vs; y: 4; text: Th.t("Reading the voice chain…"); color: Th.dim; px: 12; font.weight: Font.Normal }
  Seg { accName: Th.t("Voice profile");
    id: presetSeg
    visible: !!ytab.pg.vs
    y: 0; tone: ytab.pg.tone
    model: (ytab.pg.vs ? ytab.pg.vs.presets : []).map(n => Th.t(n))
    index: ytab.pg.vs ? ytab.pg.vs.presets.indexOf(ytab.pg.presetWant !== "" ? ytab.pg.presetWant : ytab.pg.vs.preset) : 0
    applyState: ytab.pg.applier.state("profile") || ytab.pg.applier.state("preset")
    applyMsg: ytab.pg.applier.msg("profile") || ytab.pg.applier.msg("preset")
    onRetry: { if (ytab.pg.applier.state("profile") === "failed") ytab.pg.applier.retry("profile"); else ytab.pg.applier.retry("preset") }
    onPicked: function(i) { ytab.pg.voicePreset(ytab.pg.vs.presets[i]) }
  }
  // settings that match no preset: shown as a state, not as a segment
  Chip { visible: ytab.pg.presetWant !== ""; x: presetSeg.width + 8; y: 4; h: 26; text: Th.t("Applying…"); tone: ytab.pg.tone; tinted: true
    SequentialAnimation on opacity { running: ytab.pg.presetWant !== "" && parent.visible; loops: Animation.Infinite; NumberAnimation { to: 0.45; duration: 450 } NumberAnimation { to: 1; duration: 450 } } }
  Chip { visible: ytab.pg.presetWant === "" && !!ytab.pg.vs && ytab.pg.vs.presets.indexOf(ytab.pg.vs.preset) < 0; x: presetSeg.width + 8; y: 4; h: 26; text: Th.t("Custom"); tone: ytab.pg.tone; tinted: true }
  Item {
    visible: !!ytab.pg.vs; y: 42; width: 600; height: 34
    Tog { accName: Th.t("Voice chain"); x: 0; y: 6; on: ytab.pg.voiceOn; tone: ytab.pg.tone; applyState: ytab.pg.applier.state("voice"); applyMsg: ytab.pg.applier.msg("voice"); onRetry: ytab.pg.applier.retry("voice"); onToggled: ytab.pg.voiceToggle() }
    PText { x: 50; y: 8; text: ytab.pg.voiceOn ? Th.t("Rigset Voice is running") : Th.t("Rigset Voice is stopped"); color: ytab.pg.voiceOn ? Th.fg : Th.mu; px: 13; font.weight: Font.Normal }
    Btn {
      anchors.right: parent.right; y: 2; h: 30; icon: "mic"; enabledState: ytab.pg.voiceOn && !ytab.pg.voiceDefault
      text: ytab.pg.voiceDefault ? Th.t("Already the default input") : Th.t("Use as default input")
      primary: ytab.pg.voiceDefault
      applyState: ytab.pg.applier.state("vdefault"); applyMsg: ytab.pg.applier.msg("vdefault"); onRetry: ytab.pg.applier.retry("vdefault")
      onClicked: ytab.pg.voiceUseDefault()
    }
  }
  PText {
    visible: !!ytab.pg.vs && ytab.pg.lv2Missing; y: 80; width: 600; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2
    text: Th.t("Optional: de-esser, compressor and make-up need one package, lsp-plugins-lv2. The rest works now.")
    color: Th.warn; px: 12; font.weight: Font.Normal
  }
  // equaliser: curve of high-pass + 5 bands; drag a band up or down
  Rectangle {
    visible: !!ytab.pg.vs
    id: eqBox
    y: 90 + ytab.vy; width: 600; height: 112; radius: 14
    color: "transparent"; border.width: 1; border.color: Th.fa(0.1)
    ApplyMark { readonly property var ks: ["eq0", "eq1", "eq2", "eq3", "eq4"]; state: ytab.pg.vGroup(ks); message: Th.t("Not saved"); radius: 14; badge: false; onRetry: ytab.pg.vRetry(ks) }
    PText { x: 20; y: 11; text: Th.t("EQUALISER"); color: Th.dim; mono: true; px: 12; font.letterSpacing: 2.6; font.weight: Font.Normal }
    Tog { accName: Th.t("EQUALISER"); anchors.right: parent.right; anchors.rightMargin: 18; y: 8; on: !!ytab.pg.vv("eq_on"); tone: ytab.pg.tone; applyState: ytab.pg.applier.state("v:eq_on"); applyMsg: ytab.pg.applier.msg("v:eq_on"); onRetry: ytab.pg.applier.retry("v:eq_on"); onToggled: ytab.pg.vset("eq_on", !ytab.pg.vv("eq_on"), true) }
    Canvas {
      id: eqc
      x: 20; y: 32; width: 560; height: 52
      renderTarget: Canvas.Image
      readonly property var bands: [{ f: 100, q: 0.7, t: "ls" }, { f: 300, q: 0.9, t: "pk" }, { f: 1000, q: 1, t: "pk" }, { f: 3500, q: 1, t: "pk" }, { f: 9000, q: 0.7, t: "hs" }]
      readonly property real range: 15
      readonly property string sig: [ytab.pg.vv("hpf_on"), ytab.pg.vv("hpf_freq"), ytab.pg.vv("eq_on"), ytab.pg.vv("eq0"), ytab.pg.vv("eq1"), ytab.pg.vv("eq2"), ytab.pg.vv("eq3"), ytab.pg.vv("eq4"), ytab.pg.tone, Th.fg].join("|")
      onSigChanged: requestPaint()
      function fx(f) { return width * Math.log(f / 20) / Math.log(1000) }
      function gy(g) { return height / 2 - g / range * height / 2 }
      function mag(t, f0, q, gdb, f) {
        const w0 = 2 * Math.PI * f0 / 48000, A = Math.pow(10, gdb / 40), cw = Math.cos(w0), sw = Math.sin(w0), al = sw / (2 * q)
        let b0, b1, b2, a0, a1, a2
        if (t === "pk") { b0 = 1 + al * A; b1 = -2 * cw; b2 = 1 - al * A; a0 = 1 + al / A; a1 = -2 * cw; a2 = 1 - al / A }
        else if (t === "hp") { b0 = (1 + cw) / 2; b1 = -(1 + cw); b2 = (1 + cw) / 2; a0 = 1 + al; a1 = -2 * cw; a2 = 1 - al }
        else {
          const s = 2 * Math.sqrt(A) * al
          if (t === "ls") { b0 = A * ((A + 1) - (A - 1) * cw + s); b1 = 2 * A * ((A - 1) - (A + 1) * cw); b2 = A * ((A + 1) - (A - 1) * cw - s); a0 = (A + 1) + (A - 1) * cw + s; a1 = -2 * ((A - 1) + (A + 1) * cw); a2 = (A + 1) + (A - 1) * cw - s }
          else { b0 = A * ((A + 1) + (A - 1) * cw + s); b1 = -2 * A * ((A - 1) + (A + 1) * cw); b2 = A * ((A + 1) + (A - 1) * cw - s); a0 = (A + 1) - (A - 1) * cw + s; a1 = 2 * ((A - 1) - (A + 1) * cw); a2 = (A + 1) - (A - 1) * cw - s }
        }
        const w = 2 * Math.PI * f / 48000, c1 = Math.cos(w), s1 = Math.sin(w), c2 = Math.cos(2 * w), s2 = Math.sin(2 * w)
        const nr = b0 + b1 * c1 + b2 * c2, ni = -(b1 * s1 + b2 * s2), dr = a0 + a1 * c1 + a2 * c2, di = -(a1 * s1 + a2 * s2)
        return 10 * Math.log10((nr * nr + ni * ni) / (dr * dr + di * di))
      }
      // the EQ alone: the handles sit on this line; the high-pass is drawn apart (dashed), so a handle never floats off it
      function eqResp(f) {
        let d = 0
        if (ytab.pg.vv("eq_on")) for (let i = 0; i < 5; i++) d += mag(bands[i].t, bands[i].f, bands[i].q, Number(ytab.pg.vv("eq" + i)), f)
        return d
      }
      function resp(f) { return eqResp(f) + (ytab.pg.vv("hpf_on") ? mag("hp", Number(ytab.pg.vv("hpf_freq")), 0.707, 0, f) : 0) }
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
        const tone = "" + ytab.pg.tone
        function curve(fn) {
          c.beginPath()
          for (let x = 0; x <= width; x += 2) {
            const f = 20 * Math.pow(1000, x / width)
            const y = Math.max(0, Math.min(height, gy(fn(f))))
            if (x === 0) c.moveTo(x, y); else c.lineTo(x, y)
          }
        }
        if (ytab.pg.vv("hpf_on")) {
          // what really comes out, with the high-pass cutting the lows: faint and dashed
          curve(resp); c.lineWidth = 1.5; c.strokeStyle = "" + Qt.alpha(ytab.pg.tone, 0.45); c.setLineDash([4, 4]); c.stroke(); c.setLineDash([])
        }
        curve(eqResp); c.lineWidth = 2; c.strokeStyle = tone; c.stroke()
      }
      Component.onCompleted: requestPaint()
    }
    Repeater {
      model: 5
      Item {
        id: strip
        required property int index
        readonly property real g: Number(ytab.pg.vv("eq" + index))
        x: eqc.x + eqc.fx(eqc.hf(index)) - 22; y: eqc.y; width: 44; height: eqc.height
        opacity: ytab.pg.vv("eq_on") ? 1 : 0.4
        // on the EQ line at the handle's frequency (eqc.sig makes it follow every change)
        readonly property real ly: eqc.sig, eqc.gy(Math.max(-eqc.range, Math.min(eqc.range, eqc.eqResp(eqc.hf(index)))))
        Rectangle { x: 15; y: strip.ly - 7; width: 14; height: 14; radius: 7; color: "#ffffff"
          Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: "transparent"; border.width: 1; border.color: Qt.alpha(ytab.pg.tone, 0.45) } }
        Hit { name: Th.t("EQ band %1").arg(strip.index + 1); description: String(strip.g); role: Accessible.Slider
onStepped: function(d) { const v = Math.max(-12, Math.min(12, strip.g + d * 0.5)); ytab.pg.vset("eq" + strip.index, v, false); if (!ytab.pg.vv("eq_on")) ytab.pg.vset("eq_on", true, false); ytab.pg.vFlush() }

          anchors.fill: parent; cursorShape: Qt.SizeVerCursor
          function at(my) { return Math.max(-12, Math.min(12, Math.round((eqc.range * (1 - 2 * my / height)) * 2) / 2)) }
          onPressed: function(m) { ytab.pg.vset("eq" + strip.index, at(m.y), false); if (!ytab.pg.vv("eq_on")) ytab.pg.vset("eq_on", true, false) }
          onPositionChanged: function(m) { if (pressed) ytab.pg.vset("eq" + strip.index, at(m.y), false) }
          onReleased: ytab.pg.vFlush()
        }
      }
    }
    Repeater {
      model: 5
      PText {
        required property int index
        x: eqc.x + eqc.fx(eqc.hf(index)) - 36; y: 87; width: 72; horizontalAlignment: Text.AlignHCenter
        readonly property real g: Number(ytab.pg.vv("eq" + index))
        text: (eqc.bands[index].f >= 1000 ? (eqc.bands[index].f / 1000) + "k" : eqc.bands[index].f) + "  " + (g > 0 ? "+" : "") + g.toFixed(1)
        color: Th.dim; mono: true; px: 12; font.weight: Font.Normal
      }
    }
  }
  // modules in chain order
  Repeater {
    model: ytab.pg.vs ? ytab.pg.voiceRows : []
    YetiVRow {
      pg: ytab.pg
      required property int index
      required property var modelData
      x: modelData.c === 1 ? 306 : 0; y: 90 + ytab.vy + 112 + 14 + modelData.r * 40
      half: modelData.c !== undefined
      label: modelData.l; tk: modelData.tk || ""; dep: modelData.dep || ""; a: modelData.a; b: modelData.b || null
      needs: modelData.lv && ytab.pg.lv2Missing ? Th.t("optional") : ""
    }
  }
}
