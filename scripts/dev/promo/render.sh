#!/bin/bash
# Safe Remotion render for the promo. One scene at a time while iterating.
#   render.sh still FRAME [OUT.png]        one frame (cheap look check)
#   render.sh clip START END OUT.mp4       a frame range
#   render.sh full [OUT.mp4]               the whole film (default out/rigset-promo.mp4)
# Limits (an OOM-kill taught these): 4 Chrome workers, 12 GB cap for the whole process tree. GL: the real GPU (angle-egl); PROMO_GL=swangle = software, very slow.
set -eu
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
[ -d public/raw ] || bash prep.sh
common=(--browser-executable=/usr/bin/chromium --gl="${PROMO_GL:-angle-egl}" --log=warn --timeout=180000)
vid=(--offthreadvideo-cache-size-in-bytes=700000000 --x264-preset=medium)
# systemd-run cap when a user bus exists; else a watchdog that kills the whole process group above 8 GB RSS
run() {
  if systemd-run --user --scope -q -p MemoryMax=12G true 2>/dev/null; then
    systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 -- npx remotion "$@"; return
  fi
  setsid npx remotion "$@" & local pid=$! rc=0
  ( while kill -0 "$pid" 2>/dev/null; do
      kb=$(ps -o rss= -g "$pid" 2>/dev/null | awk '{s+=$1} END {print s+0}')
      if [ "$kb" -gt 12582912 ]; then echo "render.sh: >12 GB, killing" >&2; kill -TERM -- "-$pid" 2>/dev/null; sleep 2; kill -KILL -- "-$pid" 2>/dev/null; break; fi
      sleep 1
    done ) & local w=$!
  wait "$pid" || rc=$?; kill "$w" 2>/dev/null || true; return "$rc"
}
mkdir -p out
case "${1:-full}" in
  still) run still src/index.ts Promo "${3:-out/still-$2.png}" --frame="$2" "${common[@]}" ;;
  clip) run render src/index.ts Promo "$4" --frames="$2-$3" --concurrency="${PROMO_CONC:-4}" "${common[@]}" "${vid[@]}" --crf=14 ;;
  full) # in parts of 10 s: the frame cache starts empty each time, so the memory stays flat
    out=${2:-out/rigset-promo.mp4}; parts=$(mktemp -d); n=$(grep -oP 'END = \K[0-9.]+' src/film.ts | awk '{ printf "%d", $1 * 60 }')
    npx remotion bundle src/index.ts --out-dir "$parts/bundle" --log=error >/dev/null
    for ((a = 0, i = 10; a < n; a += 600, i++)); do b=$((a + 599 < n ? a + 599 : n - 1)); run render "$parts/bundle" Promo "$parts/p$i.mp4" --frames="$a-$b" --concurrency="${PROMO_CONC:-4}" "${common[@]}" "${vid[@]}" --crf=12; echo "file 'p$i.mp4'" >> "$parts/list"; done
    ffmpeg -nostdin -v error -y -f concat -i "$parts/list" -c copy -movflags +faststart "$out"; rm -rf "$parts" ;;
  *) echo "usage: render.sh still N [png] | clip A B out.mp4 | full [out.mp4]" >&2; exit 1 ;;
esac
