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

### 4b. `prioritymode` is only set around a **capture**, and it is reset afterwards

Operationally critical, and easy to get wrong. The `prioritymode = USB` handover from §2
is not something libgphoto2 does when you connect, or when you set a property. It lives in
`camera_prepare_capture()` (`config.c:496–513`) and is undone in
`camera_unprepare_capture()` (`config.c:623–631`):

```c
/* camera_prepare_capture, PTP_VENDOR_FUJI */
/* without the firmware update ... not an error... */
if (!have_prop (camera, PTP_VENDOR_FUJI, PTP_DPC_FUJI_PriorityMode))
        return GP_OK;
/* timelapse does:  d38c -> 1 (PC Mode) ;  d207 -> 2 (USB control) */
propval.u16 = 0x0001;  ptp_setdevicepropvalue (params, 0xd38c, ...);   /* PC Mode  */
propval.u16 = 0x0002;  ptp_setdevicepropvalue (params, PTP_DPC_FUJI_PriorityMode, ...);

/* camera_unprepare_capture, PTP_VENDOR_FUJI */
propval.u16 = 0x0001;  ptp_setdevicepropvalue (params, PTP_DPC_FUJI_PriorityMode, ...);
```

Three consequences for Experiment 3:

1. **A bare `gphoto2 --set-config iso=1600` never hands over control.** `--set-config`
   does not call `camera_prepare_capture`, so the write lands while the camera is still in
   `Camera` priority — precisely the condition under which the dials would be expected to
   win. A failure there would be a failure of the *invocation*, not of the camera, and
   would be easy to misread as "Disproved".
2. **The handover must happen in the same gphoto2 process.** PTP sessions do not outlive
   the invocation, so `prioritymode` and `iso` have to be set in one command line.
3. **The full sequence is two properties, not one:** `0xD38C` ← 1 (*"PC Mode"* — note
   `ptp.h` names `0xD38C` `FUJI_LensZoomPosCaps`, which is a straightforward naming
   collision in the header; the capture path treats it as PC Mode) **then** `0xD207` ← 2.
   `0xD38C` is one of the codes the driver injects unconditionally (§5), so it has no
   gphoto2 config key and may need raw PTP.

Also note the source comment *"without the firmware update ... not an error"*: on some
bodies `prioritymode` only appears after a Fujifilm firmware update. The directive's
target of firmware 5.52 is the last X-T1 release, which is the best case here, but it
remains unverified on this body.

**Confidence: Confirmed** (source). Recorded as [D008](../../DECISIONS.md).

### 5. Correction: `--list-config` is **not** this camera's answer

This supersedes the methodology assumed in the first revision of this finding, in
`docs/EXPERIMENTS.md` (Experiment 2) and in recording rule 1 of the capability matrix. All
three said, in effect, *"libgphoto2 gates each property on the camera's own DeviceInfo, so
`--list-config` is the camera's answer, not the driver's."* **For Fuji that is false**, and
believing it would have produced a capability matrix full of properties this body never
claimed to support.

`camlibs/ptp2/library.c:399–461` — on **every** Fuji body, regardless of model, the driver
appends 60 property codes to the DeviceInfo it just read from the camera:

```c
if (di->VendorExtensionID == PTP_VENDOR_FUJI) {
    C_MEM (di->DevicePropertiesSupported = realloc(..., len + 60));
    di->DevicePropertiesSupported[len+0]  = PTP_DPC_ExposureTime;
    di->DevicePropertiesSupported[len+1]  = PTP_DPC_FNumber;
    di->DevicePropertiesSupported[len+2]  = 0xd38c;  /* PC Mode */
    ...
    di->DevicePropertiesSupported[len+11] = PTP_DPC_FUJI_ForceMode; /* on xt3 set by webcam app to 1 */
    ...                                              /* 44 more marked "seen on xt3" */
    di->DevicePropertiesSupported_len += 60;
```

Forty-four of those sixty carry the comment `/* seen on xt3 */`. They were observed on an
**X-T3** — a 2018 body, two generations after the X-T1 — and are injected unconditionally.
So a property appearing in `--list-config` on this camera may mean nothing more than *an
X-T3 once had it*.

**There is an escape hatch, and whether it applies decides how much work the matrix is:**

```c
if (ptp_operation_issupported(&camera->pl->params, PTP_OC_FUJI_GetDeviceInfo)) {
    C_PTP (ptp_fuji_getdeviceinfo (params, &props, &numprops));
    free (di->DevicePropertiesSupported);
    di->DevicePropertiesSupported     = props;      /* fabricated list DISCARDED */
    di->DevicePropertiesSupported_len = numprops;
}
```

`PTP_OC_FUJI_GetDeviceInfo` is opcode **`0x902B`**. If this body supports it, the injected
list is thrown away and replaced with the camera's real one — and `--list-config` becomes
trustworthy after all. If it does not, every row has to be qualified.

**So the first question Experiment 2 must answer is no longer "what does `--list-config`
show" but "does this camera support opcode `0x902B`?"** That is readable from
`--abilities` / the `--debug` log's operations list, both of which the discovery script now
captures.

**The honest source of truth, in descending order:**

1. **`GetDevicePropDesc` per property**, from the `--debug` log. Carries the `GetSet`
   flag — the camera's own statement of whether a property is read-only or read-write —
   plus the real allowed-value form (enum list or range). A fabricated property code
   fails this call outright, which is exactly the discrimination needed.
2. **The raw `GetDeviceInfo` response** in the `--debug` log, read *before* the driver's
   fixup is applied.
3. `--list-config` — a *candidate* list only, for Fuji.

**Confidence: Confirmed** (source, read directly). Recorded as
[D006](../../DECISIONS.md), and the capability matrix's recording rule 1 has been
rewritten accordingly.

### 6. Properties relevant to the newly-discovered stuck Av mode

[F003 §4](F003-dial-positions.md) found the camera stuck in aperture-priority, implying a
shutter-speed dial that will not report anything but `A`. That control was not in the
directive's objectives, so it was not researched. It is in better shape than expected:

| Need | gphoto2 key | PTP code | Datatype | Setter |
|---|---|---|---|---|
| shutter speed | `shutterspeed` | `0xD219` `FUJI_ShutterSpeed` | INT16 | `_put_Fuji_ShutterSpeed` |
| aperture | `aperture` | `0xD218` `FUJI_Aperture` | UINT16 | `_put_Fuji_Aperture` |

`config.c:10999, 11020`. Both are Fuji-specific properties with Fuji-specific setters —
not generic fallbacks. There are also dedicated step opcodes, which is how Fujifilm's own
software drives these: `PTP_OC_FUJI_SetShutterSpeed` `0x902C`, `PTP_OC_FUJI_SetAperture`
`0x902D`, `PTP_OC_FUJI_SetExposureCompensation` `0x902E` (`ptp.h:1003–1005`).

### 7. ISO fallbacks, if `0x500F` turns out to be read-only

§3 established that gphoto2 drives Fuji ISO through the **generic** `PTP_DPC_ExposureIndex`
`0x500F` with the generic `_put_INT` setter (`config.c:10856`). Worth knowing: Fujifilm
also defines its **own** ISO properties, and libgphoto2 has no config key for any of them.

| PTP code | Name | Note |
|---|---|---|
| `0xD02A` | `FUJI_ExposureIndex` | Fuji's own ISO property, entirely unexposed by gphoto2 |
| `0xD222`/`0xD223` | `FUJI_SensitivityFineTune1/2` | both injected by the driver's fixup (`/* seen on xt3 */`) |
| `0xD02B` | `FUJI_MovieISO` | movie-mode sensitivity |

If Experiment 3 finds `0x500F` advertised-but-read-only, this is the named next step
rather than a dead end: reach `0xD02A` by raw PTP, outside the gphoto2 config layer. Also
note `0xD212` `FUJI_CurrentState` — a bulk state read, which is the obvious implementation
for the directive's objective #3 (reliable camera-state reading).

**Confidence: Confirmed** that the codes exist and gphoto2 does not map them;
**Unknown** whether this body implements any of them.

## Evidence

- `camlibs/ptp2/library.c:399–461` (Fuji DeviceInfo fixup), `library.c:2633`,
  `camlibs/ptp2/config.c:488–520, 1546–1581, 10856, 10999, 11020, 10988`,
  `camlibs/ptp2/ptp.h:997–1009, 2717–2940`, all at tag `libgphoto2-2_5_31-release`.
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
