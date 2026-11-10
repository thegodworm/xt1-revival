#!/usr/bin/env bash
# exp-37-raw-capture.sh — does a capture freeze the body when nothing is written first?
#
# WHY THIS EXISTS
# ---------------
# F044 §6 leaves one reading standing: a healthy body reads 0xD207 = 1, a stuck body reads 2,
# and two ordinary gphoto2 sessions do not move it. So the change happens somewhere in the
# capture. But libgphoto2 writes 0xD207 = 2 at session open (F002), which has been in front of
# every capture this project has ever made -- so "the write causes the freeze" and "the capture
# causes the freeze" have never been separated.
#
# This separates them. 0x100E InitiateCapture, sent by our own client, with no
# SetDevicePropValue before it, after it, or anywhere in the session. If the body freezes
# anyway, the write is not the cause and F043's mechanism stands on its own. If it does not
# freeze, the write is the cause and there is a capture path that leaves the body usable.
#
# WHAT IT WRITES
# --------------
# Nothing. This is deliberately the first experiment in the project that sets no property at
# all. It fires the shutter, which is a physical actuation, and leaves the frame on the camera
# rather than downloading it -- a download would need more operations than the question does.
#
# ORDER MATTERS AND IS THE POINT
# ------------------------------
# gphoto2 is used ONCE, at the very end, to read the shutter counter and prove a frame was
# really taken. It cannot be used earlier: it writes 0xD207 = 2 at session open, which would put
# back exactly the write this run exists to exclude.
#
# USAGE
#   tools/exp-37-raw-capture.sh
#
# EXIT
#   0  a usable reading (froze, or did not)
#   1  INVALID — no camera, or the raw capture was never accepted

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1
if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2; exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-37-raw-capture-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-37 -> $OUT"

ptp() { xt1-release-camera; timeout 90 tools/xt1-ptp.py "$@"; }
read_prop() { ( cd "$OUT" && timeout 150 xt1-gphoto2 --get-config "$1" 2>/dev/null ) \
              | sed -n 's/^Current: *//p' | head -1; }

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
if [ -z "$DEVNO" ]; then
  echo "INVALID — no camera on the bus. Nothing was sent." | tee "$OUT/09-verdict.txt"
  exit 1
fi

# D073: who else is on the camera. A gphoto2 here would write 0xD207 and silently undo the test.
{
  echo "### who else holds it (D073)"
  echo "device      : $DEVNO"
  pgrep -a -x gphoto2 2>/dev/null || echo "gphoto2     : not running"
  pgrep -a -x gvfsd-gphoto2 2>/dev/null || echo "gvfsd       : not running"
} | tee "$OUT/01-holders.txt"

# ---- step 1: the property, read only, before anything fires
ptp handback --dry-run >"$OUT/02-before.txt" 2>&1
BEFORE="$(sed -n 's/^current: *//p' "$OUT/02-before.txt" | head -1)"
echo "step 1: 0xD207 before = '${BEFORE}'"

# ---- step 2: THE EXPERIMENT. Two releases, nothing written, no download.
echo "step 2: capture x2 with no property written"
ptp capture --times 2 --gap 3 >"$OUT/03-capture.txt" 2>&1
CAP_RC=$?
cat "$OUT/03-capture.txt"
FIRST="$(sed -n 's/^capture 1: *\([a-z]*\).*/\1/p' "$OUT/03-capture.txt" | head -1)"
SECOND="$(sed -n 's/^capture 2: *\([a-z]*\).*/\1/p' "$OUT/03-capture.txt" | head -1)"

# ---- step 3: the property again, read only
ptp handback --dry-run >"$OUT/04-after.txt" 2>&1
AFTER="$(sed -n 's/^current: *//p' "$OUT/04-after.txt" | head -1)"
echo "step 3: 0xD207 after  = '${AFTER}'"

# ---- step 4: only now may gphoto2 open. It writes 0xD207=2 on open, which is why it is last.
echo "step 4: counter (gphoto2 last, because it writes 0xD207 on open)"
CNT="$(read_prop shuttercounter)"
echo "  counter: ${CNT:-unreadable}"

{
  echo "device|${DEVNO}"
  echo "before|${BEFORE:-unreadable}"
  echo "first|${FIRST:-no-line}"
  echo "second|${SECOND:-no-line}"
  echo "after|${AFTER:-unreadable}"
  echo "counter|${CNT:-unreadable}"
  echo "rc|${CAP_RC}"
} >"$OUT/05-summary.txt"
cat "$OUT/05-summary.txt"

if [ "$FIRST" != "ok" ]; then
  echo "INVALID for the causal question — the raw 0x100E was not accepted (${FIRST:-no answer}),"
  echo "so this run says nothing about whether a capture can freeze a body. The refusal is still"
  echo "recorded: a body that will not take a host InitiateCapture is its own finding."
elif [ "$SECOND" = "ok" ]; then
  echo "THE WRITE IS THE CAUSE. Two captures with no SetDevicePropValue anywhere and the body is"
  echo "still answering. Every previous freeze happened behind libgphoto2's 0xD207 = 2 at session"
  echo "open. A capture path that writes nothing leaves the body usable."
else
  echo "THE CAPTURE IS THE CAUSE. The second 0x100E was refused with nothing written anywhere in"
  echo "the session, so the freeze does not need the authority write. 0xD207 = 2 is a symptom of"
  echo "the frozen state rather than the thing that produces it."
fi | tee "$OUT/09-verdict.txt"

[ "$FIRST" = "ok" ] || exit 1
exit 0
