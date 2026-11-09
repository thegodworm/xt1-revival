#!/usr/bin/env bash
# xt1-liveview.sh — put the X-T1's live view on this computer.
#
# WHY THIS EXISTS
# ---------------
# On 9 November the body's screen went black after a host-triggered capture, and the
# question that could not be answered from the camera was: is the camera dead, or has
# the host simply taken the view? A tethered body surrenders its display to the host in
# the PC SHOOT modes, so "black screen" and "the host owns the picture" are the same
# event seen from two ends of the cable.
#
# This tool settles it by asking the camera for preview frames. If frames arrive, the
# sensor, the image pipeline and the USB side are all alive and the dark screen is a
# display question, not a dead camera. If nothing arrives, the view is genuinely gone
# and that is a different diagnosis.
#
# It is also useful on its own: this body's LCD is unreliable, so this puts the view on
# the laptop, which is what the broken screen cannot do.
#
# WHAT IT TOUCHES
# ---------------
# `--capture-preview` asks the camera for a preview frame. It triggers NO release, so it
# adds no actuation to the count Experiment 20 reads (D042), and it writes NOTHING to
# the camera. Read-only in every sense that matters here.
#
# USAGE
#   tools/xt1-liveview.sh                  one frame, saved, reported
#   tools/xt1-liveview.sh -n 5 -i 2        five frames, two seconds apart
#   tools/xt1-liveview.sh -a               also draw the frame as terminal art
#   tools/xt1-liveview.sh -o /tmp/lv       choose the output directory
#
# EXIT
#   0  at least one frame arrived
#   1  no frame arrived — the camera offered no view (recorded as INVALID, not a
#      negative about the camera's state)
#   2  usage error

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1

FRAMES=1
INTERVAL=2
OUT=""
ASCII=0

while getopts ":n:i:o:ah" opt; do
  case "$opt" in
    n) FRAMES="$OPTARG" ;;
    i) INTERVAL="$OPTARG" ;;
    o) OUT="$OPTARG" ;;
    a) ASCII=1 ;;
    h) sed -n '2,40p' "$0"; exit 0 ;;
    *) echo "usage: $0 [-n FRAMES] [-i SECONDS] [-o DIR] [-a]" >&2; exit 2 ;;
  esac
done

case "$FRAMES" in ''|*[!0-9]*) echo "error: -n takes a number" >&2; exit 2 ;; esac
case "$INTERVAL" in ''|*[!0-9]*) echo "error: -i takes a whole number of seconds" >&2; exit 2 ;; esac
[ "$FRAMES" -ge 1 ] || { echo "error: -n must be at least 1" >&2; exit 2; }

if [ -z "$OUT" ]; then
  OUT="protocol/usb-ptp/logs/liveview-$(date +%Y%m%d-%H%M%S)"
fi
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 2; }
OUT_ABS="$(cd "$OUT" && pwd)"

# The environment script prints a banner and is the only source of the pinned wrapper
# (D047). Its output goes to the log rather than the terminal, and a failure to source
# is fatal rather than silent (D045).
if ! source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1; then
  echo "error: tools/xt1-env.sh failed to load — see $OUT/00-env.txt" >&2
  exit 1
fi

echo "live view -> $OUT"
echo "frames: $FRAMES, interval: ${INTERVAL}s"
lsusb -d 04cb:02bf >"$OUT/01-bus.txt" 2>&1 || echo "(camera not on the bus)" | tee -a "$OUT/01-bus.txt"

got=0

for i in $(seq 1 "$FRAMES"); do
  target="$OUT_ABS/lv-$(printf '%03d' "$i").jpg"
  # gphoto2 writes the preview under its own name (thumb_*.jpg), so compare the set of
  # files before and after rather than assuming the name we asked for. A `-newer`
  # comparison is NOT good enough: the reference file is created a second earlier and
  # mtimes have one-second resolution, so the first frame of the 23:34 run was reported
  # missing while thumb_lv-001.jpg was sitting on disk. Count the diff, not the clock.
  before_list="$(find "$OUT" -maxdepth 1 -name '*.jpg' -printf '%f\n' 2>/dev/null | sort)"

  # gphoto2 drops tmpfileXXXXXX in the CURRENT DIRECTORY rather than beside --filename,
  # so the call is made from the output directory to keep the repo clean.
  ( cd "$OUT_ABS" && xt1-gphoto2 --capture-preview --filename "$target" ) \
    >"$OUT/frame-$(printf '%03d' "$i").txt" 2>&1
  rc=$?

  after_list="$(find "$OUT" -maxdepth 1 -name '*.jpg' -printf '%f\n' 2>/dev/null | sort)"
  new_name="$(comm -13 <(printf '%s\n' "$before_list") <(printf '%s\n' "$after_list") | head -1)"
  newest=""
  [ -n "$new_name" ] && newest="$OUT/$new_name"

  if [ "$rc" -eq 0 ] && [ -n "$newest" ] && [ -s "$newest" ]; then
    got=$((got + 1))
    bytes="$(stat -c %s "$newest")"
    dims="$(file -b "$newest" | grep -oE '[0-9]+x[0-9]+' | head -1)"
    printf '  frame %02d  %8s bytes  %-10s %s\n' "$i" "$bytes" "${dims:-?}" "$(basename "$newest")"
    if [ "$ASCII" -eq 1 ]; then
      xt1-gphoto2 --show-preview 2>/dev/null | sed 's/^/    /'
    fi
  else
    printf '  frame %02d  NO FRAME (exit %d) — see %s\n' "$i" "$rc" "frame-$(printf '%03d' "$i").txt"
  fi

  [ "$i" -lt "$FRAMES" ] && sleep "$INTERVAL"
done

{
  echo "frames requested : $FRAMES"
  echo "frames delivered : $got"
  echo "directory        : $OUT"
} >"$OUT/02-summary.txt"

echo
cat "$OUT/02-summary.txt"

if [ "$got" -eq 0 ]; then
  {
    echo "INVALID — the camera delivered no preview frame, so this run says nothing"
    echo "about whether its screen or its image pipeline is working. Check that the"
    echo "body is on the bus and in a PC SHOOT mode, then run again."
  } >>"$OUT/02-summary.txt"
  echo
  tail -3 "$OUT/02-summary.txt"
  exit 1
fi

echo
echo "PASS — the camera's view reached this computer, so the sensor and image path are"
echo "alive. A dark camera screen next to a working preview is a display question."
exit 0
