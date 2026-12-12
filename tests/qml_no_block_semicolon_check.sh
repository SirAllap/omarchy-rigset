#!/bin/sh
# QML rejects "onX: { ... }; next: v" on one line (Unexpected token ';'): the panel then fails to load.
root=$(cd "$(dirname "$0")/.." && pwd)
if grep -rnE '\bon[A-Z][A-Za-z]*: \{[^{}]*\}[[:space:]]*;' "$root/qml"; then
  echo "FAIL: block handler followed by ';' (put the handler on its own line)"; exit 1
fi
echo "ok: no block handler followed by ';'"
