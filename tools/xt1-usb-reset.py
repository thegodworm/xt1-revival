#!/usr/bin/env python3
"""
xt1-usb-reset — force the X-T1 to re-enumerate on the USB bus, host-side.

WHY THIS EXISTS

Since 2026-11-06 the camera answers every *read* instantly and correctly while
refusing every *write* and every shutter release with PTP response 0x2019
(`PTP Device Busy`).  F007 recorded the one observation that points at a remedy: on
2026-11-05 at 11:44:34 the same blockade lifted *by itself*, and the camera
re-enumerated on the bus in the same moment (device 010 -> 011).

A re-enumeration is what a cable re-seat or a power-cycle produces.  It is also what
USBDEVFS_RESET produces, without anyone touching the camera.  That is the whole point
of this tool: it tests the "wedged session state, cleared by re-enumeration"
hypothesis without a human at the cable.

WHAT IT IS NOT

A reset is NOT a fix and NOT a verdict.  If writes work afterwards, that supports the
hypothesis; if they still fail, the blockade survives re-enumeration and the cause is
elsewhere (camera-side configuration remains the live alternative -- see F015).  This
tool deliberately draws no conclusion; it performs one action and reports what the
kernel said about it.

SAFETY

USBDEVFS_RESET is a *bus-level* operation: it is the same electrical sequence the
camera sees on a cable re-seat.  It sends no PTP command, writes no camera property,
and cannot reach firmware, calibration NVRAM or the SD card.  It is categorically
outside the D029 no-flashing boundary.

The one real risk is to the HOST side: any open PTP session dies.  That is intended --
a wedged session is the thing being cleared -- but it means this must never run while
another experiment holds the camera.  It therefore takes the same exclusive camera lock
as every other camera-touching tool (D024), via XT1_LOCK.

PERMISSIONS

Needs write access to /dev/bus/usb/<bus>/<dev>.  On this host libgphoto2's udev rules
tag PTP cameras for the logged-in seat, so this normally works without sudo.  If it
does not, the tool says so explicitly and exits 77 rather than reporting a failed
reset -- "I was not allowed to try" and "the reset did not help" are different facts.

Usage:  tools/xt1-usb-reset.py [--vid 04cb] [--pid 02bf] [--wait 25]

Exit codes
  0   reset issued and the device came back on the bus
  3   reset issued but the device did not return within --wait seconds
  4   no matching device on the bus -- nothing was done
 75   camera lock busy; another experiment holds the X-T1
 77   permission denied on the device node; nothing was done
"""

import argparse
import fcntl
import os
import re
import subprocess
import sys
import time

# linux/usbdevice_fs.h:  #define USBDEVFS_RESET  _IO('U', 20)
USBDEVFS_RESET = ord("U") << 8 | 20


def find_device(vid: str, pid: str):
    """Return (bus, dev) as zero-padded strings, or None. Parsed from lsusb."""
    try:
        out = subprocess.run(
            ["lsusb", "-d", f"{vid}:{pid}"],
            capture_output=True, text=True, timeout=15,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"xt1-usb-reset: could not run lsusb: {exc}", file=sys.stderr)
        return None
    m = re.search(r"^Bus (\d+) Device (\d+):", out, re.M)
    return (m.group(1), m.group(2)) if m else None


def main() -> int:
    ap = argparse.ArgumentParser(description="force the X-T1 to re-enumerate")
    ap.add_argument("--vid", default=os.environ.get("XT1_USB_VID", "04cb"))
    ap.add_argument("--pid", default=os.environ.get("XT1_USB_PID", "02bf"))
    ap.add_argument("--wait", type=int, default=25,
                    help="seconds to wait for the device to come back")
    args = ap.parse_args()

    found = find_device(args.vid, args.pid)
    if not found:
        print(f"xt1-usb-reset: no {args.vid}:{args.pid} on the bus. Nothing done.")
        return 4
    bus, dev = found
    node = f"/dev/bus/usb/{bus}/{dev}"
    print(f"xt1-usb-reset: {args.vid}:{args.pid} at {node}")

    # Same exclusive lock as every other camera-touching tool (D024). Held for the
    # whole reset: a concurrent PTP session would be torn down mid-command and its
    # failure would be indistinguishable from a camera-side refusal.
    lock_path = os.environ.get("XT1_LOCK", "/tmp/xt1-camera.lock")
    if os.environ.get("XT1_LOCK_HELD") == "1":
        lock_fd = None          # an ancestor already holds it; inherit (see wrapper)
    else:
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_WRONLY, 0o666)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("xt1-usb-reset: camera lock busy -- another process holds the"
                  " X-T1. Not resetting. (D024)", file=sys.stderr)
            return 75

    try:
        fd = os.open(node, os.O_WRONLY)
    except PermissionError:
        print(f"xt1-usb-reset: PERMISSION DENIED on {node}. Nothing was done -- this"
              " is NOT a failed reset.", file=sys.stderr)
        print("  Grant access with a udev rule for 04cb:02bf (same shape as"
              " tools/60-fujifilm-jig.rules), or re-seat the cable by hand.",
              file=sys.stderr)
        return 77
    except OSError as exc:
        print(f"xt1-usb-reset: could not open {node}: {exc}", file=sys.stderr)
        return 77

    try:
        fcntl.ioctl(fd, USBDEVFS_RESET, 0)
        print("xt1-usb-reset: USBDEVFS_RESET issued")
    except OSError as exc:
        # ENODEV here is the normal, successful case on many kernels: the reset
        # detaches the device before the ioctl returns.
        if exc.errno == 19:
            print("xt1-usb-reset: USBDEVFS_RESET issued (device detached, ENODEV)")
        else:
            print(f"xt1-usb-reset: ioctl failed: {exc}", file=sys.stderr)
            os.close(fd)
            return 77
    finally:
        try:
            os.close(fd)
        except OSError:
            pass

    # A reset the device never returns from is worse than no reset, so wait and say.
    deadline = time.time() + args.wait
    while time.time() < deadline:
        again = find_device(args.vid, args.pid)
        if again:
            nbus, ndev = again
            moved = (nbus, ndev) != (bus, dev)
            print(f"xt1-usb-reset: back on the bus at /dev/bus/usb/{nbus}/{ndev}"
                  f"{' (new device number -- re-enumerated)' if moved else ''}")
            # Settle: PTP does not answer the instant the device node appears.
            time.sleep(3)
            return 0
        time.sleep(1)

    print(f"xt1-usb-reset: device did NOT return within {args.wait}s.", file=sys.stderr)
    print("  Power-cycle the camera by hand. Writes were not tested.", file=sys.stderr)
    return 3


if __name__ == "__main__":
    sys.exit(main())
