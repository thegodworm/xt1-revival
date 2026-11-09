# F033 — The release is gated camera-side, not blockaded; the USB-reset remedy is Disproved

**Date:** 2026-11-09 (00:13–00:20) · **Experiment:** exp-24 counter control (**INVALID**),
plus the first live test of `tools/xt1-usb-reset.py` against an active blockade
**Agent:** Lhan (01/06)
**Camera touched:** two ISO property writes (1250 → 320 → 1250, restore verified by
read-back per `D019`), one bus-level USB reset, three refused capture attempts. No frame was
taken, no file deleted, no card operation, firmware and calibration untouched.

---

## Task

`F032` rests on a **null**: the shutter actuation counter reading 48859 across 49 hours.
Three identical readings are consistent with *a camera that took no photographs* and equally
with *a counter that has stopped working*. `F032` did not test the second, and a null without
a positive control for its instrument is exactly the shape of claim this project has had to
retract before (`F019`, `F020`).

So: make the counter move on purpose, and see whether it does.

## Hypothesis

One host-triggered capture in `PC SHOOT FIXED` — an action performed successfully on 5 and
6 November — should take the counter 48859 → 48860. If it does, `F032`'s instrument is
proven live and the null stands on a control. If the counter refuses to move while a frame is
demonstrably taken, `F032` collapses.

## Results

### The control could not be run — the camera refuses to fire

```
$ xt1-gphoto2 --get-config shuttercounter --capture-image-and-download --get-config shuttercounter
Current: 48859
*** Error ***  PTP Device Busy
ERROR: Could not capture image.
Current: 48859
```

Three capture attempts, all refused with the camera's own `0x2019`. No frame delivered.

**So the positive control for `F032` is INVALID, not negative.** It is recorded as such. The
question *"is the counter frozen?"* remains **open**, and `F032` is amended to say so rather
than leaving its null looking better supported than it is.

### The USB-reset remedy does not clear it — Disproved

`tools/xt1-usb-reset.py` was written on 6 November to test the one remedy that had ever been
seen to lift this blockade: on 5 November it cleared **by itself at the exact moment the
camera re-enumerated** (`F007`). The tool forces that re-enumeration host-side. It had never
been run against a live blockade in the three days since.

```
xt1-usb-reset: USBDEVFS_RESET issued
xt1-usb-reset: back on the bus at /dev/bus/usb/003/008
```

The reset succeeded and the body came back. **The capture was refused again**, including in
the first session after re-enumeration — the session that `F018` identified as the one that
can write.

**Disproved for this instance** (not for the 5 November property-write blockade, which was a
different symptom). The standing advice that re-enumeration is the remedy to try first is
withdrawn for the release.

> **AMENDED 2026-11-09 00:27 — the tool was never doing the thing that works.** `F034`
> tested it against the *property-write* blockade too, and it failed there as well — then an
> unprompted re-enumeration lifted that blockade on the identical command minutes later. The
> difference is visible in one number: `USBDEVFS_RESET` returns the body at **the same USB
> device number** (`008` → `008`), while a genuine re-enumeration changes it (`008` → `009`).
>
> So this verdict is **correct as written but for a sharper reason than it gives**: the tool
> is not a weak version of re-enumeration, it is a different event. The 5 November
> observation that re-enumeration lifts the blockade is **not** refuted by this run and
> should not be read as refuted — only the host-side tool is. See `F034`.

### The discriminator: property writes land while the release is refused

```
$ xt1-gphoto2 --get-config iso --set-config iso=320 --get-config iso
Current: 1250
Current: 320     <- the write LANDED, verified by read-back in the same session
```

Restored to 1250, restore verified.

| | |
|---|---|
| link, session, `PC SHOOT FIXED` profile (168 properties) | **working** |
| property reads | **working** |
| **property writes** | **working** — ISO 1250 → 320 → 1250 |
| **shutter release** | **refused, every attempt** |

A protocol-level or session-level blockade would not be this selective. **This is the exact
signature of `F016`:** on 6 November the release was refused on every path while ISO writes
landed, and the cause was identified and fixed by the owner — **`SHOOT WITHOUT LENS = OFF`**,
reverted by the body's factory reset. The camera gates the release on that setting because
this lens is manual with no electronic contacts, and `LensModel` reads empty over USB.

**Confidence: Observed** for the pattern, **Inferred** for the cause — it is the same
signature from the same body with the same lens and the same known reverting mechanism, but
nobody has looked at the menu item tonight. One look settles it.

### Why this matters beyond the fix

**It corroborates `F032`'s reading (a) by an independent mechanism.** If the release is gated
off, the body **physically cannot expose**, whatever else is wrong with it. That is a
mechanical reason for a zero count that does not depend on the counter being trustworthy at
all — and it converges with the counter evidence rather than restating it.

Two independent facts now point the same way: the count did not move, and the release is
gated shut. Both say **the body was not photographing**, which is what reading (a) claims.

**The limit, stated rather than glossed:** nobody has established *when* `SHOOT WITHOUT LENS`
reverted. If it went off before 7 November 21:02, it covers the whole fault episode and
reading (a) is strongly supported. If it reverted later, the corroboration shrinks to
tonight. The owner's report of a date-and-time prompt on 7 November is consistent with a
reset in that window, and the eight look settings captured tonight are **all at factory
defaults** — but neither dates the revert. `Unknown`, and it is the next thing worth pinning.

**And it weakens the frozen-counter alternative without excluding it.** The counter was
demonstrably live on 6 November (48851 → 48854 → 48859). For the frozen reading to hold, it
would have to have stopped between 23:18 on 6 November and now, by coincidence at the same
value. Possible; no longer symmetric with the alternative.

## Limitations

- The positive control is unrun. `F032`'s null has no instrument control behind it yet, and
  that is blocked on the same single menu item.
- The cause of the release gate is Inferred from signature, not read from the menu.
- Three refused captures are three refusals, not an exhaustive test of release paths; a
  body-triggered press was not attempted (the owner was not asked to press).

## Next action

1. **`MENU` → `SET UP` → `SHOOT WITHOUT LENS` → `ON`.** Twenty seconds, the owner's hands,
   rear controls (undamaged). It unblocks the counter control, Experiment 7, and `exp-20` —
   all three of which currently cannot run, and all three of which would otherwise produce
   refusals that *look* like results. This is the single highest-value item in the project
   right now.
2. Then the counter control re-runs in the same session and `F032` gets its control.
3. Then **Experiment 7** becomes runnable for the first time with all three of its historical
   obstacles cleared.
4. While in the menu, worth confirming the rest of the post-reset checklist in
   `docs/RECOVERY.md` Step 4: `AUTO POWER OFF` → `OFF` (the owner reports this done at
   23:08, which accounts for the 00:06:53 disconnect), and `MOUNT ADAPTOR SETTING` → 50 mm so
   EXIF records a focal length.
