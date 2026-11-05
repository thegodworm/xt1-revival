# F006 — Physical-press delivery works; property writes are blocked; Experiment 7's verdict is retracted

> **PARTIALLY SUPERSEDED by [F007](F007-the-320-write-did-land.md), 2026-11-05.**
> This finding was written from the logs of the **second** Experiment 7 attempt (11:28)
> and treated the first attempt (11:22) as having produced nothing. It had in fact
> written **ISO 320 successfully at 11:22:48**, verified by in-session read-back.
> Specifically wrong below: **§4's claim that today's `320` write failed**, and the answer
> "no, that wasn't me" given to the operator — the `6400 → 320` change *was* us. §2's
> retraction of the `NOT HONOURED` verdict **stands**: that verdict rested on the 11:28
> attempt, whose write genuinely did fail. §1 and §3 stand.

- **Date:** 2026-11-05
- **Milestone:** 01 (closing the one open question) / gates Milestone 03
- **Status:** **RUN**, partially invalid. One result Confirmed, one blocker Observed,
  one previously-reported verdict **retracted**.
- **Logs:** `protocol/usb-ptp/logs/exp-07-rearm-20261105-112809/` (with
  `VERDICT-RETRACTED.txt`), `protocol/usb-ptp/logs/exp-09-autoiso-113414/`
- **Headline:** Ten frames triggered by the **camera's own shutter button** were
  delivered to the host inside a tethered session — the delivery problem is solved. But
  the ISO write those frames were supposed to test **failed with `PTP Device Busy`**, so
  the frames say nothing about the question. The `NOT HONOURED` verdict the script
  emitted is **invalid and retracted**. Separately, **all property writes are currently
  refused** with `0x2019 PTP Device Busy`, which blocks the re-run.

## Task

Finish Experiment 7: does a frame taken with the camera's **own** shutter button honour
an ISO written by the host? Plus an operator question: ISO was observed changing without
any host write — was that us?

## Hypothesis

Expected one of HONOURED / NOT HONOURED, with the re-arm loop (D020) solving the session
dropouts that defeated the first attempt.

## Method

`tools/exp-07-rearm.sh`, target ISO `320`, 180 s windows, 25 min deadline, with
`shuttercounter` as press witness (D021). Followed by read-only probing of the live
camera and one attempted reversible write (`shutterspeed`) to test the blockade.

## Results

### 1. A physical press delivers to the host — Confirmed

| | |
|---|---|
| shutter counter | `48816` → `48825` (9 presses) |
| frames downloaded | **10** (one press yielded a RAF + JPEG pair) |
| trigger | the camera's own shutter button |

This settles the open worry from 10:28, when a press registered on the counter but no
frame arrived. Inside an open session the physical release delivers. The earlier miss was
a session gap caused by USB re-enumeration, not a property of the camera.

### 2. The ISO write never landed — so the verdict is invalid

From `attempt-1.txt`, in order:

```
The property 'Priority Mode' / 0xd207 was not set (0x2019: PTP Device Busy)
Failed to set new configuration value USB for configuration entry prioritymode.
The property 'ISO Speed'    / 0x500f was not set (0x2019: PTP Device Busy)
Failed to set new configuration value 320 for configuration entry iso.
```

In-session read-back: `Current: 2000`. Not 320. The camera was never handed authority
and never told about ISO 320. All ten frames came back at **ISO 1600** — the camera's own
value, which is exactly what writing nothing produces.

`VERDICT.txt` nevertheless printed `NOT HONOURED`, because the script branched on *did a
frame arrive* and never asked *did the write succeed*. **Retracted.** Correct outcome:
**INVALID — the question was not put to the camera.** See `VERDICT-RETRACTED.txt` and
D023. The script is fixed: the verdict is now gated on both gphoto2 not reporting a
write failure *and* the in-session read-back equalling the request.

This is the second instance of the same error class D019 was written for — treating a
downstream observation as evidence about an upstream step that never happened.

### 3. All property writes are currently refused — Observed, and a blocker

Reads are healthy; writes are not. Three independent attempts at 11:34–11:35:

| Attempt | Result |
|---|---|
| `prioritymode=USB` | `0x2019 PTP Device Busy` |
| `shutterspeed=1/15` | `0x2019 PTP Device Busy` |
| `iso=320` (no handover, twice, 3 s apart) | `0x2019 PTP Device Busy` |

Meanwhile `--get-config` on `iso`, `filmsimulation`, `expprogram`, `shutterspeed` and
`shuttercounter` all answer immediately and correctly. So the USB link, the PTP session
and the property layer are all alive — the camera is declining writes specifically.

F005 wrote `iso`, `shutterspeed`, `expprogram` and eight recipe parameters successfully
on 2026-11-04. The capability is real; its **availability is state-dependent**, which
matters a great deal for an accessory whose whole job is writing properties. See D022.

Not determined: what state the camera is in. Candidates, none tested — image review or
playback on the LCD after those 10 frames, a menu open, AF holding the property layer,
or power. The camera re-enumerated three times this morning (`006` → `007` → `010`),
which is consistent with low battery or a marginal cable.

### 4. ISO is moving, and not because of us — Observed

Operator question: *"iso changed was that you?"* **No.**

> **CORRECTED by [F007 §1](F007-the-320-write-did-land.md).** Partly yes. A host write of
> `iso=320` **succeeded at 11:22:48**, so the `6400 → 320` transition was us. The
> `2500 / 2000 / 1600` values below were never written by this project — that part of the
> answer stands. The table's `320 (today, **failed**)` is wrong: it failed at 11:28 and
> succeeded at 11:22:48.

| Time | ISO reported | Source |
|---|---|---|
| ~10:20 | 6400 | camera's own display, operator-reported |
| ~10:28 | 2500 | USB read-back |
| 11:28 | 2000 | USB read-back, `attempt-1.txt` |
| 11:30–11:31 | 1600 | EXIF of all 10 frames |
| 11:33 (×3) | 1600 | USB read-back, stable across three sessions |

Every host write this project has made: `400`, `200`, `Auto` (F005, 2026-11-04) and
`320` (today, **failed**). **2500, 2000 and 1600 were never written by us.**

Two things are therefore established:

- **The values cannot come from the physical ISO dial.** The tether-mode register
  enumerates in 1/3 stops — `200, 250, 320, 400, 500, 640, 800, 1000, 1250, 1600, 2000,
  2500, 3200, 4000, 5000, 6400, Auto`. The X-T1's ISO dial has **full-stop detents
  only**. `2500` and `2000` are not dial positions. Confirmed from the enumeration.
- **It is not drifting continuously.** Three reads 4 s apart all returned `1600`. So the
  changes are discrete events, not a live meter being sampled.

Leading explanation, **Inferred and untested**: F005 set ISO to `Auto` over PTP, that
latched, and Fuji's Auto-ISO in `M` mode floats the ISO in 1/3 stops to meter the scene —
which would produce exactly this set of values, stable while the camera sits still and
jumping when it is picked up or re-aimed. Consistent with the current state
(`expprogram=M`, `1/125`, manual lens so no aperture data) and with F005's own
observation that the body metered ISO 800 on its own under Auto.

It is only inferred. The decisive test is host-side and needs no operator: write
`shutterspeed` 3 stops slower and re-read ISO. If ISO falls ~3 stops it is being metered;
if it holds, it is a stored value and something else is setting it. **That test is
blocked by §3.**

If the inference holds, it is consequential: **Auto-ISO would be live on this body right
now**, which is the zero-hardware route D005 declared dead — D005 disproved reaching
Auto-ISO *through the camera's menu*, not the feature itself.

### 5. Incidental state

Current camera state, read 11:33: `ISO 1600`, `expprogram M`, `shutterspeed 1/125`,
`filmsimulation PRO Neg.Hi`. The operator asked (2026-11-05) for the image settings F005
left behind to be reset. Note that `PRO Neg.Hi` is **not** what F005 left (`Classic
Chrome`), and nobody has explained the change — unexplained, recorded, not invented.
The reset is still owed and is blocked by §3.

Shutter counter reached `48839` by 11:35 — the operator kept pressing after the loop
ended. Those 14 frames are on the card, shot outside any session.

## Evidence

- `protocol/usb-ptp/logs/exp-07-rearm-20261105-112809/attempt-1.txt` — the failed writes
- `.../VERDICT.txt` — the invalid verdict, preserved
- `.../VERDICT-RETRACTED.txt` — the retraction and what the run did establish
- `.../exif.txt` — 10 frames, all ISO 1600, `Manual`, 1/125, `PRO Neg. Hi`
- `.../shuttercounter-start.value` / `-end.value` — `48816` / `48825`
- `protocol/usb-ptp/logs/exp-09-autoiso-113414/01-slow.txt` — the blocked `shutterspeed` write

## Confidence

| Claim | Label |
|---|---|
| A physical shutter press delivers frames to the host inside an open session | **Confirmed** |
| The ISO 320 write failed; Experiment 7 run 2 is invalid, not negative | **Confirmed** |
| Property writes are currently refused with `0x2019` while reads succeed | **Observed** |
| ISO values 2500 / 2000 / 1600 did not originate from this project | **Confirmed** |
| Those values cannot originate from the physical ISO dial | **Confirmed** |
| Latched Auto-ISO metering explains them | **Inferred** |
| Whether a physical press honours a host ISO | **Unknown** — unchanged |

## Limitations

- The central question of Experiment 7 is still open. No progress on it this run.
- The cause of the write blockade is unknown and not reproducible on demand, so it
  cannot yet be characterised as transient or persistent.
- No battery property exists in the tether-mode config tree, so power cannot be ruled
  out from the host.

## Next action

1. **Operator:** power the camera fully off and on, and check the LCD is on the live
   shooting view rather than playback, image review or a menu. A fresh battery if one is
   to hand — the re-enumeration pattern warrants it.
2. **Operator, 5 seconds, free:** report the ISO shown on the camera's display. The host
   reads `1600`. If the display agrees, the camera's own readout mirrors the tether value
   and the ESP32's OLED is redundant for ISO; if it shows something else, the OLED is the
   only honest feedback surface. This answers an open Milestone 03 design question
   outright.
3. **Lhan, once writes work:** the 3-stop shutter-speed test from §4 — settles the
   Auto-ISO inference with no operator involvement.
4. **Lhan, once writes work:** re-run `exp-07-rearm.sh`, now verdict-gated.
5. **Lhan, same session:** the owed image-settings reset, with read-back, per D019.
