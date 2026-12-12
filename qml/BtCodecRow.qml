import QtQuick
import qs.Commons

// Codec controls of any Bluetooth headphones, from helpers/bt-ctl (BlueZ card + PipeWire sink). No device name in here.
// Rows: codec chips (one per profile the card offers), LDAC quality (kept in place, dimmed, while LDAC is not the codec),
// low-delay toggle. A codec another device already holds stays clickable: a dot on the chip and one static line "AAC: used by <name>";
// a click opens an inline confirm under the row (no bubble): Move and switch = that device goes to its best free codec first, then this one takes it.
// The result of a change shows on the control itself with the shared kit states (ApplyState + Seg/Tog applyState: applying, saved, failed + Retry), never a floating bubble.
// The page owns `bt` (the last bt-ctl status, so tests and the footer can read it): it goes in as a property and comes back through updated().
Item {
  id: row
  property string address: ""
  property bool active: false          // the page is open: read the card now and then, whatever tab is showing
  property color tone: Th.fg
  property var bt: null
  property string helperPath: ""       // a test seam: a fake bt-ctl; empty = the real helper
  signal updated(var r)

  readonly property string codec: bt && bt.active_label ? bt.active_label : ""
  readonly property var codecs: bt && bt.codecs ? bt.codecs : []
  readonly property bool ldacNow: !!bt && bt.active === "ldac"
  readonly property var lowlat: bt && bt.lowlat ? bt.lowlat : ({ target: "", on: false })
  ApplyState { id: ap }
  readonly property bool busy: ap.any()
  readonly property string codecState: ap.state("codec")   // for the tests
  property int pickCodec: -1           // the picked chip shows at once; it clears when the write ends
  property int pickLow: -1
  readonly property var held: codecs.filter(c => !!c.holder && !c.active)
  property int confirmIdx: -1          // the held codec whose "Move and switch?" question is open
  readonly property var confirmCodec: confirmIdx >= 0 && confirmIdx < codecs.length ? codecs[confirmIdx] : null
  readonly property var heldIdx: { const o = []; for (let i = 0; i < codecs.length; i++) if (codecs[i].holder && !codecs[i].active) o.push(i); return o }
  height: col.height
  width: 600

  HelperQueue { id: bq; helper: row.helperPath !== "" ? row.helperPath : Th.helper("bt-ctl") }
  function refresh() { if (address !== "") bq.run(["status", address], function(r) { if (r.ok) row.updated(r) }) }
  // key = the control that shows the state ("codec", "ldac", "lowlat")
  function send(key, args) {
    if (address === "" || busy) return false
    ap.begin(key, function() { row.send(key, args) })
    bq.run([args[0], address].concat(args.slice(1)), function(r) {
      if (r.address) row.updated(r)
      if (r.ok) ap.ok(key)
      else ap.fail(key, r.code === "codec_busy" && r.holder ? Th.t("%1: in use by %2").arg(r.codec).arg(r.holder) : Th.err(r) + " · " + Th.t(r.restored ? "the other device is back on its codec" : "kept the old codec"))
      row.pickCodec = -1; row.pickLow = -1
      row.refresh()
    }, { timeout: 7000 })   // never "Applying…" for more than ~7 s: the helper ends within ~6 s
    return true
  }
  function setCodec(i) {
    const c = codecs[i]
    if (c.id === (bt ? bt.active : "")) { confirmIdx = -1; return }
    if (c.holder) { if (!busy) confirmIdx = i; return }   // held by another device: ask first
    confirmIdx = -1
    if (send("codec", ["codec", c.id])) pickCodec = i
  }
  // yes: the other device moves first, then this one switches; bt-ctl puts the other one back when this one fails
  function confirmSwitch() { const i = confirmIdx; confirmIdx = -1; if (i >= 0 && send("codec", ["swap", codecs[i].id])) pickCodec = i }
  onCodecsChanged: if (confirmIdx >= 0 && !(confirmCodec && confirmCodec.holder)) confirmIdx = -1   // nobody holds it any more
  onActiveChanged: if (active) refresh()
  Component.onCompleted: if (active) refresh()
  // the codec (also shown in the footer of every tab) and the latency change on their own: look again now and then
  Timer { running: row.active && row.address !== ""; interval: 6000; repeat: true; onTriggered: if (!row.busy) row.refresh() }

  // only the codecs this device offers
  readonly property string help: {
    const h = { ldac: Th.t("LDAC: best quality"), aac: Th.t("AAC: steady"), sbc: Th.t("SBC: lowest delay") }
    const o = []
    for (const c of codecs) if (h[c.id]) o.push(h[c.id])
    return o.join(" · ")
  }

  component Line: Item {
    property string label: ""
    property int pitch: 40
    property string hint: ""
    width: 600; height: pitch + (hint === "" ? 0 : 22) + extra
    property int extra: 0
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Th.fa(0.06) }
    PText { width: FrameMetrics.listLabelW; y: (parent.pitch - implicitHeight) / 2; text: parent.label; color: Th.mu; px: 13; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap }
    PText { visible: parent.hint !== ""; y: parent.pitch - 4; width: 580; text: parent.hint; color: Th.dim; px: 12; font.weight: Font.Normal; elide: Text.ElideNone; wrapMode: Text.WordWrap }
  }
  Column {
    id: col
    width: 600
    Line { label: Th.t("Codec"); pitch: 44; hint: row.help; extra: row.heldIdx.length * 18 + (row.confirmCodec ? 78 : 0)
      Seg { accName: Th.t("Codec"); x: FrameMetrics.listValueX; y: (44 - height) / 2; tone: row.tone
        visible: row.codecs.length > 0
        model: row.codecs.map(c => c.label)
        marked: row.heldIdx
        index: row.pickCodec >= 0 ? row.pickCodec : row.codecs.findIndex(c => c.active)
        applyState: ap.state("codec"); applyMsg: ap.msg("codec"); onRetry: ap.retry("codec")
        onPicked: function(i) { row.setCodec(i) } }
      PText { visible: row.codecs.length === 0; x: FrameMetrics.listValueX; y: (44 - implicitHeight) / 2; text: row.bt ? Th.t("Headphones not connected") : "–"; color: Th.dim; px: 13.5; elide: Text.ElideNone }
      Column {   // the same left edge as the help line above
        x: 0; y: 60; width: 580
        Repeater { model: row.held
          PText { required property var modelData; width: 580; height: 18; text: Th.t("%1: used by %2").arg(modelData.label).arg(modelData.holder); color: Th.dim; px: 11.5; font.weight: Font.Normal; elide: Text.ElideNone } }
      }
      Rectangle {   // inline confirm, under the codec row; never a bubble
        id: ask
        visible: !!row.confirmCodec
        x: 0; y: 60 + row.heldIdx.length * 18 + 6; width: 580; height: 66
        radius: 10; color: Th.fa(0.045); border.width: 1; border.color: Th.fa(0.08)
        readonly property var c: row.confirmCodec
        readonly property string best: c && c.holder_best ? c.holder_best : ""
        PText { x: 12; y: 8; width: parent.width - 24; wrapMode: Text.WordWrap; elide: Text.ElideNone; px: 12.5; color: Th.fg; font.weight: Font.Normal
          text: !ask.c ? "" : (ask.best !== "" ? Th.t("%1 is used by %2. Move %2 to %3 and use %1 here?").arg(ask.c.label).arg(ask.c.holder).arg(ask.best) : Th.t("%1 is used by %2, and %2 has no other codec to move to.").arg(ask.c.label).arg(ask.c.holder)) }
        Row { x: 12; y: 32; spacing: 8
          Btn { text: Th.t("Move and switch"); primary: true; tone: row.tone; h: 26; visible: ask.best !== ""; onClicked: row.confirmSwitch() }
          Btn { text: Th.t("Cancel"); h: 26; onClicked: row.confirmIdx = -1 } }
      }
    }
    Line { label: "LDAC"; visible: !!row.bt && !!row.bt.ldac && row.bt.ldac.offered   // not LDAC now: the row keeps its place, dimmed and locked
      Seg { accName: "LDAC"; x: FrameMetrics.listValueX; anchors.verticalCenter: parent.verticalCenter; tone: row.tone; locked: !row.ldacNow; opacity: !row.ldacNow ? 0.4 : (row.busy ? 0.5 : 1)
        model: ["Auto", "HQ", "SQ", "MQ"]
        index: row.ldacNow && row.bt.ldac ? row.bt.ldac.options.indexOf(row.bt.ldac.quality) : -1
        applyState: ap.state("ldac"); applyMsg: ap.msg("ldac"); onRetry: ap.retry("ldac")
        onPicked: function(i) { if (row.ldacNow) row.send("ldac", ["ldac", row.bt.ldac.options[i]]) } }
      PText { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: row.ldacNow ? Th.t("last set here") : Th.t("only while LDAC is on"); color: Th.dim; px: 11.5; font.weight: Font.Normal }
    }
    Line { label: Th.t("Low-delay sound"); hint: Th.t("For games and video: switches to SBC. Sound quality drops a little."); visible: row.codecs.length > 1
      Tog { accName: Th.t("Low-delay sound"); x: FrameMetrics.listValueX; y: (40 - height) / 2; tone: row.tone; enabled: row.codecs.length > 1
        on: row.pickLow >= 0 ? row.pickLow === 1 : row.lowlat.on
        applyState: ap.state("lowlat"); applyMsg: ap.msg("lowlat"); onRetry: ap.retry("lowlat")
        onToggled: { const next = row.lowlat.on ? 0 : 1; if (row.send("lowlat", ["lowlat", next ? "on" : "off"])) row.pickLow = next } }
    }
  }
}
