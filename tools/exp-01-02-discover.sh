#!/usr/bin/env bash
# XT1 Revival — Experiments 1 and 2: detect the camera and enumerate its properties.
#
# Read-only. This script does not write a single camera setting. It answers:
#   1. Is the camera on the USB bus, and does libgphoto2 claim it?
#   2. What does it report about itself?
#   3. Which configuration properties does it actually advertise?
#
# Question 3 is the one that matters, and it is NOT answered by --list-config.
#
# libgphoto2 injects 60 property codes into every Fuji body's DeviceInfo (library.c:399-461),
# 44 of them marked "seen on xt3" -- a body two generations newer than this one. So for
# Fuji, --list-config is a list of CANDIDATES, not the camera's answer. The authority is:
#
#   1. whether the camera supports opcode 0x902B (PTP_OC_FUJI_GetDeviceInfo), in which
#      case the driver throws its fabricated list away and uses the camera's real one;
#   2. the raw GetDeviceInfo response in the --debug log;
#   3. GetDevicePropDesc per property, which carries the camera's own GetSet
#      (read-only / read-write) flag and fails outright on a fabricated code.
#
# This script captures all three. See docs/findings/F002 section 5 and DECISIONS D006.
#
# Usage:  tools/exp-01-02-discover.sh
# Output: protocol/usb-ptp/logs/exp-01-02-<timestamp>/

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=xt1-env.sh
source "$REPO/tools/xt1-env.sh" || exit 1

RUN="$XT1_LOG_DIR/exp-01-02-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$RUN"
echo "logging to $RUN"

log() { echo "== $*"; }
cap() { # cap <name> <cmd...>
    local name="$1"; shift
    echo "\$ $*" > "$RUN/$name.txt"
    "$@" >> "$RUN/$name.txt" 2>&1
    local rc=$?
    echo "[exit $rc]" >> "$RUN/$name.txt"
    return $rc
}

# ---------------------------------------------------------------- step 0: the bus
log "step 0 — USB bus"
cap 00-lsusb lsusb
cap 00-lsusb-tree lsusb -t
if lsusb | grep -qi "${XT1_USB_VID}:${XT1_USB_PID}"; then
    log "  X-T1 present ($XT1_USB_VID:$XT1_USB_PID)"
    lsusb -v -d "${XT1_USB_VID}:${XT1_USB_PID}" > "$RUN/00-lsusb-verbose.txt" 2>&1
elif lsusb | grep -qi "${XT1_USB_VID}:"; then
    log "  a Fujifilm device is present but not PID $XT1_USB_PID:"
    lsusb | grep -i "${XT1_USB_VID}:" | tee -a "$RUN/00-lsusb.txt"
    log "  NOTE: a different PID usually means the camera is in USB CARD READER mode"
    log "        rather than USB TETHER SHOOTING. Change it in the camera's SET UP menu."
else
    log "  FAIL: no Fujifilm device (VID $XT1_USB_VID) on the bus."
    log "        Camera off, cable not data-capable, or not connected. Stopping."
    exit 1
fi

# ------------------------------------------------- step 0b: get gvfs out of the way
# The desktop auto-mounts PTP cameras; gvfsd-gphoto2 then holds the device and
# gphoto2 fails with "Could not claim the USB device". This is the single most
# common false negative in this experiment, so handle it explicitly.
log "step 0b — releasing any desktop auto-mount"
if command -v gio >/dev/null 2>&1; then
    gio mount -s gphoto2 >>"$RUN/00b-unmount.txt" 2>&1 || true
fi
pgrep -a gvfsd-gphoto2 >>"$RUN/00b-unmount.txt" 2>&1 \
    && log "  gvfsd-gphoto2 still running — if the next step fails, that is why" \
    || log "  no gvfsd-gphoto2 holding the device"

# ----------------------------------------------------- experiment 1: detect + summary
log "experiment 1 — detect and identify"
cap 01-auto-detect   xt1-gphoto2 --auto-detect
cap 01-summary       xt1-gphoto2 --summary
cap 01-abilities     xt1-gphoto2 --abilities
cap 01-storage       xt1-gphoto2 --storage-info

# The camera's own firmware version, as reported by the camera. The directive says
# 5.52; we record what it actually says rather than trusting the number.
grep -i -E "version|serial|model|manufacturer" "$RUN/01-summary.txt" \
    > "$RUN/01-identity.txt" 2>/dev/null || true

# ------------------------------------------------ experiment 2: property enumeration
log "experiment 2 — configuration property enumeration"

# --- 2a: the raw PTP layer, which is the only trustworthy source for this vendor.
# The debug log contains the camera's own GetDeviceInfo response (operations AND
# properties) as received, before the driver's Fuji fixup is applied, plus a
# GetDevicePropDesc dump per property with its GetSet flag.
log "  2a — raw PTP debug capture (the authoritative source)"
xt1-gphoto2 --debug --debug-logfile="$RUN/02a-debug.log" --list-all-config \
    > "$RUN/02a-list-all-config.txt" 2>&1
echo "[exit $?]" >> "$RUN/02a-list-all-config.txt"

# Does the camera implement 0x902B? If so the driver discards its fabricated property
# list entirely and --list-config below can be trusted. This single line decides how
# much qualifying every row of the capability matrix needs.
log "  2a — checking for opcode 0x902B (FUJI_GetDeviceInfo)"
{
    echo "# Does this camera support PTP_OC_FUJI_GetDeviceInfo (0x902B)?"
    echo "#"
    echo "# If YES: libgphoto2 replaces its 60 fabricated property codes with the"
    echo "#         camera's real list, and --list-config is trustworthy."
    echo "# If NO:  --list-config includes properties only ever seen on an X-T3, and"
    echo "#         every capability-matrix row needs GetDevicePropDesc confirmation."
    echo
    if grep -qi "902b" "$RUN/02a-debug.log" 2>/dev/null; then
        echo "RESULT: 0x902b appears in the debug log. Context:"
        grep -i -n "902b" "$RUN/02a-debug.log" | head -20
    else
        echo "RESULT: no mention of 0x902b in the debug log."
        echo "        Treat --list-config as a candidate list only."
    fi
    echo
    echo "## Operations the camera reports supporting (raw, from the debug log)"
    grep -i -E "operation.*0x9[0-9a-f]{3}|OperationsSupported" "$RUN/02a-debug.log" \
        2>/dev/null | head -60 || echo "(none matched — inspect 02a-debug.log by hand)"
} > "$RUN/02a-fuji-getdeviceinfo-check.txt" 2>&1

# Per-property GetSet flags: the camera's own read-only / read-write statement.
log "  2a — extracting per-property GetSet flags"
grep -i -E "GetSet|get/set|propdesc|PropertyCode|ptp_getdevicepropdesc" \
    "$RUN/02a-debug.log" > "$RUN/02a-getset-flags.txt" 2>/dev/null \
    || echo "(no GetSet lines matched — grep 02a-debug.log manually)" \
       > "$RUN/02a-getset-flags.txt"

# --- 2b: the convenience view. Useful, but secondary, and not evidence on its own.
log "  2b — gphoto2 config view (candidates only, NOT evidence for this vendor)"
cap 02-list-config   xt1-gphoto2 --list-config

if [ -s "$RUN/02-list-config.txt" ]; then
    # Dump the full detail for every advertised property: label, type, current
    # value, and the complete set of accepted choices. This is the raw material
    # for the capability matrix.
    cap 02-list-all-config xt1-gphoto2 --list-all-config

    log "  properties advertised: $(grep -c '^/' "$RUN/02-list-config.txt")"

    # The three that decide the project.
    log "  checking the decisive properties"
    {
        echo "# Decisive property check  (order per DECISIONS D007)"
        echo "# iso          -> objective #1 (ISO control), the dial reports a fixed number"
        echo "# shutterspeed -> the stuck Av mode (F003 s4), not in the original directive"
        echo "# capturemode  -> objective #2 (DRIVE control), stuck at single frame = benign"
        echo "# prioritymode -> whether the host can take authority from the dials"
        echo "#"
        echo "# Watch for READONLY in each block. gphoto2 drives Fuji ISO through the"
        echo "# GENERIC _put_INT setter on a plain integer field, so the CLI will happily"
        echo "# accept a value the camera then rejects. READONLY here is a real verdict."
        echo
        for key in iso shutterspeed capturemode prioritymode aperture \
                   exposurecompensation whitebalance filmsimulation; do
            path=$(grep -E "/${key}\$" "$RUN/02-list-config.txt" | head -1)
            if [ -n "$path" ]; then
                echo "## $key  ->  $path  [ADVERTISED]"
                "$XT1_GPHOTO2" --get-config "$path" 2>&1
            else
                echo "## $key  ->  NOT ADVERTISED by this camera"
            fi
            echo
        done
    } > "$RUN/02-decisive-properties.txt" 2>&1
fi

# ------------------------------------------------------------------------ verdict
log "done"
{
    echo "# Experiment 1+2 result — $(date -Is)"
    echo
    echo "## Detected"
    grep -A2 "^Model" "$RUN/01-auto-detect.txt" 2>/dev/null || echo "see 01-auto-detect.txt"
    echo
    echo "## Is --list-config trustworthy on this body? (opcode 0x902B)"
    grep -E "^RESULT:" "$RUN/02a-fuji-getdeviceinfo-check.txt" 2>/dev/null \
        || echo "not reached"
    echo
    echo "## Decisive properties"
    grep -E "^## " "$RUN/02-decisive-properties.txt" 2>/dev/null || echo "not reached"
    echo
    echo "## Reminder"
    echo "A property listed above is a CANDIDATE. Nothing enters the capability matrix"
    echo "as advertised without a successful GetDevicePropDesc in 02a-debug.log, and"
    echo "nothing enters as writable without a verified write (Experiment 3)."
} | tee "$RUN/VERDICT.md"

echo
echo "Full logs: $RUN"
echo "Next: Experiment 3 (attempt an ISO write) — tools/exp-03-iso-write.sh"
echo "      Do NOT run Experiment 3 unattended; it needs someone watching the camera."
