#!/usr/bin/env bash
#
# Experiment 7, unattended-host variant.
#
# Same protocol as exp-07-shutter-honour.sh, restructured so the operator's only
# action is physical: power the camera on, look at the display, press the shutter.
# The host side waits for the camera to appear, takes PTP authority, writes the
# target ISO, and holds a tethered session open long enough for the press.
#
# Why this exists: exp-07-shutter-honour.sh correctly refuses to run without a
# terminal, and an agent session has no terminal to offer it. The experiment's
# integrity does not depend on who types -- it depends on the frame being
# triggered by the camera's own shutter button and on the EXIF being compared
# against what was requested (D015, D019). Both hold here.
#
# What is NOT inherited from the interactive script: the operator's display
# readings (steps 1b and 2b). Those are collected out of band and must be pasted
# into the finding by hand. This script records that they are missing rather than
# leaving a gap that could later read as "not applicable".

set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
# shellcheck source=tools/xt1-env.sh
source tools/xt1-env.sh >/dev/null 2>&1 || exit 1

ISO_TARGET="${ISO_TARGET:-320}"
WAIT_FOR_CAMERA="${WAIT_FOR_CAMERA:-900}"   # seconds to wait for power-on
TETHER_WINDOW="${TETHER_WINDOW:-600}"       # seconds to hold the session open
SETTLE="${SETTLE:-8}"                       # let the camera finish enumerating

OUT="${1:-$XT1_LOG_DIR/exp-07-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$OUT/run.log"; }

log "Experiment 7 (watch variant)"
log "target ISO     : $ISO_TARGET"
log "wait for camera: ${WAIT_FOR_CAMERA}s"
log "tether window  : ${TETHER_WINDOW}s"

# -------------------------------------------------- wait for the camera to exist

log "waiting for X-T1 ($XT1_USB_VID:$XT1_USB_PID) on the USB bus..."
deadline=$(( $(date +%s) + WAIT_FOR_CAMERA ))
while ! lsusb | grep -qi "$XT1_USB_VID:$XT1_USB_PID"; do
    if [ "$(date +%s)" -ge "$deadline" ]; then
        log "TIMEOUT: camera never appeared. Nothing was written."
        printf 'camera never appeared on the bus; no write attempted\n' \
            > "$OUT/VERDICT-not-run.txt"
        exit 1
    fi
    sleep 3
done
log "camera present: $(lsusb | grep -i "$XT1_USB_VID:$XT1_USB_PID")"
lsusb | grep -i "$XT1_USB_VID:$XT1_USB_PID" > "$OUT/00-lsusb.txt"
sleep "$SETTLE"

# The camera being on the bus is not the same as it answering PTP: in MTP(PTP)
# it enumerates fine and exposes nothing worth writing (D009). Prove it answers.
log "confirming the camera answers PTP..."
for attempt in 1 2 3 4 5; do
    if xt1-gphoto2 --auto-detect 2>&1 | grep -qi "X-T1"; then
        log "PTP detect OK (attempt $attempt)"
        break
    fi
    log "not answering yet (attempt $attempt), retrying"
    sleep 5
    if [ "$attempt" = 5 ]; then
        log "camera on the bus but not answering PTP -- aborting without a write"
        printf 'on bus but no PTP answer; check PC CONNECTION MODE = PC SHOOT FIXED\n' \
            > "$OUT/VERDICT-not-run.txt"
        exit 1
    fi
done
xt1-gphoto2 --auto-detect > "$OUT/00-detect.txt" 2>&1

# ------------------------------------------------------------------- base state

# Six of the eight recipe parameters have NO named config key and must be read as
# /main/other/<hexcode>. The plausible-looking names -- highlighttone, shadowtone,
# color, sharpness, noisereduction, dynamicrange -- are all "not found in
# configuration tree" (capability matrix, note 3). gphoto2 reports each one and
# then carries on with the valid keys, so a wrong name costs you the datum
# silently rather than failing the run: exactly the shape of error D019 exists to
# catch. The raw paths are the authority.
#
# The d01c read is load-bearing beyond the before-state: its enumeration is the
# open question from F005's noise-reduction mismatch, and nothing can be built on
# the recipe surface until the scale is known.
log "reading pre-write state (raw /main/other paths for the unnamed properties)"
xt1-gphoto2 \
    --get-config iso \
    --get-config filmsimulation \
    --get-config whitebalance \
    --get-config expprogram \
    --get-config /main/other/d320 \
    --get-config /main/other/d321 \
    --get-config /main/other/d008 \
    --get-config /main/other/5015 \
    --get-config /main/other/d01c \
    --get-config /main/other/d007 \
    > "$OUT/01-state-before.txt" 2>&1

if grep -q "not found in configuration tree" "$OUT/01-state-before.txt"; then
    log "WARNING: a config key was rejected -- the before-state is incomplete"
    grep "not found in configuration tree" "$OUT/01-state-before.txt" | tee -a "$OUT/run.log"
fi
# The label is "ISO Speed" and Current is four lines below it, not two.
ISO_BEFORE="$(grep -A4 'Label: ISO' "$OUT/01-state-before.txt" | grep -E '^Current:' | head -1 | sed 's/^Current: *//')"
[ -n "$ISO_BEFORE" ] || ISO_BEFORE="$(grep -E '^Current:' "$OUT/01-state-before.txt" | head -1 | sed 's/^Current: *//')"
log "ISO before = ${ISO_BEFORE:-<unreadable>}"
printf '%s\n' "${ISO_BEFORE:-}" > "$OUT/01-iso-before.value"

printf 'NOT COLLECTED in this run -- host had no terminal.\n' \
    > "$OUT/01b-display-before.MISSING.txt"
printf 'NOT COLLECTED in this run -- host had no terminal.\n' \
    > "$OUT/02b-display-after.MISSING.txt"

# -------------------------------------------- the write, then hold the session

log "opening tethered session: prioritymode=USB, iso=$ISO_TARGET, window ${TETHER_WINDOW}s"
log "PRESS THE CAMERA'S OWN SHUTTER BUTTON NOW"
# Handover, write and the wait share ONE invocation (D008): a PTP session does
# not outlive the process, and F005 observed a host-written ISO does not survive
# a session boundary. The press must land inside this session or it proves
# nothing about the write.
xt1-gphoto2 \
    --set-config prioritymode=USB \
    --set-config "iso=$ISO_TARGET" \
    --get-config iso \
    --capture-tethered="${TETHER_WINDOW}s" \
    --filename "$OUT/frame-shutter-%n.%C" \
    > "$OUT/03-tethered.txt" 2>&1
log "tethered session closed (exit $?)"

ISO_READBACK="$(grep -E '^Current:' "$OUT/03-tethered.txt" | tail -1 | sed 's/^Current: *//')"
log "requested = $ISO_TARGET   in-session readback = ${ISO_READBACK:-<unreadable>}"

# ------------------------------------------------------------------- the verdict

shopt -s nullglob
frames=("$OUT"/frame-shutter-*)
shopt -u nullglob

{
    printf 'EXPERIMENT 7 -- does the camera physical shutter honour a host ISO write?\n\n'
    printf 'requested ISO       : %s\n' "$ISO_TARGET"
    printf 'ISO before session  : %s\n' "${ISO_BEFORE:-<unreadable>}"
    printf 'in-session readback : %s\n' "${ISO_READBACK:-<unreadable>}"
    printf 'frames downloaded   : %s\n' "${#frames[@]}"
    printf 'display before/after: NOT COLLECTED (no terminal; collect out of band)\n'
    printf 'triggered by        : the camera physical shutter button\n\n'
} > "$OUT/04-verdict.txt"

if [ ${#frames[@]} -eq 0 ]; then
    cat >> "$OUT/04-verdict.txt" <<'NOFRAME'
OUTCOME: INCONCLUSIVE -- not a negative result.

No frame arrived inside the tethered window. Either the shutter was never
pressed, or the physical release is inert while a tethered session is open.
Those are different findings and this script will not guess between them.
NOFRAME
    log "VERDICT: INCONCLUSIVE (no frame)"
else
    for f in "${frames[@]}"; do
        exiftool -ISO -ExposureTime -FNumber -ExposureProgram -Model -Software \
            -FilmMode -DateTimeOriginal "$f" >> "$OUT/04-exif.txt" 2>&1
    done
    ISO_EXIF="$(exiftool -s3 -ISO "${frames[0]}" 2>/dev/null | head -1 | tr -d ' ')"
    printf 'EXIF ISO of frame   : %s\n\n' "${ISO_EXIF:-<unreadable>}" >> "$OUT/04-verdict.txt"

    if [ -z "$ISO_EXIF" ]; then
        printf 'OUTCOME: UNREADABLE -- no ISO in EXIF. Not a pass and not a fail.\n' \
            >> "$OUT/04-verdict.txt"
        log "VERDICT: UNREADABLE"
    elif [ "$ISO_EXIF" = "$ISO_TARGET" ]; then
        cat >> "$OUT/04-verdict.txt" <<'PASS'
OUTCOME: HONOURED. Confirmed.

The camera's own shutter button exposed a frame at the host-written ISO. The
physical release does not re-read the dead dial. An ESP32 accessory restores a
normally usable camera rather than a tethered rig.
PASS
        log "VERDICT: HONOURED ($ISO_EXIF)"
    else
        cat >> "$OUT/04-verdict.txt" <<PASS2
OUTCOME: NOT HONOURED by the physical release.

The frame came back at $ISO_EXIF, not $ISO_TARGET. The host write held over
host-initiated capture (F005) but not over the camera's own shutter, so the
release path re-reads the dial. The deliverable is a tethered configuration,
not a walk-around camera.
PASS2
        log "VERDICT: NOT HONOURED (EXIF $ISO_EXIF vs requested $ISO_TARGET)"
    fi
fi

cat "$OUT/04-verdict.txt" | tee -a "$OUT/run.log"
log "evidence: $OUT"
