# F022 — The damage map is wider than the dials, and a disconnect leaves the camera in a state the owner cannot correct

**Date:** 2026-11-07 · **Experiment:** none (owner observation + firmware corroboration +
log audit) · **Agent:** Lhan (01/06)
**Camera touched:** nothing. The camera was off the bus for all of this; the owner
disconnected it before this session.

---

## Task

Record and assess two observations the owner volunteered on 7 November, neither of which
was prompted by an experiment:

1. The **album (playback) and delete buttons** are on the left of the rear panel and do
   not work either.
2. **Disconnecting while in a PC connection mode** leaves the camera's shooting mode at
   **Toy Camera**, with what looked like a random ISO value — now known to be automatic ISO
   choosing for the scene (`F041` §6), not a fault.

Both are owner reports of on-camera behaviour, which is the one evidence class no host-side
tool can produce.

## Hypothesis

None going in — these were unsolicited. On reading them, two expectations worth recording
because one was wrong:

- That (1) was additive scope and nothing more. **Wrong** — it also bears on D011, the
  cheapest remaining hardware route, and it has an already-advertised software remedy.
- That (2) was a usability annoyance. **Wrong in the other direction** — it is the
  sharpest new risk to the chosen product shape, and it settles a standing question about
  release-mode state.

## Method

- Owner report, taken as camera-side ground truth (§1, §2 are observations of the body).
- `strings` over the verified XOR'd payload for the shooting-mode namespace, with hash
  re-verification first.
- A read of both connection modes' `DeviceInfo` capability lines from the 4 November logs,
  for the file-operation question.
- A sweep of the project's own record for whether shooting mode was ever logged.

No camera was connected. All firmware hashes re-verified against `MANIFEST.sha256` before
reading (4/4 `Réussi`).

## Results

### 1. Five controls are now known dead, across three locations

| control | location | source |
|---|---|---|
| ISO dial | top-left plate | [F003](F003-dial-positions.md), owner |
| DRIVE dial | top-left plate | [F003](F003-dial-positions.md), owner |
| shutter-speed dial | **top-right plate** | [F003](F003-dial-positions.md) §0b, owner |
| album / playback | rear, upper-left | **owner, 7 Nov** |
| delete | rear, upper-left | **owner, 7 Nov** |

This is consistent with the owner's own assessment on 4 November — *"I know 99 percent that
the whole left side is dead"* — and extends it from the top plate to the rear. The
top-right shutter-speed dial remains the outlier that no single-flex story explains.

Two consequences, and the second is the useful one.

**(a) It lowers the odds on [D011](../../DECISIONS.md), the cheapest hardware route.**
D011 keeps alive the possibility of bridging the ISO dial's `A` detent pads so the firmware
reads `A`, turning Auto-ISO on for the price of a solder joint and no ESP32 at all. That
rests on the fault being a **localised open circuit in one dial's traces**. Five dead
controls in three places fits a **common upstream failure** — a shared flex, a connector,
or an input controller — better than one torn trace, and bridging a dial's pads
accomplishes nothing if the break is upstream of the dial.

**Inferred, not Confirmed.** Nobody has examined the flex; the owner closed the camera on
4 November. D011 stays an open candidate, with worse odds and an explicit reason.

**(b) Album and delete already have an advertised route, and on a desk they need no work
at all.** From the camera's own `DeviceInfo` in both modes:

| mode | capabilities | storage described as |
|---|---|---|
| `PC SHOOT FIXED` | `File Download, File Deletion, No File Upload` | **`Still`** |
| `MTP(PTP)` | `File Download, File Deletion, File Upload` | **`External Memory`** |

File **download is Confirmed exercised** — this is how every proof frame in F005 and F016
arrived. File **deletion is advertised in both modes and was first verified on 9 November**
([F039](F039-deleteobject-works-and-the-trace-proves-it.md)) — one nominated object in
`Still`, `0x100B` traced and accepted. The card was not reached, so §1's open question
stands.

The storage descriptions are the part that matters. The SD card is `External Memory`, and
it is reachable in `MTP(PTP)` — the mode in which the host already auto-mounts the camera
as a volume (that contention is [D012](../../DECISIONS.md)'s whole subject). So **reviewing
and deleting images on a computer is available today, with nothing built**: connect, set
`MTP(PTP)`, browse the card in the file manager.

That does not replace the buttons *in the field*, which needs the accessory. And the
tethered mode advertising storage `Still` rather than `External Memory` is an open
question: whether `DeleteObject` reaches card-resident objects from a tethered session is
**untested**, and it is the version the accessory would need.

### 2. The shooting mode moves on its own — and `TOYCAMERA` is a member of the same enum as `MANUAL`

**Toy Camera is an ADV filter, and ADV is a DRIVE-dial position.** The DRIVE dial is dead.
So the body is taking on a shooting-mode value the dial cannot be producing.

The firmware names it, in a shooting-mode table. One neighbourhood, payload `0x284500`:

```
0x28452a FIREWORK   0x284588 DV_DC     0x2845c9 MANUAL    0x28461f PCOLO
0x284537 UNSE       0x28459b PANORAMA  0x2845d4 PROG      0x284635 \tTOYCAMERA
0x284560 ARTY       0x2845a8 MULTI     0x2845eb CUST      0x284650 DYNAMICT
```

`TOYCAMERA` sits in **one enum alongside `MANUAL`, `PROG` and `CUST`**, with the scene
modes and the ADV filters. So shooting mode on this body is a single stored value whose
domain spans exposure modes *and* filters.

Per [D038](../../DECISIONS.md) a name in a shared Fujifilm namespace is not evidence about
this body — `IRDACONNECT` is the standing counter-example, present on a body with no
infrared port. The difference here is that **the owner observed the state on the camera**;
the firmware table only supplies the name's membership. Camera-side ground truth plus a
namespace, not a namespace alone.

### 3. This retires the last form of the "nothing to write to" worry (D010)

Three different release/shooting-mode values have now been observed on a body whose DRIVE
dial is dead:

| date | value | source |
|---|---|---|
| 4 Nov | single frame | owner, on-camera |
| 5–6 Nov | `Self-timer`, `capturemode`'s sole enumerated member | host reads |
| 7 Nov | **Toy Camera** | owner, on-camera |

**A dead dial cannot produce three values.** Something other than the dial sets this state.

That is **not** a claim that *we* can set it — [F021](F021-no-cli-route-can-ask-the-camera-about-drive.md)
established that no gphoto2 route can even put the question to the camera. It does retire
[D010](../../DECISIONS.md)'s worry that this class of setting is a bare derived read of the
dial contacts with nothing for a writer to write to. There is stored state, and it changes.
**Observed.**

### 4. The disconnect behaviour is the sharpest new risk to the chosen product

The owner picked the walkaround camera over the tethered rig. Against that choice:

- Every disconnect leaves the camera in a **filter mode**, at an **unknown ISO**.
- The owner cannot see or correct it from the camera. The dials are dead — and as of §1 the
  **playback button is dead too**, so they cannot even review a frame to discover the
  filter was applied.

So the accessory's failure mode is **silently wrong pictures**, not *no pictures*. A
controller that loses power or gets unplugged does not leave the camera inert; it leaves it
shooting toy-camera-filtered JPEGs at an ISO nobody chose.

This also answers a question that has been open since Milestone 03 — whether the
controller's own screen is redundant with the camera's readout. **It is not.** The camera's
readout is the thing the owner can no longer navigate to.

### 5. A likely remedy exists and is already Confirmed writable

`expprogram` (`0x500E ExposureProgramMode`) is the shooting-mode property, and
[F005](F005-iso-write-confirmed.md) confirmed it writable for `M`/`A`/`S` with EXIF proof.
If Toy Camera is a member of its enumeration while the camera is in that state, writing
`expprogram=M` should bring it out.

**Inferred, and the caveat is load-bearing:** that enumeration is **dynamic**
([D043](../../DECISIONS.md)) — it offered one member on 6 November and four
(`M`/`A`/`S`/`Action`) on 7 November, with nothing written in between. `Action` is itself a
non-PASM mode, which is mild support that the property's domain is wider than PASM. But
this has to be checked **from the toy-camera state**, not from a healthy one, or it proves
nothing about the case that matters.

### 6. Nothing already concluded is invalidated — but the record has a gap

Checked rather than assumed. **[F005](F005-iso-write-confirmed.md)'s ISO result stands:**
ISO is recorded in EXIF independently of film simulation and filter mode, and the two proof
frames carried ISO 400 and 200 exactly as written. A filter being active could not have
manufactured those numbers.

What (2) does mean: **no experiment in this project ever recorded the shooting mode at
session start.** Any session that began after a disconnect began from an unrecorded state.
That is a gap in the record, not a wrong result — and it is the same shape as
[D050](../../DECISIONS.md), which already requires the *connection* mode in the log as an
argument. Extended to cover shooting mode.

### 7. A method error I caught in this session

My first search for the ADV filter names returned `TOYCAMERA` **1** and `MINIATURE`,
`POPCOLOR`, `SOFTFOCUS`, `DYNAMICTONE` **0** — which reads as *"only toy camera is in this
image"*. **All four are present.** The fixed-stride table truncates names with
non-printable bytes, so `strings` cut them into `MINI`, `PCOLO`, `SOFTFO`, `DYNAMICT`.

Had the zero counts gone into this finding they would have been four false negatives, and
they would have made §2's single hit look like an anomaly rather than a table. Same family
as [D033](../../DECISIONS.md)/[D037](../../DECISIONS.md)/[D038](../../DECISIONS.md):
`strings` is a derived scan, and an absence in a derived scan is not an absence in the
image.

## Evidence

- Owner comments, 7 November, issue KJ-1 (`c3a44261`)
- Owner comment, 4 November (`2172104d` answer `iso-number`): *"the whole left side is dead"*
- `reverse-engineering/firmware/official/FWUP0005-payload-xor.bin` — shooting-mode name
  table at payload `0x284500`–`0x2846c0`; further instances at `0x276078`, `0x279f1a`,
  `0x27c6ea`; `ADVFILTER` at `0x82dfd8`, `ADVBKTADVFILTER` at `0x82fd06`. All four
  `MANIFEST.sha256` entries re-verified before reading.
- `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261104-221729.summary.txt` — `File
  Download, File Deletion`, storage `Still`
- `protocol/usb-ptp/logs/exp02-mtp-ptp-assumed-20261104-221305.summary.txt` — `File
  Download, File Deletion, File Upload`, storage `External Memory`
- `protocol/usb-ptp/logs/exp-15-release-block-20261106-104032/list-config.txt` — no
  filter-specific config node; `expprogram` is the only shooting-mode property exposed

## Confidence

| Claim | Label |
|---|---|
| Album and delete buttons are non-functional | **Confirmed** — owner, on-camera |
| A disconnect from a PC mode leaves shooting mode at Toy Camera | **Confirmed** — owner, on-camera |
| The ISO after a disconnect is "random" | **Amended** — the body is on **automatic** ISO; the values were the meter's choice, not a fault (`F041` §6) |
| `TOYCAMERA` is in the same firmware enum as `MANUAL`/`PROG` | **Confirmed** — payload, hash-verified |
| Shooting/release-mode state changes without the dial | **Observed** — three distinct values on a dead dial |
| D010's "nothing to write to" worry does not apply to this property class | **Observed** |
| File deletion is *advertised* over USB in both modes | **Confirmed** — camera's own `DeviceInfo` |
| File deletion *works* on tethered `Still` storage | **Confirmed** — `0x100B` traced and accepted, 9 Nov ([F039](F039-deleteobject-works-and-the-trace-proves-it.md)) |
| Card-resident objects are deletable from a **tethered** session | **Unknown** — storage is `Still`, not `External Memory`; not reached by [F039](F039-deleteobject-works-and-the-trace-proves-it.md) |
| Review/delete on a computer works today via `MTP(PTP)` | **Inferred** — capability + storage both advertised; owner has not tried it |
| `expprogram=M` brings the camera out of Toy Camera | **Inferred** — property Confirmed writable, untested from that state |
| The damage has a common upstream cause rather than one torn trace | **Inferred** — five controls, three locations, flex never examined |
| F005's ISO result is unaffected | **Confirmed** — EXIF ISO is independent of filter mode |
| How the owner currently exits Toy Camera | **Unknown** — and it decides whether this is an annoyance or a trap |

## Limitations

§1 and §2 are owner reports. They are the right evidence class for on-camera behaviour and
the only available one, but they are single observations — the disconnect behaviour has not
been reproduced under logging, and §4's severity rests on it being repeatable.

§5's remedy is untested from the state it is meant to fix, which is the only state in which
testing it means anything.

The firmware table in §2 establishes membership of a name in a namespace. Per D038 that is
weak on its own; it is doing corroboration here, not load-bearing work.

## Next action

1. **Ask the owner how they get *out* of Toy Camera.** ADV filter selection normally runs
   through the dead DRIVE dial. If a power cycle clears it, §4 is an annoyance to design
   around. If nothing reliably clears it, §4 is a trap and the accessory's requirement
   changes from *restore state on disconnect* to *never disconnect uncontrolled*. One
   question, and it is the one that sets the severity.
2. **Record shooting mode at session start**, alongside the connection-mode label D050
   already requires. Cheap, and it closes §6's gap prospectively.
3. **Fold album/delete into the capability matrix** as a new row class (file operations),
   with deletion marked advertised-never-exercised.
4. When the camera is next on the bus for Experiment 7, **read `expprogram`'s enumeration
   from whatever state the camera is in** before writing anything. Free, and it is the only
   way §5 ever gets checked from the state that matters.
5. Tell the owner that **review and delete already work on a computer today** in
   `MTP(PTP)`. Of everything in this finding it is the only item that improves their
   situation this week.
