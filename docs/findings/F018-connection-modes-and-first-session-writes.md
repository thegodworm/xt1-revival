# F018 — The X-T1 has three connection modes, not five; and the write that landed was the first session after enumeration

**Date:** 2026-11-06 · **Experiment:** 7 (run 4) + documentation research
**Agent:** Lhan (01/06)
**Camera touched:** yes, earlier in the day — PTP property reads, attempted ISO writes,
two frames downloaded from the owner's physical presses. Nothing flashed. The camera was
**off the bus** by the time this finding was written, so the §4 recommendations are
untested.

---

## Task

Three things, in one report because they turned out to be the same subject.

1. The owner researched Fujifilm connection modes independently and brought back a guide
   documenting **five** modes, including one that can **save and restore camera settings**
   — directly relevant, because a factory reset on 5–6 November wiped this camera's
   settings with no restore path. Does that transfer to the X-T1?
2. Experiment 7's **run 4** ran at 15:53–16:00 against the owner's presses. The run that
   launched it was terminated before reporting. What did it record?
3. Does anything in the logs explain the recurring write blockade
   ([F006](F006-write-blockade-and-retracted-verdict.md),
   [D022](../../DECISIONS.md))?

## Hypothesis

1. **Expected the guide to transfer.** The X-T1 is the same product line and Fujifilm ships
   one menu architecture across a generation. A settings backup/restore mode would have
   been a straightforward answer to the reset.
2. Expected Experiment 7 to have produced a **result**, since the two obstacles that killed
   runs 1–3 were fixed and verified
   ([F015](F015-release-inhibited-on-all-paths.md),
   [F016](F016-release-restored-shoot-without-lens.md)).
3. No hypothesis going in.

Hypothesis 1 was **wrong** — the mode does not exist on this body. Hypothesis 2 was
**wrong** — INVALID again, on the one obstacle that was known to be still open.

## Method

- The owner's menu enumeration, recorded verbatim on 4 November in
  [F003 §3](F003-dial-positions.md): the X-T1's `PC CONNECTION MODE` options.
- libgphoto2 2.5.31 Fuji device table, `protocol/usb-ptp/reference/library.c`, as an
  independent cross-check on when the RAW-convert personality appears in the product line.
- The Experiment 7 logs left on disk by the terminated run:
  `logs/exp-07-20261106-155300/`, written by `tools/exp-07-rearm.sh`.
- `exiftool` read directly against the delivered frames, not the capture tool's own report.

## Results

### 1. The guide covers the X-T2/X-T3/X-T4. This body has three of its five modes. **Confirmed.**

The owner's own verbatim menu reading, from the camera, 4 November:

```
MTP(PTP) · PC SHOOT AUTO · PC SHOOT FIXED
```

Three items. The mapping:

| Guide's mode (X-T2/3/4) | This X-T1 |
|---|---|
| USB card reader | ≈ `MTP(PTP)` |
| USB tether shooting auto | `PC SHOOT AUTO` |
| USB tether shooting fixed | `PC SHOOT FIXED` |
| Wireless tether shooting fixed | **absent** |
| **USB RAW convert / backup restore** | **absent** |

**There is no official settings backup or restore on this camera. Confirmed** from the
camera's own menu, and corroborated independently in libgphoto2's device table, where the
RAW-convert comment is attached to the **X-E3** (`0x04cb:0x02d6`, 2017) and the X-T1 carries
a single product ID (`0x04cb:0x02bf`) with no second personality:

```c
/* USB Raw Converter/Backup Restore mode, firmware version 1.20 or newer */
{"Fuji:Fujifilm X-E3",   0x04cb, 0x02d6, PTP_CAP|PTP_CAP_PREVIEW},
```

**Inferred:** this is an X-Processor Pro-era feature, and the X-T1's EXR Processor II
predates it. The two independent lines of evidence agree, but neither is a statement by
Fujifilm about the X-T1 specifically.

Consequence: the settings the factory reset wiped had no restore path and still do not. The
`cfgdata` dump of [F012](F012-calibration-data-captured.md) is **not** a substitute — it is
calibration data at a lower level, and it remains an unverified copy rather than a restore
point ([D031](../../DECISIONS.md)).

### 2. `PC SHOOT FIXED` does not write frames to the SD card — and that is a problem for the chosen product shape. **Inferred, and it opens a new experiment.**

Per the guide, in tether-shooting-**fixed** the frame is saved **only to the tethered
device**, not to the memory card; tether-shooting-**auto** saves to the card. Every
capability in
[the matrix](../../protocol/usb-ptp/capability-matrix.md) was measured in `FIXED`
([D013](../../DECISIONS.md)).

The owner chose the **walkaround camera** over the tethered studio rig. A walkaround camera
needs its frames on the card. So even a positive Experiment 7 result in `FIXED` would not
by itself deliver that product.

Weak supporting observation from today, **Observed**: the shutter counter advanced
48851 → **48854** (three actuations) while **two** frames were delivered to the host. Not
decisive — a third press could have landed outside a session — but consistent.

**This opens a named, cheap, previously unasked question: does a property write land in
`PC SHOOT AUTO`?** No write has ever been attempted in that mode. It needs one session, one
ISO write, one read-back, no shutter press and no new tooling. If writes work there, the
product's target mode changes. If they do not, the walkaround shape needs rethinking
independently of Experiment 7.

### 3. The guide's genuinely useful item is `AUTO POWER OFF` → `OFF`. **Confirmed relevant.**

The camera dropping off the USB bus has interfered with a large fraction of the experiments
on record — re-enumerating as device `006 → 007 → 010 → 011` within one morning on
5 November, auto-powering-off mid-probe twice, and killing the first Experiment 7 window.
`AUTO POWER OFF → OFF` is a rear-menu setting, reachable on the undamaged controls, and
should have been found by this project rather than by the owner.

### 4. Experiment 7, run 4: **INVALID**. The write was refused again.

The script's own verdict, unedited:

```
requested ISO        : 320
shutter counter start: 48851
shutter counter end  : 48854
frames downloaded    : 2
triggered by         : the camera physical shutter button
write landed         : no (gphoto2 reported the iso write as failed)

OUTCOME: INVALID -- the ISO write did not land, so the camera was never
asked the question under test.
```

The two delivered frames, EXIF read directly off the files:

```
ISO              : 1600        <- the camera's own value, not the requested 320
Exposure Time    : 1/250
Exposure Program : Manual
Camera Model Name: X-T1
Software         : Digital Camera X-T1 Ver5.52
Film Mode        : F0/Standard (Provia)
```

The refusal is the camera's own, `0x2019`, so this is a real camera-side refusal and not an
invocation that never ran ([D045](../../DECISIONS.md)):

```
The property 'Priority Mode' / 0xd207 was not set (0x2019: PTP Device Busy)
The property 'ISO Speed'    / 0x500f was not set (0x2019: PTP Device Busy)
```

**What *is* Confirmed by this run, and it is not nothing:** the release works and delivery
works. Both obstacles that killed runs 1–3 are gone. Physical presses reached the host as
real frames. **The write blockade is the only remaining obstacle to Experiment 7.**

### 5. The write that landed was the **first session after enumeration**. **Observed — one session, needs reproducing.**

This is the sharpest observation yet on the blockade. From the same log directory, in order:

| Time | Session | Result |
|---|---|---|
| 15:54:18 | 1 | write ISO 320 → **read-back `320`. LANDED.** |
| 15:54:31 | 2 | fresh-session read → `2000` (the 320 did not survive — expected, §3.3) |
| 15:55:03 | 3 | write ISO 320 → `0x2019` **refused** |
| 15:55:11 | 4 | → **refused** |
| 15:55:19 | 5 | → **refused** |
| 15:55:26 | 6 | → **refused** |
| 15:56:12 | 7 | → **refused**, read-back `1600` |

Seventy seconds separate the write that landed from four that did not, with no change of
mode, cable, battery or command. The successful one was the **first tethered session after
the camera enumerated**.

If that pattern holds, two things follow and both are actionable:

- the remedy is **mechanical** — force a re-enumeration, then write; and
- **a probe session must never be spent before the session that matters.** Attempt 3 opened
  with a capability probe at 15:54, which on this hypothesis consumed the one session that
  could have written. The experiment defeated itself.

It is also consistent with the earlier evidence that the blockade **lifted by itself at the
exact moment the camera re-enumerated** on 5 November (device `010 → 011`,
[F007](F007-the-320-write-did-land.md)).

**Observed, not Confirmed.** One session's ordering is not a mechanism; "first session
wins" and "a session that ends badly wedges the next" both predict it, and they imply
different remedies. `tools/xt1-usb-reset.py` exists to test the host-side half and **has
never been run against a live blockade.**

### 6. Incidental: the ISO enumeration changed size again. **Observed, corroborates D043.**

Today's `0x500F` enumeration carries **21** entries — `100`, `200`…`6400`, `12800`, `25600`,
`51200`, `Auto` — against **17** on 5 November, which began at `200` and ended at
`6400`/`Auto`. Same property, same mode, same body.

This is a second instance of the dynamic-enumeration effect that
[D043](../../DECISIONS.md) was raised on (where `expprogram` offered three values one day
and one the next). It further weakens any argument of the form *"the camera enumerates one
legal value, therefore the setting is unreachable"* — which is exactly the reasoning that
had DRIVE wrongly marked Disproved.

## Evidence

- `logs/exp-07-20261106-155300/` — `write-attempt-1.log` (the landed write, with the
  21-entry enumeration), `persistence-check.log`, `rearm/`, `rearm2/VERDICT.txt`,
  `rearm2/exif.txt`, `rearm2/frame-shutter-{1,2}.jpg`
- `logs/exp-18-write-boundary-20261106-160239/state-before.txt` — camera state recorded
  before a boundary-mapping run that the terminated run did not complete
- `protocol/usb-ptp/reference/library.c` (libgphoto2 2.5.31), Fuji device table
- [F003 §3](F003-dial-positions.md) — the owner's verbatim menu enumeration
- Owner's source for the five-mode guide: pal2tech, *How to Connect Your Fujifilm Camera to
  a PC or Mac* (covers X-T2/X-T3/X-T4)

## Limitations

- **§1's generational inference is not a Fujifilm statement.** Two independent lines agree
  that RAW-convert/backup-restore is absent from the X-T1; neither is authoritative. A third
  check would be Fujifilm's own X RAW Studio compatibility list.
- **§2 rests on the guide's description of `FIXED` vs `AUTO`, not on measurement.** Nobody
  has verified on this body that `FIXED` withholds the frame from the card. The
  counter-vs-frames observation is suggestive, not decisive. **`PC SHOOT AUTO` has never
  been entered by this project at all.**
- **§5 is one session's ordering.** Two mechanisms predict it; nothing here distinguishes
  them. It is also a *post-hoc* reading of a log that was not written to test it, which is
  the weakest form of support this project accepts — it earns an experiment, not a belief.
- The owner power-cycled the camera at 16:02–16:03 and it has been off the bus since, so
  **none of §4's recommendations have been tested.**
- An `exp-18` write-boundary run recorded a starting state and did not complete. Its one
  prior observation — a **white-balance write landing while ISO and shutter speed were
  refused** — is **unverified** and deliberately not carried into this finding's
  conclusions. If real it would mean the blockade is per-property rather than
  session-global, which would change the model substantially. It needs its own run.
- **The camera's white balance is currently `Daylight`** from that run; the factory default
  is `Automatic`. Owed restore.

## Next action

1. **Experiment 7, run 5**, with the §5 protocol: re-enumerate (`xt1-usb-reset.py`),
   then spend the **first** session on the write that matters — no capability probe first —
   and hold it open for the press. Needs the owner present. **Highest value in the project.**
2. **Experiment 19 — `PC SHOOT AUTO` writes** (§2). One session, no press, no owner beyond
   a connected camera. Could change the product's target mode.
3. **Experiment 20 — the first-session hypothesis** (§5), with `xt1-usb-reset.py`. Host-only.
4. **Experiment 18 — the write boundary** (per-property vs session-global), with its state
   restore completed.
5. Recommend `AUTO POWER OFF → OFF` to the owner before the next camera session (§3).
