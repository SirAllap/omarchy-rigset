#!/bin/bash
# The short silent loops of the README, cut from the master film: loops.sh MASTER.mp4  ->  docs/media/loop-*.webp
# Every frame is stored whole (kmax=1): partial frames leave square blocks on a film this dark.
# The film has fine grain, which costs bytes and adds nothing at this size: it is smoothed first.
set -eu
here=$(cd "$(dirname "$0")" && pwd); out="$(cd "$here/../../.." && pwd)/docs/media"; src=$1; q=${Q:-58}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
one() {
  mkdir "$tmp/$1"
  ffmpeg -nostdin -v error -ss "$2" -to "$3" -i "$src" -vf "hqdn3d=3:2:6:6,fps=15,scale=800:-2:flags=lanczos" "$tmp/$1/%04d.png"
  python3 - "$out/loop-$1.webp" "$q" "$tmp/$1"/*.png <<'PY'
import sys
from PIL import Image
f = [Image.open(p).convert("RGB") for p in sys.argv[3:]]
f[0].save(sys.argv[1], save_all=True, append_images=f[1:], duration=67, loop=0, quality=int(sys.argv[2]), method=4, kmin=0, kmax=1)
PY
  echo "$1 $(stat -c %s "$out/loop-$1.webp")"
}
while read -r name a b; do one "$name" "$a" "$b" & done <<'LIST'
game 14.95 22.0
apps 22.95 26.7
mic 29.0 32.8
sound 35.4 40.4
theme 42.5 46.1
LIST
wait
