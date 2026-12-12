#!/bin/bash
# The short cut for a social feed: it opens on the game changing the mouse and says at once what Rigset is; then the why, then the rest. reddit.sh MASTER.mp4 OUT.mp4
# Every piece starts and ends on a bar of music.py (2 s), so the beat does not jump.
set -eu
here=$(cd "$(dirname "$0")" && pwd); src=$1; out=$2; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --no-project --with numpy --with scipy python "$here/music.py" "$tmp/m.wav"
label() { uv run --no-project --with pillow python "$here/label.py" "$@"; }
label "$tmp/l0.png" 84 838 40 left "Rigset" "One panel for your whole desk."
cuts=(14.6:22.6 4.6:12.6 22.6:26.6 28.6:32.6 42.6:46.6 54.6:59); f=""; l=""; i=0
for c in "${cuts[@]}"; do a=${c%:*}; b=${c#*:}; d=$(awk "BEGIN{print $b-$a}"); e=$(awk "BEGIN{print $d-0.012}")
  f+="[0:v]trim=$a:$b,setpts=PTS-STARTPTS[v$i];[1:a]atrim=$a:$b,asetpts=PTS-STARTPTS,afade=t=in:d=0.008,afade=t=out:st=$e:d=0.012[a$i];"; l+="[v$i][a$i]"; i=$((i+1)); done
ffmpeg -nostdin -v error -y -i "$src" -i "$tmp/m.wav" -loop 1 -t 2.2 -i "$tmp/l0.png" -filter_complex "$f${l}concat=n=$i:v=1:a=1[c][a];[2:v]fps=60,format=rgba,fade=t=out:st=1.95:d=0.2:alpha=1[l0];[c][l0]overlay=eof_action=pass[v]" -map "[v]" -map "[a]" -r 60 -c:v libx264 -preset slow -crf 19 -pix_fmt yuv420p -c:a aac -b:a 256k -map_metadata -1 -movflags +faststart "$out"
