#!/usr/bin/env bash
#
# Experiment 7, re-arming variant.
#
# Why this exists: during the first attempt the camera re-enumerated repeatedly
# -- observed at USB device 006, then 007, then 010 inside about five minutes.
# Each disconnect kills the open tethered session, so a single long window is the
# wrong shape: the camera is only reachable in short bursts, and the operator's
# press has to land inside whichever burst they happen to be in.
#
# So: re-arm. Every time the camera comes back, retake authority, rewrite the
# target ISO, and reopen a short window. Repeat until a frame arrives or the
# overall deadline passes.
#
# It also closes the ambiguity the original script could only label INCONCLUSIVE.
# /main/status/shuttercounter is readable in PC SHOOT FIXED, so a press leaves a
# trace even when no frame is delivered:
#
#   frame arrives                  -> compare EXIF against the request (the verdict)
#   no frame, counter UNCHANGED    -> the shutter was never pressed
#   no frame, counter INCREMENTED  -> it WAS pressed and the frame did not reach
#                                     the host; the release works but tethered
#                                     delivery does not. A different finding, and
#                                     one worth having.
#
# Nothing here writes anything except ISO, and only the value passed in.

set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
# shellcheck source=tools/xt1-env.sh
source tools/xt1-env.sh >/dev/null 2>&1 || exit 1

ISO_TARGET="${ISO_TARGET:-320}"
DEADLINE_S="${DEADLINE_S:-1500}"     # give up after this long overall
WINDOW="${WINDOW:-180}"              # per-attempt tethered window
SETTLE="${SETTLE:-6}"

OUT="${1:-$XT1_LOG_DIR/exp-07-rearm-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$OUT/run.log"; }

counter() {
    xt1-gphoto2 --get-config /main/status/shuttercounter 2>/dev/null \
        | grep -E '^Current:' | head -1 | sed 's/^Current: *//' | tr -d ' '
}

log "Experiment 7 (re-arming). target ISO $ISO_TARGET, window ${WINDOW}s, deadline ${DEADLINE_S}s"

COUNTER_START=""
deadline=$(( $(date +%s) + DEADLINE_S ))
attempt=0

while [ "$(date +%s)" -lt "$deadline" ]; do
    # ---- wait for the camera to be reachable at all
    if ! lsusb | grep -qi "$XT1_USB_VID:$XT1_USB_PID"; then
        sleep 3
        continue
    fi
    sleep "$SETTLE"
    if ! xt1-gphoto2 --auto-detect 2>/dev/null | grep -qi "X-T1"; then
        log "on the bus but not answering PTP yet"
        sleep 4
        continue
    fi

    attempt=$(( attempt + 1 ))
    c_now="$(counter)"
    if [ -z "$COUNTER_START" ] && [ -n "$c_now" ]; then
        COUNTER_START="$c_now"
        log "shutter counter baseline = $COUNTER_START"
        printf '%s\n' "$COUNTER_START" > "$OUT/shuttercounter-start.value"
    fi

    log "attempt $attempt: writing ISO $ISO_TARGET and opening a ${WINDOW}s window (counter $c_now)"
    # Handover + write + wait in ONE invocation (D008): a PTP session does not
    # outlive the process, and a host-written ISO does not survive a session
    # boundary, so the press must land inside this very session.
    xt1-gphoto2 \
        --set-config prioritymode=USB \
        --set-config "iso=$ISO_TARGET" \
        --get-config iso \
        --capture-tethered="${WINDOW}s" \
        --filename "$OUT/frame-shutter-%n.%C" \
        > "$OUT/attempt-$attempt.txt" 2>&1

    rb="$(grep -E '^Current:' "$OUT/attempt-$attempt.txt" | tail -1 | sed 's/^Current: *//')"
    log "attempt $attempt closed. in-session ISO readback = ${rb:-<unreadable>}"
    grep -qE '^\*\*\* Error' "$OUT/attempt-$attempt.txt" \
        && log "  (this attempt logged at least one PTP error -- see attempt-$attempt.txt)"

    # D023: the verdict is only meaningful if the write under test actually landed.
    # The first run of this script reported NOT HONOURED on a run where the ISO write
    # had failed with PTP Device Busy -- it branched on "did a frame arrive" and never
    # asked "was the camera ever told". Two independent checks, both required:
    #   1. gphoto2 did not report a failure for the iso entry
    #   2. the in-session read-back equals what was requested
    WRITE_OK=yes; WRITE_WHY=""
    if grep -qiE "Failed to set new configuration value .* for configuration entry iso" \
            "$OUT/attempt-$attempt.txt"; then
        WRITE_OK=no
        WRITE_WHY="gphoto2 reported the iso write as failed"
    elif [ -z "$rb" ]; then
        WRITE_OK=no
        WRITE_WHY="no in-session read-back, so the write is unverified"
    elif [ "$rb" != "$ISO_TARGET" ]; then
        WRITE_OK=no
        WRITE_WHY="in-session read-back was $rb, not the requested $ISO_TARGET"
    fi
    [ "$WRITE_OK" = yes ] || log "  WRITE DID NOT LAND: $WRITE_WHY"
    printf '%s\n' "$WRITE_OK" > "$OUT/write-landed.value"
    printf '%s\n' "$WRITE_WHY" > "$OUT/write-landed.why"

    shopt -s nullglob; frames=("$OUT"/frame-shutter-*); shopt -u nullglob
    if [ ${#frames[@]} -gt 0 ]; then
        log "FRAME ARRIVED after attempt $attempt"
        break
    fi
done

# ------------------------------------------------------------------- the verdict

COUNTER_END="$(counter)"
printf '%s\n' "${COUNTER_END:-}" > "$OUT/shuttercounter-end.value"

shopt -s nullglob; frames=("$OUT"/frame-shutter-*); shopt -u nullglob

{
    printf 'EXPERIMENT 7 (re-arming) -- does the camera physical shutter honour a host ISO write?\n\n'
    printf 'requested ISO        : %s\n' "$ISO_TARGET"
    printf 'attempts made        : %s\n' "$attempt"
    printf 'shutter counter start: %s\n' "${COUNTER_START:-<unreadable>}"
    printf 'shutter counter end  : %s\n' "${COUNTER_END:-<unreadable>}"
    printf 'frames downloaded    : %s\n' "${#frames[@]}"
    printf 'triggered by         : the camera physical shutter button\n'
    printf 'write landed         : %s%s\n\n' "${WRITE_OK:-unknown}" \
        "$([ -n "${WRITE_WHY:-}" ] && printf ' (%s)' "$WRITE_WHY")"
} > "$OUT/VERDICT.txt"

if [ "${WRITE_OK:-no}" != yes ]; then
    # The question was never put to the camera. This is not a negative result. D023.
    printf 'OUTCOME: INVALID -- the ISO write did not land, so the camera was never\n' \
        >> "$OUT/VERDICT.txt"
    printf 'asked the question under test. Reason: %s\n\n' \
        "${WRITE_WHY:-unknown}" >> "$OUT/VERDICT.txt"
    printf 'Any frames in this directory were shot at the camera own value and say\n' \
        >> "$OUT/VERDICT.txt"
    printf 'NOTHING about whether a physical press honours a host ISO. Re-run once\n' \
        >> "$OUT/VERDICT.txt"
    printf 'property writes succeed again -- see F006 and D022.\n' >> "$OUT/VERDICT.txt"
    if [ ${#frames[@]} -gt 0 ]; then
        for f in "${frames[@]}"; do
            exiftool -ISO -ExposureTime -FNumber -ExposureProgram -Model -Software \
                -FilmMode -LensModel -DateTimeOriginal "$f" >> "$OUT/exif.txt" 2>&1
        done
        printf '\nFrames were still delivered to the host, which is a finding about the\n' \
            >> "$OUT/VERDICT.txt"
        printf 'delivery path in its own right. EXIF recorded in exif.txt.\n' \
            >> "$OUT/VERDICT.txt"
    fi
elif [ ${#frames[@]} -gt 0 ]; then
    for f in "${frames[@]}"; do
        exiftool -ISO -ExposureTime -FNumber -ExposureProgram -Model -Software \
            -FilmMode -LensModel -DateTimeOriginal "$f" >> "$OUT/exif.txt" 2>&1
    done
    ISO_EXIF="$(exiftool -s3 -ISO "${frames[0]}" 2>/dev/null | head -1 | tr -d ' ')"
    printf 'EXIF ISO of the frame: %s\n\n' "${ISO_EXIF:-<unreadable>}" >> "$OUT/VERDICT.txt"
    if [ -z "$ISO_EXIF" ]; then
        printf 'OUTCOME: UNREADABLE. Not a pass and not a fail.\n' >> "$OUT/VERDICT.txt"
    elif [ "$ISO_EXIF" = "$ISO_TARGET" ]; then
        printf 'OUTCOME: HONOURED. The physical release does not re-read the dead dial.\n' \
            >> "$OUT/VERDICT.txt"
    else
        printf 'OUTCOME: NOT HONOURED. Frame came back at %s, not %s.\n' \
            "$ISO_EXIF" "$ISO_TARGET" >> "$OUT/VERDICT.txt"
    fi
elif [ -n "$COUNTER_START" ] && [ -n "$COUNTER_END" ] && [ "$COUNTER_START" != "$COUNTER_END" ]; then
    printf 'OUTCOME: PRESSED BUT NOT DELIVERED.\n\n' >> "$OUT/VERDICT.txt"
    printf 'The shutter counter moved (%s -> %s) so the release fired, but no frame\n' \
        "$COUNTER_START" "$COUNTER_END" >> "$OUT/VERDICT.txt"
    printf 'reached the host. The frame is on the card; read its EXIF to finish this.\n' \
        >> "$OUT/VERDICT.txt"
else
    # D042: "counter did not move" has two causes with opposite implications -- nobody
    # pressed the button, or the camera is refusing to release at all. Those are
    # distinguishable without the user, by asking the HOST to fire the shutter: if the
    # host cannot either, the release is inhibited camera-side and this run says nothing
    # whatsoever about the body button. On 2026-11-06 that was exactly the case (F015).
    printf 'OUTCOME: NOT PRESSED or RELEASE INHIBITED -- no frame, counter unchanged.\n\n' \
        >> "$OUT/VERDICT.txt"
    log "counter did not move -- probing whether the HOST can fire the shutter (D042)"
    if timeout 60 xt1-gphoto2 --trigger-capture > "$OUT/host-release-probe.txt" 2>&1; then
        HOST_RELEASE=yes
    else
        HOST_RELEASE=no
    fi
    COUNTER_PROBE="$(counter)"
    printf 'host-side --trigger-capture: %s (counter now %s)\n\n' \
        "$HOST_RELEASE" "${COUNTER_PROBE:-<unreadable>}" >> "$OUT/VERDICT.txt"

    if [ "$HOST_RELEASE" = no ] \
       && [ -n "$COUNTER_PROBE" ] && [ "$COUNTER_PROBE" = "$COUNTER_START" ]; then
        printf 'The HOST cannot fire the shutter either, and the counter still has not\n' \
            >> "$OUT/VERDICT.txt"
        printf 'moved. The release is inhibited on EVERY path, so this run is INVALID --\n' \
            >> "$OUT/VERDICT.txt"
        printf 'it carries no information about the body button. Do NOT record a verdict.\n\n' \
            >> "$OUT/VERDICT.txt"
        printf 'Leading cause: a fully manual / adapted lens with SHOOT WITHOUT LENS = OFF.\n' \
            >> "$OUT/VERDICT.txt"
        printf 'That default returns on a factory reset. See F015 and D042.\n' \
            >> "$OUT/VERDICT.txt"
    else
        printf 'The host CAN fire the shutter, so the release is not inhibited. The body\n' \
            >> "$OUT/VERDICT.txt"
        printf 'button was most likely never pressed inside an open window -- re-run.\n' \
            >> "$OUT/VERDICT.txt"
        printf 'Still NOT a negative result about the write.\n' >> "$OUT/VERDICT.txt"
    fi
fi

cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"
log "evidence: $OUT"
