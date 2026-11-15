#!/usr/bin/env bash
# Experiment 38 — which surviving controls produce a host-visible signal?
#
# PURPOSE
#   Route B (F071) needs to know which physical control to rebind to the drive menu.
#   This probe, for each control the owner names, captures every PTP event the camera
#   pushes and every property that moves while that control is actuated. READ-ONLY: it
#   writes no property and triggers no release.
#
# WHAT IT CAN AND CANNOT ESTABLISH  (say it plainly, so a SILENT result is not misread)
#   CAN:  whether a control is visible to the host at all, and what PTP property/event it
#         moves. A control that changes a setting shows here.
#   CANNOT: the firmware's internal UI key code (the 0x89-namespace the drive controller
#         switches on, F070). No USB channel exposes it — 0xD212 answers 0x201b. So a
#         menu-navigation control may be SILENT here, and that silence is a real datum: it
#         means this control's code must come from the static key-map, not the camera.
#
# USAGE
#   tools/exp-38-control-event-probe.sh "DRIVE button" "Q button" "Fn1" "selector up" ...
#   (with no args it runs one unnamed probe). Each probe lists ~20 s; actuate the named
#   control during its window. Nothing is written whatever you press.
#
# SAFETY / HANDLING  (AGENT-GUIDE §3)
#   - releases gvfsd-gphoto2 with pkill -x (never -f)
#   - verifies PC SHOOT FIXED from the camera (168 properties) via the tool itself
#   - the before/after property snapshot is the no-actuation witness: if the shutter
#     counter moves, the run says so
set -u

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV_PY="$REPO/../.venv-emu/bin/python"
PTP="$REPO/tools/xt1-ptp.py"

if [ ! -x "$VENV_PY" ]; then
    echo "FATAL: project venv python not found at $VENV_PY" >&2
    echo "  create it: python3 -m venv '$REPO/../.venv-emu' && '$REPO/../.venv-emu/bin/pip' install libusb1" >&2
    exit 2
fi

echo "== preflight =="
if ! lsusb | grep -qi '04cb:02bf'; then
    if lsusb | grep -qi '04cb:ff80'; then
        echo "FATAL: camera is in SERVICE mode (04cb:ff80). It runs no camera app there," >&2
        echo "       so no UI events exist. Power-cycle into normal mode." >&2
    else
        echo "FATAL: no X-T1 in normal PTP mode on the bus (expected 04cb:02bf)." >&2
    fi
    exit 3
fi
echo "  camera present: $(lsusb | grep -i 04cb)"

if pgrep -x gvfsd-gphoto2 >/dev/null; then
    echo "  releasing gvfsd-gphoto2 (pkill -x) ..."
    pkill -x gvfsd-gphoto2
    sleep 1
    pgrep -x gvfsd-gphoto2 >/dev/null && { echo "FATAL: gvfsd-gphoto2 respawned; cannot claim the interface." >&2; exit 4; }
fi
echo "  interface holder: none"

# controls to probe
if [ "$#" -eq 0 ]; then
    set -- "(unnamed)"
fi

echo
echo "== probing ${#} control(s): $* =="
echo "   each probe lists 20 s — actuate the named control during its window."
echo

rc_any=0
for control in "$@"; do
    echo "------------------------------------------------------------------"
    echo ">>> next control: '$control'"
    echo "    press ENTER when you are ready to actuate it, then do so during the window."
    read -r _ || true
    "$VENV_PY" -I "$PTP" events --seconds 20 --control "$control"
    rc=$?
    [ "$rc" -ne 0 ] && rc_any=$rc
    echo
done

echo "=================================================================="
echo "all probes done. Per-control verdicts (SIGNAL / SILENT) are in each run's"
echo "VERDICT.txt under protocol/usb-ptp/logs/exp-38-control-events-*."
echo "A SILENT control is not a failure: it means the host cannot see it, so its"
echo "internal code must come from the static key-map (F071 §8)."
exit "$rc_any"
