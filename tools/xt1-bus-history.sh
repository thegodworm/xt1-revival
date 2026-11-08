#!/usr/bin/env bash
# XT1 Revival — what the camera did on the USB bus, read after the fact.
#
# Usage:  tools/xt1-bus-history.sh              # whole kernel log
#         tools/xt1-bus-history.sh "today"      # since midnight
#         tools/xt1-bus-history.sh "2026-11-07 21:00"
#
# WHY THIS EXISTS (D058)
#
#   Until now, establishing whether the camera was present required a script to be running
#   while it happened. The owner had to coordinate with a live window, and windows missed
#   for unrelated reasons cost whole sessions (Experiment 7 runs 1-4).
#
#   The kernel log already records every USB enumeration with vendor id, product id and
#   bcdDevice, timestamped to the second, and it outlives the session. So presence is
#   readable afterwards. The owner plugs in whenever they like; this reconstructs what
#   happened. F024 recovered the body's entire 7 November history this way, hours later.
#
#   SCOPE LIMIT, and it is the whole honesty of this tool: this reports PRESENCE only.
#   It cannot tell you whether a property write landed, whether a tether held, or whether a
#   frame was delivered -- those need an open PTP session with a script running. What it
#   removes is the need to be present merely to find out whether the body came up.
#
# CALIBRATION (D038): a log's silence means nothing until the log is shown to record the
#   thing being looked for, and to be live at the time of reading. This script checks both
#   and refuses to report an absence if either check fails.
#
# COVERAGE (D061): `journalctl -k` reads the CURRENT BOOT ONLY. Until 8 November this tool
#   passed no boot selector and then printed "window examined: whole log". On 8 November
#   that label covered 16 hours of a journal retaining 17 days, and the calibration count
#   it reported was 4 when the true figure was 40. The conclusions it reached were right;
#   the stated coverage was ~100x smaller than what was available, which is the same class
#   of error as a verdict that claims more than its measurement saw. It now reads every
#   retained boot and says which boots it read.

set -uo pipefail

VID=04cb
PID_NORMAL=02bf   # imaging personality (F004)
PID_JIG=ff80      # service / jig personality (F009)

SINCE="${1:-}"

if ! command -v journalctl >/dev/null 2>&1; then
  echo "REFUSED — journalctl not available; cannot read the kernel log." >&2
  exit 3
fi

# --- boot span (D061) ----------------------------------------------------------------
# Probed rather than assumed: --boot=all is not present in every journalctl. If it is
# rejected we fall back to the current boot and SAY SO, rather than silently narrowing.
if journalctl -k --boot=all -n 1 --no-pager >/dev/null 2>&1; then
  BOOTSPAN="--boot=all"
  BOOT_NOTE="all retained boots"
else
  BOOTSPAN=""
  BOOT_NOTE="CURRENT BOOT ONLY — this journalctl rejected --boot=all, so earlier
                    sessions are invisible to this run"
fi

jk() {
  if [ -n "$SINCE" ]; then
    journalctl -k $BOOTSPAN --since "$SINCE" --no-pager 2>/dev/null
  else
    journalctl -k $BOOTSPAN --no-pager 2>/dev/null
  fi
}

# Whole retained log regardless of --since, for calibration questions.
jk_all() { journalctl -k $BOOTSPAN --no-pager 2>/dev/null; }

# --- calibration 1: is the kernel log readable and live right now? -------------------
probe_lines=$(journalctl -k -n 50 --no-pager 2>/dev/null | wc -l)
if [ "$probe_lines" -lt 1 ]; then
  echo "REFUSED — the kernel log is unreadable, so its silence would mean nothing."
  echo "          (journalctl -k returned no lines at all. Not a statement about the camera.)"
  exit 3
fi
log_newest=$(jk_all | tail -1 | cut -c1-15)
log_oldest=$(jk_all | head -1 | cut -c1-15)

# --- calibration 2: does this log ever record THIS camera? ---------------------------
# Searched over the whole retained log regardless of --since, because the question is
# whether the instrument can see the device, not whether it was there in the window.
ever=$(jk_all | grep -c "idVendor=$VID")

echo "=============================================================================="
echo " XT1 bus history — presence only (D058). Not evidence about writes or frames."
echo "=============================================================================="
echo "kernel log covers : $log_oldest  ->  $log_newest"
echo "boots read        : $BOOT_NOTE"
echo "window examined   : ${SINCE:-whole retained log}"
echo "calibration       : $ever enumeration(s) of $VID anywhere in this log"
if [ "$ever" -eq 0 ]; then
  echo
  echo "CALIBRATION FAILED — this log has never recorded vendor $VID."
  echo "  So it has not been shown capable of seeing this camera, and an absence below"
  echo "  would be uninterpretable. Most likely the log was rotated since the body was"
  echo "  last connected. NOTHING IS CONCLUDED ABOUT THE CAMERA."
  exit 2
fi
echo "                    (instrument confirmed able to see this device)"
echo

# --- the events ----------------------------------------------------------------------
events=$(jk | grep -E "idVendor=$VID|USB disconnect" || true)

# Disconnect lines do not carry a vendor id, so they are correlated by the port the
# camera most recently appeared on. Reported as such rather than silently attributed.
port=$(jk | grep "idVendor=$VID" | tail -1 | grep -oE "usb [0-9]+-[0-9.]+" | head -1)

# The port the camera last used in the WHOLE retained log. Needed for the absent case,
# where the window itself contains no camera event to derive a port from.
port_ever=$(jk_all | grep "idVendor=$VID" | tail -1 | grep -oE "usb [0-9]+-[0-9.]+" | head -1)

echo "--- camera enumerations in window ---"
n_norm=0; n_jig=0
while IFS= read -r line; do
  [ -z "$line" ] && continue
  case "$line" in
    *"idProduct=$PID_NORMAL"*) n_norm=$((n_norm+1)); echo "  NORMAL  $line" ;;
    *"idProduct=$PID_JIG"*)    n_jig=$((n_jig+1));  echo "  SERVICE $line" ;;
    *"idVendor=$VID"*)                              echo "  OTHER   $line" ;;
  esac
done <<< "$(jk | grep "idVendor=$VID")"
[ $((n_norm + n_jig)) -eq 0 ] && echo "  (none)"

if [ -n "$port" ]; then
  echo
  echo "--- disconnects on ${port}, the port the camera last used ---"
  echo "    (disconnect lines carry no vendor id; correlated by port, not asserted)"
  jk | grep "$port.*USB disconnect" | sed 's/^/  /' || echo "  (none)"
fi

# --- verdict --------------------------------------------------------------------------
echo
echo "=============================================================================="
total=$((n_norm + n_jig))
if [ "$total" -gt 0 ]; then
  echo "PRESENT — $total enumeration(s) in window: $n_norm normal, $n_jig service mode."
  last=$(jk | grep "idVendor=$VID" | tail -1)
  case "$last" in
    *"idProduct=$PID_JIG"*)
      echo "Last personality presented: SERVICE MODE ($VID:$PID_JIG)."
      echo "  Service mode runs no camera application: blank screen, no shutter, and the"
      echo "  power switch is not handled. That is expected behaviour, not a fault."
      echo "  It is left by a battery pull, then a power-on with nothing held."
      echo
      echo "  !! This is the last personality OBSERVED, not a claim about the body now."
      echo "     The exit from service mode (battery out, power on holding nothing) happens"
      echo "     entirely OFF the bus, so this log cannot see it — and a battery change"
      echo "     performs it incidentally. Do not read 'last seen in service mode' as"
      echo "     'still in service mode'. Independent evidence outranks this line: a body"
      echo "     that FIRES THE SHUTTER is running its camera application and is therefore"
      echo "     NOT in service mode (F028, observed 8 November)."
      # Is service mode a one-way door on this body? Answered from the record rather
      # than reassured about: count service entries that were followed by a return to
      # the normal personality. Read over the whole retained log, not the window.
      svc_total=0; svc_returned=0; pending=0
      while IFS= read -r l; do
        [ -z "$l" ] && continue
        case "$l" in
          *"idProduct=$PID_JIG"*)
            [ "$pending" -eq 1 ] || svc_total=$((svc_total+1)); pending=1 ;;
          *"idProduct=$PID_NORMAL"*)
            if [ "$pending" -eq 1 ]; then svc_returned=$((svc_returned+1)); pending=0; fi ;;
        esac
      done <<< "$(jk_all | grep "idVendor=$VID")"
      if [ "$svc_total" -gt 0 ]; then
        echo
        echo "  Recovery record for this body, over the whole retained log:"
        echo "    service-mode entries              : $svc_total"
        echo "    followed by a return to normal    : $svc_returned"
        if [ "$svc_returned" -gt 0 ]; then
          echo "  -> service mode is NOT a one-way door on this camera; it has come back"
          echo "     from it before. That is a property of the record, not an assurance."
        fi
      fi ;;
    *"idProduct=$PID_NORMAL"*)
      echo "Last personality presented: NORMAL imaging ($VID:$PID_NORMAL)." ;;
  esac
else
  echo "ABSENT — no camera enumeration in this window."
  echo
  echo "What this DOES establish: both of the body's working states announce themselves"
  echo "  on USB — normal as $VID:$PID_NORMAL, service mode as $VID:$PID_JIG. So a body"
  echo "  that was plugged in and did not appear is running NEITHER."
  echo
  echo "What it does NOT establish: that the body was plugged in at all. This log cannot"
  echo "  distinguish 'nothing was connected' from 'something was connected and stayed"
  echo "  silent'. Check how many devices of ANY vendor enumerated in the window:"
  any=$(jk | grep -c "New USB device found")
  echo "    devices of any vendor enumerated in window: $any"
  if [ "$any" -eq 0 ]; then
    echo "  -> zero. Consistent with nothing having been plugged in. Weak negative."
  else
    echo "  -> other devices did enumerate, so the bus was active. Stronger negative."
  fi

  # Sharper still: did anything come up on the camera's OWN port? A foreign device
  # enumerating there proves that port and its host controller are working, which
  # excludes the port as an explanation without needing the camera to prove it.
  if [ -n "$port_ever" ]; then
    echo
    echo "    port the camera last used: $port_ever"
    others_on_port=$(jk | grep "$port_ever.*New USB device found" | grep -v "idVendor=$VID" || true)
    if [ -n "$others_on_port" ]; then
      echo "    a FOREIGN device enumerated on that same port inside the window:"
      echo "$others_on_port" | sed 's/^/      /'
      echo "  -> that port and its controller are working. The port is excluded as a cause"
      echo "     by measurement, not by assumption. Strongest form of this negative."
    else
      echo "    no foreign device enumerated on that port in the window, so the port"
      echo "    itself is NOT independently confirmed working by this run."
    fi
  fi
  echo
  echo "Next step is POWER, not procedure: see docs/RECOVERY.md Step 0a."
fi
echo "=============================================================================="

# D053: hand the connection mode back. Printed even on this read-only path, because the
# obligation is about the body's state, not about what this script did.
echo
echo "Reminder (D053): if the body is reachable, leave PC CONNECTION MODE on MTP(PTP)"
echo "when finished, not PC SHOOT FIXED. In FIXED a frame has nowhere to go without a"
echo "host, and the body stays tethered across an unplug."
