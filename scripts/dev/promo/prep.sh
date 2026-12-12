#!/bin/bash
# Fill public/ (gitignored): the device drawings and the recorded beats (raw/, made by capture.sh).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
[ -f "$here/raw/beats.json" ] || { echo "no raw/beats.json: run capture.sh first" >&2; exit 1; }
rm -rf "$here/public"; mkdir -p "$here/public/art" "$here/public/raw"
cp "$root"/assets/art/*-art.png "$here/public/art/"
cp "$here"/raw/*.mp4 "$here/public/raw/"
