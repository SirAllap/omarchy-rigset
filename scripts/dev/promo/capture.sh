#!/bin/bash
# Record the raw 4K beats of the promo on a HEADLESS output: the desk stays free, nothing of your screen can be in the frame.
# Needs Hyprland 0.57+ and wf-recorder (WF=/path/to/wf-recorder). Usage: capture.sh [OUTDIR=raw]; BEATS="game mic" records only those.
# The panel is scripts/dev/stage.py (the real plugin, every device a fake).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/raw}
wf=${WF:-wf-recorder}
mon=RIGPROMO
command -v "$wf" >/dev/null || { echo "need wf-recorder (WF=...)" >&2; exit 1; }
tmp=$(mktemp -d); stage=""; rec=""; made=""
hl() { local r; r=$(hyprctl "$@"); [ "$r" = ok ] || { echo "hyprctl $*: $r" >&2; return 1; }; }
cleanup() {
  trap - EXIT INT TERM
  [ -z "$rec" ] || kill -INT "$rec" 2>/dev/null || true
  [ -z "$stage" ] || { kill "$stage" 2>/dev/null || true; wait "$stage" 2>/dev/null || true; }
  hyprctl eval 'hl.window_rule({ name = "rigpromo", enabled = false })' >/dev/null 2>&1 || true
  [ -z "$made" ] || hyprctl output remove "$mon" >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT INT TERM

hl eval "hl.monitor({ output = \"$mon\", mode = \"3840x2160@60\", position = \"12000x0\", scale = 1 })"   # far away: the pointer cannot cross into it
hl output create headless "$mon"; made=1; sleep 1
id=$(hyprctl monitors -j | jq -r --arg m "$mon" '.[] | select(.name == $m) | .activeWorkspace.id')
hl eval "hl.window_rule({ name = \"rigpromo\", match = { title = \"^Rigset stage\$\" }, workspace = \"$id silent\", no_initial_focus = true })"

python3 "$here/../stage.py" --capture > "$tmp/stage.log" 2>&1 & stage=$!
for _ in $(seq 1 120); do grep -q '^READY' "$tmp/stage.log" && break; kill -0 "$stage" 2>/dev/null || { cat "$tmp/stage.log" >&2; exit 1; }; sleep 0.5; done
ready=$(grep '^READY' "$tmp/stage.log"); echo "$ready"
get() { sed -n "s/.* $1=\([^ ]*\).*/\1/p" <<< "$ready "; }
pid=$(get pid); game=$(get game); apps=$(get apps); mic=$(get mic); mx=$(get mx); hp=$(get hp); bc=$(get bc)
ipc() { quickshell ipc --pid "$pid" call "$@" >/dev/null 2>&1 || echo "ipc $* failed" >&2; }
panel() { ipc io.github.sirallap.rigset "$@"; }
ctl() { ipc rigset.stage "$@"; }
addr=$(hyprctl clients -j | jq -r '[.[] | select(.title == "Rigset stage")][0].address')
hl dispatch "hl.dsp.window.move({ workspace = \"$id\", follow = false, window = \"address:$addr\" })" || true
hl dispatch "hl.dsp.window.fullscreen({ mode = \"fullscreen\", action = \"set\", window = \"address:$addr\" })"
sleep 2
hyprctl clients -j | jq -c --arg a "$addr" '.[] | select(.address == $a) | [.monitor, .workspace.name, .size, .fullscreen]'
if [ -n "${PROBE:-}" ]; then grim -o "$mon" "$PROBE"; exit 0; fi

mkdir -p "$out"
beats=""
clip() {   # clip NAME SECONDS: start the recorder; the beat's own commands run beside it
  "$wf" -y -o "$mon" ${WFENC:--c h264_vaapi -d /dev/dri/renderD128 -p qp=16} -f "$out/$1.mp4" >"$tmp/wf.log" 2>&1 & rec=$!
  sleep 0.7
}
cut_() { kill -INT "$rec"; wait "$rec" 2>/dev/null || true; rec=""; beats="$beats $1"; echo "clip $1 $(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out/$1.mp4")"; }
page() { panel device "$1"; sleep 0.8; [ -z "${2:-}" ] || { panel tab "$2"; sleep 0.8; }; sleep 0.8; }

b_all()     { page all; clip all; sleep 5; cut_ all; }
b_game()    { page prox 1; ctl focus orbitterm Terminal; sleep 1; clip game; sleep 1.6; ctl focus "$game" Rigset; sleep 3.6; ctl focus orbitterm Terminal; sleep 6.5; cut_ game; }   # an app with no rule: back to Desktop
b_modes()   { page prox 1; clip modes; for n in 2 3 4 1; do panel profile "$n"; sleep 1.5; done; cut_ modes; }
b_mic()     { page "$mic" 1; clip mic; sleep 2.4; ctl focus shout x; sleep 5; cut_ mic; ctl focusclear; }
b_eq()      { page "$hp" 1; clip eq; sleep 0.6; for e in bass treble vocal excited bright; do ctl eq "$e"; sleep 1.0; done; cut_ eq; }
b_codec()   { page "$hp" 3; clip codec; sleep 2.5; cut_ codec; }
b_mxcode()  { ctl focus "${apps%%,*}" Notes; page "$mx" 1; clip mxcode; sleep 2.4; cut_ mxcode; }
b_mxweb()   { page all; ctl focus "${apps##*,}" Browser; page "$mx" 1; clip mxweb; sleep 2.4; cut_ mxweb; }
b_keys()    { ctl focusclear; ctl bctheme 5b8cff; page "$bc" 1; clip keys; sleep 0.8; for c in a78bfa ff5f8f ff9f43 3ddc97 5b8cff; do ctl bctheme "$c"; sleep 1.0; done; cut_ keys; }
b_monitor() { page monitor; clip monitor; sleep 3; cut_ monitor; }
for b in ${BEATS:-all game modes mic eq codec mxcode mxweb keys monitor}; do "b_$b"; done

# keep the panel only (its box on a 4K output), right colour range, a keyframe every 15 frames so a renderer can seek
for b in $beats; do
  ffmpeg -nostdin -v error -y -i "$out/$b.mp4" -c copy -bsf:v h264_metadata=video_full_range_flag=1:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1 "$tmp/r.mp4"   # the GPU encoder writes full range without a tag
  ffmpeg -nostdin -v error -y -i "$tmp/r.mp4" -vf "crop=2680:1910:578:122,scale=in_range=pc:out_range=tv,fps=60" -c:v libx264 -preset fast -crf 13 -g 15 -bf 0 -pix_fmt yuv420p -color_range tv -colorspace bt709 "$tmp/p.mp4"
  mv "$tmp/p.mp4" "$out/$b.mp4"
done
for b in $(cd "$out" && ls *.mp4 | sed 's/\.mp4$//'); do printf '%s %s\n' "$b" "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out/$b.mp4")"; done |
  jq -Rn '{fps: 60, beats: [inputs | split(" ") | {name: .[0], file: (.[0] + ".mp4"), duration: (.[1] | tonumber)}]}' > "$out/beats.json"
echo "done: $out"
