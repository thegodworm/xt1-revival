#!/usr/bin/env bash
# Experiment 10 — watch for the write blockade (D022) to lift, and report when it does.
#
#   1. poll until a property write actually succeeds, recording the ISO the camera
#      reports and its USB device number on every poll
#   2. report, and stop
#
# It deliberately runs NO perturbation test of its own. An earlier version continued
# into a 3-stop shutter-speed write to decide whether ISO is live-metered; that test ran
# on 2026-11-05 and its verdict was retracted as invalid the same day (see the note at
# the bottom of this file, and D027). The metering question belongs to
# tools/exp-11-metering-probe.sh, which answers it with reads only.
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

# --------------------------------------------- writes are back. Stop here, deliberately.
#
# This script used to continue into a 3-stop shutter-speed write and re-read ISO, as the
# test of whether ISO is live-metered. That test ran at 11:44:34 on 2026-11-05, produced
# "ISO HELD at 6400 -> stored, not metered, Auto-ISO DISPROVED", and the verdict was
# RETRACTED as invalid the same day. It has been removed rather than fixed.
#
# Why it was unfixable in this shape: the read of `iso` sat in the same gphoto2
# invocation as the `shutterspeed` write, so the whole perturbation-and-measurement
# happened inside one second, and libgphoto2 enumerates properties at session open —
# possibly BEFORE the write whose effect was being measured. "ISO did not move" was
# therefore consistent with the camera not metering, with the camera not having
# re-metered yet, AND with the read preceding the write. See
# logs/exp-10-unblock-20261105-113932/VERDICT-RETRACTED.txt and D027.
#
# The metering question now belongs to tools/exp-11-metering-probe.sh, which changes the
# SCENE rather than an exposure parameter, samples every 2 s over 70 s, and sends no
# writes — so it is immune to the blockade, to the write-landing problem (D023) and to
# the timing problem above. D026: prefer the read-only version of a question.
#
# So this script's whole job is now to report the moment the blockade lifts, with the ISO
# series it gathered while waiting. It perturbs nothing.

{
    printf 'EXPERIMENT 10 -- write blockade watch\n\n'
    printf 'blockade cleared after : %ss\n' "$((SECONDS - started))"
    printf 'USB device at clearing : %s\n' "$dev"
    printf 'ISO read at clearing   : %s\n' "${iso_now:-unreadable}"
    printf 'cleared by             : a successful prioritymode=USB write (00-unblocked.txt)\n\n'
    printf 'ISO values seen while blocked : %s\n' \
        "$(awk -F, 'NR>1 && $3!="absent" && $3!="" {print $3}' "$SERIES" | sort -u | paste -sd' ')"
    printf 'USB device numbers seen       : %s\n' \
        "$(awk -F, 'NR>1 && $2!="" {print $2}' "$SERIES" | sort -u | paste -sd' ')"
    printf '\nOUTCOME: WRITES RESTORED. No perturbation performed and no verdict claimed\n'
    printf 'about ISO metering -- that is Experiment 11, which needs no writes at all.\n'
    printf '\nIf a device-number change accompanies the clearing, that supports D025:\n'
    printf 'an abnormally terminated tether wedges the property layer until restart.\n'
} > "$OUT/VERDICT.txt"
cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"

log "next: tools/exp-11-metering-probe.sh (operator's hand, no writes)"
log "      then tools/exp-07-rearm.sh (operator's finger, verdict-gated)"
log "evidence: $OUT"
