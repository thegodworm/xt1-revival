# F004 — First contact: USB enumeration of the X-T1

- **Date:** 2026-11-04
- **Milestone:** 01
- **Status:** **RUN.** Experiments 1 and 2 executed against the physical camera.
- **Protocol:** [`docs/EXPERIMENTS.md` → Experiments 1 and 2](../EXPERIMENTS.md)
- **Headline:** the camera was enumerated successfully and firmware **5.52 is now
  verified from the camera itself**. But the body answered in its **MTP storage
  profile**, advertising four device properties and no capture operation at all. This is
  the exact false-negative that [F002 §3](F002-libgphoto2-xt1-support.md) predicted and
  warned against. **No verdict on ISO writability can be drawn from this session** — the
  camera must be switched to `PC SHOOT FIXED` and re-enumerated.
- **Bonus:** [D006](../../DECISIONS.md) — libgphoto2's fabricated Fuji property list — is
  no longer an inference from source code. It is **Confirmed by observation**, with the
  camera itself rejecting all 60 fabricated codes.

## Task

Experiment 1: detect and identify the camera over USB. Experiment 2: enumerate what the
camera actually advertises, and establish whether `--list-config` can be trusted
(recording rule 1 / [D006](../../DECISIONS.md)).

## Hypothesis

From [F002](F002-libgphoto2-xt1-support.md), derived from libgphoto2 2.5.31 source:

- The X-T1 is in the driver table with `PTP_CAP | PTP_CAP_PREVIEW`, so capture-class
  operations were expected to be advertised.
- `iso` → `0x500F ExposureIndex`, `capturemode` → `0xD201 FUJI_ReleaseMode`,
  `prioritymode` → `0xD207 FUJI_PriorityMode`, `shutterspeed` → `0xD219` were expected to
  appear in the camera's DeviceInfo.
- Open question carried into this experiment: does the body support `0x902B`
  `FUJI_GetDeviceInfo`? If yes, libgphoto2 discards its fabricated property list and uses
  the camera's real one.

## Method

Host tooling per [D001](../../DECISIONS.md) (`gphoto2` 2.5.28 staged in
`~/.local/xt1-tools`, system `libgphoto2` 2.5.31). Camera connected by the owner over
USB; camera-side USB mode **not specified by the operator at connection time** — see
Limitations.

```
lsusb -d 04cb:
gphoto2 --auto-detect
gphoto2 --summary
env LANG=C gphoto2 --debug --debug-logfile=... --summary
gphoto2 --list-config
gphoto2 --get-config /main/other/{d303,d406,d407} /main/status/batterylevel
```

One host-side obstacle had to be cleared first: GNOME's `gvfs` auto-mounted the camera as
a storage volume, and its `gvfsd-gphoto2` backend held USB interface 0, so `--summary`
failed with `Could not claim the USB device` (`-53`). `gio mount -u` did not work against
either URI form. The backend daemon was terminated with `pkill -x gvfsd-gphoto2`, which
releases the interface and is reversible — `gvfs` respawns it on demand and nothing about
the desktop configuration was changed. Every subsequent camera command re-runs that
`pkill` first, because browsing the camera in a file manager re-takes the interface.

Logs: `protocol/usb-ptp/logs/exp01-summary.txt`,
`protocol/usb-ptp/logs/exp02-deviceinfo-debug.txt` (1747 lines),
`protocol/usb-ptp/logs/exp02-list-config-mtp.txt`.

## Results

### 1. Detection and identity — Experiment 1 passes

```
Bus 003 Device 006: ID 04cb:02bf Fuji Photo Film Co., Ltd USB PTP Camera

Model                          Port
----------------------------------------------------------
Fuji Fujifilm X-T1             usb:003,006
```

`04cb:02bf` matches the driver-table entry in `library.c:2633` exactly, and libgphoto2
resolves it to the capture-flagged `Fuji:Fujifilm X-T1` entry rather than a generic PTP
fallback. **Confirmed.**

From `--summary`, the camera's own `DeviceInfo` strings:

| Item | Value | Confidence |
|---|---|---|
| Manufacturer | `FUJIFILM` | Confirmed |
| Model | `X-T1` | Confirmed |
| **Firmware version** | **`5.52`** | **Confirmed — the directive's number is correct** |
| Serial | `59333130303415111953B03021E39A` | Confirmed |
| Vendor extension ID | ~~`0x0000000e`~~ → **`0x00000006`**, version 100 | **Corrected 2026-11-08** |
| Vendor extension description | `fujifilm.co.jp: 1.0;` | Confirmed |
| PTP standard version | 100 | Confirmed |
| Battery | `0x5001` = 3 of 3 | Observed — scale re-confirmed 8 Nov as `UINT8, range 0..3` (`D068`) |

> **Correction, 2026-11-08.** The vendor extension ID above was libgphoto2's
> **post-fixup** value. The camera's raw `DeviceInfo` bytes, read by a direct PTP client
> that does not go through libgphoto2 at all:
>
> ```
> 64 00        StandardVersion        = 100
> 06 00 00 00  VendorExtensionID      = 0x00000006   <- the camera's own value
> 64 00        VendorExtensionVersion = 100
> ```
>
> libgphoto2's debug prints the field twice, `0x00000006` before its Fuji fixup and
> `0x0000000e` after — the same before/after pair as the 4→64 property count this
> finding itself documents. See [F030](F030-direct-ptp-client.md).

Assumption 3 of the Phase 1 plan is discharged: the firmware version is no longer taken
on trust from the directive. The camera reports 5.52.

### 2. The camera advertises no capture capability whatsoever

```
Capture Formats:
Display Formats: JPEG, JFIF

Device Capabilities:
	File Download, File Deletion, File Upload
	No Image Capture, No Open Capture, No vendor specific capture
```

`Capture Formats` is **empty** and all three capture capabilities are negative. These
lines are derived from the camera's `OperationsSupported` array, not from the driver
table, so they are the camera's own answer.

### 3. `OperationsSupported` — the camera's complete operation list

Twenty-four operations, read from the debug log's pre-fixup `DeviceInfo` dump:

| Range | Operations |
|---|---|
| Standard PTP session/storage | `0x1001` GetDeviceInfo, `0x1002` OpenSession, `0x1003` CloseSession, `0x1004` GetStorageIDs, `0x1005` GetStorageInfo, `0x1006` GetNumObjects, `0x1007` GetObjectHandles, `0x1008` GetObjectInfo, `0x1009` GetObject, `0x100A` GetThumb, `0x100B` DeleteObject, `0x100C` SendObjectInfo, `0x100D` SendObject, `0x100F` FormatStore, `0x101B` GetPartialObject |
| Standard PTP property access | `0x1014` GetDevicePropDesc, `0x1015` GetDevicePropValue, **`0x1016` SetDevicePropValue** |
| Vendor, unidentified | `0x900C`, `0x900D`, `0x901D` |
| MTP object properties | `0x9801` GetObjectPropsSupported, `0x9802` GetObjectPropDesc, `0x9803` GetObjectPropValue, `0x9805` GetObjectPropList |

**Absent, and each absence matters:**

- `0x100E InitiateCapture` — no remote shutter release.
- `0x101C InitiateOpenCapture` — no bulb/open capture.
- **`0x902B FUJI_GetDeviceInfo` — absent.** The [D006](../../DECISIONS.md) escape hatch is
  closed in this mode: libgphoto2 cannot ask the camera for its real property list, so it
  falls back on its fabricated one.
- `0x902C`, `0x902D` — the Fuji step/setter opcodes that
  [F003 §4](F003-dial-positions.md) identified for shutter speed. Absent.
- `0x9207` and the rest of the Fuji capture family. Absent.

One encouraging detail inside a discouraging list: **`0x1016 SetDevicePropValue` is
advertised.** The camera is willing to accept property writes in principle. It simply is
not currently exposing any property worth writing.

### 4. `DevicePropertiesSupported` — four properties, none of them photographic

The camera's own pre-fixup list, in full:

| Code | Name | Access | Value |
|---|---|---|---|
| `0x5001` | BatteryLevel | read only | 3 (range 0–3) |
| `0xD303` | unidentified | read only | 1 |
| `0xD406` | `SessionInitiatorInfo` (MTP) | **readwrite** | `''` (empty) |
| `0xD407` | `PerceivedDeviceType` (MTP) | read only | 1 |

No `0x500F` ExposureIndex. No `0xD201` ReleaseMode. No `0xD207` PriorityMode. No `0xD219`
ShutterSpeed. **Every property F002 identified as decisive is absent**, and the only
writable property on the entire device is the MTP host-identification string.

### 5. This is the MTP storage profile, not the camera's only face

The signature is unambiguous. `0xD406 SessionInitiatorInfo` and `0xD407
PerceivedDeviceType` are Microsoft MTP device properties whose only purpose is MTP host
negotiation. Combined with the `0x9801`–`0x9805` MTP object-property operations,
`FormatStore`, `SendObject`, and a storage volume reporting `Access Capability: Read Only
with Object deletion` over a `Digital Camera Layout (DCIM)` filesystem, the body is
presenting itself as a **media storage device**.

This matches, point for point, the warning recorded in F002 §3 and repeated in the last
two reports: *`MTP(PTP)` would show a storage-oriented property set that looks exactly
like "remote control is impossible" but isn't.*

The camera owner's own answer to the Experiment 0 card enumerated the menu's options as
`MTP(PTP)`, `PC SHOOT AUTO`, `PC SHOOT FIXED`. `MTP(PTP)` is the X-T1's default. The
camera was connected without that menu being changed, so it answered in MTP mode.

Corroborating that the body can do better than this: libgphoto2's X-T1 entry carries
`PTP_CAP | PTP_CAP_PREVIEW`, flags that were added because someone's X-T1 *did* advertise
capture operations ([F002 §2](F002-libgphoto2-xt1-support.md)). The same body, same
firmware generation, in a different USB mode.

### 6. D006 is confirmed by observation, end to end

The debug log prints `DeviceInfo` twice — once as received, once after the Fuji fixup at
`library.c:399–461`. The difference is exactly the fabrication D006 described:

| | Properties |
|---|---|
| Camera's own list | **4** |
| After libgphoto2's Fuji fixup | **64** (4 real + 60 appended) |

And the camera then rejects every single appended code. `--summary` emits 60 consecutive
failures of the form:

```
Exposure Time(0x500d): error 200a on query.
F-Number(0x5007): error 200a on query.
HighLightTone(0xd320): error 200a on query.
...
```

with the debug log naming the response:

```
ptp_usb_getresp (0): PTP_OC 0x1014 receiving resp failed: PTP Device Prop Not Supported (0x200a)
```

`0x200A` is `PTP_RC_DeviceProp_NotSupported`, raised by `0x1014 GetDevicePropDesc` — the
precise authority D006 nominated for the capability matrix. The mechanism works as
designed: ask the camera per property, and fabricated codes fail loudly instead of
silently populating a matrix.

Among the 60 rejected codes are `GrainEffect` (`0xD023`) and `SetEyeAFMode` (`0xD024`) —
an X-T3-era film-simulation effect and an eye-detection AF mode, neither of which exists
on an X-T1. They are in the list because libgphoto2 appends them to every Fuji body
unconditionally, 44 of them commented `/* seen on xt3 */`. Had the matrix been filled
from `--list-config` output, it would have claimed the X-T1 supports features Fujifilm
shipped two generations later.

### 7. `--list-config` in this mode, and a correction to D006's framing

```
/main/actions/autofocusdrive      /main/status/deviceversion
/main/actions/opcode              /main/status/vendorextension
/main/status/serialnumber         /main/status/batterylevel
/main/status/manufacturer         /main/other/5001
/main/status/cameramodel          /main/other/d303
                                  /main/other/d406
                                  /main/other/d407
```

Twelve entries. No `iso`, no `capturemode`, no `prioritymode`, no `/main/imgsettings/*`
or `/main/capturesettings/*` subtree at all.

**Correction to how D006 was stated.** D006 implied `--list-config` would display the
fabricated properties and thereby mislead. In practice the config tree queries each
property while building itself and drops the ones that return `200a`, so it is
substantially self-cleaning — the 60 fabricated codes surface as `--summary` noise, not as
phantom config keys. D006's *conclusion* stands unchanged and is now Confirmed rather than
Inferred: the fixup is real, the codes are fabricated, and `GetDevicePropDesc` per property
is the right authority. But the specific failure mode it predicted for `--list-config` is
milder than described. Recorded rather than quietly amended.

`/main/actions/opcode` is worth noting for later: it sends arbitrary PTP opcodes, which is
the tool for identifying the unidentified vendor operations `0x900C`, `0x900D` and
`0x901D`. Not exercised in this session — sending unidentified opcodes at an undamaged
camera is a named experiment requiring the owner's presence under safety rule 10, not
something to do opportunistically.

## Evidence

- `protocol/usb-ptp/logs/exp01-summary.txt` — `--summary` output
- `protocol/usb-ptp/logs/exp02-deviceinfo-debug.txt` — full debug log; pre-fixup
  `DeviceInfo` at lines ~383–440, post-fixup at ~460–545
- `protocol/usb-ptp/logs/exp02-list-config-mtp.txt` — config tree in MTP mode
- libgphoto2 2.5.31 `camlibs/ptp2/library.c:399–461` (fixup), `:2633` (driver table)

## Confidence

| Claim | Confidence |
|---|---|
| Camera detected and identified as the capture-flagged X-T1 entry | **Confirmed** |
| Firmware 5.52, serial `5933…9A`, vendor extension `0x0E` | **Confirmed** |
| In this USB mode the camera advertises 24 operations and 4 properties | **Confirmed** |
| `0x902B`, `0x100E`, `0x902C`, `0x902D` are not advertised in this mode | **Confirmed** |
| `0x1016 SetDevicePropValue` is advertised | **Confirmed** |
| libgphoto2 fabricates 60 Fuji properties; camera rejects all with `0x200A` | **Confirmed** (was Inferred in D006) |
| The camera is in its `MTP(PTP)` storage mode | **Inferred** — strongly, from the MTP property/operation signature plus the storage volume; the operator did not state the menu setting |
| `PC SHOOT FIXED` will expose a different, shooting-oriented property set | **Unknown** — this is the next experiment, and the whole project turns on it |
| ISO is writable over USB | **Unknown.** Unchanged. This session contributes *nothing* to that question |

## Limitations

The single limitation dominates everything else: **the camera's USB mode was not
controlled.** The operator connected the camera and reported it as "in usb mode connected
to pc", which is true but underdetermined — the menu offers three. Enumerating a camera in
storage mode and concluding anything about remote control would be precisely the error
F002 §3 was written to prevent.

Consequently:

- The capability matrix's `Camera advertises?` column is filled **for MTP mode only**, and
  flagged as such. It is not the Milestone 01 deliverable.
- Experiment 3 (the ISO write) was **not attempted.** There is no ISO property to write to
  and no handover property to set first, so an attempt would have produced a failure with
  no diagnostic value — recordable only as *invocation failed* under
  [D008](../../DECISIONS.md) rule 3, never as *Disproved*.
- `0x900C`, `0x900D`, `0x901D` remain unidentified.
- Whether the PID changes between USB modes is unknown; `04cb:02bf` is what MTP mode
  presents.

## Next action

1. **Camera owner, one menu change:** `MENU → SET UP → CONNECTION SETTING → PC CONNECTION
   MODE → PC SHOOT FIXED`. The camera can stay plugged in; it may need a cable re-seat or
   power cycle to re-enumerate. This menu is on the rear controls, which are undamaged.
2. Re-run Experiments 1 and 2 unattended. Two minutes. The `OperationsSupported` and
   `DevicePropertiesSupported` lists from that session are the real Milestone 01 input.
3. Only then, Experiment 3 — and only if `0x500F` and `0xD207` actually appear.

If `PC SHOOT FIXED` produces the same four-property storage profile, that is a genuine and
decisive result: it would mean this body does not expose a tethering interface over USB at all,
and the Wi-Fi channel becomes the primary route rather than the parallel one.
