# F032 — The camera recorded zero shutter actuations across the entire fault episode

**Date:** 2026-11-09 (00:00–00:07) · **Experiments:** exp-23 probe (read-only), DRIVE
descriptor read (read-only), `recipe capture` (read-only), exp-21 drain (INCONCLUSIVE)
**Agent:** Lhan (01/06)
**Camera touched:** reads only. No property was written, no release was triggered, no file
was deleted, no card operation was performed. Firmware and calibration untouched.

---

## Task

The camera enumerated at **00:00:31**, four seconds after a check that showed nothing, in
the `PC SHOOT FIXED` profile the owner set at 20:44 on 8 November. Three measurements were
queued behind exactly that state. This records what the live window produced before the
body left the bus at **00:06:53** — a 6 minute 22 second window.

## Hypothesis

The fault has been described throughout as the body producing **two photographs**, the
second stranded on a black screen. Every candidate cause on the ranked list — the stuck
release, the two-frame drive mode, the stranded frame in a tethered mode, and the interval
timer proposed in `F031` — shares one prediction: **that exposures were actually taken.**

Nobody had tested that prediction. It is testable without a live session during the fault,
because the camera keeps its own actuation count and that count only ever rises.

## Method

1. `tools/xt1-ptp.py probe` — read-only, direct PTP, confirms the connection mode from the
   camera rather than from report.
2. `tools/xt1-ptp.py desc 0xd201` — read-only DRIVE descriptor.
3. `python3 -m xt1bridge recipe capture` — read-only; banks the eight look settings.
4. `shuttercounter` read three times across the window.
5. The counter's own properties checked against the recorded history, rather than assumed:
   monotonicity, and whether a factory reset clears it.
6. `tools/exp-21-drain-pending.sh "PC SHOOT FIXED" --minutes 4`.

## Results

### Connection mode — confirmed from the camera

```
model        : X-T1          firmware : 5.52
serial       : 59333130303415111953B03021E39A
properties   : 168           <- PC SHOOT tethering profile
```

168 properties. `MTP(PTP)` has 4. The owner's menu change is confirmed by the camera, not
taken on report — which matters, because an unrecorded connection mode has invalidated a
whole session's otherwise-good evidence once already (`D009`).

### The actuation counter has not moved since before the fault was reported

| when | reading | source |
|---|---|---|
| 5 nov 11:28 | 48825 | `exp-07-rearm-20261105-112809/shuttercounter-end.value` |
| 6 nov 10:24 | 48849 | `exp-07-rearm-20261106-102408/shuttercounter-start.value` |
| 6 nov ~15:00 | 48851 → 48854 | `F018` |
| **6 nov 23:18** | **48859** | `exp-19-baseline-20261106-231749/03-prestate.txt` |
| **7 nov 21:32** | **48859** | `NOT-A-RESULT-exp19-smoketest-20261107-213257/02-prestate.txt` |
| **9 nov 00:03 / 00:04 / 00:04:50** | **48859** | this run, three reads |

The fault was first reported at **21:02 on 7 November** and reported as still reproducing
on a **fresh battery** at **14:19 on 8 November**, and as firing *with nobody touching the
camera* at **19:20 on 8 November**. The bracketing readings at 6 nov 23:18 and 9 nov 00:04
strictly contain that whole episode.

**Zero actuations in 49 hours spanning every reported occurrence.**

### Why one reading bounds a window nobody was watching — checked, not assumed

This claim depends entirely on the counter being monotonic and not reset-clearable, so both
were tested against the record rather than taken on faith:

- **Monotonic.** Nine readings across five days, never once lower than its predecessor.
  **WITHDRAWN 2026-11-09 00:27 — the counter has since been observed to go down.** See
  the second amendment at the foot of this finding, and `F034`.
- **Survives a factory reset.** The body factory-reset itself on the morning of 6 November
  (owner-confirmed, with the date-and-time prompt as the discriminator). The counter read
  **48825 before and 48849 after** — it rose through the reset. So the reset does not zero
  it, and a reset cannot explain a missing count.
- **It tracks real releases.** On 5 November it moved under the owner's own presses while
  frames were delivered, and on 6 November a frame saved to the **card** also counted. So
  it is not host-delivery-specific.

One honesty note on its precision: 5 November records ten frames reaching the host against
a counter movement of nine (48816 → 48825). So per-frame fidelity is **not** established to
±1, and no claim here rests on it. The claim rests on the distinction between zero and many,
which a possible off-by-one does not touch.

### Confidence

**Observed, and strong for what it covers.** The measurement is a comparison of two
recorded numbers with no inference step — the property this project's retractions have all
lacked. What it does *not* settle is interpretation, below.

> ### AMENDED 2026-11-09 00:20 — this null has no positive control yet, and it should have
>
> Three identical readings are consistent with *a camera that took no photographs* and
> equally with *a counter that has stopped working*. **This finding did not test the second
> one**, which is the same defect `F019` and `F020` exist to prevent: a null quoted without a
> control for the instrument that produced it.
>
> The control was attempted immediately afterwards — one host-triggered capture, which should
> have taken the counter to 48860. **It could not run: the camera refuses to fire** (`0x2019`,
> three attempts). So the control is **INVALID, not passed**, and the frozen-counter
> alternative stays **open**. → `F033`
>
> Two things partly offset it, and neither is a substitute:
>
> - The counter was demonstrably live on 6 November (48851 → 48854 → 48859), so a frozen
>   reading needs it to have stopped between 23:18 that day and now, at that exact value.
> - `F033` found the release **gated shut camera-side** while property writes land. A gated
>   release means the body **physically cannot expose** — an independent mechanical reason for
>   a zero count that does not rely on the counter at all, and it converges with reading (a)
>   below rather than restating it. What is *not* established is when that gate closed.
>
> The control is blocked on one menu item (`SHOOT WITHOUT LENS` → `ON`) and should be the
> first thing re-run after it.

> ### AMENDED 2026-11-09 00:27 — the control PASSED, and the same session broke pillar 2
>
> The owner set `SHOOT WITHOUT LENS` → `ON`. The control then ran and **passed**: one host
> capture took the counter **48859 → 48860** and delivered a real 568 KB frame
> (`X-T1`, `Ver5.52`, 1/250, 50 mm). **The counter is not frozen**, and the frozen-counter
> alternative raised in the amendment above is **closed**. → `F034`
>
> **But five minutes later the counter read `48859` again.** Two independent invocations had
> recorded `48860`; the third read, after a `USBDEVFS_RESET` and a spontaneous
> re-enumeration, was lower. **So the monotonicity claim in §"Why one reading bounds a
> window" is withdrawn.**
>
> That matters to this finding specifically, not just in general. If an increment can be
> held in volatile memory and lost when the USB stack restarts, **a count that did not move
> no longer establishes that no frames were taken** — and the body power-cycled and
> re-enumerated repeatedly across the two days nobody was watching.
>
> What survives, and why the headline still holds:
>
> - The **6 November factory reset** is untouched: the count rose *through* it
>   (48825 → 48849). A software reset flushes; a bus reset does not.
> - `F033`'s mechanical argument is now the **stronger** of the two. With
>   `SHOOT WITHOUT LENS = OFF` the release is gated shut, so the body cannot expose at all,
>   and that conclusion never depended on the counter. It started as corroboration for this
>   finding and has ended up carrying it.
>
> So: **headline retained, its own evidence downgraded.** This finding is no longer the
> reason to believe the camera took no photographs; `F033` is. The open question is when the
> lens gate closed, which would decide how much of the fault window it covers.

## Two readings, and I am not choosing between them

**(a) The "two shoots" were not exposures.** Whatever the owner saw and heard, the camera
did not photograph. On this reading the fault is a **startup or initialisation fault** — a
mechanical shutter cycling as part of a boot sequence that then halts with a blank screen —
not a release fault. It accounts for the power switch being ignored (the body never reaches
the state where it handles it) and for the menu being unreachable.

**(b) Stranded captures do not increment the counter.** If the count is taken at capture
*completion*, then frames that complete nowhere — neither card nor host — would never be
counted, and every existing candidate survives untouched.

Nothing measured distinguishes these. The record constrains (b) only this far: the counter
is known to count card-saved and host-delivered frames, and a stranded frame is neither, so
(b) is a live possibility rather than a stretch.

> **AMENDED 2026-11-09 23:22 — the separating test ran, and (b) did not survive in the form
> it was written.** A host-triggered capture in `PC SHOOT FIXED` with the download declined
> took the counter **48861 → 48862** immediately, before anything was retrieved, while the
> frame sat in `/store_10000001/DSCF0001.jpg` (EXIF ISO 1600, 1.9 s, 4896×3264). Both
> instruments moved before any delivery. So a frame with no destination still counted, and
> the zero no longer needs an uncounted-frame account: the camera was not completing
> captures at all. That is reading (a), and `F033`'s mechanical gate is what carries it.
>
> **The hole left open, deliberately:** the fault's frames had **no host attached**, and this
> test's frame had one. A body that cannot complete `InitiateCapture` with nothing on the
> cable could still go uncounted, so (b) is **narrowed to the no-host case**, not Disproved.
> → `F037`

**What would separate them:** a single host-triggered capture in `PC SHOOT FIXED` with the
host declining the download, then a counter read. That produces a frame with nowhere to go
on purpose, under control, and asks whether it counted. It needs the camera and ten
minutes, and it writes no setting.

## What this does to the ranked causes

| candidate | status before | now |
|---|---|---|
| stuck-closed shutter release | Disproved (`F031`) | unchanged — and (a) removes its last symptom |
| **interval timer** (`F031`'s new lead) | proposed as the best fit | **argued strongly against** |
| two-frame drive mode (multiple exposure) | live | **argued against** under (a), untouched under (b) |
| stranded frame in a tethered mode | Unknown (`F030` withdrew its premise) | untouched — it *is* reading (b) |
| startup / initialisation fault | not on the list | **new, and (a) is its evidence** |

### A correction to F031, from a measurement I could have taken before proposing it

`F031` offered the **interval timer** as *"the candidate I should have thought of first"*,
on the strength of it being the one setting whose job is to fire the shutter unattended.

An interval timer takes **real exposures**. The counter says there were none. So the
hypothesis predicts a number, the number was already obtainable from a property this
project has read nine times, and it comes back against it.

This is a different error from `D070`'s — that was re-deriving a fact the repo already held
and getting it less right. This one is proposing a mechanism without first asking what it
predicts about an instrument already in hand and already trusted. The reflex that was
missing is cheap: before naming a cause, ask what it implies for every quantity already
measurable, then go and look. `D071`.

It is not Disproved. Under reading (b) an interval-timer frame stranded in `FIXED` would go
uncounted like any other. But it no longer leads.

## Also measured

**DRIVE (`0xD201`) is unchanged, and now has a second data point.**

```
datatype   : UINT16        camera says: READ-WRITE
current    : 4             factory    : 4
enumerates : 1 value(s) -> 4
```

`current` **and** `factory` are both 4, identical to 6 November — across the fault, the
clearance, and a factory reset. Earlier sessions saw libgphoto2 label this property
differently on different days (`single` vs `Self-timer`), which fed a since-withdrawn claim
that the legal value had changed. The **raw value has never changed.** The variation was in
the label, not the camera — consistent with the standing note that the value→label map is
untrustworthy on this body.

**Settings backup taken** — `calibration/settings-20261109-0003.json`. All eight look
settings read back at factory defaults (PROVIA/Standard, Automatic WB, DR 100, tone and
colour at 0), consistent with the 6 November reset and with nothing having been written
since. This body has no USB backup/restore connection mode (`F018`), so this file is the
only settings backup it has. Noise reduction is recorded as its raw wire value `8192` and
deliberately not interpreted, per the recipe layer's refusal to guess that scale.

**Experiment 21 — INCONCLUSIVE, and correctly so.** Zero frames delivered in 238 s, but the
camera left the bus mid-wait (`PTP I/O Error`, disconnect logged at 00:06:53), so the
closing counter read failed and nothing can be attributed. The script returned
`INCONCLUSIVE` rather than a negative — the branch amended for exactly this. A negative here
would have been weak anyway; an unattributable one is worth nothing, and is recorded as
worth nothing.

## Limitations

- Reading (a) versus (b) is unresolved, and it decides whether the fault was ever a capture
  at all. The separating test is named above.
- The window was 6 minutes 22 seconds. The body left on its own. `AUTO POWER OFF` was
  reported set to `OFF` on 6 November, so this disconnect is unexplained and is the sixth
  session interrupted by the body leaving the bus unprompted.
- The fault is currently **not reproducing** — the owner cleared it on 8 November. Every
  reading here is of a healthy body, so none of it observes the fault directly.
- No DRIVE write was attempted. See below.

## Next action

1. **The separating test** (host-triggered capture with the download declined, then a
   counter read) — ten minutes, writes no setting, decides between (a) and (b).
2. **Experiment 7** remains the project's one decisive open question and needs the owner to
   press the shutter inside a held session.
3. **The DRIVE write is deliberately not run.** `tools/xt1-ptp.py ask-drive` is built,
   tested and was authorised as a workstream, but running it unattended is a hazard specific
   to this camera: the DRIVE **dial is dead**, so a value that lands cannot be turned back by
   hand, and one of that property's plausible values is the multiple-exposure mode that sits
   in the leading two-frame story. Writing it while nobody is present risks re-creating the
   fault that was just cleared, with the owner's only remedy being a menu they have twice
   found unreachable. It needs the owner present and awake, not merely authorised. `D072`.
