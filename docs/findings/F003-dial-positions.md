# F003 — What position do the dead ISO and DRIVE dials report?

- **Date:** —
- **Milestone:** 01
- **Status:** **NOT YET RUN.** Needs the camera and the user's hands. ~15 minutes.
- **Protocol:** [`docs/EXPERIMENTS.md` → Experiment 0](../EXPERIMENTS.md)

## Task

The ISO and DRIVE dials are physically damaged, but the camera's firmware still reads
*something* from the contacts. Which position does each one report? And is that position
one whose value is configurable from the undamaged rear-button menu?

## Hypothesis

Two of the X-T1's ISO dial positions are pointers to menu-stored values rather than fixed
values:

- **`A`** → Auto-ISO, with the AUTO1/2/3 ranges set from the shooting menu.
- **`H`** → a menu-assigned high ISO value.

Supporting evidence that this is the real firmware architecture and not a guess: the Fuji
PTP property space contains `PTP_DPC_FUJI_ISOAutoSetting1/2/3` (`0xD115`–`0xD117`) and
`PTP_DPC_FUJI_ISODialHn1/2` (`0xD332`/`0xD333`) — properties that exist precisely because
those dial positions index menu-stored values. See
[F002 §4](F002-libgphoto2-xt1-support.md). **Confidence: Confirmed** that the properties
exist; **Inferred** that they map to the X-T1's menu items.

So if the dead ISO dial happens to report `A`, usable ISO control already exists today,
through the rear buttons, with no hardware and no protocol work. If it reports a fixed
number, there is no menu lever and the external interface is the only route.

## Results

*To be filled in. Record what the camera actually displays, verbatim — including whether
ISO shows as a number, `A`, `AUTO`, `H`, or blank/dashes. Do not normalise it.*

| Observation | Value | Confidence |
|---|---|---|
| ISO as displayed in viewfinder / rear LCD | | |
| ISO as displayed in the `Q` quick menu | | |
| `MENU → SHOOTING MENU → ISO` — greyed out or editable? | | |
| `MENU → SHOOTING MENU → ISO AUTO SETTING` — enterable? editable? | | |
| If ISO reads `A`: does ISO actually vary between low and bright light? | | |
| DRIVE behaviour — single frame or burst when holding the shutter? | | |
| Which other controls on the damaged plate are affected? | | |
| Exact wording of `MENU → SET UP → …` PC connection mode options | | |

The last row is for Experiment 1 rather than Experiment 0, but it is on the same menu
trip, so it is cheaper to collect at the same time.

## Evidence

*Photographs of the camera screen are ideal here — they are the only primary evidence an
agent cannot produce. Attach them to the task or drop them in `docs/findings/media/`.*

## Limitations

*To be filled in.*

## Next action

Depends entirely on the result:

- **ISO reports `A` and AUTO settings are editable** → objective #1 has a working
  zero-hardware answer. Document it, then reassess whether the ESP32 is still wanted for
  ISO or only for DRIVE and the extended settings.
- **ISO reports `H` and the H value is assignable** → a single selectable ISO, no range.
  Partial answer; worth having.
- **ISO reports a fixed number** → no menu lever. The external interface is the only
  route and Experiment 3 becomes the whole ballgame.
- **ISO reports nothing / dashes** → the firmware is getting no valid dial read at all,
  which is a different and more interesting failure mode. Record it carefully; it may
  mean the firmware is in a fallback state that a remote write could win.
