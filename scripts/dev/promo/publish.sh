#!/bin/bash
# Master film + its sound -> dist/rigset-promo.mp4 (git-ignored, about 25 MB; a smaller file shows blocks in the dark parts; attach it to a GitHub release)
# The README loops are made by loops.sh from the same master.
#   publish.sh MASTER.mp4        the sound is made here by music.py
set -eu
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd); film="$root/dist"; src=$1; mkdir -p "$film"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --no-project --with numpy --with scipy python "$here/music.py" "$tmp/music.wav"
v=(-c:v libx264 -preset veryslow -b:v 3300k -maxrate 12000k -bufsize 18000k -pix_fmt yuv420p -x264-params aq-mode=3:aq-strength=1.1:no-dct-decimate=1:deblock=-1,-1 -map_metadata -1)
ffmpeg -nostdin -v error -y -i "$src" "${v[@]}" -an -pass 1 -passlogfile "$tmp/p" -f null /dev/null
ffmpeg -nostdin -v error -y -i "$src" -i "$tmp/music.wav" -map 0:v -map 1:a "${v[@]}" -c:a aac -b:a 160k -shortest -pass 2 -passlogfile "$tmp/p" -movflags +faststart "$film/rigset-promo.mp4"
ls -la "$film" | awk '{print $5, $9}'
