#!/usr/bin/env bash
#
# Experiment 16 — can the shutter fire at all yet?
#
# F015 established that on 2026-11-06 the X-T1 refused to release on EVERY path:
# five attempts, shuttercounter unmoved at 48849, while reads, ISO writes and live
# preview all worked. Until *something* fires, Experiment 7 cannot be run at all --
# its presses carry no information (D042).
#
# This watcher waits for the camera, then asks the cheapest decisive question with
# nobody present: can the HOST fire the shutter?
#
#   counter increments -> the release is unblocked. Experiment 7 is runnable again,
#                         and this script says so rather than guessing further.
#   counter unchanged  -> still inhibited. Reported as such, explicitly NOT as a
#                         verdict about the body button and NOT as "capture is
#                         unsupported".
#
# It deliberately attempts the HOST capture BEFORE opening any tethered window. That
# ordering is the point: it discriminates the two live hypotheses for the inhibit --
#
#   (a) camera-side configuration, most likely SHOOT WITHOUT LENS = OFF restored by
#       the factory reset, with a fully manual adapted lens; and
#   (b) a wedged tethering sub-state left behind by a tether killed mid-window.
#
# A cold boot clears (b) but not (a). So if a host capture fires immediately after a
# power-cycle with no prior tether, (b) was the cause; if it still refuses, (a) is.
# Opening a tethered window first would destroy that distinction.
#
# Read-only apart from one ISO property write, which is the thing under test anyway.
# Nothing is flashed; no jig-mode command is used.
#
# Usage:  tools/exp-16-release-unblock-watch.sh
#   DEADLINE_S  how long to watch for the camera   (default 1800)
#   ISO_TARGET  ISO to write before capturing      (default 320)

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
# shellcheck source=/dev/null
source "$HERE/xt1-env.sh" >/dev/null 2>&1 || {
    echo "exp-16: could not load xt1-env.sh" >&2; exit 1; }

DEADLINE_S="${DEADLINE_S:-1800}"
ISO_TARGET="${ISO_TARGET:-320}"
OUT="$XT1_LOG_DIR/exp-16-release-unblock-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"

log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/run.log"; }

# The counter is the only witness to an actuation (D042). Everything else -- a file
# appearing, an exit code, a user saying "I pressed it" -- is downstream of it.
counter() {
    xt1-gphoto2 --get-config /main/status/shuttercounter 2>/dev/null \
        | awk -F': ' '/^Current:/ {print $2; exit}'
}

on_bus() { lsusb 2>/dev/null | grep -qi "$XT1_USB_VID:$XT1_USB_PID"; }

# Chains the env's hand-back reminder (D053). A bare `trap cleanup EXIT` here REPLACES
# it silently: this script sources xt1-env.sh above, so it inherits a trap it would
# otherwise clobber with no error and no output.
cleanup() { pkill -x gphoto2 2>/dev/null; xt1-handback-reminder; }
trap cleanup EXIT

xt1-reap-orphans

log "Experiment 16: can the shutter fire at all? (host-side, nobody present)"
log "watching for the camera in NORMAL PTP mode for ${DEADLINE_S}s"
log "evidence: $OUT"

START=$(date +%s)
SEEN=no
while [ $(( $(date +%s) - START )) -lt "$DEADLINE_S" ]; do
    if on_bus; then
        C0="$(counter)"
        if [ -n "$C0" ]; then SEEN=yes; break; fi
        log "on the bus but not answering PTP yet"
    fi
    sleep 5
done

if [ "$SEEN" != yes ]; then
    log "OUTCOME: NO CAMERA. Never answered PTP inside the window."
    log "  Not a result about the release. Nothing was tested."
    exit 0
fi

log "camera answering. shutter counter = $C0"

# A one-member enumeration here is a mirror of current state, not a constant (D043),
# so these are recorded as context for whatever the capture does -- not as verdicts.
log "state that can inhibit a release:"
xt1-gphoto2 --get-config capturemode --get-config focusmode --get-config expprogram \
            --get-config capturedelay --get-config lensname \
            > "$OUT/state-before.txt" 2>&1
grep -E '^(Label|Current):' "$OUT/state-before.txt" | paste - - | tee -a "$OUT/run.log"

log "HOST capture attempt, before any tethered window (iso=$ISO_TARGET)"
( cd "$OUT" && timeout 90 xt1-gphoto2 \
    --set-config "iso=$ISO_TARGET" --get-config iso \
    --capture-image-and-download --filename "exp16-host-%n.%C" \
    > host-capture.txt 2>&1 )
CAP_RC=$?
log "host capture exit=$CAP_RC"

ISO_READBACK="$(awk -F': ' '/^Current:/ {print $2; exit}' "$OUT/host-capture.txt" 2>/dev/null)"
C1="$(counter)"
FRAME="$(ls "$OUT"/exp16-host-* 2>/dev/null | head -1)"

# Did the invocation reach the camera AT ALL?
#
# This gate exists because its absence already produced a false verdict. On 2026-11-06
# at 10:57 `timeout 90 xt1-gphoto2 ...` exited 127 -- xt1-gphoto2 was a shell function,
# invisible to `timeout`, which execs its argument directly -- so gphoto2 never ran and
# the camera was never addressed. The counter was therefore unchanged for the most
# trivial possible reason, and the branch below recorded a full "STILL INHIBITED"
# verdict. See D044 (the wrapper) and D045 (this gate).
#
# An exit code alone is not sufficient evidence either way: gphoto2 exits non-zero on a
# camera-side refusal, which is a REAL result. So the discriminator is positive proof
# that the tool spoke to the camera -- either a property it read back, or a PTP error
# code the camera itself raised. Neither present means nothing was measured.
REACHED=no
if grep -qE '^(Label|Current|Choice):' "$OUT/host-capture.txt" 2>/dev/null \
   || grep -qE '0x[0-9a-f]{4}|PTP|gphoto2|camera' "$OUT/host-capture.txt" 2>/dev/null; then
    REACHED=yes
fi
case "$CAP_RC" in
    127|126) REACHED=no ;;   # command not found / not executable: nothing was exec'd
    75)      REACHED=no ;;   # our own lock said another process holds the camera (D024)
esac

{
    printf '=== EXPERIMENT 16 ===\n\n'
    printf 'shutter counter before : %s\n' "${C0:-<unreadable>}"
    printf 'shutter counter after  : %s\n' "${C1:-<unreadable>}"
    printf 'iso write readback     : %s (requested %s)\n' "${ISO_READBACK:-<none>}" "$ISO_TARGET"
    printf 'frame downloaded       : %s\n' "${FRAME:-<none>}"
    printf 'capture invocation     : exit %s, reached camera: %s\n\n' "$CAP_RC" "$REACHED"
    # D019: requested and observed side by side, with mismatch as its own outcome --
    # never left for a reader to notice. The ISO write is not what exp-16 tests, but a
    # mismatch must not be skimmed as a successful write.
    if [ -n "$ISO_READBACK" ] && [ "$ISO_READBACK" != "$ISO_TARGET" ]; then
        printf 'NOTE: the ISO write did NOT land -- requested %s, camera reports %s.\n' \
            "$ISO_TARGET" "$ISO_READBACK"
        printf '      The release question below is unaffected (it does not depend on\n'
        printf '      the ISO value), but no host-set ISO was in effect.\n\n'
    fi
} > "$OUT/VERDICT.txt"

if [ "$REACHED" != yes ]; then
    printf 'OUTCOME: INVALID. The capture invocation never reached the camera\n' \
        >> "$OUT/VERDICT.txt"
    printf '(exit %s, no camera-produced output in host-capture.txt).\n\n' "$CAP_RC" \
        >> "$OUT/VERDICT.txt"
    printf 'NOTHING WAS TESTED. The shutter counter is unchanged for a host-side\n' \
        >> "$OUT/VERDICT.txt"
    printf 'reason, so this is NOT evidence that the release is inhibited, NOT a\n' \
        >> "$OUT/VERDICT.txt"
    printf 'verdict about the body button, and NOT a result of any kind. Read\n' \
        >> "$OUT/VERDICT.txt"
    printf 'host-capture.txt for which step failed, fix it, and re-run. (D045)\n' \
        >> "$OUT/VERDICT.txt"
elif [ -n "$C1" ] && [ "$C1" != "$C0" ]; then
    printf 'OUTCOME: RELEASE UNBLOCKED. The counter moved, so the shutter fired.\n\n' \
        >> "$OUT/VERDICT.txt"
    printf 'Experiment 7 is runnable again. Run tools/exp-07-rearm.sh and have the\n' \
        >> "$OUT/VERDICT.txt"
    printf 'user press the BODY shutter inside an open window.\n\n' >> "$OUT/VERDICT.txt"
    printf 'This does NOT answer Experiment 7. A host-triggered frame honouring a\n' \
        >> "$OUT/VERDICT.txt"
    printf 'host-written ISO was already Confirmed on 2026-11-05 (F005). The open\n' \
        >> "$OUT/VERDICT.txt"
    printf 'question is only ever about the BODY button.\n' >> "$OUT/VERDICT.txt"
    if [ -n "$FRAME" ]; then
        EXIF_ISO="$(exiftool -s3 -ISO "$FRAME" 2>/dev/null \
                    || identify -verbose "$FRAME" 2>/dev/null | awk -F': ' '/exif:ISO/ {print $2}')"
        printf '\nEXIF ISO of the host frame: %s\n' "${EXIF_ISO:-<unreadable>}" >> "$OUT/VERDICT.txt"
    fi
elif [ -z "$C1" ]; then
    printf 'OUTCOME: INCONCLUSIVE. The counter became unreadable, so whether the\n' \
        >> "$OUT/VERDICT.txt"
    printf 'release fired is unknown. Not a negative. Likely the camera left the bus.\n' \
        >> "$OUT/VERDICT.txt"
else
    printf 'OUTCOME: STILL INHIBITED. The host could not fire the shutter either and\n' \
        >> "$OUT/VERDICT.txt"
    printf 'the counter did not move.\n\n' >> "$OUT/VERDICT.txt"
    printf 'This is NOT "capture is unsupported on the X-T1" -- it was Confirmed\n' \
        >> "$OUT/VERDICT.txt"
    printf 'working on 2026-11-05, twice, with EXIF proof (F005). It is NOT a verdict\n' \
        >> "$OUT/VERDICT.txt"
    printf 'about the body shutter button either (D042).\n\n' >> "$OUT/VERDICT.txt"
    printf 'Since a cold boot does not clear it, hypothesis (b) -- a wedged tethering\n' \
        >> "$OUT/VERDICT.txt"
    printf 'sub-state -- is weakened, and camera-side configuration is the remaining\n' \
        >> "$OUT/VERDICT.txt"
    printf 'candidate. Check SHOOT WITHOUT LENS = ON (SET UP menu) with the manual\n' \
        >> "$OUT/VERDICT.txt"
    printf 'adapted lens mounted. See F015.\n' >> "$OUT/VERDICT.txt"
    printf '\nCaveat this run cannot rule out: if the camera was NOT power-cycled since\n' \
        >> "$OUT/VERDICT.txt"
    printf 'the last killed tether, (b) is still live. Confirm a cold boot happened.\n' \
        >> "$OUT/VERDICT.txt"
fi

cat "$OUT/VERDICT.txt" | tee -a "$OUT/run.log"
log "evidence: $OUT"
