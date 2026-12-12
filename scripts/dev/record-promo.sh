#!/bin/bash
# Record the ~60 s Rigset promo: docs/media/rigset-promo.mp4 (1080p, 60 fps) and a short docs/media/rigset-promo.gif (beats 2, 3 and 7).
# You run this on the live desktop. Default mode records ONLY the panel's rectangle. --stage records the whole stage output (see below).
# It sends view commands only (open, device, tab, close). It never sends anything that writes to a device.
# Look: cards are drawn by ffmpeg in the Rigset art style (dark base, the glow and the stipple texture from assets/, accent colours of the logo,
# a slow zoompan on every card and live segment). Every segment joins the next one with an xfade crossfade, never a hard cut. No audio.
# Story (<= 65 s): every device wants its own app (cascade of the device art, labels, no brands) -> one panel -> the device art montage in mode colours
# -> game round trip (card, throwaway window, PRO X switches, card, window gone, back to Desktop) -> Yeti -> XM4 EQ and codec -> MX Master (DPI, then
# the Apps tab: two per-app rules and a focus switch) -> BCORNE (keys page lit in Static, theme colour) -> built for my desk (the All page foot: the
# "Detected, not supported yet" row and Request support) -> wire your device -> end card. Every live beat follows its own card. The art beats are drawn from assets/art with ffmpeg: no live screen.
# View only: the shell gets open, close, device and tab. The EQ preset and the codec are never changed (the IPC has no verb for them).
# The "game" beat reads the PRO X per-app rules the panel already saved (settings.json "apps" in the plugin state dir),
# picks one enabled rule whose class no BCORNE/MX rule in apps.json also matches, and opens a throwaway empty foot (or kitty) window
# with that class for ~4 s, so the panel's own focus watcher switches the profile and back. It writes no rule and no apps.json
# (both are only read). With no usable rule it shows the app-rules page instead and prints why.
# Usage: record-promo.sh [--region WxH+X+Y]    (default: the panel's layer-shell rectangle from hyprctl)
#        record-promo.sh --stage   the panel on a STAGE, not your shell: scripts/dev/stage.py runs the whole plugin in its own window on the
#                      real GPU, with every registered device present in fake helpers (PRO X with four modes and a per-app rule for a made-up game,
#                      MX Master with two per-app rules (a code editor, a browser), XM4 with a rich EQ and a codec row, a Yeti with a moving auto-level meter,
#                      BCORNE in Static, Q3, MPG, FreeBuds, ATH, and one detected unsupported USB pad on the All page foot).
#                      The story is driven through that instance's own IPC (open, close, device and tab), nothing reaches a device or the live shell,
#                      and in this mode the XM4 beat also switches the EQ preset, on the fake headset only.
#                      Capture design: do-not-disturb on; the stage window goes to its own special workspace on RIG_MONITOR (default DP-3), FULLSCREEN
#                      (it covers the bar and everything else); the recorder takes the whole output (gpu-screen-recorder -w DP-3, no region maths);
#                      before it starts and before every beat scripts/dev/stage_guard.py checks that the focused window is the stage (pid and title)
#                      and aborts if not, so your screen is never recorded; before each beat the script waits until the stage has drawn the
#                      target page (IPC rigset.stage ready). The trap restores fullscreen, the workspace, the focus and do-not-disturb.
#        record-promo.sh --stage --raw DIR   the same stage run, but ONLY the live beats: one clean clip per beat (DIR/NAME.mp4, the whole stage output, 60 fps) and DIR/beats.json
#                      (name, file, start, end, duration in seconds, plus the foot row box as fractions). No cards, no art, no ffmpeg compositing:
#                      the composition lives in scripts/dev/promo (Remotion, dev only), which reads DIR.
#        record-promo.sh --cards DIR [PANEL.png]   no recording, no panel: writes one frame per card (and one live frame from PANEL.png) to DIR
# Env:   RIG_MONITOR  output to record in --stage mode (default: DP-3)
#        RIG_MIC_ID  Yeti device id (default: yeti), RIG_MX_ID (mx-master), RIG_BC_ID (dh747-bcorne), RIG_HP_ID (xm4; ath-m50x for the ATH)
#        RIG_APPS_TAB  tab number of "Profiles & Games" (CardView tabs[2], IPC tab is 1-based; default: 3)
#        RIG_MASK  boxes x:y:w:h as fractions of the clip (the whole frame in --stage; space separated) painted over the game segment, to hide the
#                  game's name and icon the panel prints there (default: none; set it after a look at the live run)
#        RIG_FONT  font file for the cards (default: the Omarchy font), RIG_ACCENT  accent as RRGGBB (default: 9fb2ff, the logo)
#        RIG_FPS  recorder frame rate (default: 60)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
out="$root/docs/media"
mic=${RIG_MIC_ID:-yeti}
mx=${RIG_MX_ID:-mx-master}
bcorne=${RIG_BC_ID:-dh747-bcorne}
hp=${RIG_HP_ID:-xm4}
mon=${RIG_MONITOR:-DP-3}
ws=rigstage                      # the dedicated special workspace of the stage (special:rigstage)
apps_tab=${RIG_APPS_TAB:-3}
fps=${RIG_FPS:-60}
stage=""; stage_py=""; stage_pid=""; stage_game=""; stage_apps="orbitedit,orbitweb"; stage_moved=""; stage_a=""; prev_win=""; dnd_was=""; dnd_set=
shell() { if [ -n "$stage" ]; then quickshell ipc --pid "$stage_pid" call io.github.sirallap.rigset "$@"; else omarchy-shell io.github.sirallap.rigset "$@"; fi; }
stagectl() { quickshell ipc --pid "$stage_pid" call rigset.stage "$@"; }   # the stage's own extras (fake XM4 EQ preset, a PNG of the panel)
now() { date +%s.%N; }

region=""; preview=""; panel_img=""; raw=""; foot_l=0.12; foot_r=0.86; foot_cy=0.90
while [ $# -gt 0 ]; do
  case "$1" in
    --stage) stage=1; shift ;;
    --raw) raw=${2:?"--raw needs a folder"}; shift 2 ;;              # only with --stage
    --region) region=${2:?"--region needs WxH+X+Y"}; shift 2 ;;     # (not used with --stage: the whole output is recorded)
    --cards) preview=${2:?"--cards needs a folder"}; panel_img=${3:-}; shift $# ;;
    *) echo "unknown argument: $1" >&2; exit 1 ;;
  esac
done
[ -z "$raw" ] || [ -n "$stage" ] || { echo "--raw needs --stage" >&2; exit 1; }
need="ffmpeg ffprobe"
if [ -n "$stage" ]; then need="python3 quickshell hyprctl jq omarchy-shell gpu-screen-recorder $need"
elif [ -z "$preview" ]; then need="omarchy-shell gpu-screen-recorder $need"; fi
for c in $need; do
  command -v "$c" >/dev/null 2>&1 || { echo "missing: $c" >&2; exit 1; }
done

tmp=$(mktemp -d)
rec=""
game=""
# hy VERB ARG: the only compositor writes of --stage: focusmonitor, movetoworkspacesilent, togglespecialworkspace, focuswindow, fullscreen.
# Every window dispatch names its window ("address:0x.." or "pid:N"); none falls back to the active window (that once fullscreened your own
# window). fullscreen is `fullscreen set|unset SELECTOR`, never a toggle. Hyprland 0.57+ takes a Lua expression in `hyprctl dispatch`; older ones
# take "verb arg". Detected once (the probe only runs `true`). hyprctl exits 0 and may print "ok" plus "warning:" lines, or "error: ...":
# anything but exactly "ok" is a failure and is loud.
hy_lua=""
hy_sel_ok() { [[ "$1" =~ ^(address:0x[0-9a-fA-F]+|pid:[0-9]+)$ ]] || { echo "hy: refusing a dispatch without an explicit window selector: '$1'" >&2; return 1; }; }
hy_send() {
  local out; out=$(hyprctl dispatch "$@" 2>&1) || { echo "hyprctl dispatch $*: $out" >&2; return 1; }
  [ "$out" = ok ] || { echo "hyprctl dispatch $*: $out" >&2; return 1; }
}
hy() {
  local verb=$1 sel=""
  case "$verb" in
    focuswindow) sel=$2 ;;
    movetoworkspacesilent) sel=${2#*,} ;;
    fullscreen) sel=${3:-} ;;
  esac
  case "$verb" in focuswindow|movetoworkspacesilent|fullscreen) hy_sel_ok "$sel" || return 1 ;; esac
  if [ "$verb" = fullscreen ]; then case "$2" in set|unset) ;; *) echo "hy: fullscreen takes set|unset, not '$2'" >&2; return 1 ;; esac; fi
  if [ -z "$hy_lua" ]; then
    if [ "$(hyprctl dispatch 'hl.dsp.exec_cmd("true")' 2>&1)" = ok ]; then hy_lua=1; else hy_lua=0; fi
  fi
  if [ "$hy_lua" = 0 ]; then   # old form: fullscreenstate only acts on the active window, so focus the named one first
    if [ "$verb" = fullscreen ]; then
      hy_send focuswindow "$sel" || return 1
      if [ "$2" = set ]; then hy_send fullscreenstate 2 2; else hy_send fullscreenstate 0 0; fi
    else hy_send "$@"; fi
    return
  fi
  local expr
  case "$verb" in
    focusmonitor)           expr="hl.dsp.focus({ monitor = \"$2\" })" ;;
    focuswindow)            expr="hl.dsp.focus({ window = \"$2\" })" ;;
    movetoworkspacesilent)  expr="hl.dsp.window.move({ workspace = \"${2%%,*}\", follow = false, window = \"${2#*,}\" })" ;;
    togglespecialworkspace) expr="hl.dsp.workspace.toggle_special(\"$2\")" ;;
    fullscreen)             expr="hl.dsp.window.fullscreen({ mode = \"fullscreen\", action = \"$2\", window = \"$3\" })" ;;
    *) echo "hy: no Lua form for '$verb'" >&2; return 1 ;;
  esac
  hy_send "$expr"
}
# stage_fs ADDR: is it on special:$ws and fullscreen (state 2)
# stage_addr: poll up to 10 s for the client titled exactly "Rigset stage" under stage_pid or one of its descendants (stage_find.py lists the tree on failure)
stage_addr() { python3 -I "$here/stage_find.py" "$stage_pid" --timeout 10; }
stage_fs() { hyprctl -j clients | jq -e --arg a "$1" --arg w "special:$ws" '.[] | select(.address == $a and .workspace.name == $w and .fullscreen == 2)' >/dev/null 2>&1; }
guard() {   # guard [EXTRA_PID]: abort unless the focused window is the stage (or our own throwaway window) and the stage is fullscreen on its workspace
  [ -n "$stage" ] || return 0
  python3 -I "$here/stage_guard.py" "$stage_pid" --address "$stage_a" --extra "${1:-}" --monitor "$mon" --workspace "special:$ws" >/dev/null || {
    echo "ABORT: not recording, the stage is not the focused fullscreen window on $mon" >&2; exit 1; }
}
cleanup() {
  trap - EXIT INT TERM
  [ -z "$game" ] || kill "$game" 2>/dev/null || true
  [ -z "$rec" ] || { kill -INT "$rec" 2>/dev/null && wait "$rec" 2>/dev/null; } || true
  [ -n "$preview" ] || shell close >/dev/null 2>&1 || true
  if [ -n "$stage_moved" ]; then   # give the desk back: fullscreen off, the stage workspace hidden, the focus, do-not-disturb
    [ -z "$stage_a" ] || ! stage_fs "$stage_a" || hy fullscreen unset "address:$stage_a" || true   # only ever the stage's own address
  fi
  [ -z "$stage_py" ] || { kill "$stage_py" 2>/dev/null && wait "$stage_py" 2>/dev/null; } || true   # stage.py stops its quickshell and removes its temp tree
  if [ -n "$stage_moved" ]; then
    [ "$(hyprctl -j monitors | jq -r --arg m "$mon" '.[] | select(.name == $m) | .specialWorkspace.name')" != "special:$ws" ] || hy togglespecialworkspace "$ws" || true
    [ -z "$prev_win" ] || hy focuswindow "address:$prev_win" || true
  fi
  [ -z "$dnd_set" ] || omarchy-shell notifications setDnd off >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# the stage: the plugin in its own window with fake devices (scripts/dev/stage.py prints one READY line when the window can be opened)
if [ -n "$stage" ] && [ -z "$preview" ]; then
  python3 "$here/stage.py" --capture > "$tmp/stage.out" 2> "$tmp/stage.err" &
  stage_py=$!
  for _ in $(seq 1 120); do
    grep -q '^READY ' "$tmp/stage.out" 2>/dev/null && break
    kill -0 "$stage_py" 2>/dev/null || { echo "stage ended early:" >&2; tail -n 15 "$tmp/stage.err" >&2; exit 1; }
    sleep 1
  done
  ready=$(grep '^READY ' "$tmp/stage.out" | tail -n 1) || { echo "stage was not ready in 2 minutes" >&2; exit 1; }
  for kv in $ready; do
    case "$kv" in
      pid=*) stage_pid=${kv#pid=} ;;
      game=*) stage_game=${kv#game=} ;;
      apps=*) stage_apps=${kv#apps=} ;;
      mic=*) mic=${RIG_MIC_ID:-${kv#mic=}} ;;
      mx=*) mx=${RIG_MX_ID:-${kv#mx=}} ;;
      hp=*) hp=${RIG_HP_ID:-${kv#hp=}} ;;
      bc=*) bcorne=${RIG_BC_ID:-${kv#bc=}} ;;
    esac
  done
fi

# card font and accent colour (Rigset look: dark base, accent of the logo)
font=${RIG_FONT:-}
if [ -z "$font" ]; then
  fam=$(omarchy-font-current 2>/dev/null || echo sans)
  font=$(fc-match -f '%{file}' "$fam" 2>/dev/null || true)
fi
[ -f "$font" ] || { echo "no font file; set RIG_FONT" >&2; exit 1; }
accent=${RIG_ACCENT:-9fb2ff}
glow_mix="rr=0.455:gg=0.38:bb=1:aa=0.30"      # the violet end of the logo gradient (7461ff), tinted onto the white glow asset

# the game beat: one existing PRO X rule (read only), else "" and a printed reason
state="${XDG_STATE_HOME:-$HOME/.local/state}/io.github.sirallap.rigset"
game_class=""
if [ -n "$stage" ]; then
  game_class=${stage_game:-}     # a made-up game with a rule in the stage's own settings: no real rule can match its window
elif [ -z "$preview" ]; then
  why="need jq and foot or kitty (a terminal that takes any window class)"
  if command -v jq >/dev/null 2>&1 && { command -v foot || command -v kitty; } >/dev/null 2>&1; then
    why="no PRO X rule in $state/settings.json"
    [ -f "$state/apps.json" ] && others=$(jq -c '[.. | objects | select(has("match") and (.enabled != false)) | .match | strings]' "$state/apps.json" 2>/dev/null) || others="[]"
    game_class=$(jq -r --argjson o "${others:-[]}" '
        [.apps // [] | to_entries[] | select(.value.enabled and ((.value.match // "") | test("^[A-Za-z0-9_.-]+$")))] as $r
        | [$r[] | .key as $k | (.value.match | ascii_downcase) as $c
            | select(([$r[] | select(.key < $k) | .value.match | ascii_downcase | . as $m | select($c | contains($m))] | length) == 0)
            | select(([$o[] | . as $re | select($c | test($re; "i"))] | length) == 0) | $c] | first // empty' "$state/settings.json" 2>/dev/null) || game_class=""
    [ -n "$game_class" ] || why="every PRO X rule is missing, disabled, odd, or also matched by a BCORNE/MX rule"
  fi
  [ -n "$game_class" ] || echo "game beat: app-rules page only ($why)" >&2
fi

# ---- drawing (no panel needed) -------------------------------------------------------------------------------------------------------
# canvas is drawn at 3840x2160 and zoompan brings it down to 1920x1080, so the slow zoom does not jitter
cw=3840; ch=2160
enc=(-c:v libx264 -crf 12 -preset veryfast -pix_fmt yuv420p -r 60 -an)
zoom="zoompan=z='min(1+0.00028*on,1.09)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=60"

# one still background: dark base, the tinted glow, the stipple texture of the art (assets/dither.png tiled), a soft vignette
ffmpeg -v error -y -f lavfi -i "color=c=0x0e0e14:s=${cw}x${ch}" -loop 1 -i "$root/assets/glow.png" -loop 1 -i "$root/assets/dither.png" \
  -filter_complex "[1:v]format=rgba,scale=2800:2800,colorchannelmixer=${glow_mix}[g];
    [2:v]format=rgba,tile=15x9,crop=$cw:$ch,colorchannelmixer=aa=2,colorchannelmixer=aa=2[d];
    [0:v]format=rgba[b];[b][g]overlay=x=(W-w)/2:y=(H-h)/2-260[bg1];[bg1][d]overlay,vignette=angle=0.5,format=rgb24" \
  -frames:v 1 "$tmp/bg.png"

card() {   # card NAME SECONDS "big line" ["small accent line"]: art background, text, accent bar, slow zoom
  local name=$1 d=$2 big=$3 small=${4:-} fs=150 dy=0
  printf '%s' "$big" > "$tmp/$name.1.txt"
  local vf="drawtext=fontfile='$font':textfile='$tmp/$name.1.txt':fontcolor=0xf6f6fa:fontsize=$fs:x=(w-text_w)/2:y=(h-text_h)/2"
  if [ -n "$small" ]; then
    printf '%s' "$small" > "$tmp/$name.2.txt"
    dy=70
    vf="drawtext=fontfile='$font':textfile='$tmp/$name.1.txt':fontcolor=0xf6f6fa:fontsize=$((fs * 3 / 2)):x=(w-text_w)/2:y=(h-text_h)/2-$dy"
    vf="$vf,drawtext=fontfile='$font':textfile='$tmp/$name.2.txt':fontcolor=0x$accent:fontsize=$((fs / 2)):x=(w-text_w)/2:y=(h/2)+$((dy + 110))"
  else
    vf="$vf,drawbox=x=(iw-300)/2:y=ih*0.62:w=300:h=10:color=0x$accent:t=fill"
  fi
  ffmpeg -v error -y -loop 1 -framerate 60 -t "$d" -i "$tmp/bg.png" -vf "$vf,$zoom,format=yuv420p" "${enc[@]}" "$tmp/$name.mp4"
}

# live frame: the panel (scaled to fit, lanczos) over the background with a soft shadow, same slow zoom. $1 = mask filters, rest = input args
live() {   # live NAME MASK -- input args for the panel video/image (to stdout of ffmpeg: file tmp/NAME.mp4)
  local name=$1 mask=$2; shift 2
  ffmpeg -v error -y -loop 1 -framerate 60 -i "$tmp/bg.png" "$@" -filter_complex "
    [1:v]fps=60,${mask}scale=3000:1700:force_original_aspect_ratio=decrease:flags=lanczos,format=rgba,split[p][s];
    [s]drawbox=x=0:y=0:w=iw:h=ih:color=black@0.6:t=fill,pad=iw+240:ih+240:120:120:color=black@0,gblur=sigma=40[sh];
    [0:v][sh]overlay=x=(W-w)/2:y=(H-h)/2+30:format=auto:shortest=1[b];
    [b][p]overlay=x=(W-w)/2:y=(H-h)/2:format=auto:shortest=1,$zoom,format=yuv420p" "${enc[@]}" "$tmp/$name.mp4"
}

# the All page foot: foot_zoom LEFT RIGHT CY prints the zoompan filter. Fixed 2.0x zoom (a box of half the frame each way), vertically centred on CY (clamped so the box stays
# inside the frame), box left = LEFT at the start, panning smoothly right to box right = RIGHT over 150 frames (2.5 s); ease in 0.4 s from frame 20, pan from 44, ease out 0.6 s from 200 (240 frames)
foot_zoom() {
  awk -v l="$1" -v r="$2" -v cy="$3" 'BEGIN {
    z = 2.0; bw = 1 / z
    l1 = r - bw; if (l1 < l) l1 = l; if (l1 > 1 - bw) l1 = 1 - bw; if (l > 1 - bw) l = 1 - bw; if (l < 0) l = 0
    y0 = cy - bw / 2; if (y0 > 1 - bw) y0 = 1 - bw; if (y0 < 0) y0 = 0
    k = "(st(1,min(max((on-20)/24,0),1))*ld(1)*(3-2*ld(1))-st(2,min(max((on-200)/36,0),1))*ld(2)*(3-2*ld(2)))"
    p = "(st(3,min(max((on-44)/150,0),1))*ld(3)*(3-2*ld(3)))"
    printf "zoompan=z='"'"'1+%.4f*%s'"'"':x='"'"'min(max(iw*(%.4f+%.4f*%s)*%s,0),iw-iw/zoom)'"'"':y='"'"'min(max(ih*%.4f*%s,0),ih-ih/zoom)'"'"':d=1:s=1920x1080:fps=60", z - 1, k, l, l1 - l, p, k, y0, k
  }'
}
# stage: the measured fractions of the recorded All shot are the default (foot row text baseline y=0.914, text from x=0.16, Request support ends x=0.83): box left 0.12 -> right 0.86,
# centred on y=0.90. The stage `footrect` is only an override, used when it answers a visible rect inside the frame. The page may still be loading: poll up to 3 s.
foot_box() {
  local fr="" fx fy fw fh i l=0.12 r=0.86 cy=0.90
  for i in 1 2 3 4 5 6; do
    fr=$(stagectl footrect 2>&1) || fr="no foot row"
    [[ "$fr" == *"vis=1"* ]] && break
    sleep 0.5
  done
  echo "foot row: $fr"
  fx=$(sed -n 's/.*x=\([0-9.]*\) .*/\1/p' <<< "$fr"); fy=$(sed -n 's/.* y=\([0-9.]*\) .*/\1/p' <<< "$fr")
  fw=$(sed -n 's/.* w=\([0-9.]*\) .*/\1/p' <<< "$fr"); fh=$(sed -n 's/.* h=\([0-9.]*\) .*/\1/p' <<< "$fr")
  if [ -n "$fx" ] && [ -n "$fy" ] && [ -n "$fw" ] && [ -n "$fh" ] && [[ "$fr" == *"vis=1"* ]] && awk -v y="$fy" -v h="$fh" 'BEGIN { exit !(y + h <= 1.0 && y >= 0) }'; then
    read -r l r cy < <(awk -v x="$fx" -v y="$fy" -v w="$fw" -v h="$fh" 'BEGIN { printf "%.4f %.4f %.4f\n", x - 0.04, x + w + 0.03, y + h / 2 }')
  else
    echo "foot row: no usable rect ($fr); using the measured default box (left $l, right $r, centre y $cy)" >&2
  fi
  foot_l=$l; foot_r=$r; foot_cy=$cy
  zoom_foot=$(foot_zoom "$l" "$r" "$cy")
}
live_full() {   # live_full NAME MASK ZOOM -- input args: the stage output is already a 16:9 frame (panel centred on the Rigset dark background), so it fills the frame
  local name=$1 mask=$2 lz=$3; shift 3
  ffmpeg -v error -y "$@" -vf "fps=60,${mask}scale=${cw}:${ch}:flags=lanczos,$lz,format=yuv420p" "${enc[@]}" "$tmp/$name.mp4"
}

join() {   # join OUT CRF IN...: xfade every neighbour, fade in at the start and out at the end
  local o=$1 q=$2 n i inputs=() dur=() fc="" prev="[0:v]" acc xf f off names=()
  shift 2
  n=$#
  for f in "$@"; do names+=("$(basename "$f" .mp4)"); inputs+=(-i "$f"); dur+=("$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")"); done
  acc=${dur[0]}
  for ((i = 1; i < n; i++)); do
    xf=0.25                                                       # card <-> live (and card <-> card): a short fade, the text never sits over the live UI
    case "${names[i - 1]} ${names[i]}" in a[0-9]\ a[0-9]) xf=0.5;; esac   # art <-> art in the montage: the soft crossfade
    off=$(awk -v a="$acc" -v x="$xf" 'BEGIN { printf "%.3f", a - x }')
    fc="$fc${prev}[${i}:v]xfade=transition=fade:duration=$xf:offset=${off}[v${i}];"
    prev="[v${i}]"
    acc=$(awk -v o="$off" -v d="${dur[$i]}" 'BEGIN { printf "%.3f", o + d }')
  done
  fc="$fc${prev}fade=t=in:st=0:d=0.8,fade=t=out:st=$(awk -v a="$acc" 'BEGIN { printf "%.3f", a - 1.2 }'):d=1.2,format=yuv420p[vout]"
  ffmpeg -v error -y "${inputs[@]}" -filter_complex "$fc" -map "[vout]" -c:v libx264 -crf "$q" -preset slow -maxrate 6M -bufsize 12M -pix_fmt yuv420p -r 60 -an -movflags +faststart "$o"
}

# the cards, in story order (the live segment of a beat follows its card)
make_cards() {
  card c1 1.8 "Every device wants its own app."
  card c2 1.8 "Rigset puts them all in one panel."
  card cg1 1.6 "Open the game..."
  card cg2 1.6 "...ready to play."
  card cy 1.6 "My mic never clips."
  card cx 1.8 "Headphones and EQ, same place."
  card cm 1.6 "When I work, it knows too."
  card ck 1.6 "My keyboard wears my theme."
  card c9 2.4 "Built for my desk." "Open for yours."
  card c10 2.2 "Wire your device." "Send a PR."
  card c11 2.6 "Rigset" "an Omarchy plugin  ·  MIT"
}

# the cascade: every device art pops in, fast, with a generic label (no brand, no vendor app name), and stays: 10 apps for 10 devices
arts=(yeti-art prox-art mx-art mxkeys-art q3-art bcorne-art monitor-art xm4-art ath-art huawei-art)
labels=("mic app" "mouse app" "" "keyboard app" "" "" "monitor app" "headphones app" "" "earbuds app")   # each kind is labelled once; "" = same kind as the one before
cascade() {
  local args=(-loop 1 -framerate 60 -t 4.4 -i "$tmp/bg.png") fc="" i cx cy t prev="[0:v]"
  for ((i = 0; i < 10; i++)); do args+=(-loop 1 -framerate 60 -i "$root/assets/art/${arts[$i]}.png"); done
  for ((i = 0; i < 10; i++)); do
    cx=$((170 + (i % 5) * 700)); cy=$((230 + (i / 5) * 960))
    t=$(awk -v i="$i" 'BEGIN { printf "%.2f", 0.3 + i * 0.34 }')
    fc="${fc}[$((i + 1)):v]format=rgba,scale=640:700:force_original_aspect_ratio=decrease:flags=lanczos,fade=t=in:st=$t:d=0.35:alpha=1[a${i}];"
    fc="${fc}${prev}[a${i}]overlay=x=$cx+(640-w)/2:y=$cy+(700-h)/2:format=auto:shortest=1[m${i}];"
    if [ -n "${labels[$i]}" ]; then
      printf '%s' "${labels[$i]}" > "$tmp/lab$i.txt"
      fc="${fc}[m${i}]drawtext=fontfile='$font':textfile='$tmp/lab$i.txt':fontcolor=0x$accent:fontsize=64:x=$cx+(640-text_w)/2:y=$((cy + 740)):alpha='min(1,max(0,(t-$t)/0.35))'[l${i}];"
    else
      fc="${fc}[m${i}]null[l${i}];"
    fi
    prev="[l${i}]"
  done
  ffmpeg -v error -y "${args[@]}" -filter_complex "${fc}${prev}$zoom,format=yuv420p[o]" -map "[o]" "${enc[@]}" "$tmp/cascade.mp4"
}

# one device art, large, in its mode colour, slow zoom and drift over the stipple background
artshot() {   # artshot NAME SECONDS ART RRGGBB
  local name=$1 d=$2 art=$3 hex=$4 mix
  mix=$(awk -v h="$hex" 'BEGIN { r = strtonum("0x" substr(h, 1, 2)); g = strtonum("0x" substr(h, 3, 2)); b = strtonum("0x" substr(h, 5, 2)); printf "rr=%.3f:gg=%.3f:bb=%.3f:aa=0.60", r / 255, g / 255, b / 255 }')
  ffmpeg -v error -y -loop 1 -framerate 60 -t "$d" -i "$tmp/bg.png" -loop 1 -framerate 60 -i "$root/assets/glow.png" -loop 1 -framerate 60 -i "$root/assets/art/$art.png" -filter_complex "
    [1:v]format=rgba,scale=2600:2600,colorchannelmixer=${mix}[g];
    [2:v]format=rgba,scale=3000:1700:force_original_aspect_ratio=decrease:flags=lanczos[a];
    [0:v][g]overlay=x=(W-w)/2:y=(H-h)/2:format=auto:shortest=1[b];
    [b][a]overlay=x=(W-w)/2:y=(H-h)/2:format=auto:shortest=1,zoompan=z='min(1.02+0.0004*on,1.12)':x='iw/2-(iw/zoom/2)+on*0.6':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=60,format=yuv420p" "${enc[@]}" "$tmp/$name.mp4"
}
make_art() {   # the montage: the four most polished screens, each in its mode colour
  artshot a1 1.5 prox-art 5b8cff
  artshot a2 1.5 yeti-art ff9f43
  artshot a3 1.5 xm4-art 3ddc97
  artshot a4 1.5 mx-art a78bfa
  cascade
}

if [ -n "$preview" ]; then
  mkdir -p "$preview"
  make_cards; make_art
  for n in c1 c9 c11 cascade a1 a2; do ffmpeg -v error -y -ss "$([ "$n" = cascade ] && echo 4.2 || echo 1.2)" -i "$tmp/$n.mp4" -frames:v 1 "$preview/$n.png"; done
  if [ -n "$panel_img" ]; then
    live pv "" -loop 1 -framerate 60 -t 3 -i "$panel_img"
    ffmpeg -v error -y -ss 1.5 -i "$tmp/pv.mp4" -frames:v 1 "$preview/live.png"
  fi
  join "$tmp/pj.mp4" 20 "$tmp/c1.mp4" "$tmp/cascade.mp4" "$tmp/a1.mp4"
  echo "preview frames in $preview ($(ffprobe -v error -show_entries stream=width,height,r_frame_rate -of csv=p=0 "$tmp/pj.mp4"))"
  exit 0
fi

await_page() {   # await_page WANT_ID N0: the stage shows page WANT_ID (any page when empty) and has drawn a frame after the command (frame counter above N0)
  local st i
  for i in $(seq 1 100); do
    st=$(stagectl ready 2>/dev/null) || st=""
    if [ -z "$1" ] || [ "${st%% *}" = "dev=$1" ]; then
      if [ "${st##*frames=}" -gt "$2" ] 2>/dev/null; then sleep 0.4; return 0; fi    # one more beat: the page's own data has arrived
    fi
    sleep 0.1
  done
  echo "the stage did not draw '${1:-the tab}' in 10 s" >&2; exit 1
}
# view device ID / view tab N: send it; on the stage, wait until the target page is drawn
view() {
  local n0=0 st
  if [ -z "$stage" ]; then shell "$@"; return; fi
  st=$(stagectl ready 2>/dev/null) || st=""
  n0=${st##*frames=}
  shell "$@"
  if [ "$1" = device ]; then await_page "$2" "$n0"; else await_page "" "$n0"; fi
}

if [ -n "$stage" ]; then
  # 1) notifications off: a toast must never be in the frame
  dnd_was=$(omarchy-shell notifications isDnd 2>/dev/null || true)
  [ -n "$dnd_was" ] || { echo "cannot read do-not-disturb (omarchy-shell notifications isDnd)" >&2; exit 1; }
  if [ "$dnd_was" != on ]; then omarchy-shell notifications setDnd on >/dev/null 2>&1 || { echo "cannot enable do-not-disturb" >&2; exit 1; }; dnd_set=1; fi
  # 2) the stage window: its own special workspace on the monitor, then fullscreen (covers the bar and everything else)
  hyprctl -j monitors | jq -e --arg m "$mon" '.[] | select(.name == $m)' >/dev/null || { echo "monitor $mon not found (RIG_MONITOR)" >&2; exit 1; }
  prev_win=$(hyprctl -j activewindow | jq -r '.address // empty')
  hy focusmonitor "$mon"
  stage_moved=1
  stage_a=$(stage_addr) || { echo "ABORT: the stage window is not in hyprctl clients" >&2; exit 1; }   # the address is the only handle from here on
  hy movetoworkspacesilent "special:$ws,address:$stage_a"
  [ "$(hyprctl -j monitors | jq -r --arg m "$mon" '.[] | select(.name == $m) | .specialWorkspace.name')" = "special:$ws" ] || hy togglespecialworkspace "$ws"
  ok=""
  for _ in $(seq 1 50); do   # focus lands on the stage, then fullscreen is set (idempotent) until clients -j says special:$ws + fullscreen 2
    hy focuswindow "address:$stage_a" || true
    if python3 -I "$here/stage_guard.py" "$stage_pid" --address "$stage_a" --setup >/dev/null 2>&1; then
      stage_fs "$stage_a" || hy fullscreen set "address:$stage_a" || true
      if stage_fs "$stage_a" && python3 -I "$here/stage_guard.py" "$stage_pid" --address "$stage_a" --monitor "$mon" --workspace "special:$ws" >/dev/null 2>&1; then ok=1; break; fi
    fi
    sleep 0.2
  done
  [ -n "$ok" ] || { echo "ABORT: the stage window is not fullscreen on $mon" >&2; exit 1; }
  # 3) the first frame of the first page
  view device all
  guard
  echo "stage fit: $(stagectl fit)" >&2     # window size and panel scale (the panel should fill about 88 % of the height)
else
  shell open
  sleep 2
  if [ -z "$region" ]; then
    # panel rectangle: the layer whose namespace mentions rigset, else a client whose class does
    command -v jq >/dev/null 2>&1 || { echo "need jq, or pass --region" >&2; exit 1; }
    region=$(hyprctl layers -j | jq -r '[.. | objects | select(has("namespace") and (.namespace | test("rigset"; "i")))]
        | first // empty | "\(.w)x\(.h)+\(.x)+\(.y)"')
    if [ -z "$region" ]; then
      region=$(hyprctl clients -j | jq -r '[.[] | select((.class // "") | test("rigset"; "i"))]
        | first // empty | "\(.size[0])x\(.size[1])+\(.at[0])+\(.at[1])"')
    fi
    [ -n "$region" ] || { echo "panel rectangle not found; pass --region WxH+X+Y" >&2; exit 1; }
  fi
  echo "region: $region"
fi

mkdir -p "$out"
if [ -n "$stage" ]; then
  echo "recording the whole output $mon"
  gpu-screen-recorder -w "$mon" -f "$fps" -c mp4 -k h264 -q very_high -cursor no -o "$tmp/raw.mp4" &
else
  gpu-screen-recorder -w region -region "$region" -f "$fps" -c mp4 -k h264 -q very_high -cursor no -o "$tmp/raw.mp4" &
fi
rec=$!
t0=$(now)
sleep 1.5
kill -0 "$rec" 2>/dev/null || { rec=""; echo "the recorder ended early" >&2; exit 1; }

# live segments: "name start end" in seconds since the recorder started. A segment starts after the page is drawn, and only if the guard says the stage is what is on screen
marks="$tmp/marks"; : > "$marks"
seg_start() { guard; s=$(now); }
seg_end() { awk -v n="$1" -v a="$s" -v b="$(now)" -v z="$t0" 'BEGIN { printf "%s %.2f %.2f\n", n, a - z, b - z }' >> "$marks"; }

view device all; seg_start; sleep 2.8; seg_end all                                  # (2) every device in one place
view device prox; seg_start; sleep 1.8; view tab "$apps_tab"; sleep 1.0; view tab 1; sleep 0.6   # (3) PRO X: modes and backdrops, then the app rules, then back
if [ -n "$game_class" ]; then                                                       #     the panel follows the focused app: backdrop, colour and DPI change
  if [ -n "$stage" ]; then
    stagectl focus "$game_class" Rigset >/dev/null                                  #     stage: the panel is told the app has the focus; no window is opened or focused
    sleep 2.8                                                                       #     the Gaming backdrop (arcade scanlines + sweep) runs, 800 DPI in purple holds
  else                                                                              #     live: an empty window with a saved rule's class takes focus
    if command -v foot >/dev/null 2>&1; then foot -a "$game_class" -T Rigset sleep 40 >/dev/null 2>&1 &
    else kitty --class "$game_class" --title Rigset -e sleep 40 >/dev/null 2>&1 & fi
    game=$!
    sleep 3.0
  fi
  guard                                                                             #     still the stage on screen and focused
else
  sleep 3.0
fi
seg_end rulesa
if [ -n "$game" ]; then kill "$game" 2>/dev/null || true; wait "$game" 2>/dev/null || true; game=""; fi
[ -z "$stage" ] || stagectl focusclear >/dev/null                                   #     back to the desktop: the panel returns to Desktop by itself
sleep 0.4
seg_start; sleep 3.6; seg_end rulesb
view device "$mic"; seg_start; sleep 1.0; view tab 1; sleep 3.8; seg_end mic       # (4) Yeti: the auto-level meter and the gain knob move by themselves
view device "$hp"; seg_start; sleep 0.8; view tab 1; sleep 1.0; [ -z "$stage" ] || stagectl eq vocal; sleep 1.4; view tab 3; sleep 2.2; seg_end phones   # (5) XM4: equalizer, then the codec row
view device "$mx"; seg_start; view tab 1; sleep 1.4; view tab 5; sleep 0.6          # (6) MX Master: Performance (DPI), then the Apps tab with two per-app rules
if [ -n "$stage" ]; then
  stagectl focus "${stage_apps%%,*}" Notes >/dev/null; sleep 1.6                    #     the code editor has the focus: its rule applies (800 DPI, ratchet)
  stagectl focus "${stage_apps##*,}" Browser >/dev/null; sleep 1.6                  #     the browser has it: 2400 DPI, free-spin
  stagectl focusclear >/dev/null; sleep 0.6
else sleep 2.4; fi
seg_end mx
view device "$bcorne"; seg_start; view tab 1; sleep 1.0                             # (7) BCORNE: the keys page, the board lit in Static
[ -z "$stage" ] || stagectl bctheme ff9f43 >/dev/null                               #     stage: the fake theme accent changes (blue -> orange): the lit keys and the art recolour on camera
sleep 1.8; view tab 2; sleep 1.4; view tab 1; sleep 0.6; seg_end keys               #     the Lighting tab (Static, Theme swatch), back to the keys
view device all; [ -z "$stage" ] || foot_box; seg_start; sleep 4.0; seg_end foot                                 # (8) the All page foot: "Detected, not supported yet" row and Request support

kill -INT "$rec"; wait "$rec" 2>/dev/null || true
rec=""
shell close

if [ -n "$raw" ]; then   # --raw: one clean clip per live beat + beats.json, no cards and no compositing
  mkdir -p "$raw"
  while read -r name a b; do
    ffmpeg -nostdin -v error -y -ss "$a" -to "$b" -i "$tmp/raw.mp4" -vf fps=60,format=yuv420p -c:v libx264 -crf 14 -preset veryfast -an "$raw/$name.mp4"
  done < "$marks"
  jq -Rn --argjson l "$foot_l" --argjson r "$foot_r" --argjson cy "$foot_cy" '
    {fps: 60, foot: {left: $l, right: $r, cy: $cy},
     beats: [inputs | split(" ") | {name: .[0], file: (.[0] + ".mp4"), start: (.[1] | tonumber), end: (.[2] | tonumber), duration: ((.[2] | tonumber) - (.[1] | tonumber))}]}' < "$marks" > "$raw/beats.json"
  echo "raw beats in $raw ($(wc -l < "$marks") clips + beats.json)"
  exit 0
fi

seg() {    # seg NAME: cut a live segment out of the raw recording and lay it on the card background
  local name=$1 a b mask="" m mx0 my0 mw0 mh0
  read -r _ a b <<< "$(grep "^$name " "$marks")"
  if [ "$name" = rulesa ] || [ "$name" = rulesb ] && [ -n "${RIG_MASK:-}" ]; then
    for m in $RIG_MASK; do IFS=: read -r mx0 my0 mw0 mh0 <<< "$m"; mask="${mask}drawbox=x=iw*$mx0:y=ih*$my0:w=iw*$mw0:h=ih*$mh0:color=0x14141a:t=fill,"; done
  fi
  if [ -n "$stage" ]; then
    if [ "$name" = foot ]; then live_full "$name" "$mask" "$zoom_foot" -ss "$a" -to "$b" -i "$tmp/raw.mp4"
    else live_full "$name" "$mask" "$zoom" -ss "$a" -to "$b" -i "$tmp/raw.mp4"; fi
  else live "$name" "$mask" -ss "$a" -to "$b" -i "$tmp/raw.mp4"; fi
}

make_cards; make_art
[ -z "$game_class" ] || [ -n "${RIG_MASK:-}" ] || echo "warning: game beat is live and RIG_MASK is empty; check the clip for the game's name or icon" >&2
for n in all rulesa rulesb mic phones mx keys foot; do seg "$n"; done

full="$tmp/full.mp4"
join "$full" 16 "$tmp/c1.mp4" "$tmp/cascade.mp4" "$tmp/c2.mp4" "$tmp/all.mp4" "$tmp/a1.mp4" "$tmp/a2.mp4" "$tmp/a3.mp4" "$tmp/a4.mp4" \
  "$tmp/cg1.mp4" "$tmp/rulesa.mp4" "$tmp/cg2.mp4" "$tmp/rulesb.mp4" "$tmp/cy.mp4" "$tmp/mic.mp4" "$tmp/cx.mp4" "$tmp/phones.mp4" \
  "$tmp/cm.mp4" "$tmp/mx.mp4" "$tmp/ck.mp4" "$tmp/keys.mp4" "$tmp/c9.mp4" "$tmp/foot.mp4" "$tmp/c10.mp4" "$tmp/c11.mp4"

# mp4: step the quality down until it is under 14.5 MB
for q in 20 22 24 26 28 30; do
  ffmpeg -v error -y -i "$full" -c:v libx264 -crf "$q" -preset slow -pix_fmt yuv420p -r 60 -an -movflags +faststart "$out/rigset-promo.mp4"
  [ "$(stat -c %s "$out/rigset-promo.mp4")" -lt 14500000 ] && break
done

# README gif: the cascade, the game round trip and the Yeti only (cards and live), narrower and 12 fps, step the width down until it is under 7.5 MB
short="$tmp/short.mp4"
join "$short" 16 "$tmp/cascade.mp4" "$tmp/cg1.mp4" "$tmp/rulesa.mp4" "$tmp/cg2.mp4" "$tmp/rulesb.mp4" "$tmp/mic.mp4"
for gw in 720 640 560 480 400; do
  ffmpeg -v error -y -i "$short" -vf "fps=12,scale='min($gw,iw)':-1:flags=lanczos,palettegen=max_colors=96" "$tmp/pal.png"
  ffmpeg -v error -y -i "$short" -i "$tmp/pal.png" \
    -lavfi "fps=12,scale='min($gw,iw)':-1:flags=lanczos[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4" -loop 0 "$out/rigset-promo.gif"
  [ "$(stat -c %s "$out/rigset-promo.gif")" -lt 7500000 ] && break
done

for f in "$out/rigset-promo.mp4" "$out/rigset-promo.gif"; do echo "$f ($(du -h "$f" | cut -f1))"; done
[ "$(stat -c %s "$out/rigset-promo.mp4")" -lt 15000000 ] || echo "warning: mp4 over 15 MB" >&2
[ "$(stat -c %s "$out/rigset-promo.gif")" -lt 8000000 ] || echo "warning: gif over 8 MB; lower fps or width in the gif lines" >&2
