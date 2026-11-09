#!/usr/bin/env bash
# Records the camera's presence and device number once a second, so that a human unplugging
# the cable leaves a timeline: when it left, whether it came back at a new device number, and
# how long the gap was. Touches nothing on the camera -- lsusb only, no lock, no PTP.
D="$(cd "$(dirname "$0")" && pwd)"
while :; do
  dev="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/.*Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
  printf '%s  %s\n' "$(date +%H:%M:%S)" "${dev:-GONE}" >> "$D/bus-timeline.txt"
  sleep 1
done
