#!/usr/bin/env bash
# XT1 Revival — Experiment 21: give the stranded frame somewhere to go.
#
# Usage:  tools/exp-21-drain-pending.sh "PC SHOOT FIXED"
#         tools/exp-21-drain-pending.sh "PC SHOOT FIXED" --minutes 10
#
# WHY THIS EXISTS
#
#   The owner reports (2026-11-07 22:06, confirmed 2026-11-08 07:53): the camera fires
#   twice, the second frame sits unfinished on a black screen, the power switch does not
#   turn the body off, and -- the part that changes everything -- "cant navigate menu,
#   actions arent coming through the black screen."
#
#   Every remedy in docs/RECOVERY.md Steps 2 and 4 needs the menu. On a body whose
#   symptom IS an unreachable menu, that is the whole procedure asking the owner to use
#   the thing that is broken. So "fix the camera first" had nothing left in it that the
#   owner could actually reach.
#
#   This is the one exception. Candidate cause 4 -- stranded in a tethered mode with no
#   host -- has a remedy that needs no menu at all: ATTACH A HOST.
#
# THE MECHANISM, AND WHAT IS AND IS NOT ESTABLISHED
#
#   Established (F018 S2, from the owner's own connection-mode guide, and the camera's
#   behaviour on 5-6 Nov):
#     * in PC SHOOT FIXED a frame is written ONLY to the host, never to the memory card;
#     * the body stays in tethered mode across an unplug;
#     * body-triggered frames DO reach a host over this cable -- 620 KB of real image
#       data arrived from an operator press on 2026-11-06.
#
#   Therefore a frame taken in FIXED with no computer attached has nowhere to go. That
#   is a sufficient account of "an unfinished frame on a black screen" and of a power
#   switch the body will not honour while it believes a capture is in flight.
#
#   NOT established, and this is the hypothesis under test: that the body RETAINS such a
#   frame and will deliver it when a host finally appears -- in particular across the
#   battery pulls that have happened since. It may equally have been discarded. Nothing
#   measured so far distinguishes those.
#
#   So a negative here is weak and the verdict text says so. A positive is strong: a
#   frame arriving with nobody touching the camera can only have been one the body was
#   already holding.
#
# WHAT IT DOES TO THE CAMERA
#
#   Reads properties. Downloads whatever the camera pushes. WRITES NO PROPERTY and
#   TRIGGERS NO RELEASE -- that last point is load-bearing: this script must not add
#   actuations, because the actuation count is the evidence Experiment 20 depends on.
#   It records the counter before and after precisely so that can be checked rather
#   than asserted.
#
# ORDERING -- WHY THERE IS NOTHING TO CHOOSE BETWEEN
#
#   The owner asked to fix the camera before measuring it. The fix attempt above and
#   Experiment 20's measurement need the IDENTICAL physical setup: this body, this
#   cable, a tether profile. So they are one session, in this order, and the owner is
#   not being asked to pick. Run this first; if the body comes back, Step 2 of
#   RECOVERY.md becomes reachable again and the measurement is still available either
#   way.
#
# D045: a verdict is gated on positive proof the invocation reached the camera. "The
# tooling never ran" is INVALID here, a distinct outcome from "the camera held nothing".

set -uo pipefail

MODE="${1:-}"
if [ -z "$MODE" ]; then
    cat >&2 <<'EOF'
error: the camera's USB connection mode must be given explicitly.

  tools/exp-21-drain-pending.sh "PC SHOOT FIXED"
  tools/exp-21-drain-pending.sh "PC SHOOT AUTO"

Required by D050. Not bureaucracy: the mode IS the hypothesis under test here. A
drain that cannot name the mode cannot support or weaken cause 4.

If the screen is black and the menu is unreachable, report the mode the camera was
LAST set to -- it has been PC SHOOT FIXED since 4 November -- and say that you could
not confirm it. The script records your words verbatim either way.
EOF
    exit 2
fi
shift

MINUTES=10
while [ $# -gt 0 ]; do
    case "$1" in
        --minutes) MINUTES="${2:-}"; shift 2 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done
if ! [ "$MINUTES" -ge 1 ] 2>/dev/null; then
    echo "error: --minutes must be a positive integer" >&2; exit 2
fi

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$REPO/tools/xt1-env.sh" || exit 1

SLUG="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]' \
        | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//')"
SLUG="${SLUG:-unlabelled}"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$XT1_LOG_DIR/exp-21-$SLUG-$STAMP"
mkdir -p "$LOG"
printf '%s\n' "$MODE" > "$LOG/00-MODE-AS-REPORTED-BY-OPERATOR.txt"

DL="$LOG/frames"
mkdir -p "$DL"

echo "=============================================================="
echo " Experiment 21 — give the stranded frame somewhere to go"
echo " Connection mode (operator-reported) : $MODE"
echo " Waiting up to                       : $MINUTES min"
echo " Frames land in                      : $DL/"
echo " Writes no property. Triggers no release."
echo "=============================================================="

xt1-reap-orphans

read_prop() {  # read_prop <key> -> prints Current:, or nothing
    xt1-gphoto2 --get-config "$1" 2>/dev/null | sed -n 's/^Current: //p' | head -1
}

# ------------------------------------------------------- wait for the imaging personality
DEADLINE=$(( $(date +%s) + MINUTES * 60 ))
REACHED=0
BASE=""
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    if lsusb -d "$XT1_USB_VID:$XT1_USB_PID" > "$LOG/01-bus.txt" 2>&1; then
        BASE="$(read_prop shuttercounter)"
        if [ -n "$BASE" ]; then REACHED=1; break; fi
        echo "[$(date +%H:%M:%S)] camera present, shuttercounter not readable yet"
    else
        echo "[$(date +%H:%M:%S)] camera not on the bus in imaging mode — waiting"
    fi
    sleep 5
done

if [ "$REACHED" -ne 1 ]; then
    cat > "$LOG/VERDICT.txt" <<EOF
INVALID — never reached the camera within $MINUTES min.
mode reported : $MODE

This says NOTHING about whether the camera was holding a frame. Either it never
appeared on the bus in the imaging personality (04cb:$XT1_USB_PID), or it was in
MTP(PTP), which exposes four properties and not shuttercounter, or it was in service
mode (04cb:ff80), which runs no camera application at all.

Read $LOG/01-bus.txt for which.
EOF
    cat "$LOG/VERDICT.txt"
    exit 1
fi

cat "$LOG/01-bus.txt"
echo "[$(date +%H:%M:%S)] REACHED the camera. baseline actuations : $BASE"

# Context, read-only. capturemode is cause 2's witness; shutterspeed bears on cause 3,
# which the bright-light check already excluded (F023 addendum) -- recorded anyway so the
# exclusion rests on two independent observations rather than one report.
for k in capturemode shutterspeed expprogram iso batterylevel; do
    xt1-gphoto2 --get-config "$k" > "$LOG/02-$k.txt" 2>&1 || true
done
CM="$(sed -n 's/^Current: //p' "$LOG/02-capturemode.txt" 2>/dev/null | head -1)"
EP="$(sed -n 's/^Current: //p' "$LOG/02-expprogram.txt" 2>/dev/null | head -1)"
BL="$(sed -n 's/^Current: //p' "$LOG/02-batterylevel.txt" 2>/dev/null | head -1)"
echo "[$(date +%H:%M:%S)] capturemode ${CM:-unreadable} · expprogram ${EP:-unreadable} · battery ${BL:-unreadable}"

# What the camera says it is storing. In FIXED the card is bypassed, so a frame the body
# is holding is NOT expected to appear here -- this is recorded to establish that the
# storage view was checked, not because a hit is expected.
xt1-gphoto2 --storage-info > "$LOG/03-storage.txt" 2>&1 || true
xt1-gphoto2 --list-files   > "$LOG/04-list-files.txt" 2>&1 || true

# ------------------------------------------------------------------------- the drain
# --wait-event-and-download holds the session open and downloads anything the camera
# pushes of its own accord. It issues no capture. If the body is sitting on an
# undelivered frame, this is the destination it has been waiting for.
REMAIN=$(( DEADLINE - $(date +%s) ))
[ "$REMAIN" -lt 30 ] && REMAIN=30
echo
echo "[$(date +%H:%M:%S)] session open, waiting ${REMAIN}s for the camera to push anything."
echo "            DO NOT press the shutter during this step — a frame you take now is"
echo "            indistinguishable from a frame the body was already holding."
echo

# No --filename pattern on purpose. gphoto2's pattern codes are not in this build's
# documented option list, and this is not the moment to depend on one: the camera's own
# filename is better evidence anyway, because DSCF numbering ties the frame back to the
# body's own sequence. $DL is fresh per run, so there is nothing to collide with.
( cd "$DL" && xt1-gphoto2 --wait-event-and-download="${REMAIN}s" ) > "$LOG/05-drain.txt" 2>&1
DRAIN_RC=$?
echo "drain exit $DRAIN_RC" >> "$LOG/05-drain.txt"

AFTER="$(read_prop shuttercounter)"
NFRAMES=$(find "$DL" -type f | wc -l | tr -d ' ')

printf 'baseline %s\nafter    %s\nframes   %s\ndrain rc %s\n' \
    "$BASE" "${AFTER:-unreadable}" "$NFRAMES" "$DRAIN_RC" > "$LOG/06-counters.txt"

echo
echo "[$(date +%H:%M:%S)] actuations ${BASE} -> ${AFTER:-unreadable} · frames delivered: $NFRAMES"

# ------------------------------------------------------------------------- verdict
# The counter is what separates "the body handed over something it was holding" from
# "somebody pressed the shutter during the step". Without it a delivered frame proves
# nothing, which is the error class this project has retracted three verdicts for.
MOVED="unknown"
if [ "${AFTER:-x}" = "${BASE}" ]; then
    MOVED="no"
elif [ "${AFTER:-}" -gt "$BASE" ] 2>/dev/null; then
    MOVED="yes"
fi

{
if [ "$NFRAMES" -gt 0 ] && [ "$MOVED" = "no" ]; then
    cat <<EOF
DRAINED — the camera handed over $NFRAMES frame(s) it was already holding.
mode reported : $MODE

The actuation counter did NOT move ($BASE -> $AFTER), and no release was triggered by
this script, so the frame(s) in $DL/ were not taken during this step. The body was
holding undelivered image data and a host was all it needed.

This SUPPORTS candidate cause 4 (stranded in a tethered mode with no host) as the
mechanism behind the unfinished frame and the unresponsive power switch.

It does NOT by itself explain two actuations from one press. Cause 4 accounts for the
frame that will not finish; it does not account for a doubled release. Experiment 20
is still the measurement that settles that, and the camera is already set up for it.

Next: tools/exp-20-double-actuation.sh "$MODE"
Then: RECOVERY.md Step 2 — hand the mode back to MTP(PTP).
EOF
elif [ "$NFRAMES" -gt 0 ] && [ "$MOVED" = "yes" ]; then
    cat <<EOF
SELF-RELEASED — $NFRAMES frame(s) arrived AND the counter moved ($BASE -> ${AFTER:-unreadable}).
mode reported : $MODE

Read this as a POSITIVE result, not as noise. The reason that changed is new evidence.

This branch was labelled AMBIGUOUS until 2026-11-08, on the grounds that a moved counter
was equally consistent with the operator having pressed the shutter. The owner settled
that: "no pressing it does it 'automatically' once turned on". THE BODY RELEASES WITH NO
PRESS. So on a hands-off step a moving counter is the fault reproducing itself in front
of an instrument, which is what was wanted.

What this establishes:
  * the release fires with nothing touching the shutter button — witnessed by the
    camera's OWN actuation counter rather than by description;
  * $NFRAMES frame(s) of it are in $DL/ and their EXIF can be read. That settles which
    release mode produced them — and a dead DRIVE dial stuck on a two-frame mode would
    account for the count of two, which is the part cause 4 never explained.

What it does NOT establish: that the body was holding a PRE-EXISTING frame. Frames taken
during this step cannot be attributed to a buffer, so cause 4 is neither supported nor
weakened by this run. Separate questions; this answers the better one.

Next: read the EXIF of every file in $DL/, then Experiment 20 for actuations-per-press.
EOF
elif [ "$NFRAMES" -eq 0 ] && [ "$MOVED" = "no" ]; then
    cat <<EOF
NOTHING-PENDING — the session opened, the camera answered, and it pushed nothing.
mode reported : $MODE

Read this WEAKLY. It is equally consistent with:
  * the body never retained the frame — a battery pull has happened since;
  * the body retains it but only re-offers it after a release;
  * there was never an undelivered frame, and cause 4 is not the mechanism.

Nothing here chooses between those, so cause 4 is NOT excluded by this run.

What it DOES establish, and it is worth having: the camera is reachable, answering
property reads and holding a session — so the body is not bricked, and Experiment 20
can run right now on this same setup.

Next: tools/exp-20-double-actuation.sh "$MODE"
EOF
else
    cat <<EOF
INCONCLUSIVE — frames $NFRAMES, counter $BASE -> ${AFTER:-unreadable} (movement: $MOVED).
mode reported : $MODE

The counter could not be re-read, so nothing can be attributed. Read $LOG/05-drain.txt
for what the camera said. Not a result about the camera.
EOF
fi
} | tee "$LOG/VERDICT.txt"

echo
echo "logs: $LOG/"
xt1-handback-reminder
