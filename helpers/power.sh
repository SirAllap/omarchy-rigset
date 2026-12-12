#!/bin/sh
# Passive battery read: kernel power_supply nodes (HID++ mice/keyboards) and
# UPower's cache for Bluetooth LE devices. Never talks to a device.
# Output lines: PS|<model>|<status>|<capacity or empty>|<capacity_level or empty>
for p in /sys/class/power_supply/*; do
  [ "$(cat "$p/scope" 2>/dev/null)" = Device ] || continue
  [ -r "$p/model_name" ] || continue
  printf 'PS|%s|%s|%s|%s\n' "$(cat "$p/model_name")" "$(cat "$p/status" 2>/dev/null)" "$(cat "$p/capacity" 2>/dev/null)" "$(cat "$p/capacity_level" 2>/dev/null)"
done
for d in $(upower -e 2>/dev/null | grep -E '/(keyboard|mouse)_dev_'); do
  upower -i "$d" | awk -F': *' '/model:/{m=$2} /state:/{s=$2} /percentage:/{sub(/%.*/,"",$2); c=$2} END{ if (m!="") printf "PS|%s|%s|%s|\n", m, s, c }'
done
