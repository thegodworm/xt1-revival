# F007 — The ISO 320 write *did* land, before the blockade. And ISO is moving right now.

- **Date:** 2026-11-05
- **Milestone:** 01 (re-opening a question F006 reported as settled) / gates Milestone 03
- **Status:** **RUN** — log forensics plus read-only polling. No writes attempted.
- **Logs:** `protocol/usb-ptp/logs/exp-07-20261105-112019/` (the session nobody had read
  carefully), `protocol/usb-ptp/logs/exp-10-unblock-20261105-114705/`
- **Headline:** A host write of **ISO 320 succeeded at 11:22:48 today**, verified by
  in-session read-back, before any blockade. F006 §4 recorded that write as having
  failed and the operator was told "no, that wasn't me" — **both are wrong**, and the
  correction matters: the capability is intact on today's battery and today's cable.
  Separately, ISO is changing **while nothing writes to it**, observed live under
  read-only polling (`1600` → `1250`). And the blockade **cleared itself at 11:44:34 and
  returned by 11:47:05** — it is recurrent, which makes it the main technical risk to the
  walkaround product shape. The one test that ran in that window emitted a `DISPROVED`
  verdict on ISO metering; it is **retracted as invalid** (§6, D027).

## Task

Two things, neither of which needed the camera touched:

1. Re-read the logs of the *first* Experiment 7 attempt (11:22, `exp-07-watch.sh`). F006
   was written from the *second* attempt's logs (11:28, `exp-07-rearm.sh`) and treated
   the first as having produced nothing.
2. Find a test for the Auto-ISO question in F006 §4 that is not blocked by D022.

## Hypothesis

That the write blockade meant no write had succeeded today, and that the Auto-ISO
question was stuck behind it. Both turned out to be false.

## Method

- Read every log file in `exp-07-20261105-112019/`, which F006 did not cite.
- Reconstructed the timeline of the two attempts against process lifetimes.
- Replaced `exp-10-unblock-watch.sh`'s blind polling with a loop that records the ISO the
  camera reports **on every poll**, plus the USB device number. Reads only.
- Re-verified the ten frames' EXIF independently with `exiftool`.

## Results

### 1. ISO 320 was written, and the camera accepted it — Confirmed

`exp-07-watch.sh` at 11:22:48 ran
`--set-config prioritymode=USB --set-config iso=320 --get-config iso --capture-tethered=600s`.

| | |
|---|---|
| ISO read **before** the write (`01-iso-before.value`) | **6400** |
| ISO read **back after** the write (`03-tethered.txt`) | **320** |
| `prioritymode` write | failed, `PTP I/O Error (-7)` |

So the ISO write landed **even though the `prioritymode` handover failed** — the
authority handover is not a precondition for an ISO write to be accepted. That is new,
and it simplifies the accessory: D003 treated the handover as the designated mechanism.

**Why the `320` read-back is not just libgphoto2 echoing the requested value from its
property cache** — the obvious objection, and the reason this claim is Confirmed rather
than Observed: the 11:28 attempt ran the *identical* command shape
(`--set-config iso=320 … --get-config iso`) and its read-back returned **`2000`**, not
`320`. A cache that echoed the request would have said `320` both times. The read-back
tracks device state.

### 2. That session then died abnormally, ~90 s into a 600 s window

`03-tethered.txt` ends with gphoto2's fatal-error trailer, written at **11:24**, against
a window that was supposed to run to 11:32:48. The parent script never logged its
`tethered session closed` line, so it did not complete either. The tethered capture was
torn down abnormally, mid-session, with the camera having been handed a host ISO value.

### 3. Everything after that teardown refuses writes — Observed

| Time | Event | Writes |
|---|---|---|
| 11:22:48 | `iso=320` written, read back `320` | **OK** |
| ~11:24 | tether session dies, `PTP I/O Error (-7)` | — |
| 11:28:16 | `prioritymode`, `iso` | `0x2019 Device Busy` |
| 11:34:14 | `prioritymode`, `shutterspeed` | `0x2019 Device Busy` |
| 11:39–11:49 | `prioritymode`, every 15 s | `0x2019 Device Busy` |

Reads answered correctly throughout, including during the blockade.

**Inferred, and now the leading explanation of D022:** an abnormally terminated tethered
capture session leaves the X-T1's property layer wedged — it continues serving
`GetDevicePropValue` but refuses `SetDevicePropValue` until the body is power-cycled. The
blockade is not a loss of capability and not a state the operator put the camera in; it
is **a consequence of how the previous session ended**, which is to say, of our own
tooling crashing mid-tether.

This is a load-bearing constraint on the product, not a lab nuisance. See D025.

Not yet established: the causal link. The test is the power cycle. If writes return after
one, this is confirmed; if they do not, it is wrong and something else is going on.

### 4. ISO is moving on its own, under read-only polling — Observed, live

With the watcher now recording ISO on every poll and sending **no writes**:

```
time      usb_dev  iso   write_probe
11:47:05  011      1600  BUSY
11:47:21  011      1250  BUSY
11:47:36  011      1250  BUSY
   … stable at 1250 through 11:48:53
```

ISO stepped **1600 → 1250** — exactly one 1/3 stop — between two reads 16 s apart, with
nothing writing to the camera, and then held steady while the scene held steady. Together
with F006 §4's series the whole day reads `6400 → 2500 → 2000 → 1600 → 1250`:
monotonically **down**, through the morning, in 1/3-stop steps, in a room getting
brighter.

That is what a live meter looks like. It is still **Inferred** — "ISO fell as the morning
got lighter" is a correlation with time, and nobody has changed the light on purpose.

**The decisive test is no longer blocked.** F006 §4 nominated a 3-stop shutter-speed
write, which D022 blocks indefinitely. Changing the *scene* instead of the *exposure
parameter* tests the same metering loop and requires **no writes at all**:
`tools/exp-11-metering-probe.sh` polls ISO every 2 s for 70 s while the operator covers
the lens and then aims at something bright. Verdicts: `LIVE` (≥3 third-stops of swing),
`STORED` (no movement), `WEAK` (movement too small to attribute), `UNREADABLE`. Its
scoring is in ordinal 1/3-stop positions from the camera's own enumeration, and it was
unit-tested against synthetic series before being offered.

If it returns `LIVE`, Auto-ISO is working on this body today and **objective #1 has a
partial zero-hardware answer** — D005 disproved only the *menu* route to Auto-ISO.

### 5. Our own process hygiene was bad enough to make state unattributable — our error

Two experiment scripts were in flight against one camera inside the same ten minutes:
`exp-07-watch.sh` opened a 600 s window at 11:22:48, and `exp-07-rearm.sh` started at
11:28:09 — inside that window. A PTP session is exclusive; a tethered capture holds it
for its whole duration.

Whether they actually overlapped at the USB layer **cannot be established** from the
logs: the first attempt's gphoto2 child had already died at ~11:24, and whether its
parent was still resident at 11:28 is not recorded. So this is **not** being claimed as
the cause of the blockade.

It is still a defect worth fixing on its own terms, for a reason that has nothing to do
with blame: two writers on one camera makes the camera's state **unattributable at
exactly the moment a verdict depends on it**. This project has already produced two
false verdicts by reasoning about a step that never happened (D019, D023). An
unattributable camera is the same hazard one level down.

Aggravating factor: experiment scripts **outlive the agent run that launched them**, so
an orphan from a previous run can be holding the camera during the next one. Fixed in
`tools/xt1-env.sh` — an exclusive `flock` with a bounded wait, plus an explicit orphan
reaper. See D024.

While testing the reaper, `pkill -f exp-10-unblock-watch.sh` killed the shell that issued
it — the identical trap D012 already records for `pkill -f gvfsd-gphoto2`. Both now use
`-x` (exact process name) and the comment in `xt1-env.sh` says why, because the pattern
has now cost two self-inflicted kills.

### 6. The blockade lifted on its own at 11:44:34 — and the test that ran is retracted

Found after the sections above were drafted, in the logs of the watcher armed at 11:39.

**The good half, and it is substantial:**

| | |
|---|---|
| blockade cleared | **11:44:34**, 304 s into the watch |
| cleared by | `prioritymode=USB` accepted, read back `USB` |
| accompanied by | the body re-enumerating, device `010` → `011` |
| `shutterspeed` write | requested `1/15`, **read back `1/15`** |
| restore | requested `1/125`, **read back `1/125`** — verified, per D019 |
| ISO at clearing | **6400** |

So write capability is intact after the blockade, and **the clearing coincided with the
body re-enumerating** — which is substantial support for §3's wedge inference in D025. No
cleanup is owed from that run: the restore verified itself.

**The retracted half.** The same run performed the 3-stop shutter-speed test and emitted
`ISO HELD at 6400 … latched Auto-ISO is DISPROVED`. **That verdict is invalid and
retracted** (`VERDICT-RETRACTED.txt`, D027). Two independent reasons:

- **The measurement could not measure.** The `iso` read was in the *same* gphoto2
  invocation as the `shutterspeed` write; the whole test took **one second**; and
  libgphoto2 enumerates properties at session open, possibly *before* the write. "ISO did
  not move" was therefore equally consistent with *the camera does not meter ISO*, *the
  camera had not re-metered yet*, and *the read preceded the write*. Only the first was
  reported. Note this is **not** the cache-echo objection — §1 disposes of that one.
- **The camera contradicted it three minutes later.** `6400` (11:44:35) → `1600`
  (11:47:05) → `1250` (11:47:21), steady thereafter, with every write refused and nothing
  written. A stored, inert value cannot travel.

The test has been **removed** from `exp-10-unblock-watch.sh` rather than fixed; it is
unfixable in that shape. The metering question is **open**, and belongs to Experiment 11.

### 7. The blockade returned

Writes succeeded at 11:44:34 and were refused again by **11:47:05**, with nothing of ours
holding the camera in between and the device number unchanged at `011`. Refused still at
11:55.

So the wedge is **recurrent, not a one-off**, and it re-arms without a tether session of
ours dying — which §3's inference does not by itself explain. D022's "writes are
state-dependent" is the safer framing, with D025's wedge as a mechanism for at least the
11:24 → 11:44 episode. **A recurrent wedge is a far more serious constraint on a
walkaround accessory than a one-off**, and it is now the main technical risk to the
product shape the board chose. See D025.

## Evidence

- `exp-10-unblock-20261105-113932/00-unblocked.txt` — the write that cleared the blockade
- `exp-10-unblock-20261105-113932/02-slow.txt` / `03-restored.txt` — the verified
  `shutterspeed` write and its verified restore
- `exp-10-unblock-20261105-113932/VERDICT-RETRACTED.txt` — the retraction and what the
  run did establish
- `exp-07-20261105-112019/01-iso-before.value` — `6400`
- `exp-07-20261105-112019/03-tethered.txt` — `Current: 320` after the write, then
  gphoto2's fatal-error trailer
- `exp-07-rearm-20261105-112809/attempt-1.txt` — the identical command shape reading back
  `2000`, which is what rules out a cache echo
- `exp-10-unblock-20261105-114705/iso-series.csv` — the read-only ISO series
- `exp-07-rearm-20261105-112809/frame-shutter-*.{jpg,raf}` — 10 frames, all ISO 1600,
  1/125, re-verified with `exiftool` for this finding

## Confidence

| Claim | Label |
|---|---|
| A host write of `iso=320` was accepted at 11:22:48 on 2026-11-05 | **Confirmed** |
| An ISO write can be accepted while the `prioritymode` handover fails | **Observed** |
| The read-back reflects device state, not a cached echo of the request | **Confirmed** |
| The tether session terminated abnormally ~90 s into its window | **Confirmed** |
| Writes have been refused continuously since that teardown | **Observed** |
| An abnormally terminated tether session wedges the property layer | **Inferred** — supported: the blockade cleared as the body re-enumerated |
| Write capability is intact after the blockade (`shutterspeed` written and restored, both verified) | **Confirmed** |
| The blockade recurs — cleared 11:44:34, refused again by 11:47:05 | **Observed** |
| ISO is a stored, non-metered value | **retracted as INVALID**, not disproved — D027 |
| ISO changes with no host write, in 1/3-stop steps | **Observed** |
| Those changes are a live meter (latched Auto-ISO) | **Inferred** — Experiment 11 settles it |
| Two scripts overlapped at the USB layer at 11:28 | **Unknown** — not established |
| Whether a physical press honours a host ISO | **Unknown** — unchanged |

## Limitations

- The wedge hypothesis is unconfirmed until a power cycle either restores writes or
  doesn't. Nothing host-side can test it.
- Experiment 7's central question is still open. The 11:22:48 session had a correct ISO
  320 on the camera but captured **no frames** before it died, so it cannot answer it
  either.
- The ten delivered frames remain attributable only to the camera's own ISO, as F006 said.
- The `6400` read at 11:22:48 coincides with the physical dial's reported position. Whether
  that is the dial being read in tether mode or a coincidence of the meter's value at that
  moment is **unresolved**, and it matters: it is the difference between the dial being
  visible to the tether and not.

## Corrections this finding makes

1. **F006 §4's table** lists today's `320` as "failed". It failed at 11:28; it **succeeded
   at 11:22:48**. Amended in place with a pointer here.
2. **The operator was told "no, that wasn't me"** in answer to *"iso changed was that
   you?"*. Partly wrong. The **6400 → 320** change was us. The subsequent
   `2500 / 2000 / 1600 / 1250` values were not values this project ever wrote — that part
   stands.
3. **F006 §4 argued the Auto-ISO inference was weakened** by F005's rule that a
   host-written ISO does not survive a session boundary. That argument is unaffected by
   this finding but is now secondary: §4 above is direct observation of ISO moving under
   read-only polling, which is stronger evidence than either argument.

## Next action

1. **Operator — 70 seconds, works *despite* the blockade, now the top ask:**
   `exp-11-metering-probe.sh`. Cover the lens, then aim at something bright. Settles
   whether ISO is live-metered, needs no writes, and a `LIVE` verdict would hand
   objective #1 a partial zero-hardware answer. This is now ahead of the power cycle
   because it does not depend on the blockade lifting.
2. **Operator — 5 seconds, still outstanding:** the ISO number on the camera's display.
   The host reads `1250`. Agreement or disagreement decides whether the ESP32 needs its
   own OLED (Milestone 03).
3. **Operator — still worth doing, but demoted:** a full power cycle. §6 shows the
   blockade can clear without one, and §7 shows it returns, so a power cycle is a
   workaround rather than the diagnosis it looked like in §3.
4. **Lhan — characterise the recurrence.** §7 is the real risk to the product shape: how
   long does a writable window last, what ends it, does it correlate with
   re-enumeration or with LCD state? The watcher's ISO/device series is the start of
   this. Read-only, so it is never blocked.
5. **Lhan, inside the next writable window:** re-run `exp-07-rearm.sh` (verdict-gated
   now), then the owed image-settings reset with read-back. §6 shows these windows are
   short, so both must be ready to fire the moment one opens.
6. **Lhan:** every experiment script to call `xt1-reap-orphans` at startup and go through
   the locked `xt1-gphoto2`. Done for `exp-10` and `exp-11`; the older scripts need it
   before they are run again.
