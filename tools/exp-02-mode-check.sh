#!/usr/bin/env bash
# XT1 Revival — Experiment 2, re-runnable per USB connection mode.
#
# Enumerates what the camera ITSELF advertises and reports whether the properties
# objective #1 depends on are present. Read-only: issues no SetDevicePropValue and
# no vendor opcodes.
#
# Usage:  tools/exp-02-mode-check.sh "PC SHOOT FIXED"
#         tools/exp-02-mode-check.sh "MTP(PTP)"
#
# The mode label is REQUIRED and is recorded in the log. Per DECISIONS.md D009,
# enumeration output is inadmissible to the capability matrix unless the camera-side
# USB mode is recorded for that session — a storage-mode profile read as a verdict
# looks exactly like "remote control is impossible" when it is nothing of the kind.

set -uo pipefail

MODE="${1:-}"
if [ -z "$MODE" ]; then
    cat >&2 <<'EOF'
error: the camera's USB connection mode must be given explicitly.

  tools/exp-02-mode-check.sh "PC SHOOT FIXED"

Find it on the camera at:
  MENU -> SET UP -> CONNECTION SETTING -> PC CONNECTION MODE

This is not bureaucracy. See DECISIONS.md D009 and F004: the X-T1's default
MTP(PTP) mode advertises 4 properties and no capture operation, which reads as a
dead end and is not one.
EOF
    exit 2
fi

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$REPO/tools/xt1-env.sh" || exit 1

# Filename-safe slug: lowercase, keep only [a-z0-9], collapse everything else to '-'.
# The mode label is free text from a human, so it can contain anything.
SLUG="$(printf '%s' "$MODE" | tr '[:upper:]' '[:lower:]' \
        | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-//' -e 's/-$//')"
SLUG="${SLUG:-unlabelled}"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$XT1_LOG_DIR/exp02-$SLUG-$STAMP"

echo
echo "=============================================================="
echo " Experiment 2 — what does the camera advertise?"
echo " USB mode as reported by operator : $MODE"
echo " Timestamp                        : $STAMP"
echo " Logs                             : $LOG.*"
echo "=============================================================="
echo

# ---------------------------------------------------------------- detection
echo "--- lsusb ---"
if ! lsusb -d "$XT1_USB_VID:" 2>&1 | tee "$LOG.lsusb.txt"; then :; fi
if ! lsusb -d "$XT1_USB_VID:" >/dev/null 2>&1; then
    echo
    echo "RESULT: no Fujifilm device (VID $XT1_USB_VID) on the USB bus."
    echo "  The camera is off, asleep, unplugged, or on a charge-only cable."
    echo "  Note: the PID may differ between USB modes; this check is by vendor only,"
    echo "  so a miss here means nothing Fuji is enumerated at all."
    exit 1
fi
echo

echo "--- gphoto2 --auto-detect ---"
xt1-gphoto2 --auto-detect 2>&1 | tee "$LOG.autodetect.txt"
echo

# ------------------------------------------------------- camera's own DeviceInfo
# --summary is NOT the authority here: libgphoto2 appends ~60 fabricated Fuji
# property codes to every Fuji body's DeviceInfo (library.c:399-461), 44 of them
# commented /* seen on xt3 */. The debug log prints DeviceInfo twice, before and
# after that fixup. The FIRST dump is the camera's own answer. See D006/F004.
echo "--- capturing DeviceInfo (debug) ---"
xt1-release-camera
env LANG=C "$XT1_GPHOTO2" --debug --debug-logfile="$LOG.debug.txt" --summary \
    >"$LOG.summary.txt" 2>&1
echo "summary  : $(wc -l <"$LOG.summary.txt") lines"
echo "debug    : $(wc -l <"$LOG.debug.txt") lines"
echo

# Isolate the pre-fixup dump: from the first "Supported operations:" up to the
# first "Device info:" that follows it. awk over the whole file, first block only.
awk '
    /print_debug_deviceinfo.*Supported operations:/ { if (!seen) { inblk=1; seen=1 } }
    inblk { print }
    inblk && /print_debug_deviceinfo.*Device info:/ { inblk=0 }
' "$LOG.debug.txt" >"$LOG.deviceinfo-raw.txt"

if [ ! -s "$LOG.deviceinfo-raw.txt" ]; then
    echo "RESULT: could not isolate the camera's pre-fixup DeviceInfo."
    echo "  Inspect $LOG.debug.txt by hand before trusting anything below."
    exit 1
fi

CAM_OPS="$(grep -oE '0x[0-9a-f]{4}' "$LOG.deviceinfo-raw.txt" | sort -u)"
# Properties are the codes listed after "Device Properties Supported:" in the block.
CAM_PROPS="$(awk '
    /Device Properties Supported:/ { inp=1; next }
    inp && /print_debug_deviceinfo/ && /0x[0-9a-f]{4}/ { print; next }
    inp { inp=0 }
' "$LOG.deviceinfo-raw.txt" | grep -oE '0x[0-9a-f]{4}' | sort -u)"

echo "--- the camera's OWN advertised properties (pre-fixup) ---"
if [ -n "$CAM_PROPS" ]; then printf '  %s\n' $CAM_PROPS; else echo "  (none parsed)"; fi
echo "  count: $(printf '%s\n' $CAM_PROPS | grep -c . || true)"
echo

echo "--- for contrast, what libgphoto2 claims after its Fuji fixup ---"
echo "  count: $(grep -c 'error 200a on query' "$LOG.summary.txt" || true) of them are"
echo "         rejected by the camera with 0x200A DeviceProp_NotSupported."
echo "         Those are fabricated codes, not camera capabilities (D006)."
echo

# ------------------------------------------------------------------ the verdict
has() { printf '%s\n' "$CAM_OPS" | grep -qix "$1"; }

echo "=============================================================="
echo " Does this mode expose what objective #1 needs?"
echo "=============================================================="
printf '%-34s %s\n' "0x500F ExposureIndex (iso)"      "$(has 0x500f && echo YES || echo no)"
printf '%-34s %s\n' "0xD207 PriorityMode (handover)"  "$(has 0xd207 && echo YES || echo no)"
printf '%-34s %s\n' "0xD201 ReleaseMode (DRIVE)"      "$(has 0xd201 && echo YES || echo no)"
printf '%-34s %s\n' "0xD219 ShutterSpeed"             "$(has 0xd219 && echo YES || echo no)"
printf '%-34s %s\n' "0x100E InitiateCapture"          "$(has 0x100e && echo YES || echo no)"
printf '%-34s %s\n' "0x902B FUJI_GetDeviceInfo"       "$(has 0x902b && echo YES || echo no)"
printf '%-34s %s\n' "0x1016 SetDevicePropValue"       "$(has 0x1016 && echo YES || echo no)"
echo

if has 0x500f && has 0xd207; then
    cat <<EOF
VERDICT: both decisive properties are advertised in "$MODE".

  Experiment 3 is now meaningful and may proceed. It needs the camera owner
  watching the display, per safety rule 10 — the write must be confirmed on the
  camera itself and in the EXIF of a frame taken afterwards before any row of the
  capability matrix claims writability.

  Next:  tools/exp-03-iso-write.sh
EOF
elif has 0x500f; then
    cat <<EOF
VERDICT: 0x500F is advertised but 0xD207 PriorityMode is NOT.

  ISO is addressable, but Fujifilm's documented host-handover switch is missing, so
  there is no sanctioned way to tell the body the host is in charge. Given that ISO
  on this camera behaves as a continuous read of the dial contacts (D010), a write
  without handover is the case most likely to be accepted and then reverted.

  Experiment 3 may still run, but a failure MUST be recorded as "invocation failed",
  never as Disproved — D008 rule 3.
EOF
else
    cat <<EOF
VERDICT: 0x500F ExposureIndex is NOT advertised in "$MODE".

  There is no ISO property to write to in this mode. Experiment 3 is NOT attempted:
  with nothing to write and no handover to set, the result carries no information
  while looking exactly like a verdict (D009 rule 2).

  If "$MODE" was a PC SHOOT / tether mode rather than MTP(PTP), then this is a real
  and decisive result: this body exposes no USB tethering interface at all, and the
  Wi-Fi channel becomes the primary route for objective #1 rather than the parallel
  one. Record it and move Agent 03's workstream to the front.
EOF
fi

echo
echo "Logs kept: $LOG.*"
