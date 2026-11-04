# F003 — What position do the dead ISO and DRIVE dials report?

- **Date:** 2026-11-04
- **Milestone:** 01
- **Status:** **RUN AND ANSWERED** by the camera owner, on the camera, no computer.
- **Protocol:** [`docs/EXPERIMENTS.md` → Experiment 0](../EXPERIMENTS.md)
- **Headline:** the zero-hardware Auto-ISO route is **Disproved**. The DRIVE dial is stuck
  in the most benign position it could have been stuck in. A third damaged control was
  discovered that was not in the directive.

## Task

The ISO and DRIVE dials are physically damaged, but the camera's firmware still reads
*something* from the contacts. Which position does each one report? And is that position
one whose value is configurable from the undamaged rear-button menu?

## Hypothesis

Two of the X-T1's ISO dial positions are pointers to menu-stored values rather than fixed
values:

- **`A`** → Auto-ISO, with the AUTO1/2/3 ranges set from the shooting menu.
- **`H`** → a menu-assigned high ISO value.

If the dead ISO dial happened to report either, usable ISO control already existed today
through the undamaged rear buttons, with no hardware and no protocol work. Supporting
evidence that this is the real firmware architecture and not a guess: the Fuji PTP
property space contains `PTP_DPC_FUJI_ISOAutoSetting1/2/3` (`0xD115`–`0xD117`) and
`PTP_DPC_FUJI_ISODialHn1/2` (`0xD332`/`0xD333`) — properties that exist precisely because
those dial positions index menu-stored values. See
[F002 §4](F002-libgphoto2-xt1-support.md).

## Method

Camera only, no computer. Carried out by the camera owner; the agent cannot rotate a dial
or read the camera's LCD.

## Results

| # | Observation | Reported value | Confidence |
|---|---|---|---|
| 1 | ISO as displayed by the camera | **a fixed number** (not `A`, not `H`, not dashes) | Observed |
| 2 | `MENU → SHOOTING MENU → ISO AUTO SETTING` | **present but greyed out — will not open** | Observed |
| 3 | DRIVE behaviour, shutter held down | **one frame only — single-frame mode** | Observed |
| 4 | `MENU → SET UP` PC-connection options, verbatim | `MTP(PTP)`, `PC SHOOT AUTO`, `PC SHOOT FIXED` | Observed |
| 5 | Other affected controls | **camera is stuck in Av (aperture-priority) mode** | Observed |

The exact ISO number displayed was not recorded; see *Limitations*.

### 1. The ISO dial reports a fixed numeric position — the Auto-ISO route is dead

Rows 1 and 2 agree and corroborate each other. The dial is not reporting `A`, and the
greyed-out `ISO AUTO SETTING` menu is the firmware's own confirmation of that: on a
working X-T1 that menu item is enterable only when the dial sits at `A`, because
otherwise there is no Auto-ISO mode for it to configure.

So the firmware is receiving a **valid, decodable, non-auto** dial code, and it is
honouring it. This is the worst of the four outcomes the experiment anticipated:

- There is no menu lever for ISO. The rear buttons cannot reach it.
- The camera is not in a confused fallback state that a remote write might win by default.
  It is confidently reporting a number.
- **ISO is locked at one value until something overrides the dial read.**

**Confidence: Observed** — two independent on-camera observations agree.
**The zero-hardware Auto-ISO route for objective #1 is Disproved.** Recorded as
[D005](../../DECISIONS.md).

A useful corollary for later: the greyed-out menu proves the firmware gates its *UI*
on dial position. It says nothing about whether the PTP property layer is gated the same
way. Those are different code paths, and Experiment 3 tests the second one.

### 2. The DRIVE dial is stuck at single-frame — the luckiest possible failure

Of the drive dial's positions (S, CL, CH, BKT, ADV, multiple exposure, panorama, movie),
it is stuck at `S`. Single frame is:

- the position almost all stills shooting uses anyway,
- the only position that does not surprise you when you press the shutter,
- and not a mode that silently degrades image quality or exposure.

Objective #2 is therefore **real but not urgent**. The camera is fully usable for ordinary
photography with DRIVE stuck here; what is lost is burst, bracketing and the ADV filters.
That reorders the project — see [D007](../../DECISIONS.md).

**Confidence: Observed** (behavioural test, which is the correct test — the displayed
drive icon could lie, a frame count cannot).

### 3. The camera has a tether-shooting mode, and it is not called what the docs say

Row 4 is the operational unblock for Experiments 1–4. The three options are:

| Menu option | What it is | Use for this project |
|---|---|---|
| `MTP(PTP)` | storage/file-transfer profile | **avoid** — minimal property set, looks exactly like "remote control is impossible" |
| `PC SHOOT AUTO` | tether profile, entered when a host is detected | acceptable |
| `PC SHOOT FIXED` | tether profile, always on | **use this** — deterministic, no mode-switch race |

`PC SHOOT FIXED` is the one to select for every USB experiment: it removes the question of
whether the camera happened to switch profiles at the right moment. **Confidence:
Observed** that the options exist with this wording; **Inferred** that `PC SHOOT *` is the
tether profile libgphoto2's Fuji capture path expects.

### 4. Unplanned finding: a third damaged control, and it is on the other plate

Row 5 was volunteered in answer to "anything else dead?" and it changes the project's
scope. The camera is **stuck in Av (aperture-priority)**.

On an X-T1 there is no PASM dial; exposure mode is *derived* from two physical positions:

| Shutter-speed dial | Aperture ring | Resulting mode |
|---|---|---|
| `A` | `A` | Program |
| `A` | set | **Aperture priority ← where this camera is stuck** |
| set | `A` | Shutter priority |
| set | set | Manual |

Being stuck in Av while the aperture ring still works means the **shutter-speed dial is
reporting `A`** and will not report anything else. That dial is on the top-**right**
plate, not the damaged top-left one. Either the damage is more extensive than the
directive describes, or the two plates share a flex. **Confidence: Inferred** — it is the
only configuration that produces a stuck Av on this body, but it has not been confirmed
by watching the displayed shutter speed while rotating the dial. A follow-up question is
out to the owner.

Consequences:

1. **Shutter speed joins the list of controls to restore.** It was not in the directive's
   objectives. It is addressable over PTP — `shutterspeed` → `PTP_DPC_FUJI_ShutterSpeed`
   `0xD219`, with a real setter, plus a dedicated step opcode `PTP_OC_FUJI_SetShutterSpeed`
   `0x902C`. See [F002 §5](F002-libgphoto2-xt1-support.md).
2. **The camera is nevertheless usable today.** Av with a working aperture ring, a working
   exposure-compensation dial and a fixed ISO is a coherent, shootable configuration. The
   one thing that genuinely hurts is ISO: a camera locked to a single sensitivity cannot
   follow changing light.
3. **This sharpens objective #1 rather than diluting it.** ISO is the control whose loss
   actually constrains shooting, and it is now confirmed to have no menu-side workaround.

## Evidence

Owner's answers to the Experiment 0 question card on
[KJ-1](/KJ/issues/KJ-1), 2026-11-04. Primary evidence an agent cannot produce: the owner
read the camera's own displays and counted frames off its own shutter.

No photographs of the camera screens were captured. If any are taken later they belong in
`docs/findings/media/` — they would upgrade rows 1–3 from *Observed* to *Confirmed*.

## Limitations

1. **The exact ISO number was not recorded.** It matters more than it looks: the specific
   value tells us which contact pattern the broken dial is decoding as, and whether that
   pattern is plausibly an all-open or all-shorted fallback. A dial stuck at the extreme
   end of its range reads differently from one stuck mid-range.
2. **Row 5 is inferred, not confirmed.** Whether the shutter-speed dial is dead, stuck, or
   simply at `A` has not been distinguished by direct test.
3. **Two cheap zero-hardware levers remain unchecked** and were not part of the original
   Experiment 0 script — see *Next action*. Objective #1 should not be declared
   hardware-only until both are ruled out.
4. Nothing here says anything about the PTP property layer. All five rows are observations
   of the camera's own user interface.

## Next action

Experiment 0 answered its question, but it also raised two cheap checks that could still
retire objective #1 with no hardware and no protocol work. Both are rear-button only, both
take minutes, and both are now **Experiment 0b** in
[`docs/EXPERIMENTS.md`](../EXPERIMENTS.md):

- **Fn-button assignment.** `MENU → SET UP → FUNCTION (Fn) SETTING`. If `ISO` appears in
  the assignable-function list for any Fn button, ISO becomes settable from an undamaged
  button and objective #1 is solved outright. Whether Fujifilm includes `ISO` in that list
  on a body that has a dedicated ISO dial is **Unknown** — worth two minutes to find out,
  not worth asserting either way. Note `PTP_DPC_FUJI_SetFunctionButton` `0xD361` exists, so
  the assignment is also a remotely-writable property if the menu refuses.
- **The `Q` menu's ISO tile.** Whether it is editable or display-only on this body is
  likewise **Unknown**.

Then the USB channel, now that the tether menu wording is known: Experiments 1 and 2 with
the camera in `PC SHOOT FIXED`, followed by Experiment 3 — which, after this finding, is
the whole ballgame for objective #1.
