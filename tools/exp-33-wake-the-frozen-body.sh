#!/usr/bin/env bash
# exp-33-wake-the-frozen-body.sh — which of the cheap, cable-free actions brings the capture
# engine back?
#
# WHY THIS EXISTS
# ---------------
# F043: a host capture delivers a frame and the body's screen goes dark, after which
# `InitiateCapture` and every `0x1016` write return `0x2019 PTP Device Busy` while property
# reads and file operations keep answering. That makes the camera a one-photograph-per-plug-in
# device, which is fatal for anything meant to replace a shutter button.
#
# So: can it be woken without unplugging? Three candidates, in order of cost:
#
#   1. NOTHING. Time alone. A body that recovers in a minute is an inconvenience; a body that
#      never recovers is a design constraint. This is the cheapest possible answer and it has
#      never been tried -- every previous session unplugged or gave up first.
#   2. A USB PORT RESET (`USBDEVFS_RESET`). F040 measured this as the *harmless* intervention:
#      it preserves the actuation counter and the device number, unlike a re-enumeration.
#   3. A SESSION-LEVEL RESET (`--reset`), or failing that, any accepted property write. This
#      tests whether the freeze lives in the PTP session rather than in the body.
#
# A fourth candidate exists and is deliberately NOT tried: `0xD15D SetUSBMode`. It is barred
# (D029) -- it is the command that changes the camera's connection mode, and it is exactly the
# sort of write that can leave a body needing a menu it cannot show. If 1-3 all fail, the
# remaining options are the owner's hands and the cable, in that order.
#
# The probe is a real capture, not a config read: the refusal is on `InitiateCapture`, so
# anything softer would report "alive" for a body that cannot take a photograph. A probe that
# SUCCEEDS ends the run -- the method is found, and there is no reason to keep firing.
#
# USAGE
#   tools/exp-33-wake-the-frozen-body.sh
#
# EXIT
#   0  the camera took a photograph again (the verdict names which step did it)
#   1  no step brought it back

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
cd "$REPO" || exit 1

if ! source "$HERE/xt1-env.sh" >/dev/null 2>&1; then
  echo "error: tools/xt1-env.sh failed to load" >&2; exit 1
fi
xt1-no-handback-reminder

OUT="protocol/usb-ptp/logs/exp-33-wake-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "error: cannot create $OUT" >&2; exit 1; }
OUT_ABS="$(cd "$OUT" && pwd)"
source "$HERE/xt1-env.sh" >"$OUT/00-env.txt" 2>&1
echo "exp-33 -> $OUT"

g() { ( cd "$OUT_ABS" && timeout 120 xt1-gphoto2 "$@" ); }

DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
DEVNO="${DEVNO:-unknown}"
read_prop() { g --get-config "$1" 2>/dev/null | sed -n 's/^Current: *//p' | head -1; }
read_counter() { read_prop shuttercounter; }

WOKE_AT=""
ATTEMPTS=0

# A preview was capture-independent on 9 November (F042 got frames under a dark screen), so it
# was meant to be the control that says "the body is still there" even when a probe fails.
# CORRECTION, after the run: it is not. At 00:44 the preview returned -1 Unspecified error, so
# this freeze is deeper than F042's and the control is only a control when it answers.
preview_ok() {
  local tag="$1"
  g --capture-preview --filename "$OUT_ABS/pv-$tag.jpg" >"$OUT/probe-preview-$tag.txt" 2>&1
  [ -s "$OUT_ABS/pv-$tag.jpg" ] && echo yes || echo no
}

# The probe: one real capture. Success ends the run.
probe() {
  local step="$1" before after rc secs t a b
  ATTEMPTS=$((ATTEMPTS + 1))
  before="$(read_counter)"
  t="$(date +%s%N)"
  g --capture-image-and-download --filename "$OUT_ABS/wake-$step.jpg" >"$OUT/probe-capture-$step.txt" 2>&1
  rc=$?
  secs="$(awk -v t="$t" -v n="$(date +%s%N)" 'BEGIN{printf "%.1f", (n-t)/1000000000}')"
  after="$(read_counter)"
  {
    echo "### probe $step -- $2"
    echo "device number : $DEVNO"
    echo "exit          : $rc"
    echo "elapsed       : ${secs}s"
    echo "counter       : $before -> $after"
    if [ -s "$OUT_ABS/wake-$step.jpg" ]; then
      echo "frame         : $(stat -c %s "$OUT_ABS/wake-$step.jpg") bytes"
      exiftool -q -s -ISO -ExposureTime -ExposureProgram "$OUT_ABS/wake-$step.jpg" 2>&1
    else
      echo "frame         : none"
      grep -m3 -i 'busy\|error' "$OUT/probe-capture-$step.txt" 2>/dev/null
    fi
  } >"$OUT/03-probe-$step.txt" 2>&1

  echo "  probe $step: exit $rc, ${secs}s, counter $before -> $after, frame $([ -s "$OUT_ABS/wake-$step.jpg" ] && echo YES || echo no)"
  [ -s "$OUT_ABS/wake-$step.jpg" ]
}

{
  echo "### baseline -- is it still frozen?"
  echo "device number : $DEVNO"
  echo "counter       : $(read_counter)"
  echo "expprogram    : $(read_prop expprogram)"
  echo "iso           : $(read_prop iso)"
  echo "preview works : $(preview_ok base)"
} >"$OUT/01-baseline.txt" 2>&1
cat "$OUT/01-baseline.txt"

# ---------------------------------------------------------------- step 1: time alone
echo "step 1: idle retry (60 s, nothing done to the camera)"
FIRST_PROBE_AT="$(date +%s)"
if probe 1 "idle: the first probe, no intervention"; then WOKE_AT="nothing -- it had already recovered"; fi

if [ -z "$WOKE_AT" ]; then
  sleep 60
  if probe 2 "idle: after 60 s of doing nothing"; then WOKE_AT="60 s of doing nothing"; fi
fi

# ------------------------------------------------------------- step 2: a port reset
if [ -z "$WOKE_AT" ]; then
  echo "step 2: USBDEVFS_RESET (F040: preserves the counter and the device number)"
  timeout 60 python3 tools/xt1-usb-reset.py >"$OUT/02-reset.txt" 2>&1
  echo "reset exit: $?" >>"$OUT/02-reset.txt"
  sleep 4
  DEVNO="$(lsusb -d 04cb:02bf 2>/dev/null | sed -n 's/^Bus \([0-9]*\) Device \([0-9]*\).*/\1\/\2/p')"
  echo "device after reset: ${DEVNO:-absent}; preview: $(preview_ok afterreset)" >>"$OUT/02-reset.txt"
  if probe 3 "after USBDEVFS_RESET"; then WOKE_AT="a USBDEVFS_RESET"; fi
fi

# ------------------------------------------------------- step 3: a session-level reset
if [ -z "$WOKE_AT" ]; then
  echo "step 3: session-level reset"
  if g --help 2>&1 | grep -q -- '--reset'; then
    g --reset >"$OUT/04-session-reset.txt" 2>&1
    echo "gphoto2 --reset exit: $?" >>"$OUT/04-session-reset.txt"
  else
    # No --reset in this build. The nearest equivalent that is not barred is asking for a
    # property write the body should always accept -- and recording the refusal, which is
    # itself the evidence that the write path is still shut.
    echo "this gphoto2 has no --reset" >"$OUT/04-session-reset.txt"
    g --set-config capturemode=Self-timer >>"$OUT/04-session-reset.txt" 2>&1
    echo "set-config capturemode exit: $?" >>"$OUT/04-session-reset.txt"
  fi
  sleep 2
  if probe 4 "after a session-level reset attempt"; then WOKE_AT="a session-level reset"; fi
fi

# ------------------------------------------------------------------------- verdict
{
  echo "### verdict"
  echo "device        : $DEVNO"
  echo "probes fired  : $ATTEMPTS (one photograph each if they had worked)"
  echo "counter       : $(read_counter)"
  echo "preview works : $(preview_ok final)"
  echo
  if [ -n "$WOKE_AT" ]; then
    echo "THE CAMERA TOOK A PHOTOGRAPH AGAIN."
    echo "What brought it back: $WOKE_AT."
    echo
    echo "That is the answer the accessory needs: the freeze is recoverable without pulling the"
    echo "cable, by that method. Repeat it once before trusting it -- one recovery is one sample."
  else
    echo "NO SOFTWARE STEP BROUGHT THE CAPTURE ENGINE BACK."
    echo
    echo "Idle time, a port reset and a session reset all failed. Property reads still answer;"
    echo "the preview path did NOT -- it worked at 23:34 on 9 November, so this state is deeper,"
    echo "not merely longer. The remaining options need hands: the cable, or the body's own"
    echo "controls. That makes the one-shot limit a hardware or mode-level condition, and it"
    echo "moves the question to whether pressing the body's shutter button clears it -- which"
    echo "also answers F038's handover question in the same motion."
  fi
} >"$OUT/05-verdict.txt" 2>&1

echo
cat "$OUT/05-verdict.txt"
echo
echo "logs: $OUT"
[ -n "$WOKE_AT" ] && exit 0 || exit 1
