#!/usr/bin/env bash
# XT1 Revival — Experiment 20: one press, how many actuations? And whose fault?
#
# Usage:  tools/exp-20-double-actuation.sh "PC SHOOT AUTO"
#         tools/exp-20-double-actuation.sh "PC SHOOT FIXED" --minutes 15
#
# THE SYMPTOM THIS EXISTS FOR
#
#   The owner reports (2026-11-07 22:02 and 22:06): the camera fires twice from one
#   press, the second frame sits unfinished on a black screen, and the power switch
#   does not turn the camera off. It persists across a battery change.
#
# WHY GUESSING IS NOT GOOD ENOUGH HERE
#
#   Four causes fit that description and they have completely different remedies:
#
#     1. the repaired shutter button's contact is bouncing or sticking   -> hardware
#     2. the body is in a two-frame DRIVE state (multi-exposure, BKT)    -> dead dial
#     3. LONG EXPOSURE NR is taking a matching dark frame                -> one menu item
#     4. the body is stranded in a tethered mode with no host            -> one menu item
#
#   "I pressed it and it fired twice" is an ATTEMPT, not a measurement (D042).
#   `shuttercounter` is the camera's own actuation count and is the witness: it moved
#   48815 -> 48825 under ten operator presses on 2026-11-05, so it is known to respond
#   on this body.
#
# THE DISCRIMINATOR
#
#   Compare actuations-per-BUTTON-press against actuations-per-HOST-trigger. The body
#   cannot tell the two apart anywhere except at the button itself:
#
#     button 2, host 1  -> the BUTTON is doubling. Causes 2/3/4 excluded. Hardware.
#     button 2, host 2  -> the BODY is doubling. The button is fine; cause 2 or 3.
#     button 1, host 1  -> not reproducible right now; record conditions. This is a
#                          fact about the session, NOT evidence the owner misreported.
#     button 0          -> release inhibited (F015/F016: SHOOT WITHOUT LENS). Says
#                          nothing about doubling either way.
#
# HOW IT RUNS
#
#   No prompts. The owner is in chat, not at this terminal, so the interactive shape
#   this project keeps reaching for does not fit: it polls the counter and groups
#   actuations that arrive close together into one press. Press whenever you like,
#   as often as you like, and walk away when you are done.
#
# MODE WARNING, AND IT CUTS BOTH WAYS
#
#   `shuttercounter` is only exposed in a tether profile, so this REQUIRES the camera
#   in PC SHOOT AUTO or PC SHOOT FIXED. But a tether mode is also candidate cause 4 —
#   in FIXED the frame is withheld from the card entirely (F018 §2) and the camera is
#   documented as staying in tethered mode across a disconnect. So:
#
#     * prefer PC SHOOT AUTO. It still writes to the card, which keeps cause 4 out of
#       the measurement instead of baking it in.
#     * put the camera back to MTP(PTP) when finished.
#
# Writes no property. Reads `shuttercounter`, and triggers the release once at the end.

set -uo pipefail

MODE="${1:-}"
if [ -z "$MODE" ]; then
    cat >&2 <<'EOF'
error: the camera's USB connection mode must be given explicitly.

  tools/exp-20-double-actuation.sh "PC SHOOT AUTO"
  tools/exp-20-double-actuation.sh "PC SHOOT FIXED"

Read it off the camera at:
  MENU -> SET UP -> CONNECTION SETTING -> PC CONNECTION MODE

Required by D050. Not bureaucracy here either: being in a tethered mode is itself one
of the four candidate causes of the symptom under test, so a run that cannot name the
mode cannot exclude it.
EOF
    exit 2
fi
shift

MINUTES=15
POLL=2              # seconds between counter reads
BURST_GAP=8         # actuations within this many seconds count as ONE press
SKIP_HOST=0
while [ $# -gt 0 ]; do
    case "$1" in
        --minutes)   MINUTES="${2:-}"; shift 2 ;;
        --burst-gap) BURST_GAP="${2:-}"; shift 2 ;;
        --no-host)   SKIP_HOST=1; shift ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done
for n in MINUTES BURST_GAP; do
    if ! [ "${!n}" -ge 1 ] 2>/dev/null; then
        echo "error: --${n,,} must be a positive integer" >&2; exit 2
    fi
done

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$REPO/tools/xt1-env.sh" || exit 1

SLUG="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]' \
        | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//')"
SLUG="${SLUG:-unlabelled}"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$XT1_LOG_DIR/exp-20-$SLUG-$STAMP"
mkdir -p "$LOG"
printf '%s\n' "$MODE" > "$LOG/00-MODE-AS-REPORTED-BY-OPERATOR.txt"

echo "=============================================================="
echo " Experiment 20 — one press, how many actuations?"
echo " Connection mode (operator-reported) : $MODE"
echo " Watching for                        : $MINUTES min"
echo " Actuations within ${BURST_GAP}s count as one press"
echo " Logs                                : $LOG/"
echo "=============================================================="

xt1-reap-orphans

read_counter() {  # prints the camera's actuation count, or nothing
    xt1-gphoto2 --get-config shuttercounter 2>/dev/null \
        | sed -n 's/^Current: //p' | head -1
}

# ------------------------------------------------- wait for the camera, then baseline
DEADLINE=$(( $(date +%s) + MINUTES * 60 ))
BASE=""
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    if lsusb -d "$XT1_USB_VID:$XT1_USB_PID" > "$LOG/01-bus.txt" 2>&1; then
        BASE="$(read_counter)"
        [ -n "$BASE" ] && break
        echo "[$(date +%H:%M:%S)] camera present, shuttercounter not readable yet"
    else
        echo "[$(date +%H:%M:%S)] camera not on the bus in imaging mode — waiting"
    fi
    sleep 5
done

if ! [ "${BASE:-}" -ge 0 ] 2>/dev/null; then
    cat > "$LOG/VERDICT.txt" <<EOF
NOT-RUN: never obtained a shuttercounter baseline within $MINUTES min.
mode reported : $MODE

This is not a result about the camera. Either it never appeared on the bus in imaging
mode, or it was in MTP(PTP), which exposes four properties and not this one.
EOF
    cat "$LOG/VERDICT.txt"
    exit 1
fi

cat "$LOG/01-bus.txt"
echo "[$(date +%H:%M:%S)] baseline actuations : $BASE"
printf 'baseline %s at %s\n' "$BASE" "$(date -Is)" > "$LOG/02-counter-baseline.txt"

# Context that bears directly on the candidates. Shutter speed in particular: LONG
# EXPOSURE NR only engages on long exposures, so a fast shutter excludes cause 3
# without anyone walking to the camera.
for k in capturemode iso shutterspeed expprogram; do
    xt1-gphoto2 --get-config "$k" > "$LOG/03-$k.txt" 2>&1 || true
done
SS="$(sed -n 's/^Current: //p' "$LOG/03-shutterspeed.txt" 2>/dev/null | head -1)"
CM="$(sed -n 's/^Current: //p' "$LOG/03-capturemode.txt" 2>/dev/null | head -1)"
echo "[$(date +%H:%M:%S)] shutter speed ${SS:-unreadable} · capturemode ${CM:-unreadable}"

# ------------------------------------------------------------------ watch for presses
echo
echo "Press the camera's own shutter button whenever you like, as many times as you"
echo "like. Nothing to time, no window to hit. Extra presses only sharpen the result."
echo

BURSTS=()            # actuation count per detected press
cur_burst=0
last_move=0
prev="$BASE"
drops=0

while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    sleep "$POLL"
    now_t=$(date +%s)

    if ! lsusb -d "$XT1_USB_VID:$XT1_USB_PID" >/dev/null 2>&1; then
        drops=$(( drops + 1 ))
        printf '%s camera left the bus\n' "$(date -Is)" >> "$LOG/04-timeline.txt"
        continue
    fi

    now="$(read_counter)"
    if ! [ "${now:-}" -ge 0 ] 2>/dev/null; then
        printf '%s counter unreadable\n' "$(date -Is)" >> "$LOG/04-timeline.txt"
        continue
    fi

    if [ "$now" -gt "$prev" ]; then
        d=$(( now - prev ))
        printf '%s +%d  (%s -> %s)\n' "$(date -Is)" "$d" "$prev" "$now" >> "$LOG/04-timeline.txt"
        if [ "$cur_burst" -gt 0 ] && [ $(( now_t - last_move )) -gt "$BURST_GAP" ]; then
            BURSTS+=("$cur_burst")
            echo "[$(date +%H:%M:%S)] press recorded: $cur_burst actuation(s)"
            cur_burst=0
        fi
        cur_burst=$(( cur_burst + d ))
        last_move="$now_t"
        prev="$now"
    elif [ "$cur_burst" -gt 0 ] && [ $(( now_t - last_move )) -gt "$BURST_GAP" ]; then
        BURSTS+=("$cur_burst")
        echo "[$(date +%H:%M:%S)] press recorded: $cur_burst actuation(s)"
        cur_burst=0
    fi
done
[ "$cur_burst" -gt 0 ] && BURSTS+=("$cur_burst")

AFTER_BUTTON="$prev"
printf '%s\n' "${BURSTS[@]:-}" > "$LOG/05-bursts.txt"

# ------------------------------------------------------------------ host trigger
HOST_DELTA="?"
if [ "$SKIP_HOST" -eq 0 ] && lsusb -d "$XT1_USB_VID:$XT1_USB_PID" >/dev/null 2>&1; then
    echo
    echo "[$(date +%H:%M:%S)] triggering the release from the host — hands off the camera"
    before_host="$AFTER_BUTTON"
    xt1-gphoto2 --trigger-capture > "$LOG/06-host-trigger.txt" 2>&1
    printf 'exit %d\n' "$?" >> "$LOG/06-host-trigger.txt"
    sleep 6
    after_host="$(read_counter)"
    if [ "${after_host:-}" -ge 0 ] 2>/dev/null; then
        HOST_DELTA=$(( after_host - before_host ))
        printf 'host trigger: delta %d (%s -> %s)\n' \
            "$HOST_DELTA" "$before_host" "$after_host" > "$LOG/07-host-delta.txt"
        echo "[$(date +%H:%M:%S)] host trigger produced $HOST_DELTA actuation(s)"
    else
        printf 'host trigger: counter unreadable afterwards\n' > "$LOG/07-host-delta.txt"
    fi
elif [ "$SKIP_HOST" -eq 0 ]; then
    printf 'host trigger: skipped, camera off the bus at the end of the window\n' \
        > "$LOG/07-host-delta.txt"
fi

# ------------------------------------------------------------------ verdict
#
# The DISTRIBUTION is reported, never averaged. One 2 among 1s is as interesting as a
# uniform 2 — intermittency is exactly how a repaired contact fails.
btn_max=0 btn_min=0
if [ "${#BURSTS[@]}" -gt 0 ]; then
    btn_min=${BURSTS[0]}
    for d in "${BURSTS[@]}"; do
        [ "$d" -gt "$btn_max" ] && btn_max="$d"
        [ "$d" -lt "$btn_min" ] && btn_min="$d"
    done
fi

VERDICT="INCONCLUSIVE"
WHY="the samples do not separate the candidates"

if [ "${#BURSTS[@]}" -eq 0 ]; then
    VERDICT="NO-PRESSES-SEEN"
    WHY="the counter never moved. Equally consistent with nobody pressing, with the
     release being inhibited (F015/F016: SHOOT WITHOUT LENS), and with the camera
     being off the bus when it mattered — ${drops} dropout(s) were logged. Nothing is
     concluded from this (D042)."
elif [ "$btn_max" -ge 2 ] && [ "$HOST_DELTA" = "1" ]; then
    VERDICT="BUTTON-DOUBLING"
    WHY="a button press produced up to $btn_max actuations while a host trigger produced
     exactly 1. The body fires once when asked over the cable, so the doubling
     originates at the shutter button itself — the contact previously repaired.
     Camera-side causes are excluded: a two-frame DRIVE state, LONG EXPOSURE NR and a
     tethered-mode strand would each double the host trigger too."
elif [ "$btn_max" -ge 2 ] && [ "$HOST_DELTA" -ge 2 ] 2>/dev/null; then
    VERDICT="BODY-DOUBLING"
    WHY="both paths produced 2 or more actuations, so the button is not the variable.
     The body is taking two frames per release: a two-frame DRIVE state (multi-exposure
     or bracketing — unreachable, the dial is dead) or LONG EXPOSURE NR adding a dark
     frame. Shutter speed this session: ${SS:-unreadable}; capturemode: ${CM:-unreadable}."
elif [ "$btn_max" -eq 1 ] && [ "$HOST_DELTA" = "1" ]; then
    VERDICT="NOT-REPRODUCED"
    WHY="every press produced exactly one actuation, and so did the host trigger. The
     symptom did not occur under these conditions. That is a fact about this session
     and NOT evidence it was misreported — light level, aperture and shutter speed all
     differ from the owner's. Shutter speed here: ${SS:-unreadable}."
elif [ "$btn_max" -ge 2 ]; then
    VERDICT="DOUBLING-ORIGIN-UNKNOWN"
    WHY="the button produced up to $btn_max actuations, so the doubling is REAL and
     measured. But the host trigger returned no usable count (delta '$HOST_DELTA'), so
     the discriminator is missing and the origin is not established."
fi

{
    echo "Experiment 20 — one press, how many actuations?"
    echo "timestamp        : $STAMP"
    echo "MODE (operator)  : $MODE"
    echo "baseline         : $BASE -> $AFTER_BUTTON"
    echo "presses detected : ${#BURSTS[@]}"
    echo "actuations each  : ${BURSTS[*]:-none}  (min $btn_min, max $btn_max)"
    echo "host trigger     : $HOST_DELTA"
    echo "bus dropouts     : $drops"
    echo "shutter speed    : ${SS:-unreadable}"
    echo "capturemode      : ${CM:-unreadable}"
    echo
    echo "VERDICT: $VERDICT"
    echo "  $WHY"
    echo
    echo "Verdicts name what was MEASURED, never what was felt (D042)."
    echo "  BUTTON-DOUBLING         button >=2, host 1   -> hardware, at the button"
    echo "  BODY-DOUBLING           button >=2, host >=2 -> camera state, not the button"
    echo "  NOT-REPRODUCED          both 1               -> no doubling in these conditions"
    echo "  DOUBLING-ORIGIN-UNKNOWN button >=2, host '?' -> real, origin unestablished"
    echo "  NO-PRESSES-SEEN         counter never moved  -> no measurement (D045)"
} | tee "$LOG/VERDICT.txt"

echo
echo "Logs: $LOG/"
# The hand-back reminder is printed by xt1-env.sh's EXIT trap (D053), so it also
# appears on the early exits above, which are the runs most likely to end with the
# camera still sitting in a tether mode.
