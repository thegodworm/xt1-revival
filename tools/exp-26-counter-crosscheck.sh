#!/usr/bin/env bash
# XT1 Revival — Experiment 26: does 0xD154 really carry the actuation counter?
#
# Usage:  tools/exp-26-counter-crosscheck.sh "PC SHOOT FIXED"
#
# WHY THIS EXISTS
#
#   F036 decoded the camera's `0xD154 ShotCount` as the actuation count shifted left 16
#   bits. Three readings support it, and one of them is paired: the 6 November
#   `--list-all` dump printed ShotCount as -1092943872 (= 0xBEDB0000 = 48859 << 16) and
#   /main/status/shuttercounter as 48859 in the same session. 4 November decoded to
#   48810, 9 November to 48861.
#
#   That is Observed, not Confirmed, because ONE PAIRED READ IS ONE SESSION. This script
#   is the second pairing. It is the cheapest open item in the project: no write, no
#   release, no menu, no risk.
#
# WHY ONE INVOCATION AND NOT TWO
#
#   gphoto2 opens and closes a PTP session per invocation. The claim under test is that
#   both numbers describe the SAME instant of the camera's state, so reading them in two
#   invocations would leave exactly the gap the claim needs closed — and a body that
#   re-enumerates every few minutes (D020) makes "a few seconds apart" worth ruling out.
#   One invocation, four reads, interleaved shuttercounter/ShotCount/shuttercounter/
#   ShotCount: the repeat also shows whether the value moved mid-session.
#
# WHAT IT DOES TO THE CAMERA
#
#   Reads four properties. Writes NOTHING, triggers NO release, deletes NOTHING, opens
#   no vendor opcode. Safe in any connection mode, though it can only return a result in
#   the tethering profile: `0xD154` is not exposed in MTP(PTP)'s four-property set, and
#   the script says INVALID rather than pretending otherwise.
#
# WHAT A PASS DOES AND DOES NOT BUY
#
#   It confirms the ENCODING. It does NOT make the counter a second witness: 0xD154,
#   0xD310 and shuttercounter are three views of what is almost certainly one stored
#   value, so agreement between them says nothing about whether an exposure happened.
#   F032's zero still rests on F033's mechanical gate, exactly as amended.
#
#   It also fixes what "now" means for the fault question: F036 measured 48861 on
#   9 November at 18:44, so that is the baseline App-anything from here compares against.

set -uo pipefail

MODE="${1:-}"
if [ -z "$MODE" ]; then
    cat >&2 <<'EOF'
error: the camera's USB connection mode must be given explicitly.

  tools/exp-26-counter-crosscheck.sh "PC SHOOT FIXED"

Required by D050. The 0xD154 property is absent from MTP(PTP)'s four-property profile,
so the mode decides whether this run can produce a result at all. If you cannot reach
the menu to check, say so and pass what it was last set to — the script records your
words verbatim and will label the run accordingly.
EOF
    exit 2
fi
shift
if [ $# -gt 0 ]; then
    echo "error: unexpected argument: $1" >&2
    exit 2
fi

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$REPO/tools/xt1-env.sh" || exit 1

SLUG="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]' \
        | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//')"
SLUG="${SLUG:-unlabelled}"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$XT1_LOG_DIR/exp-26-counter-crosscheck-$SLUG-$STAMP"
mkdir -p "$LOG"
printf '%s\n' "$MODE" > "$LOG/00-MODE-AS-REPORTED-BY-OPERATOR.txt"

echo "=============================================================="
echo " Experiment 26 — does 0xD154 carry the actuation counter?"
echo " Connection mode (operator-reported) : $MODE"
echo " One session. Reads only. Writes nothing, fires nothing."
echo " Logs                                : $LOG/"
echo "=============================================================="
echo

xt1-reap-orphans

# read_current <widget> -> the widget's Current value, or empty.
# `head -1` is inside a capture, never used to read an exit status (D035).
read_current() {
    xt1-gphoto2 --get-config "$1" 2>/dev/null | sed -n 's/^Current: //p' | head -1
}

# ---------------------------------------------------------------- reachability
echo "--- lsusb ---"
if ! lsusb -d "$XT1_USB_VID:$XT1_USB_PID" > "$LOG/01-bus.txt" 2>&1; then
    echo "no Fujifilm imaging device (04cb:$XT1_USB_PID) on the bus." | tee -a "$LOG/01-bus.txt"
fi
cat "$LOG/01-bus.txt"
echo

# ------------------------------------------------- which key resolves 0xD154
# The 6 November dump enumerated the property via --list-all, so the accepted
# --get-config key was never established. Two candidates, tried in one pre-flight
# invocation each; recorded either way so a failed resolution is visible in the log
# rather than looking like an unreadable camera.
echo "--- resolving the 0xD154 key (pre-flight, read-only) ---"
SHOTCOUNT_KEY=""
for cand in /main/other/d154 ShotCount; do
    echo "try: xt1-gphoto2 --get-config $cand"
    v="$(read_current "$cand")"
    printf '%s\t%s\n' "$cand" "${v:-<no Current: line>}" | tee -a "$LOG/02-key-resolution.txt"
    if [ -n "$v" ] && [ "$SHOTCOUNT_KEY" = "" ]; then
        SHOTCOUNT_KEY="$cand"
    fi
done
if [ -z "$SHOTCOUNT_KEY" ]; then
    cat > "$LOG/VERDICT.txt" <<EOF
INVALID — neither key for 0xD154 resolved, so the pairing was never attempted.
mode reported : $MODE

Not a result about the camera. The likely causes, in order:

  * the body is in MTP(PTP), whose profile exposes four properties and not 0xD154;
  * the body is in service mode (04cb:ff80), which runs no camera application;
  * the property answers GetDevicePropDesc with 0x200A in this state (F036 recorded
    0xD154 present and readable in PC SHOOT FIXED on 4 and 9 November, so this would
    be new and is worth knowing).

See $LOG/02-key-resolution.txt for what each candidate returned.

Next: put PC CONNECTION MODE back to PC SHOOT FIXED and re-run. Read-only; nothing was
written.
EOF
    cat "$LOG/VERDICT.txt"
    echo "logs: $LOG/"
    exit 1
fi
echo "resolved : $SHOTCOUNT_KEY"
echo

# --------------------------------------------------------- the paired read, ONE session
CMD=(xt1-gphoto2 --get-config shuttercounter --get-config "$SHOTCOUNT_KEY" \
                 --get-config shuttercounter --get-config "$SHOTCOUNT_KEY")
{ printf 'RUN:'; printf ' %q' "${CMD[@]}"; printf '\n'; } | tee "$LOG/03-run.txt"

"${CMD[@]}" > "$LOG/03-paired-read.txt" 2>&1
RC=$?
printf 'exit %s\n' "$RC" >> "$LOG/03-paired-read.txt"
cat "$LOG/03-paired-read.txt"
echo

# ---------------------------------------------------------------- decode
awk '/^Label: /{lab=$0; sub(/^Label: /,"",lab)}
     /^Current: /{cur=$0; sub(/^Current: /,"",cur); print lab "\t" cur}' \
    "$LOG/03-paired-read.txt" > "$LOG/04-pairs.tsv"
cat "$LOG/04-pairs.tsv"

mapfile -t CUR < <(cut -f2 "$LOG/04-pairs.tsv")
C1="${CUR[0]:-}"; D1="${CUR[1]:-}"; C2="${CUR[2]:-}"; D2="${CUR[3]:-}"

is_num() { [[ "${1:-}" =~ ^-?[0-9]+$ ]]; }

# 0xD154 is a 32-bit word. gphoto2 renders it SIGNED in the widget tree and UNSIGNED in
# --summary, which is why it read as noise for two days (F036). Mask before shifting.
decode() { printf '%s' "$(( ($1 & 0xFFFFFFFF) >> 16 ))"; }
low16()  { printf '%s' "$(( $1 & 0xFFFF ))"; }

echo
if ! is_num "$C1" || ! is_num "$D1" || ! is_num "$C2" || ! is_num "$D2"; then
    cat > "$LOG/VERDICT.txt" <<EOF
INVALID — the paired read did not return four numbers.
mode reported : $MODE
read 1 : shuttercounter=${C1:-<missing>}  $SHOTCOUNT_KEY=${D1:-<missing>}
read 2 : shuttercounter=${C2:-<missing>}  $SHOTCOUNT_KEY=${D2:-<missing>}

The invocation ran (exit $RC) but at least one Current: line is absent or non-numeric.
That is either a mode that does not expose the property, or a session that ended badly
(D025). Not a statement about the encoding.

See $LOG/03-paired-read.txt.
EOF
    cat "$LOG/VERDICT.txt"
    echo "logs: $LOG/"
    exit 1
fi

SH1="$(decode "$D1")"; SH2="$(decode "$D2")"
LO1="$(low16 "$D1")";  LO2="$(low16 "$D2")"

printf '%-14s %-14s %-12s %-8s %-8s\n' "pair" "shuttercounter" "ShotCount" ">>16" "low16"
printf '%-14s %-14s %-12s %-8s %-8s\n' "1" "$C1" "$D1" "$SH1" "$LO1"
printf '%-14s %-14s %-12s %-8s %-8s\n' "2" "$C2" "$D2" "$SH2" "$LO2"
echo

QUIET="yes"
[ "$C1" = "$C2" ] && [ "$D1" = "$D2" ] || QUIET="no"

{
if [ "$SH1" = "$C1" ] && [ "$SH2" = "$C2" ] && [ "$QUIET" = "yes" ]; then
    cat <<EOF
CONFIRMED — the encoding holds twice inside one session.
mode reported : $MODE

  shuttercounter       $C1  (repeated: $C2)
  $SHOTCOUNT_KEY       $D1  (repeated: $D2)
  ShotCount >> 16      $SH1 / $SH2   <- equal to shuttercounter in both reads
  low 16 bits          $LO1 / $LO2

Both numbers were read in ONE gphoto2 invocation, so one PTP session, with the pairing
repeated either side of the session. That is the second paired read F036 asked for and
the 6 November pair is now reproduced on another day.

What this establishes: 0xD154 ShotCount = actuation count << 16. The counter can be read
as an ordinary property where the status widget is not in the config tree.

What it does NOT establish: that the counter is a trustworthy witness. These are three
renders of one stored value, most likely, so this is a second READ PATH, not a second
instrument. F032's zero still rests on F033's mechanical gate.

Live baseline for anything measured from here: $C1. Not 48859 — that is F032's bracket.

Next: F036's "Observed" can be raised to Confirmed, and the queue is unblocked for the
F032 (a)/(b) separating test, exp-21, exp-20 and Experiment 7 run 6 in this same profile.
EOF
elif [ "$QUIET" = "no" ]; then
    cat <<EOF
INCONCLUSIVE — the values moved during the read, so no pairing is claimed.
mode reported : $MODE

  shuttercounter  $C1 -> $C2
  $SHOTCOUNT_KEY  $D1 -> $D2
  >>16            $SH1 / $SH2

An actuation during the read would do this, and so would the volatile-count behaviour in
F034. Either way the two reads no longer describe one instant, which is the whole point
of the pairing. Re-run with the camera untouched and unplugged from anything else (D073).

Note the decode still agrees or disagrees in the table above; read it as a hint only.
EOF
else
    cat <<EOF
NOT REPRODUCED — the encoding did not hold in this session.
mode reported : $MODE

  shuttercounter  $C1 / $C2
  $SHOTCOUNT_KEY  $D1 / $D2
  >>16            $SH1 / $SH2   <- does not equal shuttercounter
  low 16 bits     $LO1 / $LO2

F036's decode was built on three readings, one of them paired on 6 November. If this
session contradicts it, the 6 November pair is unexplained and the encoding must not be
quoted until it is. Record this run rather than re-running until it agrees — a
relationship that only holds on some days is not a decode, and D033/D037 are about
exactly that.

Do not treat this as a camera fault either: the counter itself may be fine and the
packing different in this profile. See $LOG/03-paired-read.txt.
EOF
fi
} | tee "$LOG/VERDICT.txt"

echo "logs: $LOG/"
