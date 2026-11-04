# USB / PTP capability matrix — Fujifilm X-T1

The Milestone 01 deliverable. One row per property; a row is only allowed to claim
writability once a write has been verified on the camera's own display **and** in the
EXIF of a frame taken afterwards.

**State: the camera has been connected and enumerated once — in `MTP(PTP)` storage mode.**
Identity is now verified from the camera itself. The decisive-property rows are still
driver-side evidence from static source analysis
([F002](../../docs/findings/F002-libgphoto2-xt1-support.md)), because the one session so
far exposed no shooting properties at all
([F004](../../docs/findings/F004-usb-enumeration-mtp-mode.md), [D009](../../DECISIONS.md)).

Per [D009](../../DECISIONS.md) rule 1, enumeration output is only admissible here with the
camera-side USB mode recorded. Everything below labelled *MTP mode* is **not** the
Milestone 01 deliverable.

## Identity — verified from the camera

| Item | Value | Confidence |
|---|---|---|
| Manufacturer / model | `FUJIFILM` / `X-T1` | **Confirmed — camera's own DeviceInfo** |
| **Firmware version** | **`5.52`** — the directive's number is correct | **Confirmed — camera's own DeviceInfo** |
| Serial | `59333130303415111953B03021E39A` | **Confirmed** |
| USB VID:PID | `04cb:02bf` (in MTP mode) | **Confirmed — `lsusb`** |
| libgphoto2 model match | `Fuji Fujifilm X-T1`, the capture-flagged entry | **Confirmed — `--auto-detect`** |
| Driver flags | `PTP_CAP \| PTP_CAP_PREVIEW` | Confirmed (driver table) |
| Vendor extension | `0x0000000e` `PTP_VENDOR_FUJI`, v100, `fujifilm.co.jp: 1.0;` | **Confirmed** |
| PTP standard version | 100 | **Confirmed** |
| Supports `0x902B` `FUJI_GetDeviceInfo`? | **No — absent in MTP mode.** Unknown in `PC SHOOT FIXED` | **Confirmed (MTP mode)** |
| `0x1016 SetDevicePropValue` advertised? | **Yes**, even in storage mode | **Confirmed** |
| `0x100E InitiateCapture` advertised? | **No** in MTP mode | **Confirmed (MTP mode)** |
| PC connection mode to use | `PC SHOOT FIXED` (menu also offers `MTP(PTP)`, `PC SHOOT AUTO`) | Observed, [F003 §3](../../docs/findings/F003-dial-positions.md) |
| Mode of the one session so far | `MTP(PTP)` — **Inferred** from the MTP signature; not stated by the operator | Inferred |

## What the camera advertised in MTP(PTP) mode

Four device properties, in full. This is the camera's own pre-fixup list — compare the 64
libgphoto2 claims after its Fuji fixup ([D006](../../DECISIONS.md), now **Confirmed**: the
camera rejects all 60 appended codes with `0x200A DeviceProp_NotSupported` from `0x1014`).

| PTP code | Name | Access | Value | Read verified? |
|---|---|---|---|---|
| `0x5001` | `BatteryLevel` | read only | 3 of 3 | **yes** |
| `0xD303` | unidentified | read only | 1 | **yes** |
| `0xD406` | `SessionInitiatorInfo` (MTP) | **readwrite** | `''` | **yes** |
| `0xD407` | `PerceivedDeviceType` (MTP) | read only | 1 | **yes** |

The only writable property on the device in this mode is the MTP host-identification
string. `0xD406`/`0xD407` plus operations `0x9801`–`0x9805` are the MTP responder
signature — this is the storage profile, not the camera's only face.

Unidentified vendor operations advertised in this mode: **`0x900C`, `0x900D`, `0x901D`**.
Identifying them needs `/main/actions/opcode`, which sends arbitrary PTP opcodes — a named
experiment under safety rule 10, not an opportunistic probe.

## Decisive properties

Ordered by [D007](../../DECISIONS.md)'s revised objective ranking, not the directive's.
`Injected?` flags codes libgphoto2 fabricates into the DeviceInfo for every Fuji body — for
those, `--list-config` carries no information at all (recording rule 1).

`Advertised in MTP?` is answered for all five and is uniformly **no**. The column that
decides the project is `Advertised in PC SHOOT FIXED?`, and it is entirely unfilled —
that session has not happened yet.

| gphoto2 key | PTP code | Type | Driver setter | Injected? | Advertised in MTP? | Advertised in PC SHOOT FIXED? | Read verified? | Write verified? | Honoured on camera? | Survives disconnect? |
|---|---|---|---|---|---|---|---|---|---|---|
| `iso` | `0x500F` `ExposureIndex` | INT32 | `_put_INT` | no | **no** | **Unknown** | — | — | — | — |
| `shutterspeed` | `0xD219` `FUJI_ShutterSpeed` | INT16 | `_put_Fuji_ShutterSpeed` | no | **no** | **Unknown** | — | — | — | — |
| `capturemode` | `0xD201` `FUJI_ReleaseMode` | UINT16 | `_put_Fuji_ReleaseMode` | no | **no** | **Unknown** | — | — | — | — |
| `prioritymode` | `0xD207` `FUJI_PriorityMode` | UINT16 | `_put_Fuji_PriorityMode` | no | **no** | **Unknown** | — | — | — | — |
| — | `0xD38C` *PC Mode* | UINT16 | none (raw PTP) | **yes** | **no** | **Unknown** | — | — | — | — |

`shutterspeed` is on this list because of [F003 §4](../../docs/findings/F003-dial-positions.md):
the camera is stuck in aperture-priority, so the shutter-speed dial is a third damaged
control. It was not in the directive's objectives.

`0xD38C` is the first half of Fujifilm's handover sequence (`0xD38C` ← 1, then `0xD207` ←
2) and has no gphoto2 config key, so it needs raw PTP. Note `ptp.h` names `0xD38C`
`FUJI_LensZoomPosCaps` — a naming collision in the header; the capture path treats it as
*PC Mode*. See [F002 §4b](../../docs/findings/F002-libgphoto2-xt1-support.md) and
[D008](../../DECISIONS.md).

`prioritymode` accepts `Camera` (1) or `USB` (2) and is Fujifilm's own host-handover
switch. It is listed among the decisive properties because if the dials turn out to be
authoritative, this is the only documented mechanism that could override them.

`capturemode` accepted values: `Single frame` (1), `Continuous low speed` (2),
`Continuous high speed` (3), `Self-timer` (4), `Mup Mirror up` (5).

**Ceiling note:** those five values do not cover the X-T1 drive dial's BKT, ADV,
multiple-exposure, panorama or movie positions. A working `capturemode` write is a
partial replacement for the DRIVE dial, not a full one.

## Other properties the driver exposes for Fuji

Relevant to Milestone 05 (extended control) and Milestone 06 (film recipes). All
**Unknown** until the camera is enumerated.

| gphoto2 key | PTP code | Writable per driver | Recipe-relevant |
|---|---|---|---|
| `shutterspeed` | `0xD219` / `0x500D` | yes | |
| `aperture` | `0xD218` | yes | |
| `filmsimulation` | `0xD001` | yes | ● |
| `imageformat` | `0xD018` `Quality` | yes | ● |
| `colortemperature` | `0xD017` | yes | ● |
| `colorspace` | `0xD00A` | yes | ● |
| `imagecomment` | `0xD100` | yes | |
| `copyright` | `0xD215` | yes | |
| `devicename` | `0xD20B` | yes | |
| `focuspoint` | `0xD347` | yes | |
| `zoompos` | `0xD170` | read only | |
| `lensname` | `0xD36D` | read only | |
| `shuttercounter` | `0xD310` | read only | |

## Properties with no gphoto2 config key, reachable only by direct PTP

These matter because they are the menu-backed counterparts of the damaged dials.
Reaching them needs raw PTP calls rather than the gphoto2 config layer.

| PTP code | Name | Why it matters |
|---|---|---|
| `0xD02A` | `FUJI_ExposureIndex` | **Fuji's own ISO property.** The named fallback if `0x500F` is advertised-but-read-only. gphoto2 exposes no key for it |
| `0xD222`/`0xD223` | `FUJI_SensitivityFineTune1/2` | ISO fine tune; both *injected* by the driver fixup |
| `0xD212` | `FUJI_CurrentState` | bulk state read — the obvious implementation for objective #3 |
| `0xD115`–`0xD117` | `FUJI_ISOAutoSetting1/2/3` | the AUTO1/2/3 ranges. Was the zero-hardware ISO route; **Disproved** by [F003](../../docs/findings/F003-dial-positions.md), since the dial does not report `A` |
| `0xD332`/`0xD333` | `FUJI_ISODialHn1/2` | the ISO dial `H` position's assigned value — likewise moot while the dial reports a fixed number |
| `0xD361` | `FUJI_SetFunctionButton` | Fn-button assignment. If the *menu* will not assign ISO to an Fn button, this is the remote route to the same thing |
| `0xD101` | `FUJI_SerialMode` | second DRIVE candidate alongside `0xD201` |
| `0xD14B` | `FUJI_ButtonsAndDials` | button/dial configuration — unexplored, potentially central |
| `0xD136` | `FUJI_FunctionLock` | — |
| `0xD230` | `FUJI_ForceMode` | undocumented; name suggests an override. Do not poke speculatively (see SAFETY rule) |
| `0xD2xx`/`0xD3xx` | ~200 further Fuji properties | enumerated in `ptp.h`, mostly unmapped |

The existence of `ISODialHn*` remains the structural finding worth remembering: Fujifilm's
firmware treats some dial positions as **pointers to menu-stored values**, not as values.
That is what *would* have made a zero-hardware fix possible — but Experiment 0 found this
camera's ISO dial reporting a fixed number rather than `A` or `H`, so none of those
pointers are in play. The architecture is real; this body is not sitting on it.

## Recording rules

1. A property is `Camera advertises? = yes` only on the strength of a successful
   **`GetDevicePropDesc`** for its code, cited to a `--debug` log path.
   **Appearing in `--list-config` is not sufficient and never will be, for this vendor:**
   libgphoto2 injects 60 property codes into every Fuji body's DeviceInfo, 44 of them
   observed on an X-T3 rather than this camera — see
   [F002 §5](../../docs/findings/F002-libgphoto2-xt1-support.md) and
   [D006](../../DECISIONS.md). `GetDevicePropDesc` additionally carries the camera's own
   `GetSet` flag, which is the only authoritative statement of read-only vs read-write, and
   it fails outright on a fabricated code — which is exactly the discrimination needed.
   If the camera supports opcode `0x902B` (`PTP_OC_FUJI_GetDeviceInfo`) the driver throws
   its fabricated list away and `--list-config` becomes trustworthy; record whether it does
   as the first row of the Identity table.
2. A property is `Write verified? = yes` only with the camera's display confirming it
   **and** matching EXIF from a frame taken afterwards.
3. `Honoured on camera?` and `Survives disconnect?` are separate columns on purpose. A
   setting that holds only while tethered is a real, usable result — it just changes the
   deliverable from "repaired camera" to "camera plus attached controller". Do not blur
   the two.
4. A refusal gets recorded as **Disproved** with the PTP response code, not left blank.
