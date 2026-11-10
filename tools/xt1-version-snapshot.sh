#!/usr/bin/env bash
#
# xt1-version-snapshot.sh — record the firmware version the body reports, from two
# independent stacks, before and after a flash.
#
# Why this is a script and not a line in the procedure: the flash procedure needs the
# version *recorded*, not read off the LCD and typed from memory. Before the update it is
# the only baseline; after it, it is the only evidence that the version field we set in
# the container is the version the body actually reports. Those are not the same claim,
# and on this model nobody has measured the second one.
#
# Two sources, because either alone can lie:
#
#   1. bcdDevice from the USB descriptor, read through sysfs. This is the kernel's read of
#      what the camera announced, with no PTP session and no libgphoto2 in the path. F035
#      used exactly this: 53 enumerations, every one bcdDevice=5.52. That figure is the
#      kernel's LOG line, which formats the BCD word as %x.%02x; the sysfs file itself
#      holds the raw digits, "0552", so it is decoded below before anything is compared.
#   2. "device version:" from the PTP DeviceInfo, through libgphoto2's debug summary.
#      Independent code path, same claim, so agreement between them is worth something.
#
# Preconditions are the project's, not this script's invention: it runs the D073 holder
# check and refuses to talk to a camera somebody else is holding; it releases gvfs through
# xt1-release-camera (pkill -x, never -f); every call goes through tools/bin/xt1-gphoto2,
# which pins the 04cb port and refuses when there is no Fujifilm device.
#
# The serial is redacted from everything it saves. These logs are committed and the serial
# is not ours to publish.
#
# Usage:   tools/xt1-version-snapshot.sh LABEL        (before | after | rollback | ...)
# Env:     XT1_VERSION_LOG_ROOT   where to write (default: protocol/usb-ptp/logs)
#
# Exit:    0 both sources answered, both look like a version, and they agree
#          1 only one source answered, they disagree, or a source answered with something
#            that is not a version at all
#          3 another process holds the camera (D024/D073)      76 no Fujifilm device on the bus
#
# A non-zero exit is a recorded outcome, not a crash: the log is written either way.
#
# Every run also appends one tab-separated line to $LOG_ROOT/versions.tsv, so the
# before/after pair can be compared without opening two log directories: the whole point
# is that the outcome is recorded, and a ledger is what a later reader can diff.

set -uo pipefail

LABEL="${1:-}"
if [ -z "$LABEL" ] || [ "$LABEL" = "-h" ] || [ "$LABEL" = "--help" ]; then
    # The whole header block, however long it grows: comment lines up to the first
    # non-comment. A fixed line range went stale the first time the header was edited.
    awk 'NR > 1 { if (/^#/) { sub(/^# ?/, ""); print } else exit }' "$0"
    exit 2
fi
case "$LABEL" in
    *[!A-Za-z0-9._-]*) echo "xt1-version-snapshot: LABEL must be filename-safe" >&2; exit 2 ;;
esac

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
LOG_ROOT="${XT1_VERSION_LOG_ROOT:-$ROOT/protocol/usb-ptp/logs}"
OUT="$LOG_ROOT/version-${LABEL}-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT" || { echo "xt1-version-snapshot: cannot create $OUT" >&2; exit 2; }

# The banner goes to stderr so nothing here corrupts a parsed line on stdout.
# shellcheck source=/dev/null
source "$HERE/xt1-env.sh" >&2 || { echo "xt1-version-snapshot: xt1-env.sh failed" >&2; exit 2; }
WRAPPER="$XT1_BIN_DIR/xt1-gphoto2"
[ -x "$WRAPPER" ] || WRAPPER="$(command -v xt1-gphoto2)"

{
    echo "### snapshot"
    echo "label       : $LABEL"
    echo "when        : $(date -Is)"
    echo "git         : $(git -C "$ROOT" log --oneline -1 2>/dev/null)"
    echo "wrapper     : $WRAPPER"
    echo "output      : $OUT"
} > "$OUT/00-env.txt"

# ---- D073: who else holds the camera --------------------------------------------
{
    echo "### who else holds it (D073)"
    pgrep -a -x gphoto2 2>/dev/null || echo "gphoto2      : not running"
    pgrep -a -x gvfsd-gphoto2 2>/dev/null || echo "gvfsd        : not running"
    for pid in $(pgrep -x gvfsd-gphoto2 2>/dev/null); do
        echo "--- /proc/$pid/fd ---"
        ls -l "/proc/$pid/fd" 2>/dev/null | grep -i usb || echo "  (no usb fd)"
    done
    ls -1d "/run/user/$(id -u)/gvfs/gphot"* 2>/dev/null || echo "gvfs mounts  : none"
} > "$OUT/01-holders.txt" 2>&1

if pgrep -x gphoto2 >/dev/null 2>&1; then
    echo "xt1-version-snapshot: another gphoto2 is running. Refusing (D024)." >&2
    echo "verdict     : refused, another talker holds the camera" >> "$OUT/00-env.txt"
    exit 3
fi

xt1-release-camera 2>/dev/null || pkill -x gvfsd-gphoto2 2>/dev/null || true
sleep 1

# ---- source 1: the USB descriptor ------------------------------------------------
# /sys/.../bcdDevice is the descriptor's BCD word as bare hex digits, no dot: 0x0552 reads
# as "0552". libgphoto2 says "5.52" and the kernel's journal line says "5.52" for the same
# device. Comparing "0552" with "5.52" as strings scores two sources that AGREE as a
# disagreement -- which is what the first real run of this script did on 2026-11-10.
# Decode the way the kernel does, and keep the raw form in the log so the decoding is
# auditable rather than a silent fudge.
bcd_to_version() {
    local raw="${1:-}"
    if printf '%s' "$raw" | grep -qiE '^[0-9a-f]{4}$'; then
        printf '%d.%s' "$((16#${raw:0:2}))" "${raw:2:2}"
    else
        printf '%s' "$raw"
    fi
}

BCD=""
BCD_RAW=""
{
    echo "### lsusb"
    lsusb 2>/dev/null | grep -i "04cb" || echo "(no 04cb device on the bus)"
    echo
    echo "### sysfs descriptor"
    for dev in /sys/bus/usb/devices/*/idVendor; do
        [ -r "$dev" ] || continue
        [ "$(cat "$dev" 2>/dev/null)" = "04cb" ] || continue
        d="$(dirname "$dev")"
        echo "device      : $d"
        echo "idProduct   : $(cat "$d/idProduct" 2>/dev/null)"
        raw="$(tr -d '[:space:]' < "$d/bcdDevice" 2>/dev/null || true)"
        echo "bcdDevice   : $raw -> $(bcd_to_version "$raw")"
        echo "manufacturer: $(cat "$d/manufacturer" 2>/dev/null)"
        echo "product     : $(cat "$d/product" 2>/dev/null)"
        BCD_RAW="$raw"
        BCD="$(bcd_to_version "$raw")"
    done
} > "$OUT/02-bus.txt" 2>&1

if [ -z "$BCD" ]; then
    echo "verdict     : no Fujifilm device (04cb) on the bus; nothing to ask" >> "$OUT/00-env.txt"
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -Is)" "$LABEL" "<no 04cb device>" "<none>" \
        "no device" "76" >> "$LOG_ROOT/versions.tsv"
    echo "version     : unrecorded — no 04cb device on the USB bus"
    echo "log         : $OUT"
    exit 76
fi

# ---- source 2: PTP DeviceInfo ----------------------------------------------------
# LC_ALL, not just LANG: the staged gphoto2 is a TRANSLATED build (its own --help says
# "Utilisation : gphoto2"). When LC_ALL is set in the caller's environment it overrides
# LANG and libgphoto2's strings can come back translated, so a grep for
# "device version:" would find nothing on a run that worked perfectly. Set both, and
# treat an unparseable answer below as "not recorded" rather than as a disagreement.
env LC_ALL=C LANG=C timeout 120 "$WRAPPER" --auto-detect > "$OUT/03-autodetect.txt" 2>&1
AUTO_RC=$?
env LC_ALL=C LANG=C timeout 180 "$WRAPPER" --debug --debug-logfile="$OUT/04-debug-raw.txt" \
    --summary > "$OUT/04-summary-raw.txt" 2>&1
SUM_RC=$?

# Serial is redacted before anything is kept: the raw files are transient.
for f in "$OUT/03-autodetect.txt" "$OUT/04-summary-raw.txt" "$OUT/04-debug-raw.txt"; do
    [ -f "$f" ] || continue
    sed -E 's/(Serial Number[^:]*:).*/\1 [redacted]/I' "$f" > "${f%.txt}.txt.tmp" \
        && mv "${f%.txt}.txt.tmp" "$f"
done

DEVINFO="$(grep -m1 -o 'device version: .*' "$OUT/04-debug-raw.txt" 2>/dev/null \
           | sed 's/^device version: *//' | tr -d '\r' | cut -c1-40)"
# Did the session print device info at all? libgphoto2 logs every DeviceInfo field from
# print_debug_deviceinfo as the session opens, so the presence of those lines means the
# camera answered. It separates "the camera was silent" from "the camera answered and our
# English pattern did not match" -- a translated build, or a firmware that prints an
# unexpected field name. Conflating those would make a working contact look like a dead one.
DEVINFO_SEEN="$(grep -c 'print_debug_deviceinfo' "$OUT/04-debug-raw.txt" 2>/dev/null)"
case "$DEVINFO_SEEN" in ''|*[!0-9]*) DEVINFO_SEEN=0 ;; esac

# A version, or nothing. "5.52" passes; "5.52.0" passes; "" , "5", "unknown" and a
# sentence from a translated build do not. This is what keeps a parse failure from being
# reported as two sources disagreeing about the firmware.
versionish() {
    printf '%s' "${1:-}" | grep -qE '^[0-9]+(\.[0-9]+){1,2}$'
}
# 5.52 vs 05.52 is the same version written differently; compare numbers, keep strings.
normalise() {
    printf '%s' "$1" | awk -F. '{ for (i = 1; i <= NF; i++) printf "%s%d", (i > 1 ? "." : ""), $i }'
}

BCD_OK=0; DEV_OK=0
versionish "$BCD" && BCD_OK=1
versionish "$DEVINFO" && DEV_OK=1

{
    echo "### sources"
    echo "bcdDevice (kernel, USB descriptor) : ${BCD:-<none>}"
    echo "bcdDevice raw (sysfs, undecoded)    : ${BCD_RAW:-<none>}"
    echo "device version (PTP DeviceInfo)    : ${DEVINFO:-<none>}"
    echo "bcdDevice parseable               : $([ "$BCD_OK" = 1 ] && echo yes || echo NO)"
    echo "device    parseable               : $([ "$DEV_OK" = 1 ] && echo yes || echo NO)"
    echo "deviceinfo lines in debug log     : $DEVINFO_SEEN"
    echo
    echo "### invocations"
    echo "auto-detect exit : $AUTO_RC"
    echo "summary exit     : $SUM_RC"
} > "$OUT/05-version.txt"

AGREE=""
if [ "$BCD_OK" = 1 ] && [ "$DEV_OK" = 1 ]; then
    echo "version     : bcdDevice=$BCD  deviceinfo=$DEVINFO"
    if [ "$(normalise "$BCD")" = "$(normalise "$DEVINFO")" ]; then
        echo "             the two sources agree"
        AGREE="yes"
        RC=0
    else
        echo "             the two sources DISAGREE — record both, trust neither alone"
        AGREE="no ($BCD vs $DEVINFO)"
        RC=1
    fi
elif [ "$BCD_OK" = 1 ]; then
    if [ -n "$DEVINFO" ]; then
        # The session opened and said something; it just was not a version.
        echo "version     : bcdDevice=$BCD  deviceinfo='$DEVINFO' (answered, not a version)"
    elif [ "$DEVINFO_SEEN" -gt 0 ]; then
        # Answered, but no line matched: most likely a translated build. Recorded as an
        # unparsed answer, never as agreement and never as silence.
        echo "version     : bcdDevice=$BCD  deviceinfo=<answered, no parseable 'device version:' line>"
        AGREE="one source only (PTP answered, unparsed)"
    else
        echo "version     : bcdDevice=$BCD  deviceinfo=<none — PTP did not answer>"
        AGREE="one source only (PTP silent)"
    fi
    RC=1
elif [ "$DEV_OK" = 1 ]; then
    echo "version     : deviceinfo=$DEVINFO  bcdDevice=<not a version>"
    AGREE="one source only"
    RC=1
else
    echo "version     : unrecorded — neither source returned a version"
    echo "             bcdDevice='${BCD:-}'  deviceinfo='${DEVINFO:-}'"
    AGREE="neither"
    RC=1
fi

{
    echo "agreement   : $AGREE"
    echo "exit        : $RC"
} >> "$OUT/05-version.txt"

LEDGER="$LOG_ROOT/versions.tsv"
[ -f "$LEDGER" ] || printf 'when\tlabel\tbcdDevice\tdevice version\tagreement\texit\n' > "$LEDGER"
printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date -Is)" "$LABEL" "${BCD:-<none>}" \
    "${DEVINFO:-<none>}" "$AGREE" "$RC" >> "$LEDGER"

echo "ledger      : $LEDGER"
echo "log         : $OUT"
exit "$RC"
