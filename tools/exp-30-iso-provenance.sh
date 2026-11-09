#!/usr/bin/env bash
# exp-30-iso-provenance.sh — who moves the ISO: the body, the driver, or auto?
#
# WHY THIS EXISTS
# ---------------
# F041 caught ISO reading 1600 at 23:33 and 1250 at 23:40 on 9 November with no property
# written by this project in between. It named three candidates and refused to pick one:
# (a) auto ISO on an `A` program, (b) libgphoto2 writing properties during a preview,
# (c) the body changing state by itself. It also named the two runs that would separate
# them. This is those two runs.
#
# Test 1 (steps C below) is the trace: one `--capture-preview --debug`, then look for
# `0x1016 SetDevicePropValue` and `0x500f` (ISO) in the wire log. F039 already caught
# libgphoto2 firing unrequested `0x1016` writes around a *file* operation, so (b) is not a
# theoretical worry — if the preview path does the same, the trace shows it and (b) is
# settled in one run, for free.
#
# Test 2 (steps B and D) is the drift test: three ISO reads with no activity, then set a
# fixed 1600, then three previews with an ISO read after each. If a fixed ISO holds across
# previews, (a) is excluded. If it moves, auto ISO is confirmed and the owner's "random
# ISO" report has its cause.
#
# WHAT IT WRITES
# --------------
# One property: `iso=1600`, in step D. F005 established the write path works and is
# reflected in EXIF. NOTE THE CONSEQUENCE: if the body was on an *automatic* ISO, this
# write pins it to a fixed 1600 and no PTP command appears to exist to put it back on
# automatic -- the property reports the chosen value, not whether the choice is automatic.
# The ISO is left at 1250 at the end, the value it read before this run, but that is a
# fixed value too. Handing the body back with auto ISO restored is an OWNER action.
#
# Nothing else is written: `--capture-preview` triggers no release, so the actuation
# counter (D042, exp-20) is unaffected; it is read before and after to prove that rather
# than assert it.
#
# USAGE
#   tools/exp-30-iso-provenance.sh
#
# EXIT
#   0  both tests produced a usable reading
#   1  one of them did not (recorded as INVALID in the summary, not as a negative)

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1

if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2
  exit 1
fi
# This experiment asks for no mode and changes none, so the handback nag is noise.
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-30-iso-provenance-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-30 -> $OUT"

INVALID=0

# One camera, one talker (D024). The wrapper takes the lock; a caller that cannot get it
# fails rather than queueing, which is what we want here -- a queued ISO read is a read
# from an unattributable moment.
g() { ( cd "$OUT_ABS" && timeout 90 xt1-gphoto2 "$@" ); }

# gphoto2 writes tmpfileXXXXXX and thumb_*.jpg in the CWD, so every call above runs from
# the log directory, not the repo root.

# ---------------------------------------------------------------- step A: identity
{
  echo "### bus"
  lsusb -d 04cb:02bf || echo "NOT ON THE BUS"
  echo
  echo "### mode label (D050)"
  echo "capturemode / expprogram are read in 02-baseline.txt; the mode is part of the"
  echo "reading, because PC SHOOT FIXED and MTP(PTP) are different bodies as far as"
  echo "storage and preview are concerned."
} >"$OUT/01-bus.txt" 2>&1

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
DEVNO="${DEVNO:-unknown}"

# F040's contract: a counter read carries its device number. 003/005 and 003/007 are not
# comparable readings, and a false negative of one actuation is exactly the shape of
# F032's zero.
read_counter() {
  g --get-config shuttercounter 2>&1 | sed -n 's/^Current: *//p' | head -1
}
read_iso() {
  g --get-config iso 2>&1 | sed -n 's/^Current: *//p' | head -1
}

COUNTER_BEFORE="$(read_counter)"
ISO_A1="$(read_iso)"; sleep 1
ISO_A2="$(read_iso)"; sleep 1
ISO_A3="$(read_iso)"

{
  echo "### step A - baseline, and a stability control"
  echo "device number     : $DEVNO"
  echo "counter           : $COUNTER_BEFORE"
  echo "iso read 1        : $ISO_A1"
  echo "iso read 2        : $ISO_A2"
  echo "iso read 3        : $ISO_A3"
  echo
  g --get-config expprogram
  echo
  g --get-config capturemode
} >"$OUT/02-baseline.txt" 2>&1
ISO_START="$ISO_A3"

# Three identical reads with nothing happening between them. If these already disagree,
# the value is being read unreliably and no drift test means anything.
if [ "$ISO_A1" = "$ISO_A2" ] && [ "$ISO_A2" = "$ISO_A3" ]; then
  echo "stability : ISO stable at $ISO_START across three idle reads"
else
  echo "stability : ISO DISAGREED with itself at rest ($ISO_A1 / $ISO_A2 / $ISO_A3)"
  INVALID=1
fi

# ------------------------------------------------- step B: trace one preview (test 1)
# The point is the wire log, not the frame. --debug makes libgphoto2 narrate every PTP
# request and data phase, so an unrequested SetDevicePropValue cannot hide.
mkdir -p "$OUT_ABS/trace"
( cd "$OUT_ABS/trace" && timeout 120 xt1-gphoto2 --capture-preview --debug ) \
  >"$OUT/03-preview-debug.txt" 2>&1
TRACE_RC=$?

ISO_B="$(read_iso)"
{
  echo "### step B - one traced preview (F041 test 1)"
  echo "gphoto2 exit      : $TRACE_RC"
  echo "iso after preview : $ISO_B  (was $ISO_START)"
  echo
  echo "### every wire line that could be a property write"
  echo "--- 0x1016 SetDevicePropValue / 0x500f ISO / sendreq / senddata ---"
  grep -n -i '1016\|500f\|sendreq\|senddata\|propvalue' "$OUT/03-preview-debug.txt" \
    || echo "(no such lines in the trace)"
  echo
  echo "### counts"
  printf 'lines mentioning 1016     : %s\n' "$(grep -ci '1016' "$OUT/03-preview-debug.txt" || true)"
  printf 'lines mentioning 500f     : %s\n' "$(grep -ci '500f' "$OUT/03-preview-debug.txt" || true)"
  printf 'lines mentioning propvalue: %s\n' "$(grep -ci 'propvalue' "$OUT/03-preview-debug.txt" || true)"
  printf 'trace size               : %s lines\n' "$(wc -l <"$OUT/03-preview-debug.txt")"
} >"$OUT/04-trace-analysis.txt" 2>&1

# ------------------------------------------- step C/D: fixed ISO across previews (test 2)
g --set-config iso=1600 >"$OUT/05-set-iso.txt" 2>&1
SET_RC=$?
ISO_C1="$(read_iso)"
{
  echo "### step D - write a fixed ISO and watch it (F041 test 2)"
  echo "set-config exit   : $SET_RC"
  echo "iso after write   : $ISO_C1  (asked for 1600)"
} >"$OUT/06-iso-after-write.txt" 2>&1

for i in 1 2 3; do
  mkdir -p "$OUT_ABS/prev-$i"
  ( cd "$OUT_ABS/prev-$i" && timeout 120 xt1-gphoto2 --capture-preview ) \
    >"$OUT/07-preview-$i.txt" 2>&1
  iso_now="$(read_iso)"
  printf 'preview %d -> iso %s\n' "$i" "$iso_now" >>"$OUT/06-iso-after-write.txt"
  eval "ISO_D$i=\"\$iso_now\""
  sleep 1
done

COUNTER_AFTER="$(read_counter)"
ISO_END="$(read_iso)"

{
  echo
  echo "### step E - close"
  echo "device number     : $DEVNO"
  echo "counter before    : $COUNTER_BEFORE"
  echo "counter after     : $COUNTER_AFTER  $([ "$COUNTER_BEFORE" = "$COUNTER_AFTER" ] && echo '(unchanged - previews fired nothing)' || echo '(CHANGED)')"
  echo "iso at end        : $ISO_END"
} >>"$OUT/02-baseline.txt" 2>&1

# Return the body to the value it arrived with. This cannot restore *automatic* ISO if
# that was the setting -- only the owner can do that on the body.
if [ -n "$ISO_START" ] && [ "$ISO_END" != "$ISO_START" ]; then
  g --set-config "iso=$ISO_START" >"$OUT/08-restore.txt" 2>&1
  echo "restored iso to $ISO_START (exit $?)" >>"$OUT/08-restore.txt"
  echo "restore  : asked for $ISO_START, body now reads $(read_iso)" >>"$OUT/08-restore.txt"
fi

# ------------------------------------------------------------------------- verdict
{
  echo "### verdict"
  echo "device            : $DEVNO"
  echo "iso start         : $ISO_START"
  echo "iso after preview : $ISO_B"
  echo "iso after write   : $ISO_C1"
  echo "iso after prev 1  : ${ISO_D1:-?}"
  echo "iso after prev 2  : ${ISO_D2:-?}"
  echo "iso after prev 3  : ${ISO_D3:-?}"
  echo
  if [ "$TRACE_RC" -ne 0 ]; then
    echo "TEST 1 INVALID -- the preview did not run (exit $TRACE_RC); the trace says"
    echo "nothing about the driver either way."
  elif grep -qi '1016\|500f' <(grep -i 'sendreq\|senddata' "$OUT/03-preview-debug.txt" 2>/dev/null); then
    echo "TEST 1: the driver DOES write properties during a preview -- see 04-trace-analysis.txt."
    echo "        That makes libgphoto2 a live candidate for the F041 drift."
  else
    echo "TEST 1: no property write appears in the traced preview. The driver is not shown"
    echo "        writing ISO; read the trace excerpt before treating this as clean."
  fi
  echo
  if [ "$SET_RC" -ne 0 ]; then
    echo "TEST 2 INVALID -- the ISO write was refused (exit $SET_RC). F005's result is not"
    echo "in question; check the body is not in a mode that rejects writes."
    INVALID=1
  elif [ "${ISO_D1:-x}" = "${ISO_D2:-y}" ] && [ "${ISO_D2:-y}" = "${ISO_D3:-z}" ] && [ "${ISO_D3:-z}" = "1600" ]; then
    echo "TEST 2: a fixed 1600 held across three previews. Auto ISO is excluded as the cause"
    echo "        of the F041 drift while the value is fixed -- so the drift happened in"
    echo "        the automatic setting, or the body moved it, and a trace is now needed"
    echo "        across a transition rather than across a preview."
  else
    echo "TEST 2: the ISO did not hold at 1600 across the previews. Either the body is not"
    echo "        honouring the write, or something moves it -- this is the F041 drift"
    echo "        reproduced under control. See 06-iso-after-write.txt."
  fi
} >"$OUT/09-verdict.txt" 2>&1

echo
cat "$OUT/09-verdict.txt"
echo
echo "logs: $OUT"
exit "$INVALID"
