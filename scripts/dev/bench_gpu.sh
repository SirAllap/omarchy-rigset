#!/bin/sh
# Manual GPU bench: own headless sway on the real GPU render node + a second quickshell with the plugin. The live shell is never touched.
# Needs sway, quickshell, the Omarchy shell. Both processes are killed at the end (by pid, not by name).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
D=$(mktemp -d /dev/shm/rigset-gpu.XXXXXX); chmod 700 "$D"
printf 'output HEADLESS-1 resolution 1920x1080@60Hz\ndefault_border none\n' > "$D/sway.conf"
XDG_RUNTIME_DIR=$D WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=gles2 WLR_RENDER_DRM_DEVICE=${RIG_GPU_NODE:-/dev/dri/renderD128} \
  sway -c "$D/sway.conf" >"$D/sway.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true; wait $pid 2>/dev/null || true; rm -rf "$D"' EXIT
i=0; while [ ! -S "$D/wayland-1" ] && [ $i -lt 50 ]; do sleep 0.2; i=$((i+1)); done
RIG_GPU_RUNTIME=$D WAYLAND_DISPLAY=wayland-1 python3 "$here/bench_gpu.py" "$@"
