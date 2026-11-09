# USB / PTP capability matrix — Fujifilm X-T1

The Milestone 01 deliverable. One row per property; a row is only allowed to claim
writability once a write has been verified in the **EXIF of a frame the camera took
afterwards**.

**State: COMPLETE for the USB channel in `PC SHOOT FIXED` mode.** The central question is
answered — **ISO can be set over USB PTP on stock firmware and the camera exposes frames
at the written value.** See [F005](../../docs/findings/F005-iso-write-confirmed.md).

Per [D009](../../DECISIONS.md) rule 1 every row is scoped to a recorded camera-side USB
mode. The two modes are not variations of each other; they are different cameras as far as
PTP is concerned.

| | Properties the camera advertises | Image capture | Source |
|---|---|---|---|
| `MTP(PTP)` | **4** | no | [F004](../../docs/findings/F004-usb-enumeration-mtp-mode.md) |
| `PC SHOOT FIXED` | **168** | **yes** | [F005](../../docs/findings/F005-iso-write-confirmed.md) |

Everything below is `PC SHOOT FIXED` unless stated. For the `MTP(PTP)` property set, see
[F004](../../docs/findings/F004-usb-enumeration-mtp-mode.md); it has no bearing on
control.

## Identity — verified from the camera

| Item | Value | Confidence |
|---|---|---|
| Manufacturer / model | `FUJIFILM` / `X-T1` | **Confirmed — camera's own DeviceInfo** |
| **Firmware version** | **`5.52`** — the directive's number is correct | **Confirmed — camera's own DeviceInfo** |
| Firmware version, as a property | `0xD153` = `1362` | **Confirmed** |
| Serial | `59333130303415111953B03021E39A` | **Confirmed** |
| USB VID:PID | `04cb:02bf` | **Confirmed — `lsusb`** |
| libgphoto2 model match | `Fuji Fujifilm X-T1`, the capture-flagged entry | **Confirmed — `--auto-detect`** |
| Driver flags | `PTP_CAP \| PTP_CAP_PREVIEW` | Confirmed (driver table) |
| Vendor extension | `0x0000000e` `PTP_VENDOR_FUJI`, v100, `fujifilm.co.jp: 1.0;` | **Confirmed** |
| Supports `0x902B` `FUJI_GetDeviceInfo`? | **No**, in either mode | **Confirmed** |
| `0x1016 SetDevicePropValue` advertised? | **Yes**, in both modes | **Confirmed** |
| `0x100E InitiateCapture` advertised? | **Yes** in `PC SHOOT FIXED`, no in MTP | **Confirmed** |
| Device capabilities | `Generic Image Capture, Open Capture, No vendor specific capture` | **Confirmed** |
| Remote capture works end to end? | **Yes** — four frames captured and downloaded | **Confirmed** |
| PC connection mode to use | **`PC SHOOT FIXED`** | **Confirmed — it is the difference between 4 and 168 properties** |

## The decisive properties

Ordered by [D007](../../DECISIONS.md)'s revised objective ranking.

| gphoto2 key | PTP code | Camera advertises? | `GetSet` | Write accepted? | **Honoured in EXIF?** | Survives session end? | Verdict |
|---|---|---|---|---|---|---|---|
| `iso` | `0x500F` `ExposureIndex` | **yes** | **read-write** | **yes** | **YES — `400` and `200`, two separate frames** | **no** — reverts to `1600` | **Confirmed, session-scoped** |
| `shutterspeed` | `0x500D` `ExposureTime` | **no** (hidden, works anyway) | **read-write** | **yes** | **YES — `1/500`** | not tested | **Confirmed** |
| `expprogram` | `0x500E` `ExposureProgramMode` | **yes** | **read-write** | **yes** — `M`, `A`, `S` landed. Enumeration is **dynamic**: 1 member on 6 Nov, 4 (`M`/`A`/`S`/`Action`) on 7 Nov | **YES — `Manual`** | not tested | **Confirmed** for `M`/`A`/`S` |
| `prioritymode` | `0xD207` `FUJI_PriorityMode` | **yes** | **read-write** | **yes** | n/a | holds at `USB` | **Confirmed — and already `USB` on entry** |
| `capturemode` (DRIVE) | `0xD201` `FUJI_ReleaseMode` | **yes** | **read-write** | **NEVER ASKED** — 10 attempts, 0 `0x1016` sent; libgphoto2 aborted host-side | — | — | **Unknown** (D043, **D049**, F020) |
| — | `0xD219` `FUJI_ShutterSpeed` | **yes** | **rejects `GetDevicePropDesc` `0x200A`** | — | — | — | **Disproved** — unusable; `0x500D` is the working route |
| — | `0xD02A` `FUJI_ExposureIndex` | **no** | — | — | — | — | moot; `0x500F` works |
| — | `0xD38C` *PC Mode* | **no** (hidden, readable) | read-write | not attempted | — | — | unnecessary — `PC SHOOT FIXED` asserts handover itself |

### ISO — the answer to objective #1

`0x500F` accepted enumeration, as reported by the camera:

```
200 250 320 400 500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400 4294967295
```

`4294967295` = `0xFFFFFFFF` = **Auto**. Writing it made the camera meter ISO 800 by
itself — so Auto-ISO is reachable over PTP even though
[D005](../../DECISIONS.md) disproved it through the camera's own menu. The AUTO1/2/3
*ranges* (`0xD115`–`0xD117`) are advertised but reject `GetDevicePropDesc` with `0x200A`,
so the bounds are fixed at whatever the camera has stored.

`Survives session end? = no` is a real constraint, not a failure: it makes the deliverable
**"camera plus attached controller"** rather than "repaired camera", exactly as recording
rule 3 anticipated.

### DRIVE — the answer to objective #2, over this property

The camera returns `0xD201` as read-write with an enumeration of **one** member. Writes of
`Single Shot`, `Continuous Low Speed`, `Burst`, `1`, `2` and `3` were all refused with the
value unchanged. The refusal is well-formed — the camera is declaring one legal release
mode, not losing a fight with the dial.

libgphoto2 labels the single value `Self-timer` (`0xD201 = 4` through its
`fuji_releasemode` table). The physical dial is at **S**, `Pre-Capture Delay` is `0.0s`,
and both captures fired instantly with no delay — so the label is probably a mis-mapping
for this body and the value means single-frame. Observed, not Confirmed.

**Correction, 2026-11-06 ([D043](../../DECISIONS.md), F015): the enumeration is dynamic,
so "one legal member" is not a verdict.** `expprogram` took `M`, `A` and `S` on
2026-11-05 — three accepted values, Confirmed above — and on 2026-11-06 enumerated
exactly **one** (`M`). `focusmode` and `capturemode` did the same in that session. These
properties report what the body will accept *right now*, mirroring its current physical
or derived state. The DRIVE refusals above really happened, but a one-member enumeration
is evidence about the camera's state at the time, not about the property's reachability.
Objective #2 is therefore **Unknown**, not Disproved.

**Second correction, 2026-11-07 ([D049](../../DECISIONS.md),
[F020](../../docs/findings/F020-drive-refusal-was-host-side.md)): "the camera is declaring
one legal release mode, not losing a fight with the dial" is withdrawn — the camera was
never asked.** A debug trace of four further attempts contains **zero**
`0x1016 SetDevicePropValue` requests for `0xD201`. libgphoto2 fetched the enumeration with
`0x1014`, failed to find the requested value in its own copy of that list
(`_put_Genericu16Table [config.c:874]: failed to find value Single in list`), and aborted
host-side. The printed `Failed to set new configuration value …` names neither machine.

So **no DRIVE write has ever reached this camera.** The refusals are real events on *this
host*. Whether the body would accept a non-enumerated release mode is untested. The
`0x2019 PTP Device Busy` refusals elsewhere in this matrix are unaffected: `0x2019` is a
code the camera itself raised.

**Third correction, 2026-11-07
([F021](../../docs/findings/F021-no-cli-route-can-ask-the-camera-about-drive.md),
[D051](../../DECISIONS.md)): the two escape routes named above are closed, and the
sentence proposing them is withdrawn.** Checked against the installed sources rather than
assumed:

- **`--set-config-index`** validates the index against `gp_widget_count_choices` and then
  resolves it **back into the same choice string** (`actions.c:2023`, gphoto2 2.5.28).
  With a one-member enumeration only index 0 is legal, and index 0 is the current value.
  Same gate, different argument.
- **`/main/actions/opcode`** has no data-OUT phase. `_put_Generic_OPCode` calls
  `ptp_transaction(..., PTP_DP_GETDATA, ...)` under an explicit `/* FIXME: handle in
  data */` (`config.c:8409–8450`, libgphoto2 2.5.31). `0x1016` needs to *send* the value;
  there is nowhere to put it.

**So no gphoto2 route can put the DRIVE question to this camera.** That is also the full
explanation of F020: every CLI path into a RADIO property is gated on the camera-supplied
enumeration, and the single escape hatch is unimplemented in the required direction. A
direct PTP client issuing `0x1016` with a data-OUT phase remains possible — new code, not
a flag.

**Audit result, same date (D049 next action, F021 §3):** the host-side defect is
**confined to `capturemode`**. A mechanical sweep of every log on disk shows all four
unattributed refusals are DRIVE; every other refusal — `iso`, `prioritymode`,
`shutterspeed` — co-occurs with a camera-raised `0x2019`. No other verdict in this matrix
rests on an unattributed refusal. The sweep did find one *unsourced* clause, since
removed: the `expprogram` row claimed "`P` refused" with no log and no finding behind it
(F021 §4).

(Today's `capturedelay: 0,000s`
does independently corroborate the `Self-timer`-is-a-mis-mapping reading above.)

Remaining DRIVE routes: `0xD101 FUJI_SerialMode` is advertised but rejects
`GetDevicePropDesc`; `0x900C`/`0x900D`/`0x901D` are unidentified vendor operations. Both
need raw PTP. Per [D007](../../DECISIONS.md) DRIVE is last in priority — the dial is stuck
at the most useful position it could be stuck at.

## The film-recipe surface — Milestone 06's dependency, satisfied

All written in one invocation, all accepted, all taking visible effect in the resulting
frame's EXIF. Seven of the eight land on exactly the value written; see the noise-reduction
row.

| Parameter | PTP code | gphoto2 path | Written | EXIF of the frame | Matches? |
|---|---|---|---|---|---|
| Film simulation | `0xD001` | `filmsimulation` | `10` | `Film Mode: Classic Chrome` | yes |
| Highlight tone | `0xD320` | `/main/other/d320` | `-20` | `Highlight Tone: -2 (soft)` | yes |
| Shadow tone | `0xD321` | `/main/other/d321` | `+20` | `Shadow Tone: +2 (hard)` | yes |
| Colour | `0xD008` | `/main/other/d008` | `+10` | `Saturation: +1 (medium high)` | yes |
| Sharpness | `0x5015` | `/main/other/5015` | `+20` | `Sharpness: Hard` | yes |
| Noise reduction | `0xD01C` | `/main/other/d01c` | `0` | `Noise Reduction: +2 (strong)` | **no — scale unknown** |
| Dynamic range | `0xD007` | `/main/other/d007` | `400` | `Development Dynamic Range: 400` | yes |
| White balance | `0x5005` | `whitebalance` | `Daylight` | `White Balance: Daylight` | yes |

**Three implementation notes for Milestone 06:**

1. **Scale convention.** The wire values are the camera's internal scale: `±20` in steps
   of 10, displayed as `±2`. The recipe schema in the directive's §6 uses UI values
   (`"highlight": 1`), so the bridge must multiply by 10.
2. **`0xD01C` is not on that scale, and must not be assumed onto it.** Writing `0`
   produced `+2 (strong)`, where steps-of-10 predicts `0 (normal)`. The write is real —
   NR was `0 (normal)` in the four preceding frames and `+2 (strong)` only after this
   write — so the property works; its value mapping is simply not known. Enumerate
   `GetDevicePropDesc` on `0xD01C` before the recipe layer is implemented, or a recipe
   asking for low NR will get high NR with no error to warn anyone.
3. **Six of the eight have no named config key** and must be addressed as
   `/main/other/<code>`. Writing an invented name — `highlighttone=`, `shadowtone=`,
   `colormode=`, `noisereduction=` — produces `*** Error ***` with nothing to distinguish
   a bad key name from a camera refusal. This is a live false-negative trap for anyone
   extending the matrix; use the raw paths.

Film simulation accepted values, **verbatim** —
`exp-19-baseline-20261106-231749/02-listall.txt:137`: `PROVIA/Standard`, `Velvia/Vivid`,
`ASTIA/Soft`, `PRO Neg.Hi`, `PRO Neg.Std`, `Black & White`, `Black & White+Ye Filter`,
`Black & White+R Filter`, `Black & White+G Filter`, `Sepia`, `Classic Chrome`.
Colour temperature: 31 values, 2500 K–10000 K.

> **Corrected 2026-11-08 (`D064`).** The three filter members were listed here as
> `+Ye Filter` / `+R Filter` / `+G Filter`. The camera prints one choice string with no
> space around the `+`. That abbreviation was then copied out of this file into `mock.py`,
> where it would have refused the camera's **real** value host-side as *"not in the
> enumeration the camera offered"* — a refusal invented by the host for a value the camera
> accepts. A value in this file is the camera's own vocabulary and must not be tidied.

**The other six parameters' accepted values**, needed by the recipe layer and not
previously recorded here. Same log:

| parameter | widget | accepted |
|---|---|---|
| `HighLightTone` `0xD320` | RANGE | `-20 … 20` step `10` — five positions, displayed −2…+2 |
| `ShadowTone` `0xD321` | RANGE | `-20 … 20` step `10` |
| `ColorMode` `0xD008` | RANGE | `-20 … 20` step `10` |
| `Sharpness` `0x5015` | RANGE | `-20 … 20` step `10` |
| `DRangeMode` `0xD007` | MENU | `65535` (`0xFFFF`, DR AUTO), `100`, `200`, `400`. **No DR800 on this body.** |
| `NoiseReduction` `0xD01C` | MENU | `0`, `4096`, `8192`, `12288`, `16384` — steps of 4096, which is why item 2 above stands |
| `WhiteBalance` `0x5005` | RADIO | 12 values, incl. `Automatic` (**not** `Auto`) and one the driver cannot name: `Unknown value 0008` |

The four RANGE rows matter beyond documentation. A `RANGE` property has **no choice list**,
so any host validation of the form *is this value among the choices* passes for every value
whatsoever — see `D066`.

## Every property the camera will answer for — 78 of them

`GetDevicePropDesc` succeeded on all of these; the `Access` column is the camera's own
`GetSet` flag, which is the only authority (recording rule 1). `Adv.` records whether the
camera listed the code in its own DeviceInfo — see the §"DeviceInfo is unreliable" note
below for why `no` does not mean unusable.

| PTP code | Name | Access | Adv. |
|---|---|---|---|
| `0x5003` | Image Size | readwrite | yes |
| `0x5005` | White Balance | readwrite | yes |
| `0x5007` | F-Number | readwrite | **no** |
| `0x500a` | Focus Mode | readwrite | yes |
| `0x500b` | Exposure Metering Mode | readwrite | yes |
| `0x500d` | **Exposure Time** | readwrite | **no** |
| `0x500e` | **Exposure Program Mode** | readwrite | yes |
| `0x500f` | **Exposure Index (ISO)** | readwrite | yes |
| `0x5011` | Date & Time | readwrite | yes |
| `0x5012` | Pre-Capture Delay | readwrite | yes |
| `0x5015` | Sharpness | readwrite | yes |
| `0x501c` | Focus Metering Mode | readwrite | yes |
| `0xd001` | Film Simulation | readwrite | yes |
| `0xd007` | DRangeMode | readwrite | yes |
| `0xd008` | ColorMode | readwrite | yes |
| `0xd00a` | ColorSpace | readwrite | yes |
| `0xd00b` | WhitebalanceTune1 | readwrite | yes |
| `0xd00c` | WhitebalanceTune2 | readwrite | yes |
| `0xd017` | Color Temperature | readwrite | yes |
| `0xd018` | Quality | readwrite | yes |
| `0xd01c` | NoiseReduction | readwrite | yes |
| `0xd020` | FaceDetectionMode | readwrite | **no** |
| `0xd100` | Comment | readwrite | yes |
| `0xd103` | PreviewTime | readwrite | yes |
| `0xd106` | FrameGuideMode | readwrite | yes |
| `0xd108` | AutoImageRotation | readwrite | yes |
| `0xd10a` | ShutterPriorityMode1 | readwrite | yes |
| `0xd10b` | ShutterPriorityMode2 | readwrite | yes |
| `0xd112` | AFIlluminator | readwrite | yes |
| `0xd113` | Beep | readwrite | yes |
| `0xd136` | FunctionLock | readwrite | yes |
| `0xd145` | Password | readwrite | yes |
| `0xd153` | FirmwareVersion | read only | yes |
| `0xd154` | ShotCount | read only | yes |
| `0xd155` | ShutterExchangeCount | read only | yes |
| `0xd157` | WorldClock | readwrite | yes |
| `0xd158` | TimeDifference1 | readwrite | yes |
| `0xd159` | TimeDifference2 | readwrite | yes |
| `0xd15a` | Language | readwrite | yes |
| `0xd15b` | FrameNumberSequence | readwrite | yes |
| `0xd15d` | **SetUSBMode** | readwrite | yes |
| `0xd170` | LensZoomPos | read only | **no** |
| `0xd173` | LiveViewImageQuality | readwrite | **no** |
| `0xd174` | LiveViewImageSize | readwrite | **no** |
| `0xd201` | **ReleaseMode (DRIVE)** | readwrite | yes |
| `0xd207` | **PriorityMode** | readwrite | yes |
| `0xd208` | *unidentified* — enum `[260,512,4,772]` | readwrite | yes |
| `0xd209` | AFStatus | read only | yes |
| `0xd20b` | DeviceName | readwrite | yes |
| `0xd20c` | MediaRecord | readwrite | yes |
| `0xd20d` | MediaCapacity | read only | yes |
| `0xd20e` | FreeSDRAMImages | read only | yes |
| `0xd211` | MediaStatus | read only | yes |
| `0xd215` | Copyright | readwrite | yes |
| `0xd216` | Copyright2 | readwrite | yes |
| `0xd21c` | *unidentified* — enum `0–11` | readwrite | **no** |
| `0xd310` | TotalShotCount | read only | **no** |
| `0xd320` | **HighLightTone** | readwrite | **no** |
| `0xd321` | **ShadowTone** | readwrite | **no** |
| `0xd33f` | ViewMode1 | readwrite | **no** |
| `0xd346` | LensISSwitch | readwrite | **no** |
| `0xd34a` | InstantAFMode | readwrite | **no** |
| `0xd34b` | PreAFMode | readwrite | **no** |
| `0xd34d` | LMOMode | readwrite | **no** |
| `0xd34e` | LockButtonMode | readwrite | **no** |
| `0xd351` | ISMode | readwrite | **no** |
| `0xd359` | ExposurePreview | readwrite | **no** |
| `0xd364` | CustomAutoPowerOff | readwrite | **no** |
| `0xd365` | FileNamePrefix1 | readwrite | **no** |
| `0xd366` | FileNamePrefix2 | readwrite | **no** |
| `0xd36a` | BatteryInfo1 | read only | **no** |
| `0xd36d` | LensNameAndSerial | read only | **no** |
| `0xd36f` | FunctionLockCategory1 | readwrite | **no** |
| `0xd370` | FunctionLockCategory2 | readwrite | **no** |
| `0xd375` | FrameGuideGridInfo1 | readwrite | **no** |
| `0xd376` | FrameGuideGridInfo2 | readwrite | **no** |
| `0xd38a` | LensUnknownData | read only | **no** |
| `0xd38c` | LensZoomPosCaps / *PC Mode* | readwrite | **no** |
| `0xd38d` | LensFNumberList | read only | **no** |
| `0xd38e` | LensFocalLengthList | read only | **no** |
| `0xd406` | SessionInitiatorInfo (MTP) | readwrite | yes |
| `0xd407` | PerceivedDeviceType (MTP) | read only | yes |

`readwrite` here means *the camera says so*. Only the rows marked **Honoured in EXIF** in
the decisive-properties and recipe tables above have had that claim tested. `0xD201`
DRIVE is the standing proof that `readwrite` and *writable* are different facts.

**Do not write `0xD15D SetUSBMode`.** It is the PC-connection-mode setting itself. A
write could drop the camera back into the 4-property storage profile mid-session, and
recovering means asking the operator to walk the camera menus again.

## DeviceInfo is unreliable in both directions

| | Count |
|---|---|
| Properties the camera advertises in its own DeviceInfo | 168 |
| …**rejected** by the camera's own `GetDevicePropDesc` with `0x200A` | **66** |
| Properties that answer `GetDevicePropDesc` successfully | 78 |
| …**not advertised** by the camera at all | **30** |

The camera over-reports by 66 and under-reports by 30. Three of the properties whose
writes were verified in EXIF — `0x500D` shutter speed, `0xD320` highlight tone, `0xD321`
shadow tone — are in the under-reported 30.

This is a partial correction to [D006](../../DECISIONS.md), which described libgphoto2's
60 injected Fuji property codes as "fabricated codes, not camera capabilities". In
`MTP(PTP)` mode that was exactly right — all 60 were rejected. In `PC SHOOT FIXED`
**half of them are real capabilities the camera declines to advertise**. The injection
list is better understood as a *probe list* assembled from other Fuji bodies, which hits
about 50% on this one. D006's recording rule survives and is strengthened; only its
characterisation of the injected codes needed softening.

Notable advertised-but-rejected codes: `0x5001` BatteryLevel, `0x500C` FlashMode,
`0x5018`/`0x5019` Burst Number and Interval, `0xD115`–`0xD117` ISOAutoSetting1/2/3,
`0xD219` FUJI_ShutterSpeed, `0xD218` aperture, `0xD101` FUJI_SerialMode, `0xD14B`
FUJI_ButtonsAndDials, and the whole `0xD118`–`0xD134` block.

`0xD212 FUJI_CurrentState` — the obvious implementation for objective #3, bulk state read
— is advertised and returns `0x201B` rather than `0x200A`. A different error, which may
mean it needs a different access pattern. Worth one probe before objective #3 is designed
around per-property reads.

## Operations advertised in `PC SHOOT FIXED`

26, up from 24 in MTP mode. Standard PTP `0x1001`–`0x101C` including **`0x100E`
InitiateCapture** and **`0x101C` InitiateOpenCapture**; MTP object-property operations
`0x9801`–`0x9805`; and three unidentified vendor operations **`0x900C`, `0x900D`,
`0x901D`**, present in both modes and never probed. Identifying those needs
`/main/actions/opcode`, which sends arbitrary PTP opcodes — a named experiment under
safety rule 10, not an opportunistic probe.

`0x902B FUJI_GetDeviceInfo` is absent, so libgphoto2 never discards its injected list.
That is why the two-directional unreliability above applies at all.

## File operations — the replacement for the dead album and delete buttons

Added 2026-11-07 after the owner reported the **album (playback) and delete buttons are
also dead** ([F022](../../docs/findings/F022-wider-damage-map-and-the-disconnect-state.md)).
These are not properties, so they were never in this matrix; they are now objective-bearing.

Both lines are from the camera's own `DeviceInfo`, not from the driver's injected list:

| mode | capability line | storage described as | confidence |
|---|---|---|---|
| `MTP(PTP)` | `File Download, File Deletion, File Upload` | **`External Memory`** — the SD card | **Confirmed** (advertised) |
| `PC SHOOT FIXED` | `File Download, File Deletion, No File Upload` | **`Still`** | **Confirmed** (advertised) |

| operation | status |
|---|---|
| **Download** | **Confirmed exercised** — every proof frame in F005/F016 arrived this way |
| **Deletion** | **Confirmed exercised 9 Nov 2026** on tether storage — one owner-nominated object in `Still`, `0x100B` traced on the wire and accepted, folder empty afterwards, actuation counter unmoved ([F039](../../docs/findings/F039-deleteobject-works-and-the-trace-proves-it.md)). Note the correction there: `--capture-image-and-download` has deleted implicitly since 4 Nov, so "never exercised" was wrong — the *explicit, verified* deletion is what was new. Destructive; still gate it, and only against a frame the owner nominates |
| **Deletion of card-resident objects from a *tethered* session** | **Unknown** — tether storage is `Still`, not `External Memory`, and `F039` did not reach the card. This is the version the accessory needs |
| Review/delete on a host via `MTP(PTP)` + file manager | **Inferred available today** — capability and storage both advertised, and the host already auto-mounts the volume ([D012](../../DECISIONS.md)). Untried by the owner |

The storage-description difference is the load-bearing detail: the desk workflow and the
field workflow may not use the same mode, and only the desk one is cheap.

## Recording rules

1. A property is `Camera advertises? = yes` only on the strength of a successful
   **`GetDevicePropDesc`** for its code, cited to a `--debug` log path. Appearing in
   `--list-config` is not sufficient, and **neither is appearing in the camera's own
   DeviceInfo** — 66 advertised codes are rejected and 30 unadvertised ones work.
   `GetDevicePropDesc` carries the camera's `GetSet` flag, the only authoritative
   statement of read-only vs read-write, and it fails on codes the camera will not serve.
2. A property is `Write verified? = yes` only with **matching EXIF from a frame taken
   afterwards**. A read-back inside the same session is not sufficient: the ISO write
   read back `400` and a fresh session read `1600`, and only the EXIF distinguished
   "honoured" from "cached".
3. `Honoured in EXIF?` and `Survives session end?` are separate columns on purpose. ISO
   is `yes` / `no` — a real, usable result that makes the deliverable "camera plus
   attached controller" rather than "repaired camera". Do not blur the two.
4. A refusal gets recorded as **Disproved** with the PTP response code, not left blank.
5. When a write fails, check the **config key name** before concluding anything about the
   camera. Six recipe properties have no named key and only answer to
   `/main/other/<code>`; a wrong name and a camera refusal look identical.

## Open, for the record

- **Does the camera's own shutter button honour a host-written ISO?** Every frame here was
  host-triggered. This decides whether the end product is a usable camera or a tethering
  appliance. Costs one shutter press.
- **What does the camera's display show after a host write?** Nobody has looked.
- **Does the value survive unplug/replug?** Needs a hand on the cable.
- **Why did `0x500F` read `6400` at 22:17:29 and `1600` at 22:18:26** with no write
  issued? Unexplained. It determines what the controller should display as current ISO.
- **Wi-Fi** — untouched, and now a lower priority than when it was the parallel channel.
