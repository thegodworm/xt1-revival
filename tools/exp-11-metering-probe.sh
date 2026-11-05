#!/usr/bin/env bash
# Experiment 11 — is the ISO this camera reports a LIVE METERED value or a stored one?
#
# Why this experiment exists
# --------------------------
# F006 §4 recorded ISO changing with no host write (6400 -> 2500 -> 2000 -> 1600) and
# offered "latched Auto-ISO is metering the scene" as an inference. The test named there
# was to write a 3-stop-slower shutter speed and watch ISO move — but every property
# write has been refused with `0x2019 PTP Device Busy` since 11:28 (D022), so that test
# is blocked and has stayed blocked.
#
# This one is not blocked, because it needs NO WRITES AT ALL. Reads have never been
# refused. The scene brightness is changed by the operator's hand over the lens instead
# of by a host-written exposure parameter, and ISO is simply read.
#
# That is a strictly better experiment than the blocked one in two ways: it tests the
# camera's own metering loop rather than the host's ability to perturb it, and it cannot
# be invalidated by a failed write (D023) because it makes none.
#
# Hypotheses it separates
# -----------------------
#   LIVE    ISO tracks scene brightness -> Auto-ISO is latched and metering. The
#           zero-hardware route D005 declared dead is alive via the tether, and
#           F006 §4's inference is confirmed.
#   STORED  ISO ignores a large brightness swing -> it is a stored value, something
#           else is changing it, and the Auto-ISO story is disproved.
#
# Protocol (operator, ~70 seconds, no computer)
#   phase 1  0-20s   leave the camera pointed at the room. baseline.
#   phase 2 20-45s   COVER THE LENS with your hand, or cap it. Hold it.
#   phase 3 45-70s   UNCOVER, and point it at the brightest thing nearby.
#
# Usage: tools/exp-11-metering-probe.sh [total_seconds] [interval_seconds]

set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# shellcheck source=/dev/null
source tools/xt1-env.sh >/dev/null || exit 1

TOTAL="${1:-70}"
INTERVAL="${2:-2}"
OUT="$XT1_LOG_DIR/exp-11-metering-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$OUT/run.log"; }

xt1-reap-orphans   # D024

if ! lsusb | grep -q "$XT1_USB_VID:$XT1_USB_PID"; then
    log "camera is not on the USB bus. Nothing done, no verdict."
    printf 'OUTCOME: NOT RUN -- camera absent from the USB bus.\n' > "$OUT/VERDICT.txt"
    exit 0
fi

SERIES="$OUT/iso-series.csv"
printf 'elapsed,phase,iso\n' > "$SERIES"

log "Experiment 11 — ISO metering probe. ${TOTAL}s total, reading every ${INTERVAL}s."
log "READ-ONLY: this script sends no writes, so the D022 blockade does not affect it."
log ""
log "  0-20s : leave the camera as it is"
log " 20-45s : COVER THE LENS"
log " 45-70s : UNCOVER and aim at the brightest thing nearby"
log ""

phase_of() {
    local e=$1
    if   [ "$e" -lt 20 ]; then echo baseline
    elif [ "$e" -lt 45 ]; then echo covered
    else                       echo bright
    fi
}

started=$SECONDS
while :; do
    elapsed=$((SECONDS - started))
    [ "$elapsed" -ge "$TOTAL" ] && break
    ph="$(phase_of "$elapsed")"
    iso="$(xt1-gphoto2 --get-config iso 2>&1 | grep -E '^Current:' | tail -1 | sed 's/^Current: *//')"
    printf '%s,%s,%s\n' "$elapsed" "$ph" "${iso:-unreadable}" >> "$SERIES"
    log "  t=${elapsed}s  ${ph}  ISO=${iso:-unreadable}"
    sleep "$INTERVAL"
done

# ------------------------------------------------------------------- the verdict
#
# Compared as ordinal positions in the camera's own 1/3-stop enumeration, not as raw
# numbers, so "how many stops did it move" is meaningful. The enumeration is from the
# camera (F005 / capability matrix), not invented here.
STOPS=(200 250 320 400 500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400)
idx_of() {
    local v="$1" i
    for i in "${!STOPS[@]}"; do [ "${STOPS[$i]}" = "$v" ] && { echo "$i"; return; }; done
    echo ""
}

vals_in() { awk -F, -v p="$1" 'NR>1 && $2==p && $3!="unreadable" {print $3}' "$SERIES"; }

base_vals="$(vals_in baseline)"
cov_vals="$(vals_in covered)"
bri_vals="$(vals_in bright)"

# The honest summary statistic for "did it move" is the full spread of indices seen.
all_idx=()
while read -r v; do
    [ -n "$v" ] || continue
    i="$(idx_of "$v")"; [ -n "$i" ] && all_idx+=("$i")
done <<< "$(awk -F, 'NR>1 && $3!="unreadable" {print $3}' "$SERIES")"

# D027: a run too short to have gone through all three brightness phases cannot have
# observed a brightness swing, so it must not be allowed to say ISO failed to respond to
# one. A short run is a SMOKE TEST of the plumbing, never a result. Without this guard a
# 10-second check of "does the script work" would print `STORED`, i.e. exactly the kind
# of claim-about-something-never-observed that D019, D023 and D027 all exist to stop.
phases_seen="$(awk -F, 'NR>1 {print $2}' "$SERIES" | sort -u | wc -l)"

if [ "$TOTAL" -lt 60 ] || [ "$phases_seen" -lt 3 ]; then
    VERDICT="SMOKE TEST ONLY -- ran ${TOTAL}s covering ${phases_seen}/3 brightness phases. The plumbing works if ISO values appear above, but NO conclusion about metering is possible: there was no brightness swing to respond to. Re-run with the full 70s protocol and the operator's hand."
elif [ "${#all_idx[@]}" -lt 2 ]; then
    VERDICT="UNREADABLE -- fewer than two ISO reads succeeded. No conclusion."
else
    min=${all_idx[0]}; max=${all_idx[0]}
    for i in "${all_idx[@]}"; do
        [ "$i" -lt "$min" ] && min=$i
        [ "$i" -gt "$max" ] && max=$i
    done
    span=$(( (max - min) ))
    span_stops=$(awk -v s="$span" 'BEGIN{printf "%.2f", s/3}')

    if [ "$span" -eq 0 ]; then
        VERDICT="STORED -- ISO never moved across a covered-lens / bright-scene swing. It is not a live metered value; latched Auto-ISO is DISPROVED as the explanation for the observed changes, and their cause remains Unknown."
    elif [ "$span" -ge 3 ]; then
        VERDICT="LIVE -- ISO spanned ${span} third-stops (${span_stops} stops) across the brightness swing. The camera is metering ISO: Auto-ISO is latched and live (F006 §4 inference CONFIRMED). D005 disproved only the MENU route to Auto-ISO, not the feature."
    else
        VERDICT="WEAK -- ISO moved only ${span} third-stop(s) (${span_stops} stops). Movement is real but too small to attribute to the brightness swing rather than to whatever was already moving it. Inconclusive; re-run with a bigger swing."
    fi
fi

{
    printf 'EXPERIMENT 11 -- is the reported ISO live-metered or stored?\n\n'
    printf 'READ-ONLY. No writes attempted, so no write could invalidate it (D023).\n\n'
    printf 'duration / interval : %ss / %ss\n' "$TOTAL" "$INTERVAL"
    printf 'baseline ISO values : %s\n' "$(echo "$base_vals" | paste -sd' ')"
    printf 'covered  ISO values : %s\n' "$(echo "$cov_vals"  | paste -sd' ')"
    printf 'bright   ISO values : %s\n\n' "$(echo "$bri_vals" | paste -sd' ')"
    printf 'OUTCOME: %s\n' "$VERDICT"
} > "$OUT/VERDICT.txt"

cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"
log "evidence: $OUT"
