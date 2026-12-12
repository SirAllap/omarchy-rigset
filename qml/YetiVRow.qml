pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import qs.Commons

Item {
  required property var pg
  id: vr
  property string label: ""
  property string tk: ""
  property string dep: ""      // module this row only tunes: dimmed with it, no switch of its own
  property string needs: ""
  property bool half: false    // single slider in half a row (two modules side by side)
  property var a: null
  property var b: null
  readonly property bool on: vr.tk !== "" ? !!vr.pg.vv(vr.tk) : (vr.dep !== "" ? !!vr.pg.vv(vr.dep) : true)
  readonly property real sx: vr.half ? 138 : 160
  width: vr.half ? 294 : 600; height: 40
  // every module row has its switch; a module that cannot be switched off (gain) shows it on and not clickable, so the labels share one column
  Tog { accName: vr.label; visible: vr.dep === "" && vr.tk !== ""; x: 0; y: 9; applyState: vr.pg.applier.state("v:" + vr.tk); applyMsg: vr.pg.applier.msg("v:" + vr.tk); onRetry: vr.pg.applier.retry("v:" + vr.tk); on: vr.on; tone: vr.pg.tone
    onToggled: if (vr.tk !== "") vr.pg.vset(vr.tk, !vr.on, true) }
  PText { id: vlab; x: 50; y: 3; width: vr.sx - 54; text: Th.t(vr.label); color: vr.on ? Th.fg : Th.mu; px: 12.5; font.weight: Font.Normal; wrapMode: Text.WordWrap; elide: Text.ElideNone; maximumLineCount: 2 }
  PText { visible: vr.needs !== ""; x: 50; y: vlab.y + vlab.height + 3; width: vr.sx - 54; text: vr.needs; color: Th.warn; px: 12; font.weight: Font.Normal; elide: Text.ElideRight }
  Item {
    visible: !!vr.a; x: vr.sx; width: vr.b ? 200 : (vr.half ? 156 : 408); height: parent.height
    PText { y: 0; text: vr.a ? Th.t(vr.a.n) : ""; color: Th.dim; px: 12; font.weight: Font.Normal }
    PText { anchors.right: parent.right; y: 0; text: vr.a ? vr.fmt(sa.shown, vr.a) : ""; color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
    YetiVSlider { accName: vr.a ? Th.t(vr.a.n) : vr.label; id: sa; pg: vr.pg; y: 17; width: parent.width; from: vr.a ? vr.a.f : 0; to: vr.a ? vr.a.t : 1; step: vr.a ? vr.a.s : 1; value: vr.a ? Number(vr.pg.vv(vr.a.k)) : 0; dim: !vr.on
      applyState: vr.a ? vr.pg.applier.state("v:" + vr.a.k) : ""; applyMsg: vr.a ? vr.pg.applier.msg("v:" + vr.a.k) : ""; onRetry: vr.pg.applier.retry("v:" + vr.a.k)
      onPreviewed: function(v) { vr.pg.vset(vr.a.k, v, false) }; onCommitted: function(v) { vr.pg.vset(vr.a.k, v, true) } }
  }
  Item {
    visible: !!vr.b; x: 384; width: 204; height: parent.height
    PText { y: 0; text: vr.b ? Th.t(vr.b.n) : ""; color: Th.dim; px: 12; font.weight: Font.Normal }
    PText { anchors.right: parent.right; y: 0; text: vr.b ? vr.fmt(sb.shown, vr.b) : ""; color: Th.fg2; mono: true; px: 12; font.weight: Font.Normal }
    YetiVSlider { accName: vr.b ? Th.t(vr.b.n) : vr.label; id: sb; pg: vr.pg; y: 17; width: parent.width; from: vr.b ? vr.b.f : 0; to: vr.b ? vr.b.t : 1; step: vr.b ? vr.b.s : 1; value: vr.b ? Number(vr.pg.vv(vr.b.k)) : 0; dim: !vr.on
      applyState: vr.b ? vr.pg.applier.state("v:" + vr.b.k) : ""; applyMsg: vr.b ? vr.pg.applier.msg("v:" + vr.b.k) : ""; onRetry: vr.pg.applier.retry("v:" + vr.b.k)
      onPreviewed: function(v) { vr.pg.vset(vr.b.k, v, false) }; onCommitted: function(v) { vr.pg.vset(vr.b.k, v, true) } }
  }
  function fmt(v, sp) { const t = sp.s < 1 ? v.toFixed(1) : String(Math.round(v)); return (/^-0(\.0+)?$/.test(t) ? t.slice(1) : t) + sp.u }
}
