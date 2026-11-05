#!/usr/bin/env bash
#
# Experiment 13 — does the X-T1 enter Fujifilm's service ("jig") mode?
#
# WHAT THIS DOES TO THE CAMERA: nothing. It runs `lsusb` in a loop. No PTP session
# is opened, no tool is run, no protocol is spoken, nothing is written. The only
# physical action is the operator holding two buttons while powering on, which is
# a documented vendor sequence.
#
# This is step 1 of the staged gate in DECISIONS.md D030. Approval to probe is NOT
# approval to run `ff80` commands against the camera — that is a separate decision,
# and the write-side commands are barred outright by D029.
#
# Background: F008 §7. Entry sequence from https://github.com/tiredboffin/fffw —
#   power OFF -> connect USB -> power ON holding Shutter + Up
# The camera should then enumerate as 04cb:ff80 instead of its usual 04cb:02bf.
#
# Why this is worth doing on a WORKING camera: the only public attempt
# (https://github.com/justjake/fujimod/issues/12) tried this exact combination on an
# already-bricked X-T1 and saw nothing. A null there cannot distinguish "wrong
# combination" from "camera too dead to answer". On a working body it can.
#
# Per D027, a null here is INCONCLUSIVE, never "the X-T1 has no service mode".

set -uo pipefail

VID=04cb
PID_PTP=02bf      # normal PTP/MTP personality
PID_JIG=ff80      # service / "jig" personality

DURATION="${1:-600}"   # seconds to watch; default 10 minutes
INTERVAL=2

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$REPO/protocol/usb-ptp/logs/exp-13-jigmode-$(date +%Y%m%d-%H%M%S)"

ts() { date +%H:%M:%S; }

# Refuse to run unattended: this experiment is entirely dependent on an operator
# performing a physical sequence, and a run with nobody present can only ever
# produce a null that looks like a result. Same guard as exp-03 and exp-07.
if [ ! -t 1 ] && [ "${XT1_ALLOW_UNATTENDED:-0}" != "1" ]; then
    echo "exp-13: refusing to run without a terminal." >&2
    echo "  This experiment needs an operator to hold Shutter+Up at power-on." >&2
    echo "  A run with nobody present yields a null that is not a result (D027)." >&2
    echo "  Override only if a human is definitely driving: XT1_ALLOW_UNATTENDED=1" >&2
    exit 2
fi

mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/run.log"
SERIES="$LOG_DIR/series.csv"
echo "time,elapsed,ptp_present,jig_present,other_fuji" > "$SERIES"

say() { echo "[$(ts)] $*" | tee -a "$LOG"; }

say "Experiment 13 — jig-mode probe. Watching for ${DURATION}s."
say "Read-only: this script runs lsusb and nothing else."
say ""
say "OPERATOR — do this, and take your time:"
say "  1. Power the camera OFF."
say "  2. Leave the USB cable connected to the PC."
say "  3. Power ON while holding the SHUTTER button and the UP button together."
say "     (Up = the up arrow on the rear four-way pad.)"
say "  4. Hold them for a couple of seconds after the camera powers on."
say ""
say "  The screen may stay blank — that is expected in service mode, not a fault."
say "  Nothing is being written to the camera. Repeat as often as you like;"
say "  a power cycle holding buttons cannot damage it."
say ""
say "  If nothing is detected, try again with a FRESH BATTERY. This body has been"
say "  dropping off the USB bus all day (F006/F007), so one null proves little."
say ""

start=$(date +%s)
seen_jig=0
seen_ptp=0
seen_other=""
last_state=""

while :; do
    now=$(date +%s)
    elapsed=$(( now - start ))
    [ "$elapsed" -ge "$DURATION" ] && break

    # One lsusb call, parsed three ways. Avoids racing three separate invocations
    # against a camera that re-enumerates every couple of minutes.
    bus="$(lsusb 2>/dev/null)"
    fuji="$(printf '%s\n' "$bus" | grep -i "$VID:" || true)"

    ptp=0; jig=0; other=""
    if printf '%s\n' "$fuji" | grep -qi "$VID:$PID_PTP"; then ptp=1; seen_ptp=1; fi
    if printf '%s\n' "$fuji" | grep -qi "$VID:$PID_JIG"; then jig=1; seen_jig=1; fi

    # Any OTHER Fujifilm product id is itself a finding — the service personality
    # might not be ff80 on this body, and we must not miss it by only looking for ff80.
    other="$(printf '%s\n' "$fuji" \
        | grep -oiE "$VID:[0-9a-f]{4}" \
        | grep -viE "$VID:($PID_PTP|$PID_JIG)" \
        | sort -u | tr '\n' ' ')"
    if [ -n "${other// /}" ]; then seen_other="$seen_other $other"; fi

    echo "$(ts),$elapsed,$ptp,$jig,${other// /|}" >> "$SERIES"

    state="$ptp/$jig/${other// /|}"
    if [ "$state" != "$last_state" ]; then
        if [ "$jig" = "1" ]; then
            say ">>> JIG MODE DETECTED — $VID:$PID_JIG is on the bus."
            printf '%s\n' "$fuji" | tee -a "$LOG"
            say ">>> Stopping here. Running ff80 commands is a SEPARATE approval (D030)."
            break
        elif [ -n "${other// /}" ]; then
            say ">>> Unexpected Fujifilm product id(s): $other  <- record this, it may"
            say "    be the service personality under a different PID."
            printf '%s\n' "$fuji" | tee -a "$LOG"
        elif [ "$ptp" = "1" ]; then
            say "camera on the bus in NORMAL ptp mode ($VID:$PID_PTP) — not jig mode"
        else
            say "no Fujifilm device on the bus (camera off, or in a non-enumerating state)"
        fi
        last_state="$state"
    fi

    sleep "$INTERVAL"
done

say ""
say "================ VERDICT ================"
VERDICT_FILE="$LOG_DIR/VERDICT.txt"
{
    echo "EXPERIMENT 13 — jig-mode probe"
    echo "Ran: $(date -Iseconds), watched ${DURATION}s, sampled every ${INTERVAL}s"
    echo "Entry sequence under test: power on holding Shutter + Up (F008 §7)"
    echo "Looking for: $VID:$PID_JIG"
    echo ""
    if [ "$seen_jig" = "1" ]; then
        echo "VERDICT: CONFIRMED — the X-T1 enters jig mode."
        echo ""
        echo "  The camera enumerated as $VID:$PID_JIG."
        echo "  This means a vendor service interface is reachable on STOCK firmware,"
        echo "  and per F008 §7 fffw's cmd_bootrom() names X-T1 as supported."
        echo ""
        echo "  NEXT (needs separate board approval, D030 step 2):"
        echo "    - udev rule: ff80/60-fujig.rules -> /etc/udev/rules.d (one sudo)"
        echo "    - READ-ONLY commands only: info, ping, cfgdata dump, bootrom -o, syslog -o"
        echo "    - Take the calibration backup FIRST (D031)."
        echo "    - BARRED (D029): cfgdata write/save, ram write, rtc write, xe2 firmware"
    elif [ -n "${seen_other// /}" ]; then
        echo "VERDICT: PARTIAL — a non-PTP Fujifilm personality appeared."
        echo ""
        echo "  Product id(s) seen:$seen_other"
        echo "  Not $PID_JIG, so the tool will not match it as-is, but the camera DID"
        echo "  present a different USB personality. Worth identifying before concluding"
        echo "  anything. Record the descriptor with: lsusb -v -d $VID:<pid>"
    else
        echo "VERDICT: INCONCLUSIVE — jig mode not observed on the attempts made."
        echo ""
        echo "  This is NOT 'the X-T1 has no service mode' (D027). The run cannot"
        echo "  distinguish between:"
        echo "    (a) the X-T1 does not implement the Shutter+Up jig entry;"
        echo "    (b) the sequence was not performed, or not held long enough;"
        echo "    (c) the body failed to enumerate at all — it has been dropping off"
        echo "        the bus all day (F006/F007), on a battery of unknown charge."
        echo ""
        if [ "$seen_ptp" = "1" ]; then
            echo "  Normal PTP mode WAS seen during the run, so the cable and port are good"
            echo "  and (c) is weakened for at least part of the window."
        else
            echo "  Normal PTP mode was never seen either, so the cable/battery/port are"
            echo "  NOT established as working. Re-run with a fresh battery before"
            echo "  drawing any conclusion at all."
        fi
        echo ""
        echo "  NEXT: fresh battery, confirm the camera appears in normal mode first,"
        echo "  then retry the sequence 3-4 times holding the buttons for ~5 seconds."
    fi
} | tee "$VERDICT_FILE" | tee -a "$LOG"

say ""
say "logs: $LOG_DIR"
