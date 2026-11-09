# F034 — The shutter counter lost an increment, and the write blockade has a mechanism

**Date:** 9 November 2026, 00:18–00:27 CET
**Camera:** on the bus in `PC SHOOT FIXED` (125-entry config profile), left the bus at ~00:27
**Writes to the camera:** three ISO writes (640, twice refused, once landed); one host capture; one
`USBDEVFS_RESET`. No file deleted, no card operation, firmware untouched.

---

## Task

Three things, in the order they became answerable:

1. Run the counter control F032 needs — one host capture should push `shuttercounter`
   48859 → 48860, which tests whether the instrument behind F032's zero is alive.
2. Run Experiment 7 run 5 once the release works.
3. Account for the intermittent property-write blockade that has invalidated five
   Experiment 7 runs.

## Results

### 1. The counter control PASSED — and then the counter went backwards

```
00:18:36   shuttercounter   48859      (before)
00:18:44   shuttercounter   48860      (after one host capture)   <- control PASSED
00:19:40   shuttercounter   48860      (independent read, exp-07-rearm baseline)
00:24:11   shuttercounter   48859      (<- DECREMENT)
```

Three separate log files, two independent invocations reading `48860`. This is not a
single misread: `exp-24b/04-after.txt` and `exp-07-rearm-.../shuttercounter-start.value`
were written by different processes five minutes apart and agree.

The capture delivered a real frame — `DSCF0001.jpg`, 568 793 bytes, `X-T1`,
`Digital Camera X-T1 Ver5.52`, ISO 1000, 1/250, **50.0 mm** (the owner's
`MOUNT ADAPTOR SETTING` now reaches EXIF). So the control is a genuine pass: the
counter responded to an actuation, and **the counter is not frozen**.

**Then it lost the increment.** Bracketed between the `48860` reads and the `48859`
read, two events touched the camera's USB stack:

| time | event | device number |
|---|---|---|
| ~00:20 | `USBDEVFS_RESET` issued by `tools/xt1-usb-reset.py` | `008` → `008` |
| ~00:23:17 | the camera re-enumerated by itself | `008` → `009` |

**Confidence: Observed.** The decrement is measured and corroborated. The *cause* is
Unknown — nothing here distinguishes the host-issued reset from the spontaneous
re-enumeration, and I did not read the counter between them.

### 2. The write blockade: a bus reset is not a re-enumeration

The blockade that has cost five Experiment 7 runs separates cleanly on one variable:

| | device number | ISO write |
|---|---|---|
| `xt1-usb-reset.py` (`USBDEVFS_RESET`) | `008` → **`008`** | **refused**, `0x2019 PTP Device Busy` |
| the camera re-enumerating by itself | `008` → **`009`** | **landed first try**, read back `640` |

Tested in the strongest available shape: after the reset I ran the ISO write as the
*first* PTP session, with no probe before it — so the "I burned the writable session on
a capability probe" account from 6 November is **not** what was happening. It was refused
anyway. Then an unprompted re-enumeration occurred and the identical command succeeded.

This reconciles F033's `Disproved` verdict on `xt1-usb-reset.py` with the 5 November
observation that the blockade lifted exactly when the camera re-enumerated: **the tool
was never performing the event that works.** `USBDEVFS_RESET` resets the port and keeps
the device number; it does not make the camera's PTP stack restart the way a genuine
re-enumeration does.

**Confidence: Observed**, n=1 on each side of the comparison. Worth more than the n
suggests because the two arms ran minutes apart on the same body with the same command,
but it is not Confirmed.

### 3. The camera is changing its own ISO

With nothing touching the camera and no host write outstanding:

```
00:22:33  iso=1000
00:22:39  iso=1000
00:22:45  <unreadable>
00:23:04  iso=5000
00:23:10  iso=4000
```

Read from the camera in the same window: `expprogram = M`, `shutterspeed = 1/250`, and
the delivered frame's EXIF says `Exposure Program: Manual`, `Exposure Mode: Manual`.

**In `M` with the shutter speed fixed, the only mechanism that moves ISO by itself is
Auto-ISO.** That is the feature D005 declared unreachable and whose later "Disproved"
verdict had to be retracted in F007 — and F007 recorded the same signature
(`6400 → 1600 → 1250` under read-only polling, every write refused).

It is also a sufficient account of the `Device Busy` refusals: if the camera owns
`0x500F ExposureIndex` while metering, a host write to it is exactly what it would
refuse.

**Confidence: Observed, not established.** Four samples, two of them unreadable, and the
camera re-enumerated during the sequence. The ISO enumeration carries `Choice: 20
4294967295` — the Auto sentinel — and `Current` never read that value, which is evidence
*against* the camera being in Auto in the plain sense. Not written up as a cause.

### 4. Experiment 7 run 5 — INVALID, and for a new reason

The write **landed** this time. In-session read-back:

```
Label: ISO Speed
Current: 640          <- the write under test is in effect
```

So the question was genuinely put to the camera — the first run of Experiment 7 for
which that is true. Then:

```
*** Error ***   PTP I/O Error
*** Error (-7: 'I/O problem') ***
```

The camera left the bus about three minutes into a 900-second window, before any press
could land. Zero frames. **No answer, not a negative.** `AUTO POWER OFF` is reportedly
`OFF`, so this is the seventh session cut short by the body leaving the bus and that
pattern is now the dominant obstacle to this measurement rather than any of the three
causes previously blamed.

## What this does to F032

F032 argued that the camera took zero photographs across the fault, resting on two
pillars:

1. three identical readings of `48859`
2. the counter being **monotonic** across nine readings and rising straight through the
   6 November factory reset

**Pillar 2 is damaged.** The counter has now been observed to go *down*. If an increment
can be held in volatile memory and lost when the USB stack restarts, then a count that
did not move does not establish that no frames were taken — and the camera power-cycled
and re-enumerated repeatedly during the fault period nobody was watching.

Two things that limit how far the damage reaches:

- The 6 November factory reset is unaffected: the count rose **through** it
  (48825 → 48849), and a software reset performs an orderly flush where a bus reset does
  not.
- F033's independent mechanical argument still stands: with `SHOOT WITHOUT LENS = OFF`
  the release is gated shut, so the body physically cannot expose, and that does not
  depend on trusting the counter at all. It is now the *stronger* of the two arguments
  for "the camera was not photographing", having started as the corroboration.

F032's headline survives on F033's evidence rather than on its own. Its monotonicity
claim is amended in place.

## Limitations

- The decrement's cause is unidentified; the two candidate events were not separated.
- The write-blockade comparison is n=1 per arm.
- The Auto-ISO reading is four samples and contradicted by the `Current` value never
  reading the Auto sentinel.
- Experiment 7 remains unanswered after five runs. The write has now landed once, which
  is new; the body staying on the bus long enough for a press has never co-occurred with
  it.

## Next action

1. Re-measure the counter across a deliberate `USBDEVFS_RESET` with a read either side.
   That separates the two candidate causes and costs nothing but the cable.
2. Experiment 7 run 6, re-arming, as soon as the body holds the bus. The write is no
   longer the obstacle; bus stability is.
3. Why the body keeps leaving the bus with `AUTO POWER OFF` reportedly off — seven
   sessions now.
