# Decision log

Newest first. Each entry records what was decided, why, and what would reverse it.

---

## D004 — The DRIVE dial cannot be fully replaced over PTP; say so up front

**Date:** 2026-11-04 · **Status:** accepted

libgphoto2's `capturemode` for Fuji accepts five values: single, continuous low,
continuous high, self-timer, mirror-up. The X-T1's physical drive dial additionally has
BKT, ADV, multiple exposure, panorama and movie positions.

Objective #2 is therefore capped at a partial restoration through this interface, even in
the best case. Documented now, in the capability matrix and in
[`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md), rather than discovered as a disappointment
in Milestone 04.

**Reverses if:** direct PTP exploration finds a broader drive-mode property (`0xD101`
`FUJI_SerialMode` is the obvious candidate) that covers the remaining positions.

---

## D003 — `prioritymode` is the designated test of dial authority

**Date:** 2026-11-04 · **Status:** accepted

The Phase 1 plan's central risk is that the physical dials are authoritative and will
override or revert remote writes. Source analysis found Fujifilm's own two-state
host-handover switch: `prioritymode` = `Camera` (1) / `USB` (2),
`PTP_DPC_FUJI_PriorityMode` `0xD207` — see
[F002 §2](docs/findings/F002-libgphoto2-xt1-support.md).

Experiment 3 therefore sets `prioritymode = USB` **before** attempting an ISO write, and
records whether that set succeeds as a result in its own right. If the camera does not
advertise `0xD207`, that absence is itself close to a verdict on the external-controller
approach over USB.

**Reverses if:** the property is absent on this firmware, or present but demonstrably
unrelated to dial-backed settings.

---

## D002 — Experiment 0 (dial positions) runs before any hardware thinking

**Date:** 2026-11-04 · **Status:** accepted, approved by the board

The directive's objective #1 is ISO control, approached via an ESP32 accessory. But the
X-T1's ISO dial positions `A` and `H` are pointers to **menu-stored** values, and the
rear-button menu is undamaged. If the dead dial reports `A`, Auto-ISO is live and
configurable today with no hardware.

Fifteen minutes of hands-on checking can therefore retire the top objective, or at
minimum establish the floor that any hardware solution has to beat.

Supporting evidence for the architecture: the `PTP_DPC_FUJI_ISODialHn1/2` properties
(`0xD332`/`0xD333`) exist precisely because the dial's `H` position holds a
menu-assignable value.

**Reverses if:** the dials report fixed numeric positions, in which case there is no
menu lever and the external interface is the only route.

---

## D001 — gphoto2 staged into a user-local prefix instead of installed

**Date:** 2026-11-04 · **Status:** accepted, expedient

`sudo` on this host requires a password, which an unattended agent cannot supply, so
`apt install gphoto2` was unavailable. The CLI was extracted from its `.deb` into
`~/.local/xt1-tools` with `apt-get download` + `dpkg-deb -x`, which need no privileges.
The system already had `libgphoto2` 2.5.31 and its camlibs. See
[F001](docs/findings/F001-host-environment.md).

This unblocked Phase 1 immediately rather than parking it behind a one-line install.

**Reverses when convenient:** `sudo apt install gphoto2 libgphoto2-dev tshark` replaces
the workaround and additionally unblocks the packet-capture experiments, which genuinely
need root for `usbmon`. `tools/xt1-env.sh` prefers a system `gphoto2` automatically once
one exists, so nothing needs changing afterwards.
