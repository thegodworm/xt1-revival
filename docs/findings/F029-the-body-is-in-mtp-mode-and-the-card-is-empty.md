# F029 — The body is in MTP(PTP), not PC SHOOT FIXED; the card is empty; and "no press" moves the leading cause

**Date:** 2026-11-08 20:20–20:32 · **Experiment:** 22 (live read-only session) ·
**Agent:** Lhan (01/02/06)
**Camera touched:** yes — property reads, storage and folder enumeration, one direct PTP
read-only probe. **No property written, no release triggered, no file deleted, no card
operation.** Firmware untouched.

---

## Task

The owner reported the camera plugged in and said go ahead, and in the same card answered
the question that had been outstanding since 7 November:

> **"no pressing it does it 'automatically' once turned on"**

Two jobs followed: run the one remedy that needs no menu (Experiment 21, the drain), and
work out what that answer does to the four candidate causes in
[F023](F023-double-actuation-and-the-full-write-audit.md).

Neither went as planned, because the first thing measured contradicted a premise the
project has carried for four days.

## Hypothesis

Standing account entering this session, from [F028](F028-charged-battery-splits-the-fault-in-two.md):

* fault 1 (nothing at all) was power and is fixed;
* fault 2 (fires twice, second frame stranded, black screen) survives a charged cell;
* the leading cause of fault 2 was **candidate 4** — the body stranded in
  `PC SHOOT FIXED`, where a frame is written only to an attached host and therefore has
  nowhere to go when none is attached;
* the body had been in `PC SHOOT FIXED` **since 4 November**.

That last line was the premise. It was load-bearing for candidate 4 and it was wrong.

## Method

`gphoto2` through `tools/xt1-env.sh` (port-pinned per D047), plus the new direct PTP
client from [F030](F030-direct-ptp-client.md) as an independent second route to the same
facts. Logs: `protocol/usb-ptp/logs/exp-22-mtp-profile-20261108-202245/` and
`exp-23-ptp-probe-20261108-203147/`.

Every command in this session is a read. The write audit discipline of F023 applies and
there is nothing to audit: no `--set-config`, no capture, no delete.

## Results

### 1. The camera is in `MTP(PTP)`. It is not in `PC SHOOT FIXED`.

```
/main/actions/autofocusdrive        /main/status/batterylevel
/main/actions/opcode                /main/other/5001
/main/status/serialnumber           /main/other/d303
/main/status/manufacturer           /main/other/d406
/main/status/cameramodel            /main/other/d407
/main/status/deviceversion
/main/status/vendorextension
```

Twelve config entries. `shuttercounter` is **not in the configuration tree**. And from
`--summary`:

```
Capture Formats:
Device Capabilities:
	File Download, File Deletion, File Upload
	No Image Capture, No Open Capture, No vendor specific capture
```

That is the storage profile, identical in shape to what
[F004](F004-usb-enumeration-mtp-mode.md) recorded on 4 November before the mode was
changed. The discriminator is sharp and has been measured twice before: `MTP(PTP)`
advertises **4** device properties, `PC SHOOT FIXED` advertises **168**
([F005](F005-iso-write-confirmed.md)).

Confirmed by a second, independent route that does not go through libgphoto2 at all — the
direct PTP client reading the camera's own `DeviceInfo`:

```
properties   : 4
capture fmts : 0
  0x5001  BatteryLevel
  0xd303
  0xd406
  0xd407
```

**Confidence: Confirmed.** Two protocol stacks, one answer.

### 2. Battery is 3 of 3 — and "100%" was libgphoto2's rendering, not the camera's scale

```
gphoto2 --get-config batterylevel     Current: 100%
direct PTP GetDevicePropDesc(0x5001)  UINT8, READ-ONLY, current 3, range 0..3 step 1
```

The camera reports a **four-level** gauge. `100%` is libgphoto2 dividing 3 by 3. The
charged battery is confirmed at the top of the camera's own scale, which is the useful
part; but any future claim that depends on battery *precision* has one quarter of a scale
to work with, not a percentage.

**And this was already in the record.** [F004](F004-usb-enumeration-mtp-mode.md) wrote
`Battery | 0x5001 = 3 of 3 | Observed` on 4 November. Four days later this session read
`Current: 100%`, and *that* is the figure that was reported to the owner — a number the
project's own first finding had already shown to be a rendering of 3/3.

That is the same slip as [F015](F015-release-inhibited-on-all-paths.md)'s self-timer: a
conclusion re-derived from scratch when the notes already held it, and got less right the
second time. Worth recording as a pattern rather than a one-off, because the mechanism is
identifiable — reading the tool's output instead of the finding, when the tool's output is
the less authoritative of the two. The genuinely *new* content here is only the
confirmation of the scale by a second independent stack, and `D068`'s rule that no claim
may rest on battery precision.

### 3. The memory card is completely empty — no DCIM folder at all

```
description   = External Memory
totalcapacity = 61071360 KB
free          = 61038208 KB          <- 32.4 MB used, i.e. filesystem overhead
There are 0 folders in folder '/store_10000001'.
There is no file in folder '/store_10000001'.
```

Zero files, and **no `DCIM` directory**. A camera that has written one frame creates
`DCIM`. On 5 November this card held frames — F006 records fourteen left on it after the
owner's presses, and the shutter counter stood at 48839.

So the card has been **formatted** since, and nothing has been written to it since the
format.

### 4. Nothing this project ran emptied it

Audited in the F023 manner rather than asserted. Across `tools/`, `host/` and every
recorded command log:

| searched for | hits |
|---|---|
| `--delete`, `delete-all-files` | **0** |
| `FormatStore`, format operations | **0** |
| `--upload` | **0** |

Every write-shaped argv ever recorded: `--set-config` ×14, `--capture-tethered` ×5,
`--capture-image-and-download` ×3. The `format` matches in the logs are all the words
*"Capture Formats"* and *"Display Formats"* in `--summary` output — strings, not
operations. The new direct PTP client bars `FormatStore` (`0x100F`) by code with a stated
reason and has never issued it.

**Confidence: Confirmed** that this project did not empty the card. **Unknown** who or
what did — it is a question for the owner, not an inference.

## What this does to the four candidate causes

F023 listed four. Three were already out: long-exposure NR by the owner's bright-light
check, service mode because the shutter fires (F028), power because of the charged cell
(F028). Candidate 4 was leading. It is now in trouble, and candidate 1 has been promoted
by the owner's own answer.

### Candidate 4 (stranded in a tethered mode) — weakened, and its premise withdrawn

The mechanism *requires* `PC SHOOT FIXED`. The body is in `MTP(PTP)` today, so the
project's statement that it "has been in `PC SHOOT FIXED` since 4 November" is withdrawn.

Being careful about what that does and does not settle: **it does not exclude candidate
4**, because nobody knows which mode the body was in at the moments it faulted, and the
mode may have changed since. Two routes could have changed it — the owner, or one of the
settings losses that reset the clock and language twice. What it does do is remove the
premise the candidate was resting on, which means the candidate is now **Unknown** rather
than leading.

One observation that cuts the *other* way and deserves saying: the empty card is
**consistent** with the body having faulted in `PC SHOOT FIXED`, because in that mode
frames bypass the card entirely. A body auto-firing in a card-writing mode would have
created `DCIM`. So the card's emptiness is weak support for candidate 4 and weak evidence
against the fault having occurred in `MTP(PTP)` — *provided* the format predates the
firing. That ordering is unknown, and the whole reading depends on it. Named as the
question it is.

### Candidate 1 (the repaired shutter release) — now the leading cause, on the owner's answer

This is the reframe, and it comes from one sentence of the owner's rather than from
anything measured here.

Every version of this fault had been described as *fires twice from one press*. It is
not. It fires **with no press at all**, on power-on. And a release contact that produces
an actuation while nobody is touching it is, by definition, a contact that is closed when
it should be open.

The original project directive records that **the shutter button has already been
physically repaired**. A repair that leaves the contact shorted or bouncing is exactly
this signature, and it accounts for every symptom with one mechanism:

| symptom | a stuck-closed release explains it |
|---|---|
| fires with no press | the body sees a release the instant it powers up |
| power switch ignored | the body will not shut down mid-capture-sequence |
| menu presses "not coming through" | the body is in a capture state, not a navigable one |
| survives battery changes | it is hardware, not state |
| survives a charged cell | same |

No other candidate explains the power switch and the unreachable menu without adding a
second assumption.

**Confidence: Inferred.** Strongly, but inferred — nobody has measured the release
contact, and the hypothesis is built on the owner's description plus the prior fact of a
repair.

### And the count of two now has a mechanism, which it never had before

F023 and F028 both admitted the same gap: nothing accounted for the count being *exactly
two*. F028 said so explicitly and declined to invent a buffer-depth story. There is now a
candidate that does not require inventing anything, because both of its halves are
already-established faults on this body:

1. **The release is closed** (above), so the body is being told to shoot continuously.
2. **The DRIVE dial is dead and its position is not chosen by the owner.** This is
   measured, not supposed: three different release-mode values have been observed on that
   dead dial across the record — single frame, "self-timer", and the toy-camera ADV state
   the owner reported on 7 November.

The X-T1's DRIVE dial carries a **multiple-exposure** position. Multiple exposure on this
body is **exactly two frames**, and after the second it holds a confirmation screen
waiting for the operator to accept or retry. A held release in that mode produces: one
frame, a second frame, then a body sitting on a screen that will not proceed.

That is the owner's report, in order, including the count.

**Confidence: Inferred, and explicitly not Observed.** The value→label mapping for
`0xD201` on this body is **not trustworthy** — libgphoto2 reported value `4` as
"Self-timer" while the camera's own `Capture Delay` read `0,000s`
([F015](F015-release-inhibited-on-all-paths.md)), and the capability matrix already flags
that label as a probable mis-mapping. So this names a mechanism that fits; it does not
claim to have identified the dial position. Over-reading a plausible label as a located
fact is the F010 mistake, and it is not being repeated here.

## Evidence

* `protocol/usb-ptp/logs/exp-22-mtp-profile-20261108-202245/` — bus, list-config,
  summary, storage, file list, battery
* `protocol/usb-ptp/logs/exp-23-ptp-probe-20261108-203147/` — the camera's own
  `DeviceInfo` and property descriptors, read without libgphoto2
* `docs/findings/F030-direct-ptp-client.md` — the second route used to corroborate

## Confidence summary

| claim | confidence |
|---|---|
| the body is in `MTP(PTP)`, 4 properties, no capture | **Confirmed** (two stacks) |
| battery is 3/3 on a four-level scale; `100%` is a rendering | **Confirmed** |
| the card holds zero files and has no `DCIM` | **Confirmed** |
| this project did not empty the card | **Confirmed** (audit) |
| "has been in PC SHOOT FIXED since 4 November" | **Withdrawn** |
| candidate 4 (stranded tether frame) | **Unknown** — premise withdrawn, not excluded |
| candidate 1 (stuck-closed repaired release) | **Inferred**, now leading |
| multiple exposure accounts for the count of two | **Inferred**, mechanism only |
| which release mode the dead DRIVE dial reports | **Unknown** |

## Limitations

* **Experiment 21 did not run.** It requires `shuttercounter` as its proof-of-reach
  witness, and `MTP(PTP)` does not expose it. The script would have returned `INVALID`
  by design; it was not run rather than run to produce a non-result.
* **Experiment 20 cannot run in this mode either**, for the same reason: the actuation
  counter is the instrument, and this profile does not carry it.
* **The fault was not observed in this session.** The body has been quiescent on the
  cable for twelve minutes. Whether that is because `MTP(PTP)` locks out the body's own
  controls while connected — plausible, untested — or because the fault is intermittent,
  is unknown. It is **not** evidence that anything is fixed.
* The format timing is unknown and the candidate-4 reading above depends on it.

## Next action

1. **The camera needs to be in `PC SHOOT FIXED`** for any of the remaining measurements.
   Both instruments — the actuation counter and `0xD201` — live only in that profile.
2. Then Experiment 21 and 20 in one session, which now needs nothing from the owner but
   a power cycle, because the body fires by itself: a counter that moves hands-off is the
   fault reproducing in front of the instrument (amended verdict branch, `D069`).
3. Ask the owner about the card format, and whether the body is currently showing a
   normal screen on the cable.
