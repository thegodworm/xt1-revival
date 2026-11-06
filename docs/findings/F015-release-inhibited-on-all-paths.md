# F015 — The shutter release is inhibited on *every* path, not just the body button

- **Date:** 2026-11-06
- **Experiment:** 15 (`protocol/usb-ptp/logs/exp-15-release-block-20261106-104032/`)
- **Related:** retires the 2026-11-06 attempt at Experiment 7; see F006, F007, D009, D019, D023, D027

> **RESOLVED, same day — see [F016](F016-release-restored-shoot-without-lens.md).**
> This finding's conclusion stands: the inhibit was real, present on every path, and the
> body shutter button was not the variable. Its leading hypothesis was also right —
> `SHOOT WITHOUT LENS` was found **`OFF`**, and setting it `ON` restored the release. A
> body-triggered frame now reaches the host.
>
> One correction to §"Next action" below: it nominated a host capture after a cold boot
> as the discriminator, and the exp-16 run that attempted it **is retracted** — the
> invocation never reached the camera (exit 127; D044, D045), so it discriminated
> nothing. The operator's menu check settled it instead. The five release attempts
> recorded in this finding are unaffected: each produced the camera's own `0x2019` PTP
> response, which is a camera-side refusal, not a command that was never sent.

## Task

The user reported, twice: *"nothing happens when i press the shutter"*, during an open
Experiment 7 tethered window. Establish whether that is the Experiment 7 answer — the
body's own shutter not honouring a host-written ISO — or something else.

## Hypothesis

Going in, the obvious reading was the bad one for the project: a tethered session with
the host holding authority disables the camera's own shutter button, which would make
this a tethered studio rig rather than the walkaround camera the user chose.

That reading was wrong, and it would have reversed the ESP32 go-recommendation on an
artefact.

## Method

Read the re-arm loop's own record first, then discriminate with a host-side test that
needs no user involvement: if the *host* can fire the shutter while the *body button*
cannot, the block is specific to the button. If neither can, the block is upstream of
both and says nothing about the body button.

## Results

### The shutter counter never moved

`shuttercounter` is the authority here: it is the camera's own count of actuations and
it is incremented by a release regardless of where the frame is delivered. On 2026-11-05
this exact counter went 48815 → 48825 under body-button presses, so it is known to
respond.

| time | event | counter |
|---|---|---|
| 10:24:15 | baseline, before attempt 1 | **48849** |
| 10:26:16 | attempt 1 window closed (user pressing) | 48849 |
| 10:28:26 | attempt 2 window closed (user pressing) | 48849 |
| 10:40:43 | before host capture | 48849 |
| 10:43:0x | after 3 host-side release attempts | **48849** |

**Five independent release attempts, zero actuations.** The release did not fire. This
is categorically different from 2026-11-05, where the release fired and the *delivery*
failed (frame went to the card instead of the host).

### The host cannot fire it either

```
$ gphoto2 --set-config iso=320 --get-config iso --capture-image-and-download
Current: 320                      <- the ISO write LANDED
*** Error ***
PTP Device Busy
ERROR: Could not capture image.
```

Repeated twice more with `--trigger-capture`: `Could not trigger capture`, both times.
Persistent, not transient.

### Everything else in the same session works

| operation | result |
|---|---|
| property reads (`shuttercounter`, `iso`, `focusmode`, …) | **work** |
| full config enumeration | **119 entries** — a real tethering profile, not the 4-property storage profile (D009 gate is clear) |
| ISO **write** | **works** — written 320, read back 320, three separate times today |
| live preview (`--capture-preview`) | **works** — 6696-byte JPEG delivered |
| **shutter release** | **refused, every path** |

So the link, the session, the mode gate, the property layer and the imaging pipeline are
all live. The inhibit is localised precisely to the mechanical release.

## Confidence

**Observed → Confirmed** that the release is inhibited on all tested paths. The
observation is the claim: a counter either increments or it does not, and it did not,
across five attempts and two independent trigger mechanisms.

**Unknown** why. Candidate causes are not yet discriminated — see Next action.

## Consequences

1. **The 2026-11-06 Experiment 7 attempt is INVALID, not negative.** With no actuation
   on any path, the user's presses carry no information about whether a body-triggered
   frame honours a host-written ISO. The question remains **open**, as it has been since
   2026-11-05. This is the fourth time a verdict has had to be refused on the grounds
   that the measurement could not see what the verdict claimed (D019 / D023 / D027), and
   the first time the guard caught it *before* it was reported rather than after.

2. **The "tethered session disables the body shutter" story is not supported.** The
   `prioritymode=USB` handover **failed** in both attempts (`PTP I/O Error`, visible in
   `attempt-1.txt` and `attempt-2.txt`), so the host never held authority — and the
   release is refused anyway, including for the host itself.

## Two corrections to prior statements

### The self-timer warning was wrong

This morning the user was told to expect *"a 2 or 10 second delay with the front lamp
blinking"* because `capturemode` read `Self-timer`. The delay property says otherwise:

```
Label: Capture Delay
Current: 0,000s                 <- no delay
Choice: 0 10,000s  1 2,000s  2 0,000s
```

**There is no delay to wait through.** So the user's "nothing happens" is literal, and
the advice to let the timer run was noise.

The reason the warning was wrong was already in this repo. The capability matrix recorded
on 2026-11-05 that libgphoto2 labels this body's single `0xD201` value `Self-timer` via
its `fuji_releasemode` table, while the dial sits at `S` and `capturedelay` is `0.0s` —
and concluded the label is probably a **mis-mapping for single-frame**. Today's
`capturedelay: 0,000s` corroborates that. So `capturemode: Self-timer` was never a
self-timer; I re-derived a conclusion my own notes had already reached, and told the user
to wait for a countdown that does not exist.

### The "exactly one legal value" property is a pattern, not a DRIVE fact

F005 recorded objective #2 as **Disproved** because `capturemode` offered exactly one
legal value and refused six writes. Today three separate properties behave identically:

```
capturemode   Current: Self-timer   Choice: 0 Self-timer     (only)
focusmode     Current: Manual       Choice: 0 Manual         (only)
expprogram    Current: M            Choice: 0 M              (only)
```

`expprogram` is the one that settles it, because this repo has it measured twice. On
2026-11-05 it was written successfully to **`M`, `A` and `S`** — three accepted values,
Confirmed in the capability matrix. Today it enumerates **one**. The enumeration is
therefore **dynamic**, reporting what the body will currently accept rather than a fixed
set. "One legal value" is a symptom of that mirroring, not evidence a setting is
unreachable. The refusal mechanism in F005 is real; the explanation attached to it was
wrong. **Objective #2's Disproved label is downgraded to Unknown** (D043).

I also asserted this morning that `capturemode`'s single value had *changed* from
single-frame to self-timer, and argued from the change. **That premise was false** — the
matrix recorded the `Self-timer` label on 2026-11-05 as well. The value did not move;
`expprogram` carries this conclusion instead.

## The leading hypothesis, and why the firmware could not corroborate it

`Lens Name` reads empty (`,,`) — the camera detects **no lens**, which is expected and
correct for the user's fully manual adapted lens. On Fujifilm X bodies the release is
gated on a setting usually labelled **SHOOT WITHOUT LENS**, which must be `ON` for a
lens with no electronic contacts. Its factory default is `OFF`.

The camera **factory-reset itself** between 2026-11-05 and today (confirmed: film
simulation back to PROVIA, white balance back to Automatic). On 2026-11-05, with the
same lens on the same body, the release fired. That is the discriminator: same hardware,
fired before the reset, refuses after it.

**Inferred**, not Confirmed. One menu toggle tests it.

### A test that failed to discriminate, reported as such

Searching the official 5.52 payload for `SHOOT WITHOUT LENS`, `sans objectif`,
`RELEASEWITHOUT`, `NOLENS` and symbol-style `*LENS*` / `*RELEASE*` names returned
**nothing**. That absence carries **zero information**, and calibrating it is what shows
why:

| known X-T1 menu label | ASCII hits in payload |
|---|---|
| `SILENT MODE` | 0 |
| `FILM SIMULATION` | 0 |
| `MOUNT ADAPT` | 0 |
| `SELF-TIMER` / `SELF TIMER` | 0 |
| `SHUTTER TYPE` | 0 |
| `OSD DEBUG` | 1 |

Every one of those menus demonstrably exists on this body. User-facing menu text is
therefore **not** stored as ASCII in this image — it lives in a localised resource table.
Only developer strings like `OSD DEBUG` are plain ASCII. So this search cannot find the
setting whether or not it exists, and it is recorded here as non-discriminating rather
than quietly counted as evidence against the hypothesis (D039/F014 discipline).

## Limitations

- Why the release is inhibited is **Unknown**. `SHOOT WITHOUT LENS` is the leading
  candidate; a wedged tethering sub-state left by the killed re-arm loop is a live
  alternative, as is some other default the reset restored.
- Nothing here tests the body shutter button's behaviour under a *successful* host ISO
  write. That is still the open question the project's product shape depends on.
- `capturemode` = `Self-timer` with `capturedelay` = `0.000s` is unexplained.

## Next action

Two checks, in this order, both cheap:

1. **Menu, user's hands:** set `SHOOT WITHOUT LENS` to `ON` (SET UP menu; French locale
   wording may differ). Also set `MOUNT ADAPTOR SETTING` → focal length, for EXIF.
2. **Power-cycle, then host capture first, before any tethered window** — this
   discriminates the wedged-session hypothesis from the menu hypothesis. If a host
   capture fires immediately after a cold boot with no prior tether, the wedge was the
   cause; if it still refuses, the inhibit is camera-side configuration.

Only once *some* path fires does re-running Experiment 7 mean anything.
