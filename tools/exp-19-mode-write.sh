#!/usr/bin/env bash
# XT1 Revival — Experiment 19: does a property write land, and WHO refused it?
#
# Usage:  tools/exp-19-mode-write.sh "PC SHOOT AUTO"
#         tools/exp-19-mode-write.sh "PC SHOOT FIXED" --target-iso 500
#
# Two questions, one session:
#
#   1. Does a property write land in the camera's CURRENT connection mode? The mode
#      is the whole variable, so the label is REQUIRED (D009, D050). The 2026-11-06
#      23:17 run produced perfectly good write evidence and is INADMISSIBLE as a mode
#      test because nobody recorded which mode the camera was in.
#
#   2. When a write fails, WHO refused it? (D049.) Every DRIVE refusal on record was
#      read as the camera declining. The debug trace of the 23:19 run shows
#      libgphoto2's own table lookup failing with no SetDevicePropValue ever sent:
#
#        _put_Genericu16Table [config.c:874]: failed to find value Single in list
#        gp_context_error: Property 'capturemode' not found.
#        Failed to set new configuration value Single for configuration entry capturemode.
#
#      That last line is the only one a non-debug run prints, and it names neither the
#      camera nor the library. A host-side rejection and a camera refusal are different
#      findings about different machines; this script will not let them share a verdict.
#
# Writes only: ISO (restored to its starting value, restore verified) and one
# capturemode attempt. No capture, no vendor opcode, no firmware path.

set -uo pipefail

MODE="${1:-}"
if [ -z "$MODE" ]; then
    cat >&2 <<'EOF'
error: the camera's USB connection mode must be given explicitly.

  tools/exp-19-mode-write.sh "PC SHOOT AUTO"
  tools/exp-19-mode-write.sh "PC SHOOT FIXED"

Read it off the camera at:
  MENU -> SET UP -> CONNECTION SETTING -> PC CONNECTION MODE

Not bureaucracy. The mode IS the experiment (D009, D050). An unlabelled run cannot
answer "does a write land in AUTO" no matter how clean its write evidence is, and the
X-T1's 119-property profile and RAM storage layout look IDENTICAL in AUTO and FIXED,
so the mode cannot be recovered from the log afterwards.
EOF
    exit 2
fi
shift

TARGET_ISO="500"
while [ $# -gt 0 ]; do
    case "$1" in
        --target-iso) TARGET_ISO="${2:-}"; shift 2 ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$REPO/tools/xt1-env.sh" || exit 1

SLUG="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]' \
        | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//')"
SLUG="${SLUG:-unlabelled}"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$XT1_LOG_DIR/exp-19-$SLUG-$STAMP"
mkdir -p "$LOG"

# The mode label is the first thing written, before anything can go wrong.
printf '%s\n' "$MODE" > "$LOG/00-MODE-AS-REPORTED-BY-OPERATOR.txt"

echo
echo "=============================================================="
echo " Experiment 19 — does a write land, and who refuses it?"
echo " Connection mode (operator-reported) : $MODE"
echo " Target ISO                          : $TARGET_ISO"
echo " Logs                                : $LOG/"
echo "=============================================================="
echo

xt1-reap-orphans

if ! lsusb -d "$XT1_USB_VID:$XT1_USB_PID" > "$LOG/01-bus.txt" 2>&1; then
    echo "The camera is not on the USB bus in imaging mode ($XT1_USB_VID:$XT1_USB_PID)."
    echo "Nothing was attempted. This is not a result."
    echo "NOT-RUN: camera absent" > "$LOG/VERDICT.txt"
    exit 1
fi
cat "$LOG/01-bus.txt"

# ---------------------------------------------------------------- classifier
#
# Reads one debug trace and decides who, if anyone, refused the write.
#   $1 trace file   $2 property code (e.g. 0x500f)   $3 requested   $4 observed-after
# Prints one of: LANDED | MISMATCH | CAMERA-REFUSED | HOST-REJECTED | INVALID
classify_write() {
    local trace="$1" prop="$2" requested="$3" observed="$4"
    local sent reached host_reject cam_refuse

    # Did the write actually leave the host for THIS property? (D049)
    sent=$(grep -c -F "0x1016 (Set device property value) ($prop)" "$trace" 2>/dev/null || true)
    # Did we talk to the camera at all? GetDevicePropDesc round-trips prove the link. (D045)
    reached=$(grep -c -F "0x1014 (Get device property description) ($prop)" "$trace" 2>/dev/null || true)
    # libgphoto2 rejecting locally against its own cached enumeration.
    host_reject=$(grep -c -E "failed to find value|not found\.$" "$trace" 2>/dev/null || true)
    # The camera itself answering with a PTP response code.
    cam_refuse=$(grep -c -E "was not set|0x2019|Device Busy|Access Denied" "$trace" 2>/dev/null || true)

    if [ "$reached" -eq 0 ]; then
        echo "INVALID"            # never spoke to the camera; says nothing either way
    elif [ "$sent" -gt 0 ] && [ "$observed" = "$requested" ]; then
        echo "LANDED"
    elif [ "$sent" -gt 0 ] && [ "$cam_refuse" -gt 0 ]; then
        echo "CAMERA-REFUSED"     # the camera was asked and declined
    elif [ "$sent" -eq 0 ] && [ "$host_reject" -gt 0 ]; then
        echo "HOST-REJECTED"      # libgphoto2 declined; the camera never saw it
    elif [ "$sent" -gt 0 ]; then
        echo "MISMATCH"           # accepted, then reported something else (D019)
    else
        echo "INVALID"
    fi
}

read_prop() {  # $1 config key -> prints the camera's current value, or empty
    xt1-gphoto2 --get-config "$1" 2>/dev/null | sed -n 's/^Current: //p' | head -1
}

# ---------------------------------------------------------------- pre-state
echo
echo "--- pre-state ---"
xt1-gphoto2 --get-config iso --get-config shuttercounter 2>&1 \
    | tee "$LOG/02-prestate.txt" | grep -E "^(Label|Current):"
ISO_BEFORE="$(sed -n 's/^Current: //p' "$LOG/02-prestate.txt" | head -1)"

if [ -z "$ISO_BEFORE" ]; then
    echo
    echo "Could not read ISO. Without a starting value there is nothing to restore to"
    echo "and nothing to compare against. Stopping rather than writing blind."
    echo "NOT-RUN: pre-state unreadable" > "$LOG/VERDICT.txt"
    exit 1
fi
echo "ISO before: $ISO_BEFORE"

if [ "$ISO_BEFORE" = "$TARGET_ISO" ]; then
    echo
    echo "NOTE: the camera is ALREADY at ISO $TARGET_ISO. A write to the value a"
    echo "property already holds is unfalsifiable — success and no-op are identical."
    for alt in 500 640 320 800; do
        if [ "$alt" != "$ISO_BEFORE" ]; then TARGET_ISO="$alt"; break; fi
    done
    echo "Switching target to ISO $TARGET_ISO."
fi

# How many properties does this mode expose? Fingerprints the profile; 4 means the
# MTP(PTP) storage profile and the run should not be read as a tethering result (F004).
echo
echo "--- profile size ---"
xt1-gphoto2 --list-config > "$LOG/03-listconfig.txt" 2>&1
PROFILE_N="$(grep -c '^/' "$LOG/03-listconfig.txt" || true)"
echo "config entries advertised: $PROFILE_N"

# Where do frames go in this mode? The owner's connection-mode guide says FIXED saves
# only to the host while AUTO also writes the card. If an SD/DCIM volume appears here
# and did not in FIXED, that is the difference, visible without taking a photograph.
echo
echo "--- storage volumes ---"
xt1-gphoto2 --storage-info > "$LOG/04-storage.txt" 2>&1
grep -E "^(label|description|basedir|access)=" "$LOG/04-storage.txt" || true
if grep -qi "dcim" "$LOG/04-storage.txt"; then
    echo ">>> an SD-card-style DCIM volume IS exposed in this mode"
else
    echo ">>> no DCIM volume exposed (RAM tethering buffers only)"
fi

# ---------------------------------------------------------------- ISO write
echo
echo "--- ISO write: requesting $TARGET_ISO ---"
xt1-gphoto2 --debug --debug-logfile "$LOG/05-iso-trace.txt" \
    --set-config "iso=$TARGET_ISO" --get-config iso > "$LOG/05-iso-out.txt" 2>&1
sed -n 's/^Current: //p' "$LOG/05-iso-out.txt" | head -1 > "$LOG/05-iso-observed.txt"
ISO_OBSERVED="$(cat "$LOG/05-iso-observed.txt")"
ISO_VERDICT="$(classify_write "$LOG/05-iso-trace.txt" 0x500f "$TARGET_ISO" "$ISO_OBSERVED")"

printf 'requested : %s\nobserved  : %s\nverdict   : %s\n' \
    "$TARGET_ISO" "${ISO_OBSERVED:-<unreadable>}" "$ISO_VERDICT" | tee "$LOG/05-iso-verdict.txt"

# ---------------------------------------------------------------- DRIVE write
# capturemode's enumeration is dynamic and has held exactly one value all project.
# The attempt is kept because the ATTRIBUTION is the point, not the outcome.
echo
echo "--- capturemode (DRIVE) enumeration + one write attempt ---"
xt1-gphoto2 --get-config capturemode > "$LOG/06-drive-enum.txt" 2>&1
grep -E "^(Label|Readonly|Current|Choice)" "$LOG/06-drive-enum.txt" || true
DRIVE_BEFORE="$(sed -n 's/^Current: //p' "$LOG/06-drive-enum.txt" | head -1)"

xt1-gphoto2 --debug --debug-logfile "$LOG/06-drive-trace.txt" \
    --set-config capturemode=Single --get-config capturemode > "$LOG/06-drive-out.txt" 2>&1
DRIVE_OBSERVED="$(sed -n 's/^Current: //p' "$LOG/06-drive-out.txt" | head -1)"
DRIVE_VERDICT="$(classify_write "$LOG/06-drive-trace.txt" 0xd201 Single "$DRIVE_OBSERVED")"

printf 'requested : %s\nobserved  : %s\nverdict   : %s\n' \
    Single "${DRIVE_OBSERVED:-<unreadable>}" "$DRIVE_VERDICT" | tee "$LOG/06-drive-verdict.txt"

if [ "$DRIVE_VERDICT" = "HOST-REJECTED" ]; then
    echo
    echo "  NOTE: libgphoto2 refused this locally — no SetDevicePropValue reached the"
    echo "  camera. This is NOT evidence about the camera, and must not be recorded as"
    echo "  one. Testing 0xd201 properly means bypassing the library's enumeration"
    echo "  check (raw opcode), which is a separate, gated experiment."
fi

# ---------------------------------------------------------------- restore
echo
echo "--- restoring ISO to $ISO_BEFORE ---"
xt1-gphoto2 --set-config "iso=$ISO_BEFORE" --get-config iso > "$LOG/07-restore.txt" 2>&1
ISO_RESTORED="$(sed -n 's/^Current: //p' "$LOG/07-restore.txt" | head -1)"
if [ "$ISO_RESTORED" = "$ISO_BEFORE" ]; then
    RESTORE="verified by read-back ($ISO_RESTORED)"
else
    RESTORE="NOT VERIFIED — wanted $ISO_BEFORE, camera reports ${ISO_RESTORED:-<unreadable>}"
fi
echo "$RESTORE" | tee "$LOG/07-restore-verdict.txt"

# A host-written ISO has never survived a session boundary (F005). Say so rather than
# letting a reader take the restore as proof the camera is back to its own value.
echo "(note: host ISO writes do not survive the PTP session; the camera reverts to its"
echo " own metered value on the next connection regardless of this restore)"

# ---------------------------------------------------------------- verdict
{
    echo "Experiment 19 — write admissibility by connection mode"
    echo "timestamp            : $STAMP"
    echo "MODE (operator)      : $MODE"
    echo "config entries       : $PROFILE_N"
    echo "DCIM volume exposed  : $(grep -qi dcim "$LOG/04-storage.txt" && echo yes || echo no)"
    echo
    echo "ISO   requested $TARGET_ISO -> observed ${ISO_OBSERVED:-<unreadable>} : $ISO_VERDICT"
    echo "DRIVE requested Single -> observed ${DRIVE_OBSERVED:-<unreadable>} : $DRIVE_VERDICT"
    echo "  (capturemode enumerated: $(grep -c '^Choice' "$LOG/06-drive-enum.txt" || echo 0) value(s), was '$DRIVE_BEFORE')"
    echo "restore              : $RESTORE"
    echo
    if [ "$PROFILE_N" -le 8 ]; then
        echo "CAUTION: only $PROFILE_N properties advertised. That is the storage profile,"
        echo "not a tethering profile (F004). Read nothing about writability from this run."
    fi
    echo "Verdict names WHO refused, never just THAT it failed (D049)."
    echo "  LANDED         the camera was asked and complied"
    echo "  CAMERA-REFUSED the camera was asked and declined"
    echo "  HOST-REJECTED  libgphoto2 declined locally; the camera never saw it"
    echo "  MISMATCH       accepted, then reported a different value"
    echo "  INVALID        the property was never round-tripped; no information"
} | tee "$LOG/VERDICT.txt"

echo
echo "Logs: $LOG/"
