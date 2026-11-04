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

XT1_LOCAL_PREFIX="${XT1_LOCAL_PREFIX:-$HOME/.local/xt1-tools}"

if command -v gphoto2 >/dev/null 2>&1; then
    XT1_GPHOTO2="$(command -v gphoto2)"
    XT1_GPHOTO2_SOURCE="system package"
elif [ -x "$XT1_LOCAL_PREFIX/usr/bin/gphoto2" ]; then
    XT1_GPHOTO2="$XT1_LOCAL_PREFIX/usr/bin/gphoto2"
    XT1_GPHOTO2_SOURCE="user-local prefix $XT1_LOCAL_PREFIX"
    export LD_LIBRARY_PATH="$XT1_LOCAL_PREFIX/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
else
    echo "xt1-env: no gphoto2 found." >&2
    echo "  Install it:  sudo apt install gphoto2 libgphoto2-dev" >&2
    echo "  Or stage it rootless:  see docs/findings/F001-host-environment.md" >&2
    return 1 2>/dev/null || exit 1
fi

export XT1_GPHOTO2
xt1-gphoto2() { "$XT1_GPHOTO2" "$@"; }
export -f xt1-gphoto2 2>/dev/null || true

# Known USB identity of the X-T1, from libgphoto2's device table.
# camlibs/ptp2/library.c:2633 -> {"Fuji:Fujifilm X-T1", 0x04cb, 0x02bf, PTP_CAP|PTP_CAP_PREVIEW}
export XT1_USB_VID=04cb
export XT1_USB_PID=02bf

# Where experiment logs land. Every run is kept; experiments must be reproducible
# and that means keeping the output of the runs you actually did.
export XT1_LOG_DIR="${XT1_LOG_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/protocol/usb-ptp/logs}"
mkdir -p "$XT1_LOG_DIR"

echo "xt1-env ready"
echo "  gphoto2 : $XT1_GPHOTO2 ($XT1_GPHOTO2_SOURCE)"
echo "  camera  : Fujifilm X-T1, USB $XT1_USB_VID:$XT1_USB_PID"
echo "  logs    : $XT1_LOG_DIR"
echo "  use     : xt1-gphoto2 --auto-detect"
