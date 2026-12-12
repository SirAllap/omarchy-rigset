#!/bin/sh
# Header row geometry: DeviceFrame (every device page) and CardView (PRO X) put the switcher box, the tab strip and the
# status item (chip / battery) on one vertical centre with one height. Fails if any centre differs by > 1 px.
# Needs /usr/share/omarchy/shell. Run from anywhere.
root=$(cd "$(dirname "$0")/.." && pwd)
D=$(mktemp -d /dev/shm/hdr-geo.XXXXXX); trap 'rm -rf "$D"' EXIT
for x in Commons Ui services; do ln -s /usr/share/omarchy/shell/$x "$D/$x"; done
ln -s "$root/qml" "$D/qml"; ln -s "$root/js" "$D/js"
cat > "$D/shell.qml" <<'Q'
import QtQuick
import Quickshell
import "qml"
ShellRoot { Component.onCompleted: {
  var M = FrameMetrics
  var items = [["switcher box", M.swY, M.swH], ["tabs", M.tabY, M.tabH], ["chip", M.chipY, M.chipH], ["battery", M.statusY, M.statusH]]
  var cy = items.map(function (i) { return i[1] + i[2] / 2 })
  var ok = true
  for (var i = 0; i < items.length; i++) {
    if (Math.abs(cy[i] - cy[0]) > 1 || items[i][2] !== M.ctlH) ok = false
    console.log("RESULT " + items[i][0] + " cy=" + cy[i] + " h=" + items[i][2])
  }
  // real items: instantiate a DeviceFrame and read the live geometry
  var c = Qt.createComponent("qml/DeviceFrame.qml")
  if (c.status !== 1) { console.log("RESULT load " + c.errorString()); ok = false }
  else {
    var f = c.createObject(null, { switcher: [{ n: "A", ic: "mic", on: true, num: 1 }, { n: "B", ic: "mic", num: 2 }], tabs: [{ ic: "mic", n: "One" }, { ic: "mic", n: "Two" }], statusKind: "chip", statusText: "Default input" })
    var all = []
    function walk(it) { for (var k = 0; k < it.children.length; k++) { all.push(it.children[k]); walk(it.children[k]) } }
    walk(f)
    function cyOf(it) { var p = it.mapToItem(f, 0, 0); return p.y + it.height / 2 }
    var sw = all.filter(function (x) { return x.radius === M.swRadius && x.height === M.swH && x.x === M.swX })
    var tb = all.filter(function (x) { return x.radius === M.tabRadius && x.height === M.tabH && x.width === M.tabW - 0 || (x.radius === M.tabRadius && x.height === M.tabH) })
    var ch = all.filter(function (x) { return x.tinted !== undefined && x.h === M.chipH && x.radius === M.ctlRadius })
    console.log("RESULT live sw=" + sw.length + " tab=" + tb.length + " chip=" + ch.length)
    if (!sw.length || !tb.length || !ch.length) ok = false
    else {
      var a = cyOf(sw[0]), b = cyOf(tb[0]), d = cyOf(ch[0])
      console.log("RESULT live cy sw=" + a + " tab=" + b + " chip=" + d)
      if (Math.abs(a - b) > 1 || Math.abs(a - d) > 1) ok = false
    }
  }
  // kicker (eyebrow): the same y on hero tabs and list tabs, and it is FrameMetrics.eyebrowY
  var ky = []
  for (var lm = 0; lm < 2; lm++) {
    var kf = c.createObject(null, { listMode: lm === 1, eyebrow: "KICKERTEST", numValue: 5 })
    var kall = []
    function kwalk(it) { for (var k = 0; k < it.children.length; k++) { kall.push(it.children[k]); kwalk(it.children[k]) } }
    kwalk(kf)
    var kt = kall.filter(function (x) { return x.text === "KICKERTEST" })
    ky.push(kt.length ? kt[0].mapToItem(kf, 0, 0).y : -1)
  }
  console.log("RESULT kicker y hero=" + ky[0] + " list=" + ky[1] + " want=" + M.eyebrowY)
  if (ky[0] !== M.eyebrowY || ky[1] !== M.eyebrowY) ok = false
  console.log("RESULT " + (ok ? "PASS" : "FAIL"))
  Qt.quit() } }
Q
out=$(QT_QPA_PLATFORM=offscreen timeout 60 quickshell -p "$D/shell.qml" 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep 'RESULT' | sed 's/.*RESULT/RESULT/')
echo "$out"
echo "$out" | grep -q 'RESULT PASS'
