#!/usr/bin/env bash
# XT1 Revival — Experiment 3: can ISO be written over USB PTP, and does it stick?
#
# THE central experiment of Phase 1. After F003 disproved the zero-hardware Auto-ISO
# route, this is the single experiment objective #1 depends on.
#
# This script WRITES to the camera. It writes camera *settings* only -- no firmware, no
# memory addresses, no unidentified properties. Every property it touches is named below
# and documented in protocol/usb-ptp/capability-matrix.md. Per SAFETY rule 10 the camera
# is not an uncontrolled test environment: the script is interactive by default, prints
# each command before running it, and restores the starting value at the end.
#
# DO NOT RUN THIS UNATTENDED. It needs someone watching the camera's display -- that
# observation IS the result. A --set-config that returns success proves only that the
# camera accepted the packet.
#
# Usage:
#   tools/exp-03-iso-write.sh --dry-run          # print the plan, touch nothing
#   tools/exp-03-iso-write.sh                    # interactive, prompts before each write
#   tools/exp-03-iso-write.sh --iso 1600         # choose the target value
#   tools/exp-03-iso-write.sh --yes              # skip the prompts (still logs everything)
#
# Output: protocol/usb-ptp/logs/exp-03-<timestamp>/

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=xt1-env.sh
source "$REPO/tools/xt1-env.sh" || exit 1

TARGET_ISO=1600
DRY_RUN=0
ASSUME_YES=0
while [ $# -gt 0 ]; do
    case "$1" in
        --iso)     TARGET_ISO="$2"; shift 2 ;;
        --dry-run) DRY_RUN=1; shift ;;
        --yes|-y)  ASSUME_YES=1; shift ;;
        -h|--help) sed -n '2,28p' "${BASH_SOURCE[0]}"; exit 0 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done

RUN="$XT1_LOG_DIR/exp-03-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$RUN"

log()  { echo "== $*"; }
note() { echo "$*" >> "$RUN/NOTES.md"; }

# Run a gphoto2 command, echoing it first and teeing its output. Returns gphoto2's rc.
gp() { # gp <logname> <args...>
    local name="$1"; shift
    echo
    echo "\$ gphoto2 $*"
    { echo "\$ gphoto2 $*"; "$XT1_GPHOTO2" "$@" 2>&1; echo "[exit $?]"; } \
        | tee "$RUN/$name.txt" | sed 's/^/   /'
    grep -q '^\[exit 0\]$' "$RUN/$name.txt"
}

confirm() { # confirm <prompt>
    [ "$ASSUME_YES" = 1 ] && return 0
    local reply
    read -r -p ">> $1 [y/N] " reply
    case "$reply" in [yY]*) return 0 ;; *) echo "   skipped."; return 1 ;; esac
}

pause_and_ask() { # pause_and_ask <question> <notes-key>
    [ "$ASSUME_YES" = 1 ] && { note "- **$2:** (not asked, --yes)"; return 0; }
    local reply
    echo
    echo "   *** LOOK AT THE CAMERA ***"
    read -r -p ">> $1 " reply
    note "- **$2:** $reply"
}

# --------------------------------------------------------------------------- preflight
log "preflight"
if ! lsusb | grep -qi "${XT1_USB_VID}:"; then
    log "no Fujifilm device (VID $XT1_USB_VID) on the USB bus."
    log "  Plug the camera in, power it on, and set PC connection mode to"
    log "  PC SHOOT FIXED (not MTP(PTP)) -- see docs/findings/F003 section 3."
    # A dry run is for reviewing the plan, so it does not need the camera.
    [ "$DRY_RUN" = 1 ] || exit 1
    log "  (dry run — continuing anyway to print the plan)"
else
    log "  Fujifilm device present"
fi

cat <<EOF

  Experiment 3 — ISO write
  ------------------------
  Target ISO      : $TARGET_ISO
  Logs            : $RUN
  Dry run         : $([ "$DRY_RUN" = 1 ] && echo yes || echo "NO — this will write to the camera")

  Before starting, confirm on the camera:
    * PC connection mode is PC SHOOT FIXED   (MTP(PTP) hides most properties)
    * a card is in the camera                (step 6 takes a frame, for EXIF)
    * you can see the ISO readout             (viewfinder, rear LCD, or Q screen)

  Properties this script writes, and nothing else:
    prioritymode  0xD207  FUJI_PriorityMode   Camera(1) <-> USB(2)
    iso           0x500F  ExposureIndex       the actual experiment

EOF

if [ "$DRY_RUN" = 1 ]; then
    log "dry run — stopping before any write."
    rmdir "$RUN" 2>/dev/null   # leave no empty log directory behind
    exit 0
fi
confirm "Ready to begin?" || exit 0

{
    echo "# Experiment 3 — ISO write, $(date -Is)"
    echo
    echo "Target ISO: $TARGET_ISO"
    echo
    echo "## Observations"
} > "$RUN/NOTES.md"

# ------------------------------------------------------------- step 1: starting state
log "step 1 — record the starting state"
gp 01-get-iso-before --get-config iso
gp 01-get-prioritymode --get-config prioritymode

START_ISO="$(grep -E '^Current:' "$RUN/01-get-iso-before.txt" | head -1 | sed 's/^Current: *//')"
log "  ISO before: ${START_ISO:-<unreadable>}"
note "- **ISO reported before the write:** ${START_ISO:-unreadable}"

if grep -qi "READONLY" "$RUN/01-get-iso-before.txt"; then
    log "  NOTE: the camera flags iso READONLY. A write is still attempted — the flag"
    log "        and the behaviour are two separate facts and both belong in the matrix."
    note "- **iso flagged READONLY by the camera:** yes"
fi

pause_and_ask "What ISO does the camera's own display show right now?" \
              "ISO on camera display, before"

# -------------------------------------------------------- step 2: handover + the write
# ONE invocation. libgphoto2 only does the prioritymode=USB handover inside
# camera_prepare_capture() and reverses it afterwards, and a PTP session does not
# outlive the process -- so splitting these across two commands means the handover is
# already gone when the write lands. That mistake produces a convincing false
# "Disproved". See docs/findings/F002 section 4b and DECISIONS D008.
log "step 2 — handover and write, in a single session"
if confirm "Set prioritymode=USB and iso=$TARGET_ISO in one invocation?"; then
    gp 02-handover-and-write \
        --set-config prioritymode=USB \
        --set-config "iso=$TARGET_ISO" \
        --get-config iso
    WRITE_RC=$?
    note "- **single-session write returned:** $([ $WRITE_RC = 0 ] && echo success || echo failure)"

    # Did the handover itself work? Without it, nothing downstream is interpretable.
    if grep -qi "prioritymode" "$RUN/02-handover-and-write.txt" \
       && grep -qiE "error|failed|not supported" "$RUN/02-handover-and-write.txt"; then
        log "  WARNING: the handover may have failed. If prioritymode could not be set,"
        log "           record this as 'invocation failed', NOT as 'Disproved' (D008)."
        note "- **handover suspect:** yes — see 02-handover-and-write.txt"
    fi
fi

# ----------------------------------------------------------- step 3: the real question
log "step 3 — the actual result is on the camera, not in this terminal"
pause_and_ask "Did the ISO on the camera's display change to $TARGET_ISO? (yes/no/what it shows)" \
              "ISO on camera display, after"

# ------------------------------------------------------------------ step 4: re-read
log "step 4 — re-read the property in a fresh session"
gp 04-get-iso-after --get-config iso
AFTER_ISO="$(grep -E '^Current:' "$RUN/04-get-iso-after.txt" | head -1 | sed 's/^Current: *//')"
log "  ISO after (fresh session): ${AFTER_ISO:-<unreadable>}"
note "- **ISO re-read in a fresh session:** ${AFTER_ISO:-unreadable}"

# A fresh session is deliberate: it is the first test of whether the value is cached in
# the driver or actually held by the camera.

# -------------------------------------------------- step 5: EXIF, the only hard proof
log "step 5 — EXIF check (the only test a property cache cannot fake)"
if confirm "Take a frame and pull its EXIF? (needs a card in the camera)"; then
    gp 05-capture --capture-image-and-download --filename "$RUN/exp03-frame.%C"
    FRAME="$(ls "$RUN"/exp03-frame.* 2>/dev/null | head -1)"
    if [ -n "$FRAME" ]; then
        log "  frame: $FRAME"
        for tool in exiftool exiv2 identify; do
            if command -v "$tool" >/dev/null 2>&1; then
                { echo "\$ $tool $FRAME"; "$tool" "$FRAME" 2>&1; } \
                    > "$RUN/05-exif.txt"
                grep -i -E "iso|sensitivity|shutter|aperture|f.?number" "$RUN/05-exif.txt" \
                    | tee "$RUN/05-exif-iso.txt" | sed 's/^/   /'
                break
            fi
        done
        [ -s "$RUN/05-exif.txt" ] || {
            log "  no EXIF tool found (exiftool / exiv2 / identify)."
            log "  The frame is saved — read its EXIF later. Install: sudo apt install libimage-exiftool-perl"
        }
        note "- **EXIF ISO of the frame taken after the write:** see 05-exif-iso.txt"
    else
        log "  no frame downloaded — capture may have failed; see 05-capture.txt"
    fi
fi

# NOTE for whoever reads this log later: --capture-image-and-download goes through
# camera_prepare_capture(), which sets prioritymode=USB itself, and then
# camera_unprepare_capture(), which sets it back to Camera(1). So the capture in step 5
# both re-asserts the handover and then drops it. If the EXIF matches but step 6 shows
# the value reverting, that ordering is the first thing to suspect.

# ------------------------------------------------------- step 6: does it survive?
log "step 6 — survival across a reconnect"
echo
echo "   Unplug the USB cable, wait a few seconds, plug it back in."
confirm "Done — re-read ISO now?" && {
    gp 06-get-iso-reconnect --get-config iso
    note "- **ISO after unplug/replug:** $(grep -E '^Current:' "$RUN/06-get-iso-reconnect.txt" | head -1 | sed 's/^Current: *//')"
    pause_and_ask "And what does the camera's display show after the reconnect?" \
                  "ISO on camera display, after reconnect"
}

# ------------------------------------------------------------------ restore and verdict
log "restoring the starting state"
if [ -n "${START_ISO:-}" ] && confirm "Set iso back to $START_ISO?"; then
    gp 07-restore --set-config prioritymode=USB --set-config "iso=$START_ISO"
fi
gp 07-restore-prioritymode --set-config prioritymode=Camera

{
    echo
    echo "## Verdict"
    echo
    echo "Pick ONE, per docs/EXPERIMENTS.md Experiment 3:"
    echo
    echo "- [ ] **Confirmed** — write succeeded, display changed, EXIF matched, survived reconnect"
    echo "- [ ] **Confirmed, with constraint** — all of the above but reverts on disconnect;"
    echo "      objective #1 is solved *while tethered*, which makes the deliverable"
    echo "      'camera plus attached controller' rather than 'repaired camera'"
    echo "- [ ] **Disproved for this interface** — write reported success, display/EXIF unchanged"
    echo "- [ ] **Disproved** — write refused. Record the PTP response code, then:"
    echo "      Experiment 5 (packet capture) and raw PTP to 0xD02A (FUJI_ExposureIndex),"
    echo "      which gphoto2 does not expose. Not a dead end."
    echo "- [ ] **Invocation failed** — the prioritymode handover did not take, so the"
    echo "      write was never made under host authority. NOT a verdict on the camera (D008)."
    echo
    echo "Then write it up in docs/findings/F004-iso-write.md and update"
    echo "protocol/usb-ptp/capability-matrix.md."
} >> "$RUN/NOTES.md"

echo
log "done"
echo "Logs and observations: $RUN"
echo "Fill in the verdict:   $RUN/NOTES.md"
