# F030 — A direct PTP client, so the camera can finally be asked about DRIVE; and F020's method was not sound

**Date:** 2026-11-08 20:25–20:35 · **Agent:** Lhan (02/06)
**Camera touched:** yes — one **read-only** probe (`OpenSession`, `GetDeviceInfo`, four
`GetDevicePropDesc`, `CloseSession`). **No property written.** The write path exists and
has not been pointed at the camera.

---

## Task

The owner selected, from three no-camera options: *"A purpose-built PTP client to finally
ask the camera about DRIVE."*

The reason it is needed is [F020](F020-drive-refusal-was-host-side.md): the
ten `capturemode` write attempts recorded as *"the camera refused"* never reached the
camera. libgphoto2 compares a requested value against its own enumeration and returns
without emitting anything. [F021](F021-no-cli-route-can-ask-the-camera-about-drive.md)
then closed both cheap routes around that — `--set-config-index` is fenced by the same
list, and the driver's `opcode` action cannot carry a data phase.

So objective #2 rests on a door nobody has knocked on, and knocking requires speaking PTP
directly.

## Hypothesis

Expected going in: that this would need `sudo`, a new udev rule, and a dependency the
host does not have — the same friction the jig personality needed in
[F009](F009-jig-mode-confirmed.md). All three were wrong, in the project's favour.

## Method

Two new modules and one tool, with the boundary placed where it makes the untestable part
small:

| file | needs a camera? |
|---|---|
| `host/python/xt1bridge/ptp.py` — container framing, typed value codecs, `DevicePropDesc` and `DeviceInfo` parsers, response-code table | **no** — pure bytes, stdlib only |
| `host/python/xt1bridge/ptp_usb.py` — libusb1 bulk transport, session, write allowlist | yes |
| `tools/xt1-ptp.py` — `probe` (read-only), `desc` (read-only), `ask-drive` (the write) | yes |

The split is not tidiness. This camera has been reachable for a few minutes at a time
across five days; a protocol layer testable only against live hardware would be tested
approximately never. 39 new tests, 175 total, standard library only.

## Results

### 1. No sudo and no new udev rule — measured

```
crw-rw-r--+ 1 root plugdev 189, 259 /dev/bus/usb/003/004
user:thegodworm:rw-
```

libgphoto2's packaged udev rules tag camera-class devices for the logged-in seat, and the
normal personality `04cb:02bf` inherits that. The jig personality needed
`60-fujifilm-jig.rules` because it presents class 255/33/255, which those rules do not
match. This one does not. `libusb1` 1.0.27 was already staged in
`/home/thegodworm/.local/xt1-tools/venv-fffw`, and the tool re-execs itself into that
interpreter rather than failing with an import error the owner would have to diagnose
(D034/D044's lesson).

### 2. The transport works, live, first attempt

```
$ tools/xt1-ptp.py probe
manufacturer : FUJIFILM
model        : X-T1
firmware     : 5.52
serial       : 59333130303415111953B03021E39A
operations   : 25
properties   : 4
```

That serial is **byte-identical** to the one this body reported over libgphoto2's PTP on
4 November ([F004](F004-usb-enumeration-mtp-mode.md)) and to the string embedded at
offset `0x11b` of the calibration dump taken through the jig protocol on 6 November
([F012](F012-calibration-data-captured.md)). **Three independent protocol stacks, one number, no
inference step** — the observation is the claim, which is the property that made F012 and
F013 trustworthy.

### 3. The write framing is byte-identical to libgphoto2's

The strongest check available without sending anything. libgphoto2 wrote these exact
bytes to this exact body on 6 November, and they are in the debug trace:

```
request  10 00 00 00 01 00 16 10  03 00 00 00 07 d2 00 00
data     0e 00 00 00 02 00 16 10  03 00 00 00 02 00
```

Our encoder produces both, byte for byte, as a test assertion. This matters because if
the framing differed by one byte, the camera's reply to `ask-drive` would be a statement
about our bug and would then be recorded as the camera's view of DRIVE.

### 4. The camera's own answer about `0xD201`, parsed from real bytes

The descriptor libgphoto2 read on 6 November, now parsed by our codec as a test fixture:

```
property   : 0xd201  Fuji ReleaseMode (DRIVE)
datatype   : UINT16
camera says: READ-WRITE
current    : 4
factory    : 4
form       : enum
enumerates : 1 value(s)
             4   <- current
```

One legal value, equal to the current value, on a property the camera itself calls
writable. **That single enumerated value is the whole of objective #2's obstruction**:
libgphoto2 checks against this list, finds nothing, and sends nothing. Sending past it is
what `ask-drive` does.

### 5. `0xD201` is not reachable today, and the tool says so instead of producing a result

```
--- 0xd201 Fuji ReleaseMode (DRIVE) (in the camera's list: no) ---
      camera answered DevicePropNotSupported
```

The body is in `MTP(PTP)` ([F029](F029-the-body-is-in-mtp-mode-and-the-card-is-empty.md)),
which exposes four properties. `ask-drive` checks the camera's own property list first and
exits `INVALID` with "this is NOT a DRIVE result" rather than recording a refusal. That
guard is the point: `DevicePropNotSupported` from a wrong connection mode and a genuine
camera refusal are different claims, and D009 exists because the two were confused once
already.

## The correction: F020's stated measurement could not have worked

F020's central evidence was quoted as:

```
$ grep -c 'SetDevicePropValue' 10-drive-debug.txt
0
```

**libgphoto2 does not print that string.** It prints `Set device property value`. In 88 031
bytes of trace:

| pattern | occurrences |
|---|---|
| `SetDevicePropValue` | **0** |
| `Set device property value` | **11** |
| `0x1016` | **11** |

That count was guaranteed to be zero whatever the camera did. It was a non-discriminating
instrument reported as a measurement.

### The conclusion survives, on better evidence, and now has a positive control

Extracting the property code from the parameter field of every `0x1016` request container
in the trace:

| trace | property codes in `SetDevicePropValue` requests |
|---|---|
| `10-drive-debug.txt` (the DRIVE attempt) | `0xd207` ×2, `0xd38c` ×1 — **no `0xd201`** |
| `11-iso-debug.txt` (same session, ISO) | **`0x500f` ×1**, `0xd207` ×2, `0xd38c` ×1 |

And the host-side veto, named with file and line:

```
_put_Genericu16Table [config.c:874](0): failed to find value Single in list
gp_context_error              (0): Property 'capturemode' not found.
```

The ISO trace is the **positive control F020 lacked**: the same extraction finds a real
property write (`0x500f`, the ISO write that landed) in a trace from the same session. So
finding zero `0xd201` writes is a measured absence rather than a pattern that never
matches. F020's conclusion is **unchanged and better supported than when it was written**.

### Why this is a new error class rather than one already guarded

This project has guards for the result (D019), the action (D023), ordering and duration
(D027), the counter witness (D042), and whether the invocation ran at all (D045). D038
covers absence in a derived scan — but that is about *scope*: a scan that examined less
than it claimed. This is about *pattern validity*: a search whose pattern could not match
anything, over the correct and complete data. None of the existing guards reach it, and
the symptom is the worst available — a count of zero, which reads as a strong negative.
Recorded as `D067`.

## A second, smaller correction: F004's vendor extension ID was the driver's, not the camera's

F004 reported `Vendor ext : 0x0000000e`. The camera's raw `DeviceInfo` bytes:

```
64 00        StandardVersion       = 100
06 00 00 00  VendorExtensionID     = 0x00000006      <- the camera's own value
64 00        VendorExtensionVersion = 100
```

libgphoto2's debug prints the field **twice**, `0x00000006` before its Fuji fixup and
`0x0000000e` after — the same before/after pair as the 4→64 property count F004 itself
documented. F004 quoted the post-fixup value. Corrected in place; the direct client reads
`0x00000006`.

Minor in itself, and a clean demonstration of why this transport is worth having: it reads
the camera, not the driver.

## Safety

Writes are allowlisted **before the transport opens**, in the `ff80-guard.sh` pattern:

| code | |
|---|---|
| `0xD201` | DRIVE — the property F020 showed is unasked |
| `0x500F` | ISO — CONFIRMED writable by EXIF (F005); the control case |
| `0xD207` | Camera/USB authority handover |
| `0x100F` | **BARRED** — `FormatStore`, erases the memory card |
| `0x1010` / `0x1011` | **BARRED** — `ResetDevice` / `SelfTest`, not to be sent to a body with an unexplained fault |

Anything outside the allowlist raises `HostRefusal`, a distinct exception type with its
own exit code, so a host refusal can never be logged as the camera declining — which is
precisely the confusion F020 found. Firmware and calibration are not reachable from this
USB personality at all; those live behind the jig protocol and `ff80-guard.sh`.

`0x500F` is on the list deliberately: a write path that has never succeeded at anything
cannot support a negative, so the tool can demonstrate itself against a property already
confirmed writable by an independent route before anyone reads a DRIVE result from it.

## Confidence summary

| claim | confidence |
|---|---|
| the transport reaches this camera and reads its own `DeviceInfo` | **Confirmed** — live |
| serial matches across three protocol stacks | **Confirmed** |
| our write framing is byte-identical to libgphoto2's | **Confirmed** — test assertion |
| `0xD201` is UINT16, READ-WRITE, current 4, enumerating only {4} | **Confirmed** — real bytes |
| F020's grep was non-discriminating | **Confirmed** |
| F020's conclusion (no `0xd201` write was ever sent) | **Confirmed**, with a positive control |
| F004's `0x0000000e` was post-fixup | **Confirmed** |
| whether the camera will accept a DRIVE value | **Unknown** — the write path is unrun |

## Limitations

* **The write path has never been exercised against the camera.** Everything above is the
  read path plus unit tests. `ask-drive` is built, argument-refusal paths verified, and
  unrun.
* It cannot run until the body is in `PC SHOOT FIXED` — `0xD201` is absent from the
  `MTP(PTP)` profile and the tool refuses rather than producing a result.
* An accepted write would still not be a honoured write. F005's noise-reduction error
  (requested `0`, camera photographed at `+2`) and F015's accepted-but-inhibited release
  are both on record. `ask-drive`'s `ACCEPTED` text says so and requires a frame.
* The value→label map for `0xD201` is untrustworthy on this body, so the tool probes and
  reports **raw numbers** and asserts no labels.

## Next action

1. Body into `PC SHOOT FIXED`, then `tools/xt1-ptp.py probe` to confirm `0xD201` is
   exposed and read its live enumeration.
2. `ask-drive --value 1` as the single cheapest decisive ask, then `--sweep`.
3. Either outcome is a result objective #2 has never had: an acceptance opens a route, and
   a value-specific refusal would make **Disproved** defensible for the first time, because
   the host-side veto is excluded here by construction and the transcript records the bytes.
