# USB / PTP capability matrix — Fujifilm X-T1

The Milestone 01 deliverable. One row per property; a row is only allowed to claim
writability once a write has been verified on the camera's own display **and** in the
EXIF of a frame taken afterwards.

**State: no camera has been connected yet.** Every row below is driver-side evidence
from static source analysis ([F002](../../docs/findings/F002-libgphoto2-xt1-support.md)).
The `Camera advertises?` and `Write verified?` columns are the whole point of the matrix
and are entirely unfilled.

## Identity

| Item | Value | Confidence |
|---|---|---|
| libgphoto2 model string | `Fuji Fujifilm X-T1` | Confirmed |
| USB VID:PID | `04cb:02bf` | Confirmed (driver table) |
| Driver flags | `PTP_CAP \| PTP_CAP_PREVIEW` | Confirmed |
| Vendor extension | `PTP_VENDOR_FUJI` (`0x0E`) | Confirmed |
| Firmware version | directive says 5.52 — **unverified** | Unknown |
| Serial | — | Unknown |

## Decisive properties

| gphoto2 key | PTP code | Type | Driver setter | Camera advertises? | Read verified? | Write verified? | Honoured on camera? | Survives disconnect? |
|---|---|---|---|---|---|---|---|---|
| `iso` | `0x500F` `ExposureIndex` | INT32 | `_put_INT` | **Unknown** | — | — | — | — |
| `capturemode` | `0xD201` `FUJI_ReleaseMode` | UINT16 | `_put_Fuji_ReleaseMode` | **Unknown** | — | — | — | — |
| `prioritymode` | `0xD207` `FUJI_PriorityMode` | UINT16 | `_put_Fuji_PriorityMode` | **Unknown** | — | — | — | — |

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
| `0xD115`–`0xD117` | `FUJI_ISOAutoSetting1/2/3` | the AUTO1/2/3 ranges — the zero-hardware ISO route |
| `0xD332`/`0xD333` | `FUJI_ISODialHn1/2` | the ISO dial `H` position's assigned value |
| `0xD101` | `FUJI_SerialMode` | second DRIVE candidate alongside `0xD201` |
| `0xD14B` | `FUJI_ButtonsAndDials` | button/dial configuration — unexplored, potentially central |
| `0xD136` | `FUJI_FunctionLock` | — |
| `0xD230` | `FUJI_ForceMode` | undocumented; name suggests an override. Do not poke speculatively (see SAFETY rule) |
| `0xD2xx`/`0xD3xx` | ~200 further Fuji properties | enumerated in `ptp.h`, mostly unmapped |

The existence of `ISODialHn*` is the structural finding worth remembering: Fujifilm's
firmware treats some dial positions as **pointers to menu-stored values**, not as values.
That is what makes a zero-hardware partial fix possible at all.

## Recording rules

1. A property is `Camera advertises? = yes` only when it appears in this camera's
   `--list-config` output, with the log path cited.
2. A property is `Write verified? = yes` only with the camera's display confirming it
   **and** matching EXIF from a frame taken afterwards.
3. `Honoured on camera?` and `Survives disconnect?` are separate columns on purpose. A
   setting that holds only while tethered is a real, usable result — it just changes the
   deliverable from "repaired camera" to "camera plus attached controller". Do not blur
   the two.
4. A refusal gets recorded as **Disproved** with the PTP response code, not left blank.
