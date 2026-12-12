import QtQuick
import qs.Commons
import "../js/kitflow.js" as KF

// The 5-band equaliser box in the same state model. The page passes bands (shape), gains [5], eqOn and the write function.
// A band is written on release as name prefix + index (eq0..eq4), the switch as prefix + "_on". Both show their own mark.
KitRow {
  id: r
  property string prefix: "eq"
  property var bands: []
  property var gains: [0, 0, 0, 0, 0]
  property var eqOn: 0
  property int curveH: 52
  property int below: 0                  // room kept under the box (the headphone pages keep 6 px before the next row)
  property color tone: Th.neutral
  property var local: ({})               // gains being dragged, shown until the write ends
  property int band: 0
  property string sig: ""
  wide: true; rowHeight: curveH + 80 + below
  readonly property string bandKey: prefix + band
  function sendBand(i, v) { if (disabled || absent || !ap || !write) return; const k = prefix + i; KF.send(ap, k, function (val, done) { return r.write(k, val, done) }, v) }
  EqBox {
    curveH: r.curveH; tone: r.tone; bands: r.bands; sig: r.sig; eqOn: !!r.eqOn
    gains: [0, 1, 2, 3, 4].map(i => r.local[i] !== undefined ? r.local[i] : (r.gains[i] !== undefined ? r.gains[i] : 0))
    applyState: r.ap ? r.ap.state(r.bandKey) : ""; applyMsg: r.ap ? r.ap.msg(r.bandKey) : ""
    toggleState: r.ap ? r.ap.state(r.prefix + "_on") : ""
    onRetry: if (r.ap) { r.ap.retry(r.bandKey); r.ap.retry(r.prefix + "_on") }
    onBandEdited: function(i, v) { r.band = i; const n = Object.assign({}, r.local); n[i] = Math.round(v); r.local = n }
    onToggled: if (!r.disabled && r.ap && r.write) KF.send(r.ap, r.prefix + "_on", function (val, done) { return r.write(r.prefix + "_on", val, done) }, r.eqOn ? 0 : 1)
    onReleased: { const i = r.band; const v = r.local[i]; r.sendBand(i, v); const n = Object.assign({}, r.local); delete n[i]; r.local = n }
  }
}
