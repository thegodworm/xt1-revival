#!/usr/bin/env bash
# Experiment 12 — one camera owner, two questions, no timing window for the operator.
#
# Replaces running exp-10 (blockade watch) and exp-11 (metering probe) side by side,
# which would have had two processes contending for one camera — the thing D024 exists
# to prevent. This is the single owner, and it answers both:
#
#   Q1  is the reported ISO live-metered?   -> by logging ISO every 2 s and looking for
#                                              a large excursion
#   Q2  when do writes come back?           -> by probing prioritymode every 15 s
#
# WHY FREE-RUNNING, AND NOT A PHASED PROTOCOL
# -------------------------------------------
# exp-11 asks the operator to cover the lens during seconds 20-45 of a 70 s run. That
# requires them to be watching a clock that only this script can see. The same mistake
# cost a whole cycle this morning: Experiment 7's first attempt opened a 600 s window,
# the operator's press landed in a session gap, and the frame went to the card instead of
# the host. The fix then was to re-arm repeatedly instead of demanding a hit inside one
# window, and it worked — ten frames arrived.
#
# So: this script just watches for a long time. The operator covers the lens and then
# aims at something bright WHENEVER THEY LIKE, as many times as they like, and hangs up
# on the clock entirely. Any real excursion gets caught.
#
# VERDICT DISCIPLINE (D027)
# -------------------------
# A free run cannot verify that the operator actually changed the light. So "no swing
# observed" is INCONCLUSIVE, never STORED — it is equally consistent with "ISO is not
# metered" and with "nobody covered the lens". Only a positive swing concludes anything.
#
# Usage: tools/exp-12-freerun-monitor.sh [total_seconds] [read_interval_seconds]

set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# shellcheck source=/dev/null
source tools/xt1-env.sh >/dev/null || exit 1

TOTAL="${1:-1500}"
INTERVAL="${2:-2}"
WRITE_PROBE_EVERY=15

OUT="$XT1_LOG_DIR/exp-12-freerun-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$OUT/run.log"; }

xt1-reap-orphans   # D024

SERIES="$OUT/series.csv"
printf 'time,elapsed,usb_device,iso,write_probe\n' > "$SERIES"

# The camera's own 1/3-stop ISO enumeration (F005 / capability matrix). Compared as
# ordinal positions so "how many stops" is meaningful.
STOPS=(200 250 320 400 500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400)
idx_of() {
    local v="$1" i
    for i in "${!STOPS[@]}"; do [ "${STOPS[$i]}" = "$v" ] && { echo "$i"; return; }; done
    echo ""
}

log "Experiment 12 — free-running monitor. ${TOTAL}s, ISO every ${INTERVAL}s,"
log "write probe every ${WRITE_PROBE_EVERY}s."
log ""
log "OPERATOR: no timing to hit. Any time in the next $((TOTAL / 60)) minutes —"
log "  1. cover the lens with your hand for ~15 seconds"
log "  2. uncover it and aim at the brightest thing nearby for ~15 seconds"
log "  Do that once or twice. Whenever. Extra repeats cost nothing."
log ""

started=$SECONDS
last_probe=-999
prev_dev=""
prev_iso=""
unblock_at=""


while [ $((SECONDS - started)) -lt "$TOTAL" ]; do
    elapsed=$((SECONDS - started))

    usbline="$(lsusb | grep "$XT1_USB_VID:$XT1_USB_PID")"
    if [ -z "$usbline" ]; then
        printf '%s,%s,,absent,\n' "$(date +%T)" "$elapsed" >> "$SERIES"
        [ -n "$prev_dev" ] && { log "camera left the bus (was device $prev_dev)"; prev_dev=""; }
        sleep 5; continue
    fi
    dev="$(sed -n 's/^Bus [0-9]* Device \([0-9]*\).*/\1/p' <<<"$usbline")"
    if [ "$dev" != "$prev_dev" ]; then
        log "camera on the bus as device $dev${prev_dev:+ (was $prev_dev -- re-enumerated)}"
        prev_dev="$dev"
    fi

    iso="$(xt1-gphoto2 --get-config iso 2>&1 | grep -E '^Current:' | tail -1 | sed 's/^Current: *//')"

    probe_result=""
    if [ $((elapsed - last_probe)) -ge "$WRITE_PROBE_EVERY" ]; then
        last_probe=$elapsed
        probe="$(xt1-gphoto2 --set-config prioritymode=USB --get-config prioritymode 2>&1)"
        if grep -qiE 'Failed to set new configuration value .* prioritymode|Device Busy' <<<"$probe"; then
            probe_result=BUSY
        else
            probe_result=OK
            if [ -z "$unblock_at" ]; then
                unblock_at="$elapsed"
                printf '%s\n' "$probe" > "$OUT/00-unblocked.txt"
                log "WRITES ARE WORKING again at t=${elapsed}s (ISO reads ${iso:-unreadable})"
                log "  -> a writable window is open. exp-07-rearm.sh and the owed reset"
                log "     should be fired now; see F007 §6-7, these windows are short."
            fi
        fi
    fi

    printf '%s,%s,%s,%s,%s\n' "$(date +%T)" "$elapsed" "$dev" "${iso:-unreadable}" "$probe_result" >> "$SERIES"

    # Only log ISO to the console when it CHANGES. A 20-minute run at 2 s would otherwise
    # bury the interesting lines under 600 identical ones.
    if [ -n "$iso" ] && [ "$iso" != "$prev_iso" ]; then
        log "  t=${elapsed}s  ISO ${prev_iso:-?} -> ${iso}${probe_result:+   write=$probe_result}"
        prev_iso="$iso"
    fi

    sleep "$INTERVAL"
done

# ------------------------------------------------------------------- the verdict

vals="$(awk -F, 'NR>1 && $4!="unreadable" && $4!="absent" && $4!="" {print $4}' "$SERIES")"
all_idx=()
while read -r v; do
    [ -n "$v" ] || continue
    i="$(idx_of "$v")"; [ -n "$i" ] && all_idx+=("$i")
done <<< "$vals"

if [ "${#all_idx[@]}" -lt 2 ]; then
    VERDICT="UNREADABLE -- fewer than two ISO reads succeeded. No conclusion."
else
    mn=${all_idx[0]}; mx=${all_idx[0]}
    for i in "${all_idx[@]}"; do
        [ "$i" -lt "$mn" ] && mn=$i
        [ "$i" -gt "$mx" ] && mx=$i
    done
    span=$((mx - mn))
    span_stops=$(awk -v s="$span" 'BEGIN{printf "%.2f", s/3}')
    if [ "$span" -ge 6 ]; then
        VERDICT="LIVE -- ISO spanned ${span} third-stops (${span_stops} stops), ${STOPS[$mn]} to ${STOPS[$mx]}. A swing that large is a meter responding to the scene, not drift. The camera is metering ISO: objective #1 has a partial zero-hardware answer, and D005 disproved only the MENU route to Auto-ISO."
    elif [ "$span" -ge 3 ]; then
        VERDICT="LIKELY LIVE -- ISO spanned ${span} third-stops (${span_stops} stops), ${STOPS[$mn]} to ${STOPS[$mx]}. Consistent with metering, but not large enough to rule out whatever was already moving ISO on its own. Re-run with a harder brightness swing (lens fully capped, then a lamp)."
    else
        VERDICT="INCONCLUSIVE -- ISO moved only ${span} third-stop(s) over the run. This does NOT disprove metering: a free run cannot confirm the operator changed the light, so no-swing is equally consistent with 'ISO is not metered' and with 'nobody covered the lens'. D027."
    fi
fi

{
    printf 'EXPERIMENT 12 -- free-running ISO monitor + write probe\n\n'
    printf 'READ-ONLY for the ISO question. The only writes are prioritymode probes.\n\n'
    printf 'duration / read interval : %ss / %ss\n' "$TOTAL" "$INTERVAL"
    printf 'ISO samples              : %s\n' "${#all_idx[@]}"
    printf 'distinct ISO values      : %s\n' "$(printf '%s\n' "$vals" | sort -u | paste -sd' ')"
    printf 'USB device numbers       : %s\n' \
        "$(awk -F, 'NR>1 && $3!="" {print $3}' "$SERIES" | sort -u | paste -sd' ')"
    if [ -n "$unblock_at" ]; then
        printf 'writes returned at       : t=%ss\n' "$unblock_at"
    else
        printf 'writes returned at       : never during this run (blockade held throughout)\n'
    fi
    printf '\nOUTCOME: %s\n' "$VERDICT"
} > "$OUT/VERDICT.txt"

cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"
log "evidence: $OUT"
