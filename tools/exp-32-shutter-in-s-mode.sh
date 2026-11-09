#!/usr/bin/env bash
# exp-32-shutter-in-s-mode.sh — the shutter speed the host chooses, with the program out of
# the way.
#
# CORRECTION, 10 NOVEMBER, after the run: every capture here was refused, including step 1's
# control, which writes nothing. That control is the useful result -- it shows the refusals
# are the frozen body's doing (F043), not the refused `0x500d` write's. `expprogram=S` was
# refused `0x2019` as well, so this run says nothing about whether `S` is reachable.
#
# The reasoning in this header that survives: the capture engine's busy state is worth
# knowing about, because an accessory that writes optimistically would go deaf. What does not
# survive is attributing that state to the write.
#
# WHY THIS EXISTS
# ---------------
# exp-31 proved the capture path works (a real 2.7 MB, 4896x3264 frame, counter +1, EXIF
# `ExposureProgram: Aperture-priority AE`, `ExposureTime: 0.6`) and then failed to write a
# shutter speed at all:
#
#     The property 'Shutter Speed' / 0x500d was not set (0x2019: PTP Device Busy)
#
# Twice, followed by "Failed to set new configuration value 1/500". After that, two
# captures in a row returned `PTP Device Busy` and `-110 I/O in progress` in 0.3 s.
#
# Two things follow, and this run separates them.
#
# **One:** `0x500d` is the shutter-speed property, and in `A` the body has no reason to
# accept one -- the program is deriving it from the meter. The fix to try is to take the
# program out of `A` first, i.e. `expprogram=S`, where the *photographer* owns the shutter
# and the body owns the aperture. That is exactly the shape the revival needs: a dead
# shutter dial replaced by a value sent over the cable.
#
# **Two:** a refused write appears to leave the capture engine busy. If that is true it is
# a behaviour worth knowing on its own, because an accessory that writes optimistically
# would go deaf after its first refusal and look like a dead camera. So step 1 below is a
# plain capture with nothing written -- if that works, the busy state was transient and the
# refusal is the only thing B and C died of.
#
# WHAT IT WRITES
# --------------
# `expprogram` (to `S`, restored to whatever it was), `shutterspeed` (twice, restored).
# Both are on the surface F005 established as writable. Nothing else, and the ISO is left
# alone -- it is on automatic (F041 amendment) and the owner's setting.
#
# USAGE
#   tools/exp-32-shutter-in-s-mode.sh
#
# EXIT
#   0  a usable reading came back
#   1  it did not (INVALID, never a negative about the camera)

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1

if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2; exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-32-shutter-s-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-32 -> $OUT"

g() { ( cd "$OUT_ABS" && timeout 150 xt1-gphoto2 "$@" ); }

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
DEVNO="${DEVNO:-unknown}"

read_prop() { g --get-config "$1" 2>/dev/null | sed -n 's/^Current: *//p' | head -1; }
read_counter() { read_prop shuttercounter; }
still_here() { lsusb -d 04cb:02bf >/dev/null 2>&1; }

INVALID=0
CAPTURES=0

{
  echo "### baseline"
  echo "device number : $DEVNO"
  echo "counter       : $(read_counter)"
  echo "expprogram    : $(read_prop expprogram)"
  echo "shutterspeed  : $(read_prop shutterspeed)"
  echo "iso           : $(read_prop iso)  (automatic)"
  echo "capturemode   : $(read_prop capturemode)"
} >"$OUT/01-baseline.txt" 2>&1

PROG_BEFORE="$(read_prop expprogram)"
SHUTTER_BEFORE="$(read_prop shutterspeed)"
COUNTER_BEFORE="$(read_counter)"

# One capture, with one retry after a pause. The retry is what distinguishes "the body is
# busy for a moment" from "the body refuses to capture".
capture() {
  local tag="$1" note="$2" t0 t1 rc before after secs
  before="$(read_counter)"
  t0="$(date +%s%N)"
  g --capture-image-and-download --filename "$OUT_ABS/cap-$tag.jpg" >"$OUT/03-capture-$tag.txt" 2>&1
  rc=$?
  if [ "$rc" -ne 0 ] && [ ! -s "$OUT_ABS/cap-$tag.jpg" ]; then
    echo "--- exit $rc, waiting 10 s for the body to leave its busy state, retrying ---" \
      >>"$OUT/03-capture-$tag.txt"
    sleep 10
    g --capture-image-and-download --filename "$OUT_ABS/cap-$tag.jpg" >>"$OUT/03-capture-$tag.txt" 2>&1
    rc=$?
  fi
  t1="$(date +%s%N)"
  after="$(read_counter)"
  secs="$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.1f", (b-a)/1000000000}')"
  {
    echo "### capture $tag -- $note"
    echo "device number  : $DEVNO"
    echo "gphoto2 exit   : $rc"
    echo "elapsed        : ${secs}s"
    echo "counter        : $before -> $after"
    if [ -s "$OUT_ABS/cap-$tag.jpg" ]; then
      CAPTURES=$((CAPTURES + 1))
      echo "file           : $(stat -c %s "$OUT_ABS/cap-$tag.jpg") bytes"
      echo
      exiftool -q -s -ISO -ExposureTime -FNumber -ExposureProgram -BrightnessValue \
        -ImageSize "$OUT_ABS/cap-$tag.jpg" 2>&1
    else
      echo "NO FILE"
      INVALID=1
    fi
  } >"$OUT/04-capture-$tag.txt" 2>&1
  echo "  capture $tag: exit $rc, ${secs}s, counter $before -> $after"
}

# ---- step 1: was the busy state transient? A capture with nothing written.
echo "capture D (control: the busy state after exp-31's refusals)"
capture d "control: nothing written, expprogram $PROG_BEFORE"

if ! still_here; then echo "camera left the bus" | tee "$OUT/05-abort.txt"; INVALID=1; fi

# ---- step 2: take the program out of A, where the shutter is derived rather than set.
if still_here; then
  g --set-config expprogram=S >"$OUT/06-set-prog.txt" 2>&1
  PROG_RC=$?
  PROG_NOW="$(read_prop expprogram)"
  if [ "$PROG_NOW" != "S" ] && [ "$PROG_RC" -ne 0 ]; then
    # Some bodies refuse S but accept M; M is also acceptable for this question.
    g --set-config expprogram=M >>"$OUT/06-set-prog.txt" 2>&1
    PROG_RC=$?
    PROG_NOW="$(read_prop expprogram)"
  fi
  {
    echo "asked expprogram=S, exit $PROG_RC, body reads $PROG_NOW (was $PROG_BEFORE)"
  } >>"$OUT/06-set-prog.txt"
  echo "program now: $PROG_NOW (exit $PROG_RC)"
else
  PROG_NOW=""
  echo "program step skipped: camera gone" >>"$OUT/05-abort.txt"
fi

# ---- step 3: write a fast shutter, capture, and let EXIF answer.
write_shutter() {
  local value="$1" tag="$2"
  g --set-config "shutterspeed=$value" >"$OUT/07-write-$tag.txt" 2>&1
  local rc=$?
  echo "asked shutterspeed=$value, exit $rc, body reads $(read_prop shutterspeed)" \
    >>"$OUT/07-write-$tag.txt"
  echo "  wrote $value: exit $rc, reads back $(read_prop shutterspeed)"
  return "$rc"
}

if still_here; then
  write_shutter 1/500 fast
  echo "capture E (program $PROG_NOW, wrote 1/500)"
  capture e "wrote shutterspeed=1/500 with program $PROG_NOW"
fi

if still_here; then
  write_shutter 1/30 slow
  echo "capture F (wrote 1/30)"
  capture f "wrote shutterspeed=1/30"
fi

# ---- step 4: put the body back the way it was found.
{
  echo "### restore"
  if [ -n "$SHUTTER_BEFORE" ]; then
    g --set-config "shutterspeed=$SHUTTER_BEFORE" >>"$OUT/08-restore.txt" 2>&1
    echo "shutter: asked $SHUTTER_BEFORE, reads $(read_prop shutterspeed)" >>"$OUT/08-restore.txt"
  fi
  if [ -n "$PROG_BEFORE" ]; then
    g --set-config "expprogram=$PROG_BEFORE" >>"$OUT/08-restore.txt" 2>&1
    echo "program: asked $PROG_BEFORE, reads $(read_prop expprogram)" >>"$OUT/08-restore.txt"
  fi
  echo "iso: $(read_prop iso) (automatic, untouched)" >>"$OUT/08-restore.txt"
} 2>&1

COUNTER_AFTER="$(read_counter)"
DELTA="$(awk -v a="$COUNTER_BEFORE" -v b="$COUNTER_AFTER" 'BEGIN{print b-a}')"
exif_of() { exiftool -q -s -ExposureTime "$OUT_ABS/cap-$1.jpg" 2>/dev/null | sed 's/.*: *//'; }

{
  echo "### verdict"
  echo "device        : $DEVNO"
  echo "program       : $PROG_BEFORE -> $PROG_NOW -> $(read_prop expprogram)"
  echo "counter       : $COUNTER_BEFORE -> $COUNTER_AFTER (delta $DELTA, $CAPTURES files)"
  echo
  echo "EXIF ExposureTime:"
  echo "  D control (body chose) : $(exif_of d)"
  echo "  E written 1/500        : $(exif_of e)"
  echo "  F written 1/30         : $(exif_of f)"
  echo
  if [ "$CAPTURES" -eq 0 ]; then
    echo "INVALID -- nothing came back."
  elif [ -n "$(exif_of e)" ] && [ -n "$(exif_of f)" ] && [ "$(exif_of e)" != "$(exif_of f)" ]; then
    echo "Two different written shutter speeds produced two different EXIF exposure times."
    echo "The host is choosing the shutter and the body is using it -- which is the whole"
    echo "point of the revival."
  elif [ -n "$(exif_of e)" ]; then
    echo "E and F do not differ enough to claim control. Compare against the control and"
    echo "check 07-write-*.txt for the read-back before concluding anything."
  fi
  echo
  if [ "$DELTA" -ne "$CAPTURES" ] 2>/dev/null || [ "$CAPTURES" -eq 0 ]; then
    echo "counter vs files: delta $DELTA against $CAPTURES files -- mismatch, read it with"
    echo "                  the device number $DEVNO (F040)."
  else
    echo "counter vs files: delta equals files; no hidden actuation."
  fi
} >"$OUT/09-verdict.txt" 2>&1

echo
cat "$OUT/09-verdict.txt"
echo
echo "logs: $OUT"
exit "$INVALID"
