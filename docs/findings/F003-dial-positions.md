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

---

# Experiment 0b — the last two zero-hardware ISO levers

- **Date:** 2026-11-04
- **Status:** **RUN AND ANSWERED** by the camera owner.
- **Headline:** both levers are **Disproved**. ISO *is* offered in the Fn-assignment list
  and the `Q` menu *does* show an ISO tile — and neither will change the value. Objective
  #1 has no remaining menu-side route. More importantly, the *manner* of failure changes
  the diagnosis: ISO is not merely UI-gated, it is pinned at the value store.

## Results

| # | Question | Answer | Confidence |
|---|---|---|---|
| 0b.1 | Does `ISO` appear in the Fn-button assignment list? | **Yes — and assigning it has no effect.** The function is assignable; pressing the button does not change ISO | Observed |
| 0b.2 | Is the `Q` menu's ISO tile editable? | **No.** It displays the value; turning a command dial will not change it | Observed |
| 0b.3 | Which ISO number is displayed? | Not determined. The owner had already disassembled the camera | Unknown |
| 0b.4 | Does the shutter-speed dial do anything? | **No.** Display stays at `A` regardless of dial position | **Observed** — upgraded from Inferred |
| 0b.5 | Camera availability for tethering | Connected to the host during this session | Observed |

Additionally volunteered: the owner has **opened the camera** and reports ~99% confidence
that the entire left-side control cluster is dead — the ISO dial and the drive-mode dial
(positions BKT, CH, CL, S, panorama, Adv).

## Interpretation

### 1. Three independent UI paths to ISO, all blocked — and that is worse than it sounds

The evidence now reads:

| Path | Behaviour |
|---|---|
| `ISO AUTO SETTING` menu | Greyed out (Experiment 0) |
| Fn button assigned to ISO | Assignable, press has no effect |
| `Q` menu ISO tile | Displays value, will not change it |

Experiment 0 concluded that the firmware "gates its UI on dial position". That reading was
too generous to the project. A UI gate would explain *one* greyed-out menu. It does not
explain an Fn handler that accepts the assignment and then declines to act, nor a `Q` tile
that renders the current value and refuses to edit it.

The better explanation is that **ISO is not a stored setting on this body at all** — it is
a *derived read* of the dial contacts, re-evaluated continuously. Every UI path that
displays ISO reads the dial; every path that would change it has nothing to write to,
because the dial position *is* the value. That is consistent with all three observations
and with the X-T1's design as a camera with absolute-position mechanical dials.

**This lowers the prior on the PTP write succeeding**, and that should be said plainly
rather than discovered at Experiment 3. If ISO is a continuous read of a hardware contact,
a `SetDevicePropValue` on `0x500F` has the same problem the Fn handler has.

The counter-argument is real but narrower than previously implied: Fujifilm's
`0xD207 PriorityMode` exists specifically so the host can take authority during tethering,
and the entire point of a tethering mode is that the camera stops honouring its own
controls. So the question is no longer "can a write beat the dial" but "**does the
tethering code path read the dial at all**". That is a genuinely different code path, and
it remains **Unknown** — but it is now the single hinge of objective #1, not one test among
several.

### 2. The shutter-speed dial is confirmed dead, and the damage is not confined to the left plate

Experiment 0 inferred this from the stuck aperture-priority mode. It is now directly
observed: the display stays at `A` wherever the dial is put. The shutter-speed dial is on
the top-**right** plate, so either the damage is wider than the directive's description, or
the two plates share a flex circuit. **Observed**, cause **Unknown**.

Net damage inventory: ISO dial, drive-mode dial (both top-left), shutter-speed dial (top
-right). Working: aperture ring, exposure-compensation dial, all rear controls, shutter
button (previously repaired).

### 3. The camera being open reopens a route that D005 did not close

[D005](../../DECISIONS.md) disproved the Auto-ISO route *in software* — the dial does not
report `A`, so Auto-ISO cannot be reached from the menu. It did **not** disprove reaching
`A` **at the contacts**.

The X-T1's ISO dial is an absolute-position encoder: a small set of contacts producing one
code per detent. If the failure is a torn trace or a worn conductive layer leaving an open
circuit, then bridging the pads that correspond to the `A` detent would make the firmware
read `A` — at which point Auto-ISO becomes live and its AUTO1/2/3 ranges are configurable
from the undamaged rear buttons. Objective #1 would be solved with a solder joint and no
ESP32, no protocol work, and no custom firmware.

This is **Inferred and unverified**, and it carries real preconditions: the contact pattern
for `A` has to be determined, the flex has to be repairable or jumperable, and safety rules
4 and 5 apply in full — no probing of unidentified contacts without establishing what they
carry. It is also irreversible in a way the software routes are not, since it would pin ISO
to Auto permanently unless a switch is fitted.

It is recorded here because the owner has the camera open *now*, which is the one moment
when examining the flex is nearly free, and because it is the only route that would make
objective #1 independent of whether the PTP write works. Logged as
[D011](../../DECISIONS.md).

## Limitations

- 0b.3 is unanswered, so the ISO value the broken dial decodes to is still unknown. It
  matters for a contact-level repair (it identifies which code the contacts are currently
  producing) and is recoverable later from the EXIF of any recent frame.
- "99% the whole left side is dead" is the owner's assessment from inspection, not a
  continuity measurement. Treated as Observed for planning, not as a characterised fault.
- Nothing in Experiment 0b touches the PTP layer.
