# Decision log

Newest first. Each entry records what was decided, why, and what would reverse it.

---

## D012 — Every camera command releases the gvfs backend first

**Date:** 2026-11-04 · **Status:** accepted, mechanical

GNOME auto-mounts the X-T1 as a storage volume and its `gvfsd-gphoto2` backend holds USB
interface 0, so `gphoto2` fails with `Could not claim the USB device` (`-53`).
`gio mount -u` did not work against either URI form. Every camera command in this project
is therefore prefixed with `pkill -x gvfsd-gphoto2`.

`-x` matters: a bare `pkill -f gvfsd-gphoto2` matches the agent's own shell command line
and kills the invoking process. That happened once during Experiment 2.

The kill is reversible and non-invasive — `gvfs` respawns the backend on demand, and no
desktop setting is changed. Browsing the camera in a file manager re-takes the interface,
so the prefix is needed on *every* invocation, not just the first.

**Reverses if:** a udev rule or `gvfs` ignore-list is configured for `04cb:02bf`, which
would be cleaner but needs root.

---

## D011 — A contact-level jumper to the ISO dial's `A` position stays on the table

**Date:** 2026-11-04 · **Status:** open candidate, not authorized work

[D005](#d005) disproved the Auto-ISO route *in software*: the dial reports a fixed number,
so `A` is unreachable from the menu. It did not disprove reaching `A` **at the contacts**.

The X-T1's ISO dial is an absolute-position encoder — a few contacts producing one code per
detent. If the fault is an open circuit from a torn trace, bridging the pads for the `A`
detent makes the firmware read `A`, which makes Auto-ISO live and its AUTO1/2/3 ranges
configurable from the undamaged rear buttons. That solves objective #1 with a solder joint:
no ESP32, no protocol work, no custom firmware.

Recorded now because the owner has the camera **open**, which is the one moment when
examining the flex is nearly free, and because it is the only route to objective #1 that
does not depend on the PTP write working — which [F003 §0b](docs/findings/F003-dial-positions.md)
just made less likely.

Preconditions before this becomes real work: the `A` contact pattern must be determined
(firmware RE, or continuity mapping against a known-good dial), safety rules 4 and 5 apply
in full, and the trade-off must be accepted that it pins ISO to Auto permanently unless a
switch is fitted.

**Reverses if:** the failure is not an open circuit but a damaged conductive layer that
cannot produce a clean code, or the flex is not practically repairable.

---

## D010 — ISO is treated as a derived read of the dial, not a stored setting

**Date:** 2026-11-04 · **Status:** accepted, working model

Three independent firmware paths to ISO are now known to be blocked: the `ISO AUTO SETTING`
menu is greyed out, an Fn button assigned to `ISO` accepts the assignment and then does
nothing, and the `Q` menu's ISO tile displays the value but will not edit it.
See [F003 Experiment 0b](docs/findings/F003-dial-positions.md).

Experiment 0 called this a UI gate. That was too generous. A UI gate explains one greyed
menu; it does not explain a handler that accepts an assignment and declines to act, nor a
tile that renders a value and refuses to edit it. The model that fits all three is that
**ISO is a continuous derived read of the dial contacts** — there is no stored value to
write, because the dial position *is* the value.

Consequence, stated before Experiment 3 rather than discovered during it: **this lowers
the prior on the PTP write succeeding.** A `SetDevicePropValue` on `0x500F` faces the same
obstacle the Fn handler does.

The counter-argument survives but is narrower than previously claimed. `0xD207 PriorityMode`
exists so the host can take authority during tethering, and a tethering mode's whole purpose
is that the camera stops honouring its own controls. So the question is no longer "can a
write beat the dial" but "**does the tethering path read the dial at all**" — a genuinely
different code path, still **Unknown**, and now the single hinge of objective #1.

**Reverses if:** the write in `PC SHOOT FIXED` with the handover set is honoured and
survives, which would prove the tethering path bypasses the dial read.

---

## D009 — No writability verdict from a session whose USB mode was not controlled

**Date:** 2026-11-04 · **Status:** accepted, binding on the Milestone 01 deliverable

Experiments 1 and 2 ran successfully against the camera and returned a **storage profile**:
24 operations, 4 device properties, `No Image Capture`, empty `Capture Formats`, and the MTP
signature properties `0xD406 SessionInitiatorInfo` / `0xD407 PerceivedDeviceType`. None of
`0x500F`, `0xD201`, `0xD207`, `0xD219` was advertised, and `0x902B` was absent.
See [F004](docs/findings/F004-usb-enumeration-mtp-mode.md).

Read naively this is "remote control is impossible". It is instead the precise
false-negative that [F002 §3](docs/findings/F002-libgphoto2-xt1-support.md) was written to
prevent: the camera was in `MTP(PTP)`, its default, because the connection menu was never
changed. The operator reported it as "in usb mode connected to pc" — true, and
underdetermined, since the menu offers three.

Rules adopted:

1. A session's enumeration output is only admissible to the capability matrix if the
   camera-side USB mode is **recorded** for that session. Mode-unknown rows are labelled,
   not merged.
2. Experiment 3 is not attempted when `0x500F` and `0xD207` are absent from the camera's
   own `DevicePropertiesSupported`. There is nothing to write to and no handover to set, so
   the result would be *invocation failed* under [D008](#d008) rule 3 and would carry no
   information — while looking exactly like a verdict.
3. `0x1016 SetDevicePropValue` **is** advertised even in storage mode. The camera accepts
   property writes in principle; it was exposing nothing worth writing.

**Reverses if:** `PC SHOOT FIXED` yields the same four-property profile. That would be a
real result — this body would expose no USB tethering interface at all, and the Wi-Fi
channel becomes the primary route rather than the parallel one.

---

## D008 — Every write experiment sets the handover in the same gphoto2 invocation

**Date:** 2026-11-04 · **Status:** accepted

libgphoto2 performs the `prioritymode = USB` handover (D003) **only** inside
`camera_prepare_capture()`, and reverses it in `camera_unprepare_capture()`. A plain
`--set-config iso=1600` therefore writes while the camera is still in `Camera` priority —
exactly the condition under which the dials are expected to win. See
[F002 §4b](docs/findings/F002-libgphoto2-xt1-support.md).

Rules adopted for every write experiment:

1. Set `prioritymode` and the target property **in one gphoto2 command line**. PTP sessions
   do not survive the process, so two invocations means the handover is gone before the
   write lands.
2. Treat the full Fujifilm sequence as two writes: `0xD38C` ← 1 (*PC Mode*) then `0xD207`
   ← 2 (*USB control*). `0xD38C` has no gphoto2 config key.
3. A write that fails **without** a confirmed preceding handover is recorded as
   *invocation failed*, never as *Disproved*. The distinction decides whether the project
   continues.

**Reverses if:** the camera does not advertise `0xD207` at all, in which case there is no
handover to sequence and the finding is about the body, not the invocation.

---

## D007 — Objective order revised: ISO first, shutter speed second, DRIVE last

**Date:** 2026-11-04 · **Status:** accepted · **supersedes the directive's §2 ordering for
Phase 1 execution only**

Experiment 0 ([F003](docs/findings/F003-dial-positions.md)) changed the relative cost of
each broken control:

| Control | Stuck at | Practical cost | Revised rank |
|---|---|---|---|
| ISO | a fixed number, no menu workaround | **high** — cannot follow changing light | 1 |
| shutter speed | `A` (stuck in Av), newly discovered | moderate — Av is shootable, but no manual or long exposures | 2 |
| DRIVE | single frame | low — the position stills shooting uses anyway | 3 |

The directive ranks DRIVE second because it was assumed to be stuck somewhere harmful. It
is stuck at single frame, which is benign, so it drops below the shutter-speed dial — a
control the directive does not mention because its failure was not yet known.

This reorders *effort within Phase 1*. It does not drop anything: objective #2 keeps its
experiment (Experiment 4) and its row in the capability matrix.

**Reverses if:** the owner tells us burst/bracketing matters more to their shooting than
manual shutter control, which is a preference call, not a technical one.

---

## D006 — For Fuji, `--list-config` is a candidate list, not evidence

**Date:** 2026-11-04 · **Status:** accepted · **corrects our own earlier methodology**

The first revision of the capability matrix, `docs/EXPERIMENTS.md` and
[F002](docs/findings/F002-libgphoto2-xt1-support.md) all stated that libgphoto2 gates each
property on the camera's own DeviceInfo, making `--list-config` the camera's answer. **That
is false for Fuji.** `library.c:399–461` appends 60 property codes to the DeviceInfo on
every Fuji body unconditionally; 44 carry the comment `/* seen on xt3 */` — an X-T3, two
generations newer than this camera. See [F002 §5](docs/findings/F002-libgphoto2-xt1-support.md).

Had this gone unnoticed, the Milestone 01 deliverable would have been a matrix of
properties this body never claimed to support — the exact failure mode the directive's
§4 warns about ("do not claim a setting is controllable merely because it appears in the
configuration listing"), reached by a route the directive did not anticipate.

Adopted instead:

1. Experiment 2's **first** question is whether the camera supports opcode `0x902B`
   (`PTP_OC_FUJI_GetDeviceInfo`). If it does, libgphoto2 discards its fabricated list and
   `--list-config` is trustworthy. If not, every row carries a qualifier.
2. Authority for the matrix is `GetDevicePropDesc` per property from the `--debug` log —
   it carries the camera's own `GetSet` (read-only / read-write) flag and the real allowed
   values, and it fails outright on a fabricated code.
3. Recording rule 1 of the capability matrix is rewritten to match.

**Reverses if:** nothing. This is a source-confirmed fact about the driver.

---

## D005 — The zero-hardware Auto-ISO route is Disproved

**Date:** 2026-11-04 · **Status:** accepted · **closes D002**

Experiment 0 ran. The dead ISO dial reports **a fixed number**, and
`MENU → SHOOTING MENU → ISO AUTO SETTING` is **greyed out** — the firmware's own
confirmation that the dial is not at `A`. See
[F003](docs/findings/F003-dial-positions.md).

So the hoped-for cheap fix does not exist: there is no menu lever for ISO on this body, the
rear buttons cannot reach it, and the firmware is confidently honouring a valid non-auto
dial code rather than sitting in a fallback state a remote write might win by default.

The resequencing in D002 was still correct — it cost 15 minutes of the owner's
time and removed the possibility that the whole ESP32 build was unnecessary. A disproved
hypothesis that cheap is a good trade.

**Consequence:** Experiment 3 (can ISO be written over PTP?) is now the single experiment
objective #1 depends on. Two cheap menu-side levers remain unchecked first — Fn-button
assignment and the `Q` menu's ISO tile, now Experiment 0b — and objective #1 is not
declared hardware-only until both are ruled out.

**Reverses if:** Experiment 0b finds `ISO` in the Fn-button assignment list, or the dial is
later made to decode as `A` (a physical repair of the ISO contacts alone, rather than the
whole upper assembly — out of current scope, but it would restore Auto-ISO plus
rear-button range control with no software at all).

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
