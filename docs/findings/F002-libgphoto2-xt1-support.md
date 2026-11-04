# F002 — libgphoto2 X-T1 support, and the `prioritymode` control-handover mechanism

- **Date:** 2026-11-04
- **Milestone:** 01 — camera communication discovery
- **Method:** static source analysis of libgphoto2 2.5.31 (`camlibs/ptp2`), plus
  `gphoto2 --list-cameras` / `--abilities` against the locally installed library.
  **No camera was connected.**

## Task

Before touching the camera, establish from the driver source what the USB/PTP channel
can offer an X-T1 at all, and specifically whether anything in the protocol addresses
the central risk: that the physical ISO and DRIVE dials are authoritative and will
override or revert a remote write.

## Hypothesis

Going in, the expectation recorded in the Phase 1 plan was pessimistic — that the X-T1
predates Fujifilm's real tethering era, that libgphoto2's write support for Fuji
configuration properties was doubtful, and that no host-takes-control mechanism existed.

## Results

### 1. The X-T1 is an explicitly supported model, with capture flags

`camlibs/ptp2/library.c:2633` in the 2.5.31 release:

```c
{"Fuji:Fujifilm X-T1",   0x04cb, 0x02bf, PTP_CAP|PTP_CAP_PREVIEW},
```

- USB IDs: **VID `0x04cb`, PID `0x02bf`**.
- `PTP_CAP` = the driver claims remote capture; `PTP_CAP_PREVIEW` = live preview.

For contrast, the sibling X-T10 one line below carries flags `0` — no capture claim:

```c
{"Fuji:Fujifilm X-T10",  0x04cb, 0x02c8, 0},
```

The X-T1 is therefore one of the *better*-supported Fuji bodies of its generation in
libgphoto2, not one of the worse. **This contradicts the pessimistic assumption in the
Phase 1 plan** and is the single best piece of news in Phase 1 so far.

Driver-reported abilities (`gphoto2 --camera "Fuji Fujifilm X-T1" --port usb: --abilities`):

```
USB support                      : yes
Capture choices                  : Image, Preview
Configuration support            : yes
File upload support              : yes
```

**Confidence: Confirmed** (that the driver makes these claims).
**Confidence that they work on this specific body at firmware 5.52: Unknown.**
`Configuration support: yes` is a per-*driver* flag, not a per-property guarantee, and
the properties the driver exposes are gated at runtime by `have_prop()` against what the
camera's own `DeviceInfo` advertises. A camera that does not advertise a property simply
will not show it in `--list-config`.

### 2. There is a documented host-takes-control mechanism: `prioritymode`

This is the finding that bears directly on the dial-authority question.
`camlibs/ptp2/config.c`, in `camera_prepare_capture()`:

```c
case PTP_VENDOR_FUJI:
    /* without the firmware update ... not an error... */
    if (!have_prop (camera, PTP_VENDOR_FUJI, PTP_DPC_FUJI_PriorityMode))
        return GP_OK;

    /* timelapse does:
     * d38c -> 1   (PC Mode)
     * d207 -> 2   (USB control)
     */
    propval.u16 = 0x0001;
    ptp_setdevicepropvalue (params, 0xd38c, &propval, PTP_DTC_UINT16);
    propval.u16 = 0x0002;
    ptp_setdevicepropvalue (params, PTP_DPC_FUJI_PriorityMode, &propval, PTP_DTC_UINT16);
```

And the value table (`config.c:1577`):

```c
static struct deviceproptableu16 fuji_prioritymode[] = {
    { N_("Camera"), 1, PTP_VENDOR_FUJI },
    { N_("USB"),    2, PTP_VENDOR_FUJI },
};
```

Fujifilm's own protocol has a two-state "who is in charge" switch —
**`prioritymode`: Camera (1) or USB (2)** — exposed as the gphoto2 config key
`prioritymode` (`PTP_DPC_FUJI_PriorityMode` = `0xD207`), with a working setter.

If the X-T1 advertises `0xD207`, then there is a vendor-sanctioned way to tell the
camera that the host, not the body, is authoritative. That is precisely the mechanism
the project needs, and it means the external-controller approach is not obviously
blocked by the dials.

Two caveats, both load-bearing:

- The source comment *"without the firmware update ... not an error"* means some Fuji
  bodies/firmware levels lack this property entirely. Whether firmware 5.52 on the X-T1
  has it is **Unknown** until Experiment 1.
- "USB priority" governing *capture* parameters does not necessarily mean it governs
  *dial-backed* parameters. A camera can honour a remote ISO while in USB priority and
  still snap back to the dial on disconnect — or refuse ISO specifically because the dial
  is a hardware position rather than a stored setting. **Unknown**, and it is exactly what
  Experiment 3 tests.

**Confidence: Confirmed** that the mechanism exists in the protocol and the driver.
**Inferred** that it is the relevant lever for dial authority.
**Unknown** whether this body exposes it or whether it covers ISO/DRIVE.

### 3. ISO and DRIVE both have named config keys with write paths

From the Fuji section of the `config.c` property table:

| Objective | gphoto2 config key | PTP property | Type | Setter present? |
|---|---|---|---|---|
| **#1 ISO** | `iso` | `PTP_DPC_ExposureIndex` (`0x500F`, standard PTP) | `INT32` | yes — `_put_INT` |
| **#2 DRIVE** | `capturemode` | `PTP_DPC_FUJI_ReleaseMode` (`0xD201`) | `UINT16` | yes — `_put_Fuji_ReleaseMode` |
| control handover | `prioritymode` | `PTP_DPC_FUJI_PriorityMode` (`0xD207`) | `UINT16` | yes — `_put_Fuji_PriorityMode` |

Note that ISO uses the **standard** PTP `ExposureIndex` code, not a Fuji vendor code.
That is mildly encouraging: it is the most widely implemented property in all of PTP.

DRIVE mode values the driver will accept (`config.c:1546`):

```c
{ "Single frame",           1 },
{ "Continuous low speed",   2 },
{ "Continuous high speed",  3 },
{ "Self-timer",             4 },
{ "Mup Mirror up",          5 },
```

This covers S / CL / CH / self-timer. The X-T1's physical drive dial has more positions
than this (BKT, ADV, multiple exposure, panorama, movie), so even a fully working
`capturemode` write would be a **partial** replacement for the DRIVE dial, not a complete
one. Worth knowing before it becomes a disappointment.

**Confidence: Confirmed** (the keys, codes and value tables are as quoted).
**Unknown** whether this camera advertises `0x500F` and `0xD201`.

### 4. Two additional zero-hardware levers, found in the property list

`camlibs/ptp2/ptp.h` defines Fuji vendor properties that mirror the X-T1's
menu-configurable dial positions:

```c
#define PTP_DPC_FUJI_ISOAutoSetting1   0xD115   /* AUTO1 */
#define PTP_DPC_FUJI_ISOAutoSetting2   0xD116   /* AUTO2 */
#define PTP_DPC_FUJI_ISOAutoSetting3   0xD117   /* AUTO3 */
#define PTP_DPC_FUJI_ISODialHn1        0xD332   /* ISO dial "H" assignment */
#define PTP_DPC_FUJI_ISODialHn2        0xD333
```

The existence of `ISODialHn*` is itself informative: it confirms that Fujifilm's
architecture treats certain **dial positions as pointers to menu-stored values** rather
than as the values themselves. That is the architectural basis for the zero-hardware
partial fix flagged in the Phase 1 plan:

- If the dead ISO dial physically reports **`A`**, Auto-ISO is active and its range is
  set from the rear menu (undamaged) — usable ISO control, no hardware.
- If it reports **`H`**, the H value is menu-assignable — a single selectable ISO.

These properties are not exposed as gphoto2 config keys, so reaching them over USB would
need direct PTP calls. But reaching them **through the camera's own rear-button menu**
needs nothing at all. Hence Experiment 0 runs first.

**Confidence: Confirmed** that the property codes exist.
**Inferred** that they correspond to the X-T1's AUTO1/2/3 and ISO-dial-H menu items.
**Unknown** which position each dead dial actually reports — Experiment 0.

## Evidence

- `camlibs/ptp2/library.c:2633`, `camlibs/ptp2/config.c:488–520, 1546–1581, 10856, 10988`,
  `camlibs/ptp2/ptp.h:2717–2940`, all at tag `libgphoto2-2_5_31-release`.
- Local `gphoto2 2.5.28` CLI against `libgphoto2 2.5.31` — see
  [F001](F001-host-environment.md) for how that was obtained without root.
- Source copies retained under `protocol/usb-ptp/` for offline reference.

## Limitations

Everything here is **static source analysis**. Not one byte has been exchanged with the
camera. The driver's claims, the property codes and the value tables are facts about
libgphoto2; they are not yet facts about this X-T1. Specifically unresolved:

1. Does this body, at its actual firmware level, advertise `0xD207` (prioritymode),
   `0x500F` (ISO) and `0xD201` (release mode)?
2. Does a successful ISO write survive — on the camera's own display, and on re-read?
3. Does it survive a USB disconnect, or does the dial reassert on unplug? (Matters a lot:
   a setting that only holds while tethered still serves the project, but it changes the
   product from "repaired camera" to "camera that needs the controller attached".)
4. Does the camera need to be in a particular PC-connection mode for the full property
   set to appear? Near-certainly yes, and the menu to change it is on the undamaged rear
   controls.

## Next action

Experiment 0 (dial positions, user's hands) and Experiment 1 (`--auto-detect`,
`--summary`, `--list-config` with the camera tethered). Protocol in
[`docs/EXPERIMENTS.md`](../EXPERIMENTS.md).
