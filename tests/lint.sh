#!/bin/sh
# Optional linters. Each runs only when installed; a missing tool is skipped, not a failure.
# Exit 1 if any installed linter reports a problem.
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 1
rc=0
if command -v ruff >/dev/null 2>&1; then
    echo "== ruff"; ruff check --select E9,F63,F7,F82 . || rc=1
else echo "== ruff: not installed, skipped"; fi
if command -v shellcheck >/dev/null 2>&1; then
    echo "== shellcheck"
    for f in tests/*.sh helpers/*.sh; do [ -f "$f" ] && { shellcheck -S warning "$f" || rc=1; }; done
else echo "== shellcheck: not installed, skipped"; fi
if command -v qmllint >/dev/null 2>&1; then
    echo "== qmllint (syntax errors only; shell imports may not resolve)"
    for f in qml/*.qml; do
        out=$(qmllint -I qml "$f" 2>&1) || true
        echo "$out" | grep -E "Error|error:" | grep -vE "module .* is not installed|Failed to import|Could not find|not found" && rc=1
    done
else echo "== qmllint: not installed, skipped"; fi
exit $rc
