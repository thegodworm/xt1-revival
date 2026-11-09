#!/usr/bin/env bash
# exp-31-shutter-under-host-control.sh — can this host choose the shutter speed and have
# the body actually use it?
#
# CORRECTION, 10 NOVEMBER, after the run: this experiment is INVALID for the shutter
# question, and its own header explained the failures wrongly.
#
# Capture A worked (2.7 MB frame, counter +1, EXIF 0.6 s at ISO 1600). The body's screen then
# went dark, and every later step failed with `0x2019 PTP Device Busy` -- the captures in
# 0.3 s, the `0x500d` and `expprogram` writes too. I first read that as "A program refuses a
# written shutter". It does not follow: the writes were attempted on a body that had already
# frozen, so the refusal says nothing about program modes.
#
# The disproving control is in exp-32, which opens with a capture and NOTHING written first
# -- and that capture fails identically. See F043. A rewrite that writes the program and the
# shutter BEFORE any capture is the run that would answer the question.
#
# WHY THIS EXISTS
# ---------------
# The body's shutter-speed dial is dead (F003, F022). Everything the project is for comes
# down to one question that has never been asked cleanly: **the whole camera stays at
# whatever the program says except for the shutter**, so can a host pick a shutter speed
# over USB and have the exposure honour it? F005 established the property is writable and
# that a written ISO reaches EXIF. This does the same for the shutter, and checks the
# result against the file's own EXIF rather than against the property read-back -- because
# exp-30 has just shown that a property can read one value while the body does another.
#
# The read-back is not evidence. EXIF is.
#
# WHAT IT DOES
# ------------
#   1. snapshots every setting (`--list-all-config`) and the property choice lists
#   2. capture A: no shutter written, the body picks — the control
#   3. capture B: write a specific fast speed, capture, read EXIF
#   4. capture C: write a specific slow speed, capture, read EXIF
#   5. restores the original shutter value and program, reads the counter, reports
#
# Three captures are expected to add exactly three to the actuation count (D042). Anything
# else is reported, not smoothed over.
#
# WHAT IT WRITES
# --------------
# `shutterspeed` (twice) and `share`/program only if it moved. F005 established the
# exposure property surface is writable on this body. Original values are captured first
# and written back at the end. ISO is NOT written: exp-30 showed a write to it does not
# stick while the body is on automatic, and the owner has just confirmed the body is on
# automatic ISO; pinning it would be a state the owner cannot see and we cannot restore.
#
# NOTE — the body reports `capturemode = Self-timer` and offers no other choice, so every
# capture here is delayed by the camera's self-timer and takes seconds, not milliseconds.
# The elapsed time is recorded per capture; it is a fact about this body, not a fault.
#
# USAGE
#   tools/exp-31-shutter-under-host-control.sh
#
# EXIT
#   0  a usable reading came back
#   1  it did not (recorded as INVALID, never as a negative about the camera)

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1

if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2
  exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-31-shutter-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-31 -> $OUT"

# One camera, one talker (D024). gphoto2 litters the CWD, so every call runs from the log
# directory.
g() { ( cd "$OUT_ABS" && timeout 150 xt1-gphoto2 "$@" ); }

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
DEVNO="${DEVNO:-unknown}"

read_prop() { g --get-config "$1" 2>/dev/null | sed -n 's/^Current: *//p' | head -1; }
# F040's contract: a counter read carries the device number it was read at.
read_counter() { read_prop shuttercounter; }
choices() { g --get-config "$1" 2>/dev/null | sed -n 's/^Choice: *[0-9]* *//p'; }

still_here() {
  lsusb -d 04cb:02bf >/dev/null 2>&1
}

# The Fuji driver exposes the shutter under more than one name depending on the body and
# the program mode; take the first that answers rather than assuming `shutterspeed`.
shutter_prop() {
  local p
  for p in shutterspeed shutterspeed2 shutterspeed3; do
    if g --get-config "$p" 2>/dev/null | grep -q '^Current:'; then echo "$p"; return 0; fi
  done
  return 1
}

INVALID=0
SHUTTER_PROP="$(shutter_prop)" || SHUTTER_PROP=""

# ------------------------------------------------------------ step A: what is this body
g --list-all-config >"$OUT/01-list-config.txt" 2>&1
{
  echo "### baseline, 10 November"
  echo "device number      : $DEVNO"
  echo "shutter property   : ${SHUTTER_PROP:-NONE FOUND}"
  echo "shutter counter    : $(read_counter)"
  echo
  echo "expprogram         : $(read_prop expprogram)"
  echo "capturemode        : $(read_prop capturemode)"
  echo "iso                : $(read_prop iso)   (automatic -- see F041 amendment)"
  echo "f-number           : $(read_prop f-number)"
  echo "shutterspeed       : $(read_prop "${SHUTTER_PROP:-shutterspeed}")"
  echo "exposurecompensation: $(read_prop exposurecompensation)"
  echo "imagequality       : $(read_prop imagequality)"
  echo "imageformat        : $(read_prop imageformat)"
  echo "drange             : $(read_prop drange)"
  echo "filmsimulation     : $(read_prop filmsimulation)"
} >"$OUT/02-baseline.txt" 2>&1

{
  echo "### choice lists (what this body will accept)"
  for p in "${SHUTTER_PROP:-shutterspeed}" f-number iso expprogram capturemode; do
    echo "--- $p ---"
    choices "$p"
    echo
  done
} >"$OUT/03-choices.txt" 2>&1

PROG_BEFORE="$(read_prop expprogram)"
SHUTTER_BEFORE="$(read_prop "${SHUTTER_PROP:-shutterspeed}")"
COUNTER_BEFORE="$(read_counter)"

# ------------------------------------------------------------------- step C: the captures
# One function for all three, so the only thing that differs between the control and the
# two written speeds is the value written beforehand.
CAPTURES=0
capture() {
  local tag="$1" note="$2" t0 t1 rc before after fname secs
  before="$(read_counter)"
  t0="$(date +%s%N)"
  g --capture-image-and-download --filename "$OUT_ABS/cap-$tag.jpg" \
    >"$OUT/05-capture-$tag.txt" 2>&1
  rc=$?
  # Self-timer capture: libgphoto2's default capture timeout can expire before the body
  # fires. One retry with a longer camera-side timeout, recorded, not hidden.
  if [ "$rc" -ne 0 ] && [ ! -s "$OUT_ABS/cap-$tag.jpg" ]; then
    echo "--- first attempt exit $rc; retrying with --timeout 90 ---" >>"$OUT/05-capture-$tag.txt"
    g --capture-image-and-download --timeout 90 --filename "$OUT_ABS/cap-$tag.jpg" \
      >>"$OUT/05-capture-$tag.txt" 2>&1
    rc=$?
  fi
  t1="$(date +%s%N)"
  after="$(read_counter)"
  secs="$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.1f", (b-a)/1000000000}')"
  fname="cap-$tag.jpg"

  {
    echo "### capture $tag -- $note"
    echo "device number    : $DEVNO"
    echo "gphoto2 exit     : $rc"
    echo "elapsed          : ${secs}s  (self-timer is on; this is not shutter lag)"
    echo "counter before   : $before"
    echo "counter after    : $after"
    echo
    if [ -s "$OUT_ABS/$fname" ]; then
      CAPTURES=$((CAPTURES + 1))
      echo "file             : $fname, $(stat -c %s "$OUT_ABS/$fname") bytes"
      echo "image            : $(file -b "$OUT_ABS/$fname" | cut -c1-90)"
      echo
      echo "--- EXIF, which is the only evidence that counts ---"
      exiftool -q -s -ISO -ExposureTime -FNumber -ExposureProgram -ShutterSpeedValue \
        -BrightnessValue -ImageSize "$OUT_ABS/$fname" 2>&1
    else
      echo "NO FILE -- this capture produced nothing; it counts as INVALID, not as a refusal."
      INVALID=1
    fi
  } >"$OUT/06-capture-$tag.txt" 2>&1
  echo "  capture $tag: exit $rc, ${secs}s, counter $before -> $after"
}

echo "capture A (body's own shutter, control)"
capture a "control: nothing written, expprogram is $PROG_BEFORE"

if ! still_here; then echo "camera left the bus before capture B" | tee "$OUT/07-abort.txt"; INVALID=1; fi

# ------------------------------------------------------------------ step D: a fixed speed
WRITTEN_FAST="1/500"
if [ -n "$SHUTTER_PROP" ] && still_here; then
  if ! choices "$SHUTTER_PROP" | grep -qxF "$WRITTEN_FAST"; then
    # Fall back to whatever this body calls its nearest fast speed, and say so.
    WRITTEN_FAST="$(choices "$SHUTTER_PROP" | grep -E '^1/(250|400|500|640|750|800|1000)$' | head -1)"
    echo "1/500 not offered; using $WRITTEN_FAST" >"$OUT/07-abort.txt"
  fi
  g --set-config "$SHUTTER_PROP=$WRITTEN_FAST" >"$OUT/07-write-fast.txt" 2>&1
  {
    echo "wrote $SHUTTER_PROP=$WRITTEN_FAST, exit $?"
    echo "read back        : $(read_prop "$SHUTTER_PROP")"
    echo "expprogram now   : $(read_prop expprogram)  (was $PROG_BEFORE)"
  } >>"$OUT/07-write-fast.txt"
  echo "capture B (wrote $WRITTEN_FAST)"
  capture b "wrote $SHUTTER_PROP=$WRITTEN_FAST"
else
  echo "capture B skipped: no shutter property or camera gone" >>"$OUT/07-abort.txt"
  INVALID=1
fi

# ------------------------------------------------------------------- step E: a slow speed
WRITTEN_SLOW="1/30"
if [ -n "$SHUTTER_PROP" ] && still_here; then
  if ! choices "$SHUTTER_PROP" | grep -qxF "$WRITTEN_SLOW"; then
    WRITTEN_SLOW="$(choices "$SHUTTER_PROP" | grep -E '^1/(15|20|25|30|40|50|60)$' | tail -1)"
  fi
  g --set-config "$SHUTTER_PROP=$WRITTEN_SLOW" >"$OUT/08-write-slow.txt" 2>&1
  echo "wrote $SHUTTER_PROP=$WRITTEN_SLOW, read back $(read_prop "$SHUTTER_PROP")" \
    >>"$OUT/08-write-slow.txt"
  echo "capture C (wrote $WRITTEN_SLOW)"
  capture c "wrote $SHUTTER_PROP=$WRITTEN_SLOW"
else
  echo "capture C skipped: no shutter property or camera gone" >>"$OUT/07-abort.txt"
  INVALID=1
fi

# ------------------------------------------------------------------------ step F: restore
{
  echo "### restore"
  if [ -n "$SHUTTER_PROP" ] && [ -n "$SHUTTER_BEFORE" ]; then
    g --set-config "$SHUTTER_PROP=$SHUTTER_BEFORE" >>"$OUT/09-restore.txt" 2>&1
    echo "shutter: asked for $SHUTTER_BEFORE, now reads $(read_prop "$SHUTTER_PROP")" \
      >>"$OUT/09-restore.txt"
  fi
  if [ "$(read_prop expprogram)" != "$PROG_BEFORE" ]; then
    g --set-config "expprogram=$PROG_BEFORE" >>"$OUT/09-restore.txt" 2>&1
    echo "expprogram: asked for $PROG_BEFORE, now reads $(read_prop expprogram)" \
      >>"$OUT/09-restore.txt"
  else
    echo "expprogram: unchanged at $PROG_BEFORE" >>"$OUT/09-restore.txt"
  fi
  echo "iso      : $(read_prop iso) (automatic; not touched -- owner's setting)" \
    >>"$OUT/09-restore.txt"
} 2>&1

COUNTER_AFTER="$(read_counter)"
DELTA="$(awk -v a="$COUNTER_BEFORE" -v b="$COUNTER_AFTER" 'BEGIN{print b-a}')"

# ---------------------------------------------------------------------------- verdict
exif_of() { exiftool -q -s -ExposureTime "$OUT_ABS/cap-$1.jpg" 2>/dev/null | sed 's/.*: *//'; }
{
  echo "### verdict"
  echo "device            : $DEVNO"
  echo "counter           : $COUNTER_BEFORE -> $COUNTER_AFTER (delta $DELTA, $CAPTURES files)"
  echo "program           : $PROG_BEFORE -> $(read_prop expprogram)"
  echo "shutter written   : $WRITTEN_FAST, $WRITTEN_SLOW"
  echo
  echo "EXIF ExposureTime per capture:"
  echo "  A (control) : $(exif_of a)"
  echo "  B ($WRITTEN_FAST) : $(exif_of b)"
  echo "  C ($WRITTEN_SLOW) : $(exif_of c)"
  echo
  if [ "$CAPTURES" -eq 0 ]; then
    echo "INVALID -- no frame came back, so this says nothing about shutter control."
  elif [ "$(exif_of b)" = "$(exif_of c)" ]; then
    echo "The two written speeds produced the SAME EXIF exposure time. Either the body is"
    echo "not honouring the write, or both writes landed on the same value. Check"
    echo "07-write-fast.txt and 08-write-slow.txt before drawing a conclusion."
  elif [ -n "$(exif_of b)" ] && [ -n "$(exif_of c)" ]; then
    echo "The host's written shutter speeds appear in the files' own EXIF. That is the"
    echo "thing the revival needs: a dead dial replaced by a value sent over the cable,"
    echo "with the exposure actually taken at that speed."
  fi
  echo
  if [ "$DELTA" -ne "$CAPTURES" ] 2>/dev/null || [ "$CAPTURES" -eq 0 ]; then
    echo "counter vs files  : MISMATCH (delta $DELTA against $CAPTURES files) -- read it"
    echo "                    with the device number $DEVNO in mind (F040)."
  else
    echo "counter vs files  : delta equals the number of files; no hidden actuation."
  fi
} >"$OUT/10-verdict.txt" 2>&1

echo
cat "$OUT/10-verdict.txt"
echo
echo "logs: $OUT"
exit "$INVALID"
