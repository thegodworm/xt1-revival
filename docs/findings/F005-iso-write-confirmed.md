# F005 — ISO can be set over USB PTP. Objective #1 is Confirmed.

- **Date:** 2026-11-04
- **Milestone:** 01
- **Status:** **RUN.** Experiments 2 (re-run in `PC SHOOT FIXED`), 3 and 4 executed
  against the physical camera, plus unplanned probes of exposure program, Auto-ISO and
  the film-recipe property group.
- **Protocol:** [`docs/EXPERIMENTS.md` → Experiments 2, 3, 4](../EXPERIMENTS.md)
- **Logs:** `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261104-221729.*`,
  `protocol/usb-ptp/logs/exp-03-20261104-221826/`
- **Headline:** **ISO was written over USB PTP and the camera exposed frames at the
  written value.** `ISO 400` and `ISO 200` were set from the host and both appear in the
  EXIF of frames the camera then took. Two for two, with no firmware modification.
  Objective #1 has a working route.
- **Also confirmed in the same session:** remote shutter release, remote shutter-speed
  selection, remote exposure-program selection (which addresses the stuck-Av problem),
  remote Auto-ISO, and the **entire film-recipe parameter set** — film simulation,
  highlight tone, shadow tone, colour, sharpness, noise reduction, dynamic range, white
  balance — all writable, all taking effect, all verified in EXIF. Seven of those eight
  land on exactly the value written; noise reduction takes effect on an unidentified
  scale (§7).
- **Disproved in the same session:** DRIVE mode. The camera advertises `0xD201` as
  read-write but offers exactly **one** legal value and refuses every other. Objective
  #2 has no route through this property.

## Task

Three questions, in priority order:

1. Does `PC SHOOT FIXED` expose the properties objective #1 needs? (Experiment 2 re-run —
   [F004](F004-usb-enumeration-mtp-mode.md) answered this only for `MTP(PTP)`.)
2. Can ISO be written, and is the written value *honoured* rather than merely accepted?
   (Experiment 3 — the central experiment of Phase 1.)
3. Can DRIVE mode be written? (Experiment 4.)

## Hypothesis

[D010](../../DECISIONS.md) had lowered the odds on question 2. Experiment 0b found three
separate camera-side paths to ISO all blocked — the dedicated dial, an Fn button, and the
`Q`-menu tile — which fits **ISO being a continuous derived read of the dial contacts**
with no stored value for any writer to write. The surviving counter-argument was narrow:
`0xD207 PriorityMode` exists so that a host can take authority during tethering, and the
question was reduced to *does the tethering code path read the dial at all*.

Expected outcome, stated before the run: **Unknown, leaning negative** — most likely a
write accepted with `0x2001 OK` and then reverted or ignored.

**That expectation was wrong, and wrong in the project's favour.** The tethering code
path does not read the dial.

## Method

Tooling as in [F001](F001-host-environment.md): user-local `gphoto2` 2.5.31 via
`tools/xt1-env.sh`, `gvfs` released before each call per [D012](../../DECISIONS.md).

Camera state: `MENU → SET UP → CONNECTION SETTING → PC CONNECTION MODE` set by the
operator to **`PC SHOOT FIXED`**, cable re-seated afterwards, mode label recorded per
[D009](../../DECISIONS.md) rule 1.

1. `tools/exp-02-mode-check.sh "PC SHOOT FIXED"` — read-only enumeration.
2. Read ISO three times in separate sessions to establish whether the value is stable.
3. Handover and write in **one** invocation per [D008](../../DECISIONS.md):
   `--set-config prioritymode=USB --set-config iso=400 --get-config iso`.
4. Re-read ISO in a fresh process.
5. **The decisive step:** write ISO and trigger a capture in one invocation, download the
   frame, read its EXIF. A property cache can fake a read-back. It cannot fake the EXIF
   of a frame the camera's own metering and sensor produced.
6. Repeat step 5 at a second, different ISO to rule out coincidence.
7. Experiment 4: attempt `capturemode` writes across all plausible values and labels.
8. Opportunistic probes within the same already-open, already-authorised session:
   exposure program, Auto-ISO, and the recipe property group.
9. Restore every touched property to its pre-experiment value and verify.

## Results

### 1. The mode is the whole story

| | Properties the camera advertises | `0x100E InitiateCapture` |
|---|---|---|
| `MTP(PTP)` ([F004](F004-usb-enumeration-mtp-mode.md)) | **4** | no |
| `PC SHOOT FIXED` | **168** | **yes** |

26 operations, up from 24, and the two added are `0x100E InitiateCapture` and
`0x101C InitiateOpenCapture`. `Device Capabilities` changed from `No Image Capture, No
Open Capture` to **`Generic Image Capture, Open Capture`**. Capture formats appeared.

All five decisive properties are present: `0x500F` ISO, `0xD207` PriorityMode, `0xD201`
ReleaseMode, `0xD219` ShutterSpeed, `0x100E` InitiateCapture. `0x902B
FUJI_GetDeviceInfo` is still absent.

One detail that mattered more than expected: **`0xD207 PriorityMode` already read `USB`
(2) before anything was written to it.** `PC SHOOT FIXED` asserts the handover itself.
[D008](../../DECISIONS.md)'s single-invocation discipline was therefore belt-and-braces
rather than load-bearing — but it was free, and it would have been load-bearing in
`PC SHOOT AUTO`.

### 2. ISO reads back the camera's real value

```
Label: ISO Speed
Readonly: 0
Type: RADIO
Current: 1600
Choice: 0 200 … Choice: 15 6400
Choice: 16 4294967295
```

Read-write per the camera's own `GetDevicePropDesc` `GetSet` flag — not the driver's
opinion. The enumeration is the X-T1's real native ISO range, 200–6400, plus
`4294967295` = `0xFFFFFFFF` = **Auto**.

### 3. The write

```
$ gphoto2 --set-config prioritymode=USB --set-config iso=400 --get-config iso
Current: 400
[exit 0]
```

Accepted. Which proves almost nothing on its own — this is exactly the result
[D008](../../DECISIONS.md) warned reads as success while meaning nothing.

A **fresh session** then read `1600` again. So on the face of it: accepted in-session,
reverted out of session. Had the experiment stopped there, the honest verdict would have
been *"Disproved for this interface"*.

### 4. EXIF — the step that cannot be faked

```
$ gphoto2 --set-config prioritymode=USB --set-config iso=400 \
          --capture-image-and-download
New file is in location /store_10000001/DSCF0001.jpg on the camera
```

```
Camera Model Name : X-T1
Software          : Digital Camera X-T1 Ver5.52
Exposure Program  : Manual
Exposure Time     : 1/80
ISO               : 400          <-- the host-written value
```

Repeated at a different value, with shutter speed set in the same invocation:

```
Exposure Time     : 1/500        <-- host-written
ISO               : 200          <-- host-written
```

**Both frames were exposed at the ISO the host wrote.** The sensor gain the camera
actually applied was the host's value, not the dead dial's. Two for two.

This is the result Phase 1 existed to obtain. Remote capture also works, which was not
assumed and is not required by objective #1 — but it is how the EXIF proof was obtained,
and it is the mechanism that made the proof possible at all.

### 5. Auto-ISO, which [D005](../../DECISIONS.md) had disproved, works over PTP

```
$ gphoto2 --set-config iso=4294967295 --capture-image-and-download
ISO           : 800        <-- the camera metered this itself
Exposure Time : 1/60
```

[D005](../../DECISIONS.md) disproved Auto-ISO **through the camera's own menu**, because
the dial does not report `A` and `ISO AUTO SETTING` is therefore greyed out. It did not
disprove the *feature*. Over PTP the host can select Auto directly, and the camera
performed real auto-sensitivity metering — ISO 800 at 1/60, chosen by the body.

The AUTO1/2/3 **range** properties `0xD115`–`0xD117` are advertised but reject
`GetDevicePropDesc` with `0x200A`, so the ranges themselves are not remotely
configurable. Auto-ISO is reachable; its bounds are whatever the camera has stored.

### 6. Exposure program is writable — the stuck-Av problem has a route

`0x500E` offers `M`, `A`, `S`, `Action` and accepts `M` and `A`; `P` is refused, which is
correct, since the X-T1 derives `P` from two dials both at `A` rather than offering it as
a mode. While tethered the camera reported **`M`**, and the captured frames' EXIF says
`Exposure Program: Manual`.

So the stuck-aperture-priority state recorded in
[F003 §4](F003-dial-positions.md) is **not** a constraint on the tethered path. With
shutter speed (`0x500D`, full 1/32000–32s enumeration) and ISO both host-writable, full
manual exposure control exists over USB.

### 7. The film-recipe surface is already available

Written in one invocation and verified in the resulting frame's EXIF:

| Parameter | Written | EXIF of the frame |
|---|---|---|
| Film simulation | `10` Classic Chrome | `Film Mode: Classic Chrome` |
| Highlight tone | `-20` | `Highlight Tone: -2 (soft)` |
| Shadow tone | `+20` | `Shadow Tone: +2 (hard)` |
| Colour | `+10` | `Saturation: +1 (medium high)` |
| Sharpness | `+20` | `Sharpness: Hard` |
| Noise reduction | `0` | `Noise Reduction: +2 (strong)` ← **does not match** |
| Dynamic range | `400` | `Development Dynamic Range: 400` |
| White balance | `Daylight` | `White Balance: Daylight` |

Eight parameters written, eight accepted, and **seven of the eight land on the value the
host asked for**. Milestone 06's read/write dependency is satisfied by the stock firmware
over USB. The scale convention for those seven is the camera's internal one — `±20` on the
wire is `±2` in the UI, i.e. steps of 10 — which the recipe schema will have to encode.

**Noise reduction is the exception, and it is a trap rather than a failure.** Written `0`;
the frame came back `+2 (strong)`. Under the steps-of-10 convention `0` should have
displayed as `0 (normal)`, so the convention does not hold for `0xD01C`.

The write did take effect — NR across the five frames of this session, in order, is
`0 (normal)`, `0 (normal)`, `0 (normal)`, `0 (normal)`, `+2 (strong)`, and the only thing
between frames 4 and 5 is this recipe write. So the property is genuinely host-writable
and the camera acted on it. What is **not** established is the value→UI mapping: `0` on the
wire means *strong*, not *normal*, so `0xD01C` is on some other scale (plausibly an enum,
or inverted) that this session did not enumerate.

Consequence for Milestone 06, and the reason this is worth more than a footnote: a bridge
that implements the directive's `"noise_reduction": -2` by the same arithmetic as the other
six parameters **will silently set the opposite of what the recipe says**. `0xD01C` needs
its enumeration read before the recipe layer is written.

Note the key names: `filmsimulation`, `whitebalance`, `colortemperature`, `colorspace`
and `imageformat` have named config keys; **highlight tone, shadow tone, colour,
sharpness, noise reduction and dynamic range do not** and must be addressed as
`/main/other/d320`, `d321`, `d008`, `5015`, `d01c`, `d007`. Writing them by invented
names such as `highlighttone=` fails silently-ish with `*** Error ***` and no indication
that the *name* rather than the *camera* refused.

### 8. DRIVE is refused — and not by the dial

```
Label: Still Capture Mode
Readonly: 0
Current: Self-timer
Choice: 0 Self-timer          <-- the only choice
```

`0xD201` is flagged read-write, and the camera's `GetDevicePropDesc` returns an
enumeration with **one** member. Six write attempts — `Single Shot`, `Continuous Low
Speed`, `Burst`, and raw `1`, `2`, `3` — were all refused, value unchanged.

Two things worth separating:

- The refusal is well-formed, not a dial fight. The camera is declaring that exactly one
  release mode is legal right now and holding to it.
- The label `Self-timer` is libgphoto2 mapping `0xD201 = 4` through its
  `fuji_releasemode` table. The physical dial sits at **S (single)**, and both captures
  fired instantly with `Pre-Capture Delay` at `0.0s`, so **no self-timer behaviour was
  observed.** The label is almost certainly a mis-mapping for this body, and the value is
  single-frame. Recorded as Observed-with-caveat, not as fact.

### 9. An ISO value changed by itself, and that is not yet explained

The operator reported the camera displaying **ISO 6400**, and the first enumeration in
`PC SHOOT FIXED` at 22:17:29 read `0x500F` as `6400`. Fifty-seven seconds later, with no
write issued in between, it read `1600`, and stayed at `1600` across repeated reads and
across the session boundary after every write.

No command issued in that window writes anything. The possibilities are: the operator
touched the camera; the body re-derived the value on entering the tether profile; or
`1600` is a stored tether-side value distinct from the dial-derived one the display
shows. **Unknown**, flagged rather than guessed, and it is the one loose thread in an
otherwise clean session. It matters because it determines what the controller should
display as "the camera's current ISO".

### 10. The DeviceInfo list is unreliable in *both* directions

[D006](../../DECISIONS.md) established that libgphoto2 injects 60 property codes into
every Fuji body's DeviceInfo, and [F004](F004-usb-enumeration-mtp-mode.md) confirmed it
with all 60 rejected in MTP mode. In `PC SHOOT FIXED` the picture is more interesting:

| | Count |
|---|---|
| Properties the camera advertises in its own DeviceInfo | 168 |
| …of those, **rejected** by the camera's own `GetDevicePropDesc` with `0x200A` | **66** |
| Properties that answer `GetDevicePropDesc` successfully | 78 |
| …of those, **not advertised** by the camera at all | **30** |

So the camera over-reports by 66 and under-reports by 30. The 30 hidden-but-working
properties include **`0x500D` Exposure Time** and **`0xD320`/`0xD321` highlight and
shadow tone** — three of the properties whose writes were verified in EXIF above.

This is a partial correction to how D006 was phrased. The injected codes were described
as "fabricated codes, not camera capabilities". In MTP mode that was exactly right. In
tether mode **half of them are real capabilities the camera declines to advertise**, and
libgphoto2's injection list is better understood as a *probe list* assembled from other
Fuji bodies, which hits on this one about 50% of the time. The recording rule survives
intact and is in fact strengthened: `GetDevicePropDesc` per property is the only
authority, and neither direction of the DeviceInfo list may be trusted.

### 11. Restoration — issued, but **not** verified

A restore invocation was issued for film simulation, highlight tone, shadow tone, colour,
sharpness, noise reduction, dynamic range, white balance and ISO.

Its log, `11-restore.txt`, is **zero bytes**. No read-back, no confirmation, no error
either. So the honest statement is: the restore was *sent*, and nothing is known about
whether it landed. An earlier draft of this finding said the values were "verified by
read-back" — that claim had no evidence behind it and is withdrawn. It is precisely the
false-success reporting the directive prohibits, caught only because the prose was checked
against its own log.

By the time this surfaced the camera was off the USB bus, so it cannot be verified
retrospectively. **Assume the camera's image settings are currently in the experiment's
state rather than yours**: Classic Chrome, highlight `-2`, shadow `+2`, colour `+1`,
sharpness hard, NR `+2 strong`, DR `400`, WB daylight. All of it is resettable from the
rear-panel menus, which are undamaged — or on the next tethered session, by me.

`prioritymode` reads `USB`, which is where it was before the session began — `PC SHOOT
FIXED` holds it there, so that one needs nothing.

Procedural consequence: a restore step is a verification step and must capture its
read-back output like any other. Folded into [D019](../../DECISIONS.md).

## Evidence

- `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261104-221729.{summary,debug,deviceinfo-raw}.txt`
- `protocol/usb-ptp/logs/exp-03-20261104-221826/` — 15 command logs
- `frame-iso400.jpg`, `frame-iso200.jpg`, `frame-isoauto.jpg`, `frame-recipe2.jpg` and
  their `exiftool` output, in the same directory. These are the primary evidence.

## Confidence

| Claim | Confidence |
|---|---|
| `PC SHOOT FIXED` exposes 168 properties and image capture | **Confirmed** |
| `0x500F` ISO is read-write per the camera's own `GetSet` flag | **Confirmed** |
| An ISO write is accepted and read back within the session | **Confirmed** |
| **The camera exposes frames at the host-written ISO** | **Confirmed — EXIF, twice, two different values** |
| Remote shutter release works | **Confirmed** |
| Shutter speed is host-writable and honoured | **Confirmed — EXIF** |
| Exposure program is host-writable (`M`/`A`/`S`) | **Confirmed** |
| Auto-ISO is selectable over PTP and the body meters it | **Confirmed — EXIF** |
| Auto-ISO *ranges* (`0xD115`–`0xD117`) are not remotely configurable | **Confirmed — `0x200A`** |
| All eight film-recipe parameters are host-writable, and the write takes effect | **Confirmed — EXIF** |
| Seven of the eight land on the exact value written (steps-of-10 scale) | **Confirmed — EXIF** |
| `0xD01C` noise reduction is writable but **not** on that scale — `0` → `+2 strong` | **Confirmed — EXIF** |
| What scale `0xD01C` *is* on | **Unknown — not enumerated** |
| Post-experiment restore landed | **Unknown — restore log is empty, camera now off the bus** |
| DRIVE mode cannot be changed via `0xD201` | **Disproved** (well-formed refusal, single-member enum) |
| `0xD201 = 4` means single-frame, not self-timer | Observed — instant release, no delay |
| The host-written ISO does **not** persist past the session | Observed — fresh-session read returns `1600` |
| ISO changed from `6400` to `1600` with no write issued | **Unknown — unexplained** |
| The camera's DeviceInfo over-reports by 66 and under-reports by 30 | **Confirmed** |

## Limitations

What this session did **not** establish, in descending order of importance:

1. **Whether the camera's own shutter button honours the host-written ISO.** Every frame
   here was triggered by the host through `InitiateCapture`. The usability question for
   the deliverable is different: with a controller attached and an ISO written, can the
   operator raise the camera and shoot *normally*? If yes, the project's end state is a
   fully usable camera. If only host-triggered captures honour the value, the end state
   is a tethered studio rig. **This single question decides the shape of the product.**
2. **What the camera's display shows after a host write.** Nobody has looked. It governs
   whether the ESP32's OLED is the only feedback surface or a redundant one.
3. **Whether the value survives unplug/replug.** The within-host revert is observed; the
   physical reconnect case needs a hand on the cable.
4. **Why ISO moved from 6400 to 1600 unprompted** (§9).
5. **DRIVE.** `0xD201` is closed. `0xD101 FUJI_SerialMode` is advertised but rejects
   `GetDevicePropDesc`; raw PTP is the only remaining route and it is not obviously
   promising.
6. **Wi-Fi** — untouched. Now a lower priority: USB works.
7. **`0x900C`, `0x900D`, `0x901D`** — three unidentified vendor operations, advertised in
   both modes, never probed.

## Next action

The go/no-go recommendation for the ESP32 build is now **go**, with one qualification: the
answer to limitation 1 determines whether the controller is a usable accessory or a
tethering appliance, and it costs one shutter press to find out.

Recommended immediately:

1. **Experiment 5 — shutter-button honouring.** Host sets ISO to a distinctive value and
   holds a session open with `--capture-tethered`; the operator presses the camera's own
   shutter; read the EXIF of the resulting frame. Answers limitations 1, 2 and 3 in one
   short hands-on session.
2. Then Milestone 02, the Python bridge, against a surface that is now known rather than
   hypothesised.
