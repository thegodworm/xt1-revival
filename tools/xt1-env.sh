#!/usr/bin/env bash
# XT1 Revival — environment for the Phase 1 camera experiments.
#
# Usage:  source tools/xt1-env.sh
#         xt1-gphoto2 --auto-detect
#
# Why this exists: gphoto2's CLI could not be installed system-wide on this host
# (sudo requires a password). It was staged into a user-local prefix instead.
# See docs/findings/F001-host-environment.md.
#
# If `gphoto2` is ever installed properly (sudo apt install gphoto2), this script
# detects it and uses the system binary instead.

# Candidate locations for the staged prefix, in order. $HOME is checked but is not
# relied on: an agent session may run with $HOME pointing at a sandbox directory
# rather than the login home, so the real home is resolved from the username too.
_xt1_candidates=(
    "${XT1_LOCAL_PREFIX:-}"
    "$HOME/.local/xt1-tools"
    "$(getent passwd "$(id -un)" 2>/dev/null | cut -d: -f6)/.local/xt1-tools"
)

XT1_GPHOTO2=""
if command -v gphoto2 >/dev/null 2>&1; then
    XT1_GPHOTO2="$(command -v gphoto2)"
    XT1_GPHOTO2_SOURCE="system package"
else
    for _p in "${_xt1_candidates[@]}"; do
        [ -n "$_p" ] || continue
        if [ -x "$_p/usr/bin/gphoto2" ]; then
            XT1_LOCAL_PREFIX="$_p"
            XT1_GPHOTO2="$_p/usr/bin/gphoto2"
            XT1_GPHOTO2_SOURCE="user-local prefix $_p"
            export LD_LIBRARY_PATH="$_p/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
            break
        fi
    done
fi
unset _xt1_candidates _p

if [ -z "$XT1_GPHOTO2" ]; then
    echo "xt1-env: no gphoto2 found." >&2
    echo "  Install it:  sudo apt install gphoto2 libgphoto2-dev" >&2
    echo "  Or stage it rootless:  see docs/findings/F001-host-environment.md" >&2
    return 1 2>/dev/null || exit 1
fi

export XT1_GPHOTO2

# Release the camera from GNOME's gvfs before talking to it.
#
# gvfs auto-mounts the X-T1 as a storage volume and its gvfsd-gphoto2 backend holds
# USB interface 0, so gphoto2 fails with "Could not claim the USB device" (-53).
# `gio mount -u` does not work against either URI form; killing the backend does, and
# is harmless — gvfs respawns it on demand and no desktop setting is changed.
#
# Browsing the camera in a file manager re-takes the interface, so this runs before
# EVERY invocation, not just the first. See DECISIONS.md D012.
#
# `-x` is load-bearing: `pkill -f gvfsd-gphoto2` matches this script's own command
# line and kills the caller. That happened once, during Experiment 2.
xt1-release-camera() {
    pkill -x gvfsd-gphoto2 2>/dev/null && sleep 1
    return 0
}

# One camera, one talker. See DECISIONS.md D024.
#
# A PTP session is exclusive and a tethered capture holds it for its whole window. On
# 2026-11-05 two experiment scripts were in flight against this body inside the same
# ten minutes (exp-07-watch's 600 s window opened 11:22:48; exp-07-rearm started
# 11:28:09), which makes the camera's state unattributable at exactly the moment a
# verdict depends on it. Worse, experiment scripts outlive the agent run that launched
# them, so an orphan from a previous run can be holding the camera right now.
#
# So every invocation takes an exclusive lock, and the wait is bounded: a caller that
# cannot get the camera must say so and fail, never queue silently behind an orphan and
# then report whatever it eventually sees as a result.
#
# The path is deliberately fixed and NOT derived from $TMPDIR: agent runs get a
# per-run scratch TMPDIR, so a $TMPDIR-based lock would give every run its own lock
# and serialise nothing — which is the precise failure it exists to prevent.
export XT1_LOCK="${XT1_LOCK:-/tmp/xt1-revival-camera.lock}"

# Stray gphoto2 processes from an earlier, dead run. Called explicitly by experiment
# scripts at startup — never implicitly, because killing a process another script is
# deliberately running would be the same bug wearing a different hat.
#
# `-x` matches the process NAME exactly and is load-bearing for the same reason it is
# on xt1-release-camera: `pgrep -f <path-to-gphoto2>` also matches any shell whose
# command line merely mentions that path — including the script doing the reaping, and
# including the agent's own shell. Demonstrated the hard way twice now: once on
# `pkill -f gvfsd-gphoto2` during Experiment 2, and again on
# `pkill -f exp-10-unblock-watch.sh`, which killed the shell that issued it.
#
# Never touches the caller's own process tree.
xt1-reap-orphans() {
    local found=0 pid
    for pid in $(pgrep -x gphoto2 2>/dev/null); do
        [ "$pid" = "$$" ] && continue
        # Skip anything descended from this shell: that is our own child, not an orphan.
        if [ "$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')" = "$$" ]; then continue; fi
        echo "xt1-env: reaping orphaned gphoto2 pid $pid (held the camera across runs)" >&2
        kill "$pid" 2>/dev/null && found=$((found + 1))
    done
    [ "$found" -gt 0 ] && sleep 2
    return 0
}

# Wrapper that takes the lock, releases the camera from gvfs, then talks to it.
# Prefer this over bare gphoto2.
# This function is a THIN DELEGATE to tools/bin/xt1-gphoto2 and must stay that way.
#
# It used to be a second, independent implementation of the same locking logic. On
# 2026-11-06 the executable gained port pinning (D047) and this function did not, so
# any script that sourced xt1-env.sh kept talking to a Ventoy USB stick while a direct
# shell call worked correctly. Two bodies of code for one behaviour means a fix can
# land on one and silently miss the other -- and the miss is invisible, because both
# paths return plausible-looking output. One implementation, one place to fix it.
xt1-gphoto2() {
    "$XT1_BIN_DIR/xt1-gphoto2" "$@"
}
export -f xt1-release-camera xt1-reap-orphans xt1-gphoto2 2>/dev/null || true

# tools/bin holds a REAL EXECUTABLE xt1-gphoto2 with behaviour identical to the
# function above. It is on PATH because a shell function is invisible to anything that
# execs its argument directly: `timeout 90 xt1-gphoto2 ...` exited 127 without ever
# reaching the camera, and a script watching only the shutter counter cannot tell that
# apart from a camera refusing to fire. See tools/bin/xt1-gphoto2 and D044.
export XT1_BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/bin"
export PATH="$XT1_BIN_DIR:$PATH"

# Known USB identity of the X-T1, from libgphoto2's device table.
# camlibs/ptp2/library.c:2633 -> {"Fuji:Fujifilm X-T1", 0x04cb, 0x02bf, PTP_CAP|PTP_CAP_PREVIEW}
export XT1_USB_VID=04cb
export XT1_USB_PID=02bf

# Where experiment logs land. Every run is kept; experiments must be reproducible
# and that means keeping the output of the runs you actually did.
export XT1_LOG_DIR="${XT1_LOG_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/protocol/usb-ptp/logs}"
mkdir -p "$XT1_LOG_DIR"

# D053: a session that puts the camera in a tether mode hands it back. Installed as an
# EXIT trap rather than a line at the bottom of each script, because the scripts that
# most need it are the ones that exit early -- camera absent, write refused, window
# closed. A reminder only printed on the happy path is a reminder for the sessions that
# did not need it. Call xt1-no-handback-reminder in a script that never asks for a mode.
#
# Why this matters concretely: the body sat in PC SHOOT FIXED from 4 to 7 November, a
# mode Fujifilm documents as not functioning normally and as withholding frames from the
# card entirely. See F023 section 5.
export XT1_HANDBACK_REMINDER=1
xt1-no-handback-reminder() { export XT1_HANDBACK_REMINDER=0; }
xt1-handback-reminder() {
    [ "${XT1_HANDBACK_REMINDER:-1}" = "1" ] || return 0
    echo
    echo "--------------------------------------------------------------"
    echo " Hand the camera back (D053): PC CONNECTION MODE -> MTP(PTP)"
    echo "   MENU -> SET UP -> CONNECTION SETTING -> PC CONNECTION MODE"
    echo " The PC SHOOT modes take control of the body and FIXED keeps it"
    echo " after unplug, writing frames only to the host, never the card."
    echo " MTP(PTP) also mounts the card, which restores playback/delete."
    echo "--------------------------------------------------------------"
}
export -f xt1-handback-reminder xt1-no-handback-reminder 2>/dev/null || true
trap xt1-handback-reminder EXIT

echo "xt1-env ready"
echo "  gphoto2 : $XT1_GPHOTO2 ($XT1_GPHOTO2_SOURCE)"
echo "  camera  : Fujifilm X-T1, USB $XT1_USB_VID:$XT1_USB_PID"
echo "  logs    : $XT1_LOG_DIR"
echo "  use     : xt1-gphoto2 --auto-detect"
