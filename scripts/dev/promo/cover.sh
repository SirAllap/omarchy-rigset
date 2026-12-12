#!/bin/bash
# The cover of the README and of the plugin store: cover.sh [OUT.png]  (default: preview.png in the repository root)
# cover/cover.html is the composition. panel.webp = the real panel with a game in front, game.webp = the invented game of the film.
set -eu
here=$(cd "$(dirname "$0")" && pwd); out=${1:-$(cd "$here/../../.." && pwd)/preview.png}
tmp=$(TMPDIR=/tmp mktemp -d); trap 'rm -rf "$tmp"' EXIT   # a short path: the browser keeps a socket in it
TMPDIR=$tmp timeout 60 chromium --headless=new --user-data-dir="$tmp/u" --no-first-run --allow-file-access-from-files --hide-scrollbars --force-device-scale-factor=1 --window-size=2560,1440 --virtual-time-budget=4000 --screenshot="$tmp/c.png" "file://$here/cover/cover.html" >/dev/null 2>&1
magick "$tmp/c.png" -resize 1920x1080 -strip "$out"
echo "$out $(stat -c %s "$out")"
