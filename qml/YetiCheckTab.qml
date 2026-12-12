pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  id: ytab
  required property var pg
  visible: ytab.pg.tab === ytab.pg.checkTab; width: 600; height: ckBar.y + 22 + 6 * 46 + 96 + ckNote.height
  // hero: verdict + action
  PText { y: 4; width: 420; text: ytab.pg.ckStage === "ready" ? Th.t("Get ready: read this") + " · " + Math.max(1, Math.ceil(4 - (ytab.pg.ckNow - ytab.pg.ckT0) / 1000)) : ytab.pg.ckStage === "recording" ? Th.t("Read out loud") : (ytab.pg.ckStage === "analysing" ? Th.t("Measuring…") : ytab.pg.ckHead.t); color: ytab.pg.ckStage === "" || ytab.pg.ckStage === "done" ? ytab.pg.ckHead.c : Th.fg; px: 26; font.weight: Font.DemiBold }
  PText { id: ckSent; y: 44; width: 420; text: (ytab.pg.ckStage === "recording" || ytab.pg.ckStage === "ready") ? Th.t("«Hi, can you hear me well? Today I am testing the new microphone: one, two, three. Sixty-six silly sisters sing softly. Now a bit louder, as if I were laughing with friends, and then quiet again, almost a whisper.»") : (ytab.pg.ckStage === "error" ? (ytab.pg.ck && ytab.pg.ck.error ? Th.err(ytab.pg.ck) : Th.t("The check failed"))   : ytab.pg.ckFixText); color: (ytab.pg.ckStage === "recording" || ytab.pg.ckStage === "ready") ? Th.fg : Th.fg2; px: (ytab.pg.ckStage === "recording" || ytab.pg.ckStage === "ready") ? 15 : 13; wrapMode: Text.WordWrap; font.weight: Font.Normal }
  Btn {
    anchors.right: parent.right; y: 8; h: 36; icon: "mic"
    enabledState: ytab.pg.ckStage !== "recording" && ytab.pg.ckStage !== "analysing" && ytab.pg.ckStage !== "ready"
    text: ytab.pg.ckStage === "ready" ? Th.t("Starts in") + " " + Math.max(1, Math.ceil(4 - (ytab.pg.ckNow - ytab.pg.ckT0) / 1000)) : ytab.pg.ckStage === "recording" ? Math.max(0, Math.ceil(20 - (ytab.pg.ckNow - ytab.pg.ckT0) / 1000)) + " s" : (ytab.pg.ckStage === "analysing" ? Th.t("Measuring…") : (ytab.pg.ck ? Th.t("Check again") : Th.t("Check how I sound")))
    onClicked: ytab.pg.runCheck()
  }
  Btn {
    anchors.right: parent.right; y: 54; h: 34; icon: "check"; primary: true
    visible: ytab.pg.ckStage === "done" && !!ytab.pg.ckPlan && !ytab.pg.ckFixed
    text: Th.t("Fix it for me")
    applyState: ytab.pg.applier.state("fix"); applyMsg: ytab.pg.applier.msg("fix"); onRetry: ytab.pg.applier.retry("fix")
    onClicked: ytab.pg.fixCheck()
  }
  // progress bar under the sentence, however many lines it wraps to
  Rectangle { id: ckBar; y: Math.max(112, ckSent.y + ckSent.height + 16); width: 600; height: 4; radius: 2; color: Th.fa(0.06)
    Rectangle { height: parent.height; radius: 2; color: ytab.pg.tone; width: ytab.pg.ckStage === "recording" ? parent.width * Math.min(1, (ytab.pg.ckNow - ytab.pg.ckT0) / 20000) : (ytab.pg.ckStage === "analysing" || ytab.pg.ck ? parent.width : 0)
      opacity: ytab.pg.ckStage === "analysing" ? 0.4 : 1 } }
  // results
  Column {
    y: ckBar.y + 22; width: 600
    Repeater {
      model: [ { k: "volume", n: "Volume" }, { k: "distortion", n: "Broken?" }, { k: "cuts", n: "Cut-outs" }, { k: "noise", n: "Background" }, { k: "tone", n: "Tone" }, { k: "filters", n: "Filters" } ]
      Item {
        id: row
        required property var modelData
        readonly property var it: ytab.pg.ckItem(modelData.k)
        width: 600; height: 46
        opacity: row.it ? 1 : 0.35
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
        Rectangle { y: 19; width: 8; height: 8; radius: 4; color: row.it ? ytab.pg.sevCol(row.it.sev) : Th.fa(0.15) }
        PText { x: 18; y: 13; width: 110; text: Th.t(row.modelData.n); color: Th.mu; px: 13; font.weight: Font.Normal }
        PText { x: 130; y: 13; width: 130; text: ytab.pg.ckValue(row.it); mono: true; px: 12.5; color: row.it ? Th.fg : Th.dim }
        PText { x: 268; y: 6; width: 332; height: 36; verticalAlignment: Text.AlignVCenter; text: ytab.pg.ckSay(row.it); px: 12.5; color: row.it ? (row.it.sev === "ok" ? Th.fg2 : ytab.pg.sevCol(row.it.sev)) : Th.dim; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideNone; font.weight: Font.Normal }
      }
    }
  }
  // hear it as they do
  PText { y: ckBar.y + 22 + 6 * 46 + 22; text: Th.t("HEAR IT AS THEY DO"); color: Th.dim; mono: true; px: 11; font.letterSpacing: 2.6; font.weight: Font.Normal }
  Row {
    y: ckBar.y + 22 + 6 * 46 + 46; spacing: 8
    Repeater {
      model: [ { n: "raw", t: "Raw mic" }, { n: "voice", t: "With filters" }, { n: "discord", t: "On Discord" }, { n: "meet_bad", t: "Meet, bad network" } ]
      Btn {
        required property var modelData
        h: 32; icon: ytab.pg.ckPlaying === modelData.n ? "pause" : "play"
        primary: ytab.pg.ckPlaying === modelData.n; tone: ytab.pg.tone   // the clip playing now is highlighted
        enabledState: !!ytab.pg.ck && ytab.pg.ck.files && ytab.pg.ck.files.indexOf(modelData.n) >= 0
        text: Th.t(modelData.t)
        onClicked: ytab.pg.playCheck(modelData.n)
      }
    }
  }
  PText { id: ckNote; y: ckBar.y + 22 + 6 * 46 + 96; width: 600; text: Th.t("Discord: Opus 64 kbps. Meet, bad network: Opus 12 kbps with 15 % loss expected. Plays on your default output."); color: Th.dim; px: 12; wrapMode: Text.WordWrap; font.weight: Font.Normal }
}
