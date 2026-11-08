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

set -uo pipefail

VID=04cb
PID_NORMAL=02bf   # imaging personality (F004)
PID_JIG=ff80      # service / jig personality (F009)

SINCE="${1:-}"

if ! command -v journalctl >/dev/null 2>&1; then
  echo "REFUSED — journalctl not available; cannot read the kernel log." >&2
  exit 3
fi

jk() {
  if [ -n "$SINCE" ]; then
    journalctl -k --since "$SINCE" --no-pager 2>/dev/null
  else
    journalctl -k --no-pager 2>/dev/null
  fi
}

# --- calibration 1: is the kernel log readable and live right now? -------------------
probe_lines=$(journalctl -k -n 50 --no-pager 2>/dev/null | wc -l)
if [ "$probe_lines" -lt 1 ]; then
  echo "REFUSED — the kernel log is unreadable, so its silence would mean nothing."
  echo "          (journalctl -k returned no lines at all. Not a statement about the camera.)"
  exit 3
fi
log_newest=$(journalctl -k -n 1 --no-pager 2>/dev/null | head -1 | cut -c1-15)
log_oldest=$(journalctl -k --no-pager 2>/dev/null | head -1 | cut -c1-15)

# --- calibration 2: does this log ever record THIS camera? ---------------------------
# Searched over the whole log regardless of --since, because the question is whether the
# instrument can see the device, not whether the device was there in the window.
ever=$(journalctl -k --no-pager 2>/dev/null | grep -c "idVendor=$VID")

echo "=============================================================================="
echo " XT1 bus history — presence only (D058). Not evidence about writes or frames."
echo "=============================================================================="
echo "kernel log covers : $log_oldest  ->  $log_newest"
echo "window examined   : ${SINCE:-whole log}"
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
      echo "  It is left by a battery pull, then a power-on with nothing held." ;;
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
