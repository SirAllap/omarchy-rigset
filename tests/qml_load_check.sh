#!/bin/sh
# Loads every qml/*.qml (minus the EXCL list) with quickshell offscreen; fails on any Error status.
# Needs /usr/share/omarchy/shell (Commons, Ui, services). Run from anywhere.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
D=$(mktemp -d /dev/shm/qml-load.XXXXXX); trap 'rm -rf "$D"' EXIT
for x in Commons Ui services; do ln -s /usr/share/omarchy/shell/$x "$D/$x"; done
ln -s "$root/qml" "$D/qml"; ln -s "$root/js" "$D/js"
# Every qml/*.qml is loaded, so no branch edits a list. Exclude only files that cannot load standalone:
# MicMute, Toast: PanelWindow needs a layer-shell backend, absent offscreen.
# RigsetPanel: needs the KeyboardPanel type from the parent shell.
EXCL=" MicMute Toast RigsetPanel "
names=$(cd "$root/qml" && for f in *.qml; do n=${f%.qml}; case "$EXCL" in *" $n "*) continue;; esac; printf '"%s"
' "$n"; done | paste -sd,)
cat > "$D/shell.qml" <<Q
import QtQuick
import Quickshell
import "js/q3rects.js" as QR
ShellRoot { Component.onCompleted: {
  for (var n of [$names]) { var c = Qt.createComponent("qml/" + n + ".qml");
    console.log("RESULT " + n + " status=" + c.status + " " + (c.status === 3 ? c.errorString() : "")) }
  // Instantiate: delegates and bindings only throw (ReferenceError...) once they run, not at createComponent.
  // Q3LayerLegend with fixture data, then a keymap change to run its crossfade script.
  function km(code) { var l = []; for (var y = 0; y < 4; y++) { var rows = []; for (var r = 0; r < 6; r++) { var row = []; for (var c = 0; c < 20; c++) row.push(code); rows.push(row) } l.push(rows) } return l }
  var lc = Qt.createComponent("qml/Q3LayerLegend.qml")
  if (lc.status === 1) {
    var o = lc.createObject(null, { width: 600, height: 200, rects: QR.RECTS, keymap: km(4), lyr: 1 })
    console.log("RESULT instantiate Q3LayerLegend " + (o ? "ok" : "null"))
    if (o) { o.keymap = km(5); o.lyr = 3; o.hovId = "0,1" }
  }
  // Atm50Page with no bt-ctl answer yet (bt null): bindings must not read through null (journal: Cannot read property 'active' of null)
  var ac = Qt.createComponent("qml/Atm50Page.qml")
  if (ac.status === 1) {
    var a = ac.createObject(null, { e: { id: "atm", kind: "headphones", name: "LE_ATH-M50xBT2", address: "00:11:22:33:44:55" }, active: false })
    console.log("RESULT instantiate Atm50Page " + (a ? "ok" : "null"))
    if (a) { a.tab = 1 }
  }
  Qt.callLater(function() { Qt.quit() }) } }
Q
all=$(QT_QPA_PLATFORM=offscreen timeout 60 quickshell -p "$D/shell.qml" 2>&1 | sed 's/\x1b\[[0-9;]*m//g' || true)
out=$(echo "$all" | grep 'RESULT' || true)
rt=$(echo "$all" | grep -E 'ReferenceError|TypeError' || true)
[ -n "$rt" ] && echo "$rt" | sed 's/^/RUNTIME /'
bad_rt=0; [ -n "$rt" ] && bad_rt=1
echo "$out" | sed 's/\x1b\[[0-9;]*m//g' | sed 's/.*RESULT/RESULT/'
bad=0
echo "$out" | grep -q 'status=3' && bad=1
[ "$bad_rt" = 1 ] && bad=1
# Delegates only fail at runtime: every user of a component with `required property` must bind it.
for f in $(cd "$root/qml" && grep -l '^ *required property' Yeti*.qml); do
  c=${f%.qml}
  for u in $(cd "$root/qml" && grep -lE "(^|[^A-Za-z])$c *\{" Yeti*.qml); do
    for r in $(cd "$root/qml" && sed -n "/^ *required property/{s/.*property [a-z]* \([A-Za-z0-9_]*\).*/\1/p}" "$f" | head -1); do
      n=$(cd "$root/qml" && awk -v c="$c" -v r="$r" '
        $0 ~ "(^|[^A-Za-z])" c " *\\{" { inb=1; seen=0; line=NR; depth=0 }
        inb { if ($0 ~ "(^|[ ;{])" r ":") seen=1; t=$0; o=gsub(/\{/,"{",t); cl=gsub(/\}/,"}",t); depth+=o-cl
              if (depth<=0) { if (!seen) print line; inb=0 } }' "$u")
      for l in $n; do echo "MISSING required $r: $c used at qml/$u:$l"; bad=1; done
    done
  done
done
exit $bad
