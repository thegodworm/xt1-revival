#!/usr/bin/env bash
# exp-35-handback.sh — does handing authority back with 0xD207 let the body take a second
# photograph?
#
# WHY THIS EXISTS
# ---------------
# F043: after a host capture the body refuses every further capture with `0x2019 PTP Device
# Busy` until power is removed. exp-34 tests whether that is a closeable capture; this tests
# the other candidate, which is arguably the better one:
#
#   the body is in `PC SHOOT FIXED`, where authority was handed to this host, and the host
#   never handed it back. 0xD207 is that handover -- libgphoto2 writes it at session open
#   and again at session close, which is exactly the shape of "take authority, give it back".
#   D053 already says a session that takes the camera must hand it back; this asks whether
#   the camera can be revived by doing precisely that.
#
# ORDER OF THE TEST, and why it costs what it costs
# -------------------------------------------------
# One capture is expected to freeze the body. Every attempt after that is a cheap 0.2 s
# refusal, so the sequence is: fire once, confirm it is stuck, then for each value the
# camera itself advertises for 0xD207 write it and try to fire again. The first value that
# works names the fix. If none does, the handback is not the lever and the run says so.
#
# A refusal to *write* 0xD207 is a result in its own right: it would mean the handback
# cannot even be delivered once the body is stuck, and the fix would have to happen before
# the capture rather than after it.
#
# WHAT IT WRITES
# --------------
# 0xD207 only, only values in the camera's own enumeration, and it restores the original
# value at the end. No other property is touched. Each capture is a real release.
#
# USAGE
#   tools/exp-35-handback.sh
#
# EXIT
#   0  a usable reading (fixed, or definitively not fixed)
#   1  INVALID — no camera, or the first capture never fired

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1
if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2; exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-35-handback-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-35 -> $OUT"

g() { ( cd "$OUT_ABS" && timeout 150 xt1-gphoto2 "$@" ); }
# gvfs re-grabs the camera between calls, so it is released before EVERY direct-client run
# (D012), not once at the top.
ptp() { xt1-release-camera; timeout 90 tools/xt1-ptp.py "$@"; }
read_prop() { g --get-config "$1" 2>/dev/null | sed -n 's/^Current: *//p' | head -1; }
read_counter() { read_prop shuttercounter; }

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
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

capture() {  # tag -> sets CAP_RC, leaves cap-<tag>.jpg
  g --capture-image-and-download --filename "$OUT_ABS/cap-$1.jpg" >"$OUT/02-capture-$1.txt" 2>&1
  CAP_RC=$?
}

# ---- step 1: fire once. This is the capture expected to leave the body stuck.
#
# If the body is ALREADY stuck when this run starts -- it has been since the last session,
# because nobody has pulled the battery -- that is not a reason to stop. Starting stuck tests
# the most interesting branch of the handback question directly: can this state be written to
# at all? The two paths are labelled separately so the result cannot be read as the other one.
STUCK_AT_START="no"
echo "step 1: capture 1"
capture 1
COUNTER_1="$(read_counter)"
if [ -s "$OUT_ABS/cap-1.jpg" ]; then
  echo "  frame: $(stat -c %s "$OUT_ABS/cap-1.jpg") bytes, counter $COUNTER_BEFORE -> $COUNTER_1"
elif grep -qi 'busy' "$OUT/02-capture-1.txt"; then
  STUCK_AT_START="yes"
  echo "  REFUSED BUSY — the body was already stuck before this run fired anything."
  echo "  Continuing: the stuck state is exactly what the handback is meant to clear."
else
  echo "  NO FRAME (exit $CAP_RC), and not a busy refusal — this run cannot say anything." \
    | tee "$OUT/09-verdict.txt"
  exit 1
fi

# ---- step 2: establish (or re-confirm) that a capture really fails.
echo "step 2: capture 2, no intervention (the control)"
capture 2
if [ -s "$OUT_ABS/cap-2.jpg" ]; then
  echo "  SECOND FRAME ARRIVED with no intervention — the body did not freeze this time."
  echo "  That is a result, not a failure: F043's one-shot headline is not reliable." \
    | tee "$OUT/06-not-stuck.txt"
  STUCK="no"
else
  echo "  refused (exit $CAP_RC) — the body is stuck, as expected"
  STUCK="yes"
fi
COUNTER_2="$(read_counter)"

{
  echo "### the stuck control"
  echo "started stuck  : $STUCK_AT_START"
  echo "counter        : $COUNTER_BEFORE -> $COUNTER_1 -> $COUNTER_2"
  echo "second capture : $([ "$STUCK" = yes ] && echo 'refused — stuck' || echo 'DELIVERED — not stuck')"
  [ "$STUCK" = yes ] && grep -m3 -i 'busy\|error' "$OUT/02-capture-2.txt"
} >"$OUT/03-stuck.txt" 2>&1
cat "$OUT/03-stuck.txt"

# ---- step 3: what does the camera offer for 0xD207?
echo "step 3: read 0xD207"
ptp handback --dry-run >"$OUT/04-desc-0xd207.txt" 2>&1
DESC_RC=$?
CURRENT="$(sed -n 's/^current: *//p' "$OUT/04-desc-0xd207.txt" | head -1)"
ENUM="$(sed -n 's/^enum: *//p' "$OUT/04-desc-0xd207.txt" | head -1)"
sed -n '1,12p' "$OUT/04-desc-0xd207.txt"
echo "  exit $DESC_RC, current=${CURRENT:-?}, enum=${ENUM:-?}"

FIXED_AT=""
WRITE_REFUSED="no"
if [ "$STUCK" = yes ] && [ -n "${ENUM:-}" ]; then
  # ---- step 4: write each advertised value, then try to fire.
  # 1 goes first on purpose: ptp.py documents 0xD207 as Camera=1 / USB=2, so the value that
  # hands authority back is 1, and enumeration order says nothing about meaning. The rest of
  # the advertised values follow, deduplicated.
  for v in $(printf '%s\n' 1 $ENUM | awk '!seen[$0]++'); do
    [ "$v" = "$CURRENT" ] && continue
    echo "step 4: hand back with 0xD207 <- $v"
    ptp handback --value "$v" >"$OUT/05-write-$v.txt" 2>&1
    W_RC=$?
    grep -E 'ACCEPTED|camera answered|REFUSED|read back' "$OUT/05-write-$v.txt" | sed 's/^/  /'
    if grep -q 'camera answered' "$OUT/05-write-$v.txt" && ! grep -q 'ACCEPTED' "$OUT/05-write-$v.txt"; then
      WRITE_REFUSED="yes"
    fi
    echo "  retrying the capture"
    capture "hb$v"
    if [ -s "$OUT_ABS/cap-hb$v.jpg" ]; then
      FIXED_AT="$v"
      echo "  FRAME DELIVERED after handback $v ($(stat -c %s "$OUT_ABS/cap-hb$v.jpg") bytes)"
      break
    else
      echo "  still refused (exit $CAP_RC)"
    fi
  done
fi

# ---- step 5: put the handover back the way it was found.
if [ -n "${CURRENT:-}" ] && [ -n "${ENUM:-}" ]; then
  ptp handback --value "$CURRENT" >"$OUT/07-restore.txt" 2>&1
  echo "restored 0xD207 to $CURRENT (exit $?)" >>"$OUT/07-restore.txt"
fi

COUNTER_AFTER="$(read_counter)"
DELTA="$(awk -v a="$COUNTER_BEFORE" -v b="$COUNTER_AFTER" 'BEGIN{print b-a}')"

{
  echo "### verdict"
  echo "device            : $DEVNO"
  echo "counter           : $COUNTER_BEFORE -> $COUNTER_AFTER (delta $DELTA)"
  echo "second capture    : $([ "$STUCK" = yes ] && echo 'refused before the handback' || echo 'worked before the handback')"
  echo "started stuck     : $STUCK_AT_START"
  echo "0xD207 current    : ${CURRENT:-unreadable}"
  echo "0xD207 enum       : ${ENUM:-unreadable}"
  echo "handback value    : ${FIXED_AT:-none worked}"
  echo
  if [ -z "${ENUM:-}" ]; then
    echo "INVALID — 0xD207 could not be read, so no handback value could be chosen. That is a"
    echo "statement about this run, not about the hypothesis."
  elif [ "$STUCK" = no ]; then
    echo "The body took two photographs in a row with nothing done to it. The one-shot limit"
    echo "is not reliable, and every conclusion resting on it needs re-measuring."
  elif [ -n "$FIXED_AT" ]; then
    echo "Handing authority back with 0xD207 <- $FIXED_AT let the body take another"
    echo "photograph. Repeat before believing it: one recovery is one sample, and a body that"
    echo "recovered on its own looks identical to one that was fixed."
  elif [ "$WRITE_REFUSED" = yes ]; then
    echo "The handback could not even be WRITTEN while the body was stuck — the camera"
    echo "answered rather than accepting. So if 0xD207 is the lever, it has to be pulled"
    echo "before the capture, not after it. That is the next run."
  else
    echo "Every advertised handback value was accepted and the body still refused to capture."
    echo "The authority handover is not the fix; F043 §9's power-cycle conclusion stands."
  fi
} >"$OUT/09-verdict.txt" 2>&1
echo
cat "$OUT/09-verdict.txt"
echo
echo "logs: $OUT"
