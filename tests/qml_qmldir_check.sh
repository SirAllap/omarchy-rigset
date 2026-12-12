#!/bin/sh
# A qml/*.qml used as a type must have a line in qml/qmldir, else the panel fails: "X is not a type".
root=$(cd "$(dirname "$0")/.." && pwd)
bad=0
for f in "$root"/qml/*.qml; do
  n=$(basename "$f" .qml)
  grep -qE "^(singleton )?$n [0-9.]+ $n\.qml" "$root/qml/qmldir" && continue
  # used as a type anywhere: "Name {" in any qml file
  if grep -rqE "(^|[^A-Za-z0-9_.])${n}[[:space:]]*\{" "$root" --include=*.qml; then
    echo "FAIL: $n.qml is used as a type but missing from qml/qmldir"; bad=1
  fi
done
[ $bad = 0 ] && echo "ok: every qml/*.qml used as a type is in qml/qmldir"
exit $bad
