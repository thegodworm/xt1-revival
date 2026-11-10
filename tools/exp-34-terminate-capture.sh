#!/usr/bin/env bash
# exp-34-terminate-capture.sh — would closing the capture explicitly stop the body getting
# stuck?
#
# WHY THIS EXISTS
# ---------------
# F043: a host capture delivers its frame, and the body then refuses every further capture
# with `0x2019 PTP Device Busy` until power is removed. Closing the capture the host opened
# is the obvious repair, and this run tests whether it is even a thing that can be done.
#
# WHAT THE PROTOCOL SAYS, AND WHY IT DECIDES THE SHAPE OF THE TEST
# ---------------------------------------------------------------
# PTP has two capture shapes and only one of them has a closing command:
#
#   0x100e InitiateCapture      one-shot. Nothing to terminate; the camera finishes it.
#   0x101c InitiateOpenCapture  streaming. Paired with 0x1018 TerminateOpenCapture, whose
#                               one parameter is the TransactionID of the 0x101c.
#
# libgphoto2 uses the pair for PREVIEW -- the exp-30 trace shows `0x101c` at 0.213 s and
# `0x1018` at 0.52 s -- and uses `0x100e` for stills. So "close the capture after the
# download" can only help if the still path left an *open* capture behind, and the trace
# taken in arm A is what says whether it did.
#
# The pessimistic prior, stated before the run: the busy state survived `0x1003 CloseSession`
# and two brand-new sessions (F043 §3). A state that outlives its session is not normally
# cleared by a command sent inside one. This script gives that prior a chance to be wrong.
#
# TWO ARMS
# --------
#   A. one capture with --debug, then read the opcode order. Was there a 0x101c to close, and
#      did the still path terminate anything at all?
#   B. if a 0x101c exists, send 0x1018 for plausible transaction ids and then try a second
#      capture. If none exists, record that the hypothesis is UNAVAILABLE rather than failed
#      -- those are different results and this project has confused them before.
#
# THE TRAP IN ARM B: libgphoto2 does not print the transaction id, so the number 0x1018 needs
# is not in the trace. A wrong id is rejected by the camera and changes nothing, so a short
# sweep is safe; every response is recorded, not just the last.
#
# WHAT IT WRITES: nothing to the camera except 0x1018, which writes no property and takes no
# photograph. If anything changes the camera's state it is the capture, not the closing.
#
# USAGE
#   tools/exp-34-terminate-capture.sh
#
# EXIT
#   0  the run produced a usable reading (fixed, or definitively not fixed)
#   1  INVALID -- no camera, or no capture to reason about

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1
if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2; exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-34-terminate-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-34 -> $OUT"

g() { ( cd "$OUT_ABS" && timeout 150 xt1-gphoto2 "$@" ); }
DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
read_prop() { g --get-config "$1" 2>/dev/null | sed -n 's/^Current: *//p' | head -1; }
read_counter() { read_prop shuttercounter; }

if [ -z "$DEVNO" ]; then
  echo "INVALID — no camera on the bus. Nothing was sent." | tee "$OUT/09-verdict.txt"
  exit 1
fi

COUNTER_BEFORE="$(read_counter)"
{
  echo "### baseline"
  echo "device number : $DEVNO"
  echo "counter       : $COUNTER_BEFORE"
  echo "expprogram    : $(read_prop expprogram)"
  echo "capturemode   : $(read_prop capturemode)"
} >"$OUT/01-baseline.txt" 2>&1
cat "$OUT/01-baseline.txt"

# ---------------------------------------------------------------- arm A: what does the
# still path actually send? A traced capture, because the trace is the only thing that can
# say whether an open capture exists.
echo "arm A: one traced capture"
g --capture-image-and-download --debug --filename "$OUT_ABS/cap-1.jpg" >"$OUT/03-capture-1.txt" 2>&1
C1_RC=$?
COUNTER_MID="$(read_counter)"

{
  echo "### arm A — the still capture's own opcode order"
  echo "gphoto2 exit   : $C1_RC"
  echo "frame          : $([ -s "$OUT_ABS/cap-1.jpg" ] && stat -c %s "$OUT_ABS/cap-1.jpg" || echo none) bytes"
  echo "counter        : $COUNTER_BEFORE -> $COUNTER_MID"
  echo
  echo "--- capture-lifecycle opcodes, in the order they went on the wire ---"
  grep -n 'ptp_usb_sendreq.*\(0x100e\|0x101c\|0x1018\|0x100b\|0x1003\|0x1016 (Set device property value) (0xd207\)' \
    "$OUT/03-capture-1.txt" || echo "  (none found — the driver may not log at this level)"
  echo
  echo "--- counts ---"
  for op in 100e 101c 1018 1003; do
    printf '  %s : %s\n' "$op" "$(grep -c "ptp_usb_sendreq.*0x$op " "$OUT/03-capture-1.txt" || true)"
  done
} >"$OUT/04-arm-a.txt" 2>&1
cat "$OUT/04-arm-a.txt"

OPEN_CAPTURES="$(grep -c 'ptp_usb_sendreq.*0x101c ' "$OUT/03-capture-1.txt" || true)"
echo
echo "open captures initiated (0x101c): ${OPEN_CAPTURES:-0}"

# --------------------------------------------------- arm B: close it, then try again
FIXED="no"
if [ "${OPEN_CAPTURES:-0}" -gt 0 ]; then
  echo "arm B: send 0x1018 for plausible transaction ids, then retry the capture"
  xt1-release-camera
  for txn in 1 2 3 4; do
    timeout 60 tools/xt1-ptp.py terminate-capture --txn "$txn" >>"$OUT/05-arm-b.txt" 2>&1
    echo "  txn $txn exit: $?"
  done
else
  {
    echo "### arm B — UNAVAILABLE"
    echo "The traced still capture issued no 0x101c InitiateOpenCapture, so there is no open"
    echo "capture for 0x1018 to terminate. A still capture is a one-shot 0x100e and PTP gives"
    echo "it no closing command. Closing the capture is therefore not a lever that exists on"
    echo "this path — not a lever that was tried and failed."
    echo
    echo "Unless the trace above shows 0x101c, treat the hypothesis as structurally unavailable,"
    echo "and the remaining candidates as: the authority handover 0xD207 (F043 §9), and power."
  } >"$OUT/05-arm-b.txt"
fi
cat "$OUT/05-arm-b.txt" 2>/dev/null

# --------------------------------------------------- arm C: does a second capture work?
echo "arm C: second capture"
g --capture-image-and-download --filename "$OUT_ABS/cap-2.jpg" >"$OUT/06-capture-2.txt" 2>&1
C2_RC=$?
COUNTER_AFTER="$(read_counter)"
[ -s "$OUT_ABS/cap-2.jpg" ] && FIXED="yes"

{
  echo "### arm C — the second capture, in a fresh session"
  echo "device number  : $DEVNO"
  echo "gphoto2 exit   : $C2_RC"
  echo "frame          : $([ -s "$OUT_ABS/cap-2.jpg" ] && stat -c %s "$OUT_ABS/cap-2.jpg" || echo none)"
  echo "counter        : $COUNTER_MID -> $COUNTER_AFTER"
  [ "$C2_RC" -ne 0 ] && grep -m3 -i 'busy\|error' "$OUT/06-capture-2.txt"
} >"$OUT/07-arm-c.txt" 2>&1
cat "$OUT/07-arm-c.txt"

{
  echo "### verdict"
  echo "device            : $DEVNO"
  echo "counter           : $COUNTER_BEFORE -> $COUNTER_AFTER"
  echo "open captures seen: ${OPEN_CAPTURES:-0}"
  echo "second capture    : $([ "$FIXED" = yes ] && echo 'WORKED' || echo 'refused or absent')"
  echo
  if [ "$C1_RC" -ne 0 ] && [ ! -s "$OUT_ABS/cap-1.jpg" ]; then
    echo "INVALID — the first capture did not fire, so there is no stuck state to test."
  elif [ "${OPEN_CAPTURES:-0}" -eq 0 ]; then
    if [ "$FIXED" = yes ]; then
      echo "The body took a SECOND photograph without any intervention beyond the first."
      echo "That means it is not reliably one-shot, which changes F043's headline and is the"
      echo "most important thing this run could have found."
    else
      echo "There was no open capture to close, and the body refused the second photograph"
      echo "anyway. So an in-session termination cannot be the fix on this path, and the"
      echo "remaining candidates are the 0xD207 authority handover and power."
    fi
  elif [ "$FIXED" = yes ]; then
    echo "0x1018 was sent for an open capture and the next capture WORKED. Repeat this before"
    echo "believing it — one recovery is one sample, and a body that was going to recover"
    echo "anyway looks identical to one that was fixed."
  else
    echo "0x1018 was sent and the second capture was still refused. Closing the capture is not"
    echo "sufficient; the state outlives it, as F043 §3 predicted it would."
  fi
} >"$OUT/09-verdict.txt" 2>&1
echo
cat "$OUT/09-verdict.txt"
echo
echo "logs: $OUT"
