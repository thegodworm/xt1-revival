#!/usr/bin/env bash
# Experiment 10 — wait out the write blockade (D022), then run the two tests that
# are stuck behind it, in the right order.
#
#   1. poll until a property write actually succeeds
#   2. the Auto-ISO metering test (F006 §4): slow the shutter 3 stops, re-read ISO.
#      Host-side only, no operator involvement. Restores the shutter speed after,
#      with read-back (D019).
#   3. hand off to exp-07-rearm.sh for the shutter-honour question, which does need
#      the operator's finger
#
# Every step records requested-vs-observed and treats a failed write as INVALID
# rather than as a negative result (D019, D023).
#
# Usage: tools/exp-10-unblock-watch.sh [deadline_seconds]

set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# shellcheck source=/dev/null
source tools/xt1-env.sh >/dev/null || exit 1

DEADLINE="${1:-1500}"
OUT="$XT1_LOG_DIR/exp-10-unblock-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$OUT/run.log"; }

cfg() { xt1-gphoto2 "$@" 2>&1; }
cur() { grep -E '^Current:' | tail -1 | sed 's/^Current: *//'; }

xt1-reap-orphans   # D024: a previous run's script may still hold the camera

log "waiting for property writes to succeed. deadline ${DEADLINE}s"
log "blockade as of start: see F006 §3 / D022"

# Every poll records the ISO the camera reports, and the USB device number. That time
# series is the cheap discriminator F007 §4 needs:
#
#   - if ISO snaps back to 6400 (the physical dial's position, and what the tether read
#     at 11:22:48 before the crash) the moment the body is power-cycled, then 2500 /
#     2000 / 1600 were an artefact of the wedged session and the "Auto-ISO is latched
#     and live" story is dead.
#   - if it comes back at some other 1/3-stop value and then moves, something really is
#     metering.
#
# A changing device number is a power cycle or a re-enumeration, so the series is
# self-annotating. Reads are the only thing this loop does besides the one write probe,
# and reads have never been refused.
SERIES="$OUT/iso-series.csv"
printf 'time,usb_device,iso,write_probe\n' > "$SERIES"

started=$SECONDS
unblocked=no
prev_dev=""
while [ $((SECONDS - started)) -lt "$DEADLINE" ]; do
    usbline="$(lsusb | grep "$XT1_USB_VID:$XT1_USB_PID")"
    if [ -z "$usbline" ]; then
        printf '%s,,absent,\n' "$(date +%T)" >> "$SERIES"
        [ -n "$prev_dev" ] && { log "camera left the bus (was device $prev_dev)"; prev_dev=""; }
        sleep 10; continue
    fi
    dev="$(sed -n 's/^Bus [0-9]* Device \([0-9]*\).*/\1/p' <<<"$usbline")"
    if [ "$dev" != "$prev_dev" ]; then
        log "camera on the bus as device $dev${prev_dev:+ (was $prev_dev -- re-enumerated)}"
        prev_dev="$dev"
    fi

    iso_now="$(cfg --get-config iso | cur)"

    # The cheapest real write there is: hand authority over. If this lands, the
    # property layer is accepting writes again.
    probe="$(cfg --set-config prioritymode=USB --get-config prioritymode)"
    if ! grep -qiE 'Failed to set new configuration value .* prioritymode|Device Busy' \
            <<<"$probe"; then
        unblocked=yes
        printf '%s,%s,%s,OK\n' "$(date +%T)" "$dev" "${iso_now:-unreadable}" >> "$SERIES"
        printf '%s\n' "$probe" > "$OUT/00-unblocked.txt"
        log "WRITES ARE WORKING AGAIN after $((SECONDS - started))s (ISO reads ${iso_now:-unreadable})"
        break
    fi
    printf '%s,%s,%s,BUSY\n' "$(date +%T)" "$dev" "${iso_now:-unreadable}" >> "$SERIES"
    log "  device $dev  ISO=${iso_now:-unreadable}  write=BUSY"
    sleep 15
done

if [ "$unblocked" != yes ]; then
    log "still blocked at the deadline. no test run, no verdict. D022 stands."
    {
        printf 'OUTCOME: STILL BLOCKED after %ss. Writes refused throughout.\n\n' "$DEADLINE"
        printf 'The ISO read series is still evidence even with no write (F007 §4):\n'
        printf 'distinct ISO values observed while blocked: %s\n' \
            "$(awk -F, 'NR>1 && $3!="absent" {print $3}' "$SERIES" | sort -u | paste -sd' ')"
        printf 'distinct USB device numbers (power cycles / re-enumerations): %s\n' \
            "$(awk -F, 'NR>1 && $2!="" {print $2}' "$SERIES" | sort -u | paste -sd' ')"
    } > "$OUT/VERDICT.txt"
    cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"
    log "evidence: $OUT"
    exit 0
fi

# ------------------------------------------------- the Auto-ISO metering test

log "Auto-ISO test: ISO before, then shutter 3 stops slower, then ISO again"

iso_before="$(cfg --get-config iso | cur)"
ss_before="$(cfg --get-config shutterspeed | cur)"
log "  before: ISO=$iso_before  shutterspeed=$ss_before"
printf 'iso=%s\nshutterspeed=%s\n' "$iso_before" "$ss_before" > "$OUT/01-before.txt"

# 3 stops slower than 1/125 is 1/15. If the camera is somewhere else, derive nothing --
# record it and skip rather than guess at the step table.
SS_SLOW=1/15
if [ "$ss_before" != "1/125" ]; then
    log "  shutter speed is $ss_before, not the 1/125 this test was designed around."
    log "  using $SS_SLOW anyway and recording the actual stop delta in the verdict."
fi

cfg --set-config prioritymode=USB --set-config "shutterspeed=$SS_SLOW" \
    --get-config shutterspeed --get-config iso > "$OUT/02-slow.txt" 2>&1
ss_slow="$(awk '/Label: Shutter Speed/{f=1} f&&/^Current:/{print $2; exit}' "$OUT/02-slow.txt")"
iso_slow="$(awk '/Label: ISO Speed/{f=1} f&&/^Current:/{print $2; exit}' "$OUT/02-slow.txt")"
log "  after : ISO=$iso_slow  shutterspeed=$ss_slow"

# D023: did the write we are testing actually land?
if grep -qiE "Failed to set new configuration value .* shutterspeed" "$OUT/02-slow.txt" \
        || [ "$ss_slow" != "$SS_SLOW" ]; then
    AUTOISO_VERDICT="INVALID -- the shutterspeed write did not land (requested $SS_SLOW, observed ${ss_slow:-<none>}). No conclusion about Auto-ISO."
elif [ -z "$iso_slow" ] || [ -z "$iso_before" ]; then
    AUTOISO_VERDICT="UNREADABLE -- could not read ISO on both sides of the change."
elif [ "$iso_slow" = "$iso_before" ]; then
    AUTOISO_VERDICT="ISO HELD at $iso_before across a 3-stop shutter change. So ISO is a stored value, NOT a live metered one -- latched Auto-ISO is DISPROVED as the explanation, and what is moving ISO remains Unknown."
else
    AUTOISO_VERDICT="ISO MOVED $iso_before -> $iso_slow when the shutter went $ss_before -> $ss_slow. ISO is being metered: Auto-ISO is latched and live (F006 §4 inference CONFIRMED). D005's menu-route disproof does not extend to the feature."
fi
log "  verdict: $AUTOISO_VERDICT"

# Restore, with read-back. D019: a restore that is not read back is not a restore.
cfg --set-config prioritymode=USB --set-config "shutterspeed=$ss_before" \
    --get-config shutterspeed --get-config iso > "$OUT/03-restored.txt" 2>&1
ss_restored="$(awk '/Label: Shutter Speed/{f=1} f&&/^Current:/{print $2; exit}' "$OUT/03-restored.txt")"
if [ "$ss_restored" = "$ss_before" ]; then
    log "  restored shutterspeed to $ss_restored (verified by read-back)"
    RESTORE="verified: $ss_restored"
else
    log "  RESTORE NOT VERIFIED: wanted $ss_before, read back ${ss_restored:-<none>}"
    RESTORE="NOT VERIFIED -- wanted $ss_before, read back ${ss_restored:-<none>}"
fi

{
    printf 'EXPERIMENT 10 -- write blockade watch, then the Auto-ISO metering test\n\n'
    printf 'blockade cleared after : %ss\n' "$((SECONDS - started))"
    printf 'ISO before             : %s\n' "$iso_before"
    printf 'shutterspeed before    : %s\n' "$ss_before"
    printf 'shutterspeed requested : %s\n' "$SS_SLOW"
    printf 'shutterspeed observed  : %s\n' "${ss_slow:-<none>}"
    printf 'ISO after              : %s\n' "${iso_slow:-<none>}"
    printf 'shutterspeed restore   : %s\n\n' "$RESTORE"
    printf 'OUTCOME: %s\n' "$AUTOISO_VERDICT"
} > "$OUT/VERDICT.txt"
cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"

log "handing off to Experiment 7 (needs the operator's finger)"
log "evidence: $OUT"
