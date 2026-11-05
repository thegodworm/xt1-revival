#!/usr/bin/env bash
#
# Experiment 14 — take the calibration backup, the moment access appears.
#
# Approved by the board 2026-11-05 20:07 (D030 step 2, "all read-only"), scoped here to
# the three commands that are genuinely read-only:
#
#   info          — vendor/model/firmware/serial strings
#   ping          — transport liveness
#   cfgdata dump  — the whole config/adjustment data area to a file
#
# DELIBERATELY NOT RUN HERE: `bootrom` and `syslog`. Both write one byte to the config
# RAM copy (tag 0xf7, USB debug enable) before reading, restoring it afterwards. That
# makes them not read-only, the board's approval was given on my description that every
# approved command only reads, and that description was wrong. They need their own yes.
# tools/ff80-guard.sh refuses them until XT1_ALLOW_CFG_RAM_BYTE=1 is set.
#
# Why this is armed rather than run once: the camera has to be power-cycled into jig
# mode AFTER the udev rule is installed, and the operator cannot be expected to signal
# the moment that happens (the lesson from Experiment 7, D020/D021). So this polls, and
# fires by itself.

set -uo pipefail

VID=04cb
PID=ff80

DURATION="${1:-1500}"
INTERVAL=10

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GUARD="$REPO/tools/ff80-guard.sh"
OUT_DIR="$REPO/protocol/jig/cfgdata"
LOG_DIR="$REPO/protocol/jig/logs"
STAMP="$(date +%Y%m%d-%H%M%S)"
LOG="$LOG_DIR/exp-14-$STAMP.log"

mkdir -p "$OUT_DIR" "$LOG_DIR"

ts() { date +%H:%M:%S; }
say() { echo "[$(ts)] $*" | tee -a "$LOG"; }

say "Experiment 14 — armed. Watching ${DURATION}s for jig mode + USB access."
say "Will run, in order: info, ping, cfgdata dump. Nothing else."
# The udev rule is installed and verified (D032 step 2, confirmed 2026-11-05 20:18).
# All that remains is an enumeration that happens AFTER it — the rule binds at plug/
# power-on time, so a session already on the bus cannot inherit it.
say "Udev rule: installed. Operator needs only to power-cycle into jig mode"
say "  (power off, USB connected, power on holding Shutter + Up)."

start=$(date +%s)
state=""

while :; do
    now=$(date +%s)
    [ $(( now - start )) -ge "$DURATION" ] && { say "window closed without access"; exit 1; }

    if ! lsusb | grep -qi "$VID:$PID"; then
        [ "$state" = "absent" ] || { say "jig mode not on the bus — waiting"; state=absent; }
        sleep "$INTERVAL"; continue
    fi

    # Probe access with the cheapest read there is. `info` issues no write of any kind.
    probe="$("$GUARD" info 2>&1)"
    if printf '%s' "$probe" | grep -q "LIBUSB_ERROR_ACCESS\|Insufficient user access"; then
        [ "$state" = "noaccess" ] || {
            say "jig mode present, but no USB access yet — udev rule not applied to THIS"
            say "  enumeration. Install the rule, then power-cycle into jig mode again."
            state=noaccess
        }
        sleep "$INTERVAL"; continue
    fi

    if printf '%s' "$probe" | grep -q "not found"; then
        [ "$state" = "gone" ] || { say "device vanished between lsusb and open — retrying"; state=gone; }
        sleep "$INTERVAL"; continue
    fi

    say ">>> ACCESS CONFIRMED. Camera info:"
    printf '%s\n' "$probe" | tee -a "$LOG"
    break
done

say ""
say "--- ping ---"
"$GUARD" ping 2>&1 | tee -a "$LOG"

say ""
say "--- cfgdata dump (the calibration backup) ---"
DUMP="$OUT_DIR/cfgdata-$STAMP.bin"
"$GUARD" cfgdata dump -o "$DUMP" 2>&1 | tee -a "$LOG"

say ""
say "================ VERDICT ================"
VERDICT="$LOG_DIR/exp-14-$STAMP-VERDICT.txt"
{
    echo "EXPERIMENT 14 — calibration backup over the jig interface"
    echo "Ran: $(date -Iseconds)"
    echo ""
    if [ -s "$DUMP" ]; then
        sz=$(stat -c %s "$DUMP")
        sha=$(sha256sum "$DUMP" | cut -d' ' -f1)
        echo "RESULT: a dump file exists."
        echo "  file   : $DUMP"
        echo "  size   : $sz bytes"
        echo "  sha256 : $sha"
        echo ""
        # Size alone is not success: a file of constant bytes is a failed read that
        # produced a file anyway. Check the content carries actual variation. Sampled
        # over the first 64 KiB so this stays instant on a multi-megabyte dump.
        uniq=$(head -c 65536 "$DUMP" | od -An -v -tu1 | tr -s ' ' '\n' | grep . | sort -u | wc -l)
        echo "  distinct byte values in the first 64 KiB: $uniq of 256"
        if [ "$uniq" -lt 8 ]; then
            echo ""
            echo "  ⚠ WARNING: almost no variation in the content. This is what a failed"
            echo "    or refused read looks like when it still writes a file. Treat as"
            echo "    SUSPECT, not as a backup, until the content is inspected."
        fi
        echo ""
        echo "  HONESTY CONSTRAINT (D031): this is an UNVERIFIED COPY of the calibration"
        echo "  data, not a restore point. Verifying a restore would need 'cfgdata write',"
        echo "  which is barred by D029. Never describe it as a restore point."
        # The blob is gitignored (per-body, serial-linked, size unknown in advance),
        # so the hash is the committed record that it existed and what it was.
        printf '%s  %s\n' "$sha" "protocol/jig/cfgdata/$(basename "$DUMP")" \
            >> "$REPO/protocol/jig/MANIFEST.sha256"
        echo ""
        echo "  hash appended to protocol/jig/MANIFEST.sha256 (the blob is gitignored)"
        echo "  THE FILE ITSELF IS NOT BACKED UP ANYWHERE ELSE. Copy it off this machine."
    else
        echo "RESULT: NO DUMP FILE, or an empty one."
        echo "  Read the log above for which step failed. Do not record this as"
        echo "  'cfgdata dump is unsupported on the X-T1' unless the tool said so —"
        echo "  the X-T1 is absent from this command's tested-model list, so an"
        echo "  outright refusal is a plausible and INFORMATIVE outcome, but so is"
        echo "  a dropped USB link."
    fi
} | tee "$VERDICT" | tee -a "$LOG"

say ""
say "log: $LOG"
