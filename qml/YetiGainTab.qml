pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: ytab
  required property var pg
  readonly property real gainShown: gainSl.shown
  visible: ytab.pg.tab === 0; width: 600; height: 368
  // mode: Auto (the unit yeti-autogain drives the ALSA gain) or Manual; right of it the controller's last move
  Item {
    y: 0; width: 600; height: FrameMetrics.rowH
    PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Gain mode"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal; elide: Text.ElideNone }
    Seg { accName: Th.t("Gain mode");
      x: FrameMetrics.ctlX; model: [Th.t("Auto"), Th.t("Manual")]; index: ytab.pg.autoShown ? 0 : 1; tone: ytab.pg.tone
      applyState: ytab.pg.applier.state("auto"); applyMsg: ytab.pg.applier.msg("auto"); onRetry: ytab.pg.applier.retry("auto")
      onPicked: function(i) { ytab.pg.setAuto(i === 0) }
    }
    PText {
      anchors.right: parent.right; width: 340; height: parent.height; verticalAlignment: Text.AlignVCenter
      horizontalAlignment: Text.AlignRight; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal
      wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2
      readonly property var last: ytab.pg.lv && ytab.pg.lv.auto ? ytab.pg.lv.auto.last : null
      text: !ytab.pg.autoOn ? Th.t("You set the gain. The meter and the advice stay live.")
          : (last ? (last.what === "alsa" ? (last.to < last.from ? Th.t("Auto lowered the gain") : Th.t("Auto raised the gain")) + " " + last.from + " → " + last.to + " dB" : Th.t("Auto set a voice source to 100 %")) + " · " + (last.what === "alsa" ? Th.t(last.reason) + " · " : "") + String(last.time).slice(11, 16)
                  : Th.t("No moves yet. Auto lowers gain on clipping and raises it slowly when quiet."))
    }
  }
  // level meter: peak (40 bars over -60..0 dBFS) with a hold tick, RMS bar under it, target band -18..-6
  Item {
    id: meter
    y: 46; width: 600; height: 56
    readonly property int n: 40
    readonly property real per: 600 / 60
    function xOf(db) { return Math.max(0, Math.min(60, db + 60)) * per }
    Rectangle { x: meter.xOf(-18); y: -7; width: meter.xOf(-6) - meter.xOf(-18); height: 2; radius: 1; color: Qt.alpha(ytab.pg.tone, 0.55) }
    Repeater {
      model: meter.n
      Rectangle {
        required property int index
        readonly property real db: -60 + (index + 1) * 60 / meter.n
        readonly property bool lit: ytab.pg.lvl >= db - 60 / meter.n
        x: index * 15; width: 12; height: 26; radius: 2
        color: lit ? (db > -3 ? Th.urgent : (db > -12 ? Th.warn : ytab.pg.tone)) : Th.fa(0.07)
        opacity: lit ? (0.55 + 0.45 * index / meter.n) : 1
      }
    }
    Rectangle { visible: ytab.pg.live && ytab.pg.pk > -60; x: meter.xOf(ytab.pg.pk) - 1; y: -2; width: 2; height: 32; radius: 1; color: ytab.pg.pk > -1 ? Th.urgent : Th.fg }
    Rectangle { y: 32; width: 600; height: 6; radius: 3; color: Th.fa(0.07) }
    Rectangle { y: 32; width: meter.xOf(ytab.pg.rmsLvl); height: 6; radius: 3; color: Qt.alpha(ytab.pg.tone, 0.85) }
    Repeater {
      model: [ { db: -60, t: "-60 dB" }, { db: -40, t: "-40" }, { db: -20, t: "-20" }, { db: -12, t: "-12" } ]
      PText { required property var modelData; x: (modelData.db + 60) / 60 * 600; y: 41; text: modelData.t; mono: true; px: 12; color: Th.dim; font.weight: Font.Normal }
    }
  }
  // rows
  Item {
    y: 114; width: 600; height: FrameMetrics.rowH
    PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Gain"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
    YetiSlider { accName: Th.t("Gain"); id: gainSl; pg: ytab.pg; x: FrameMetrics.ctlX; width: 230; from: ytab.pg.mic ? ytab.pg.mic.min : 0; to: ytab.pg.mic ? ytab.pg.mic.max : 33; value: Math.max(0, ytab.pg.gain); dim: ytab.pg.micMuted; applyState: ytab.pg.applier.state("gain"); applyMsg: ytab.pg.applier.msg("gain"); onRetry: ytab.pg.applier.retry("gain"); onCommitted: function(v) { ytab.pg.setGain(v) } }
    PText { x: FrameMetrics.ctlX + 246; y: FrameMetrics.hintY; width: 100; text: ytab.pg.gain >= 0 ? gainSl.shown + " dB" + (ytab.pg.autoOn ? " · auto" : "") : "–"; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
    PText { x: 436; y: 8; text: Th.t("Mic on"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
    Tog { accName: Th.t("Mic on"); x: 500; y: 6; on: !(ytab.pg.micMuted || ytab.pg.knobMuted); tone: Th.good; applyState: ytab.pg.applier.state("mute"); applyMsg: ytab.pg.applier.msg("mute"); onRetry: ytab.pg.applier.retry("mute"); onToggled: ytab.pg.toggleMute() }
    PText { x: 546; y: 8; width: 56; text: ytab.pg.knobMuted ? Th.t("Knob") : (ytab.pg.micMuted ? Th.t("Muted") : Th.t("Live")); color: ytab.pg.knobMuted || ytab.pg.micMuted ? Th.urgent : Th.fg2; px: 13; font.weight: Font.Normal }
  }
  Item {
    y: 164; width: 600; height: FrameMetrics.rowH
    PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Headphones"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal; elide: Text.ElideNone }
    // the Yeti headphone jack: its volume (ALSA PCM, shown in %), whether the PC sound goes there, mute.
    // The Yeti has no jack sense: whether headphones are plugged in cannot be read, so the output is your pick
    YetiSlider { accName: Th.t("Headphones"); id: hpSl; pg: ytab.pg; x: FrameMetrics.ctlX; width: 170; from: ytab.pg.pcm ? ytab.pg.pcm.min : 0; to: ytab.pg.pcm ? ytab.pg.pcm.max : 96; value: Math.max(0, ytab.pg.hp); dim: ytab.pg.hpMuted; applyState: ytab.pg.applier.state("hp"); applyMsg: ytab.pg.applier.msg("hp"); onRetry: ytab.pg.applier.retry("hp"); onCommitted: function(v) { ytab.pg.setHp(v) } }
    PText { x: FrameMetrics.ctlX + 180; y: FrameMetrics.hintY; width: 44; text: ytab.pg.hp >= 0 ? Math.round(hpSl.shown / Math.max(1, hpSl.to) * 100) + " %" : "–"; color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal }
    Btn { x: FrameMetrics.ctlX + 228; y: 2; h: 30; icon: "headphones"; primary: ytab.pg.hpOut
      text: ytab.pg.hpOut ? Th.t("PC sound here") : Th.t("Send PC sound here")
      applyState: ytab.pg.applier.state("hpout"); applyMsg: ytab.pg.applier.msg("hpout"); onRetry: ytab.pg.applier.retry("hpout")
      onClicked: ytab.pg.setHpOut(!ytab.pg.hpOut) }
    Tog { accName: Th.t("Headphones"); anchors.right: parent.right; y: 6; on: !ytab.pg.hpMuted; tone: ytab.pg.tone; applyState: ytab.pg.applier.state("hpmute"); applyMsg: ytab.pg.applier.msg("hpmute"); onRetry: ytab.pg.applier.retry("hpmute"); onToggled: ytab.pg.toggleHpMute() }
  }
  Item {
    y: 214; width: 600; height: FrameMetrics.rowH
    PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Knob"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
    Seg { accName: Th.t("Knob"); x: FrameMetrics.ctlX; model: [Th.t("PC volume"), Th.t("Mic gain")]; index: ytab.pg.knobEff === "gain" ? 1 : 0; tone: ytab.pg.tone; applyState: ytab.pg.applier.state("knob"); applyMsg: ytab.pg.applier.msg("knob"); onRetry: ytab.pg.applier.retry("knob"); onPicked: function(i) { ytab.pg.setKnob(i === 1) } }
    PText { x: FrameMetrics.ctlX + 222; y: FrameMetrics.hintY; width: 278; text: ytab.pg.knobEff === "gain" ? Th.t("Front knob sets the mic gain, 1 dB a step.") : Th.t("Front knob changes the PC volume."); color: Th.dim; px: FrameMetrics.hintPx; font.weight: Font.Normal; elide: Text.ElideRight }
  }
  Item {
    y: 264; width: 600; height: FrameMetrics.rowH
    PText { y: 8; width: FrameMetrics.labelW; text: Th.t("Test"); color: Th.mu; px: FrameMetrics.labelPx; font.weight: Font.Normal }
    Btn {
      id: testBtn
      x: FrameMetrics.ctlX; y: 2; h: 30; icon: "mic"; enabledState: !ytab.pg.testBusy && ytab.pg.natName !== ""
      text: ytab.pg.testStage === "recording" ? Th.t("Recording 5 s…") : (ytab.pg.testStage === "playing" ? Th.t("Playing back…") : Th.t("Test the raw mic: record 5 s"))
      onClicked: ytab.pg.runTest()
    }
    Chip {
      visible: !!ytab.pg.testRes || ytab.pg.testStage === "failed"
      x: testBtn.x + testBtn.width + 10; y: 3; h: 28; px: 12; tinted: true
      readonly property var vi: ytab.pg.testRes ? ytab.pg.vmap[ytab.pg.testRes.verdict] : null
      tone: vi ? vi.c : Th.urgent
      text: ytab.pg.testRes ? Th.t("Peak") + " " + (ytab.pg.testRes.speech_peak_db !== null ? ytab.pg.testRes.speech_peak_db : ytab.pg.testRes.peak_db).toFixed(1) + " dB · " + Th.t(vi.t) + (ytab.pg.testRes.clips > 0 ? " · " + ytab.pg.testRes.clips + " " + Th.t("clips") : "") : Th.t("Test failed")
    }
  }
  // signal chain: capsule -> ALSA hardware gain -> PipeWire volume (software) -> the app
  Item {
    y: 312; width: 600; height: 30
    PText { y: 6; width: FrameMetrics.labelW; text: Th.t("CHAIN"); color: Th.dim; mono: true; px: 12; font.letterSpacing: 1.6; font.weight: Font.Normal }
    Row {
      x: FrameMetrics.ctlX; spacing: 4
      Repeater {
        model: [
          { t: Th.t("Capsule"), c: Th.fg2 },
          { t: "ALSA " + (ytab.pg.gain >= 0 ? ytab.pg.gain : "–") + " dB", c: ytab.pg.tone },
          { t: "PipeWire " + (ytab.pg.pwVol >= 0 ? Math.round(ytab.pg.pwVol * 100) + " %" : "–"), c: ytab.pg.pwHigh ? Th.warn : ytab.pg.tone, warn: ytab.pg.pwHigh },
          { t: Th.t("App gain"), c: Th.fg2, app: true }
        ]
        Row {
          id: lk
          required property int index
          required property var modelData
          spacing: 4
          Rectangle {
            width: lt.implicitWidth + 18; height: 30; radius: 9
            color: lk.modelData.warn ? Qt.alpha(Th.warn, 0.15) : Th.fa(0.045); border.width: 1
            border.color: lk.modelData.warn ? Qt.alpha(Th.warn, 0.5) : Th.fa(0.08)
            PText { id: lt; anchors.centerIn: parent; text: lk.modelData.t; px: 12; color: lk.modelData.c; font.weight: lk.modelData.warn ? Font.DemiBold : Font.Normal }
          }
          Btn { visible: lk.index === 2 && ytab.pg.pwVol > 1.005; h: 30; px: 12; text: Th.t("Set to 100%"); primary: ytab.pg.pwHigh; applyState: ytab.pg.applier.state("pw100"); applyMsg: ytab.pg.applier.msg("pw100"); onRetry: ytab.pg.applier.retry("pw100"); onClicked: ytab.pg.setPw100() }
          PText { y: 7; text: "→"; color: Th.dim; px: 13; visible: lk.index < 3 }
        }
      }
    }
  }
  PText { y: 352; width: 600; text: Th.t("Gain is the microphone's own hardware gain (ALSA Mic, 0-33 dB), not the PipeWire volume."); color: Th.dim; px: 12; font.weight: Font.Normal }
}
