# F037 — An undelivered frame still counts, so the zero was not a counting artefact

**Date:** 2026-11-09, 23:21–23:22 CET · **Experiments:** F032's separating test, TASKS 0a
**Camera:** on the bus in normal mode (`04cb:02bf`), `usb:003,003`, enumerated 23:17:45
**Writes to the camera:** none. No property written, no setting changed. One host-triggered
capture, one file retrieval, one host-side `USBDEVFS_RESET`. No card operation, no delete.

---

## Task

Two queued measurements that need no hands, both blocked for two days on a body that would
either not stay on the bus or not fire:

1. **`F032`'s separating test.** That finding's headline — zero actuations across the whole
   fault — survived only on `F033`'s mechanical gate once its own counter argument was
   damaged. It left two readings that nothing had distinguished: **(a)** the two "shoots"
   were never exposures, or **(b)** frames that finish nowhere go uncounted. The test named
   there was a host-triggered capture with the download declined, then a counter read.
2. **`TASKS` 0a.** The counter was seen going 48860 → 48859 across a `USBDEVFS_RESET`
   *and* a spontaneous re-enumeration, neither separated. Read it either side of a reset.

## Hypothesis

For the separating test: if the counter only advances when a frame is **delivered**, a
capture that is never downloaded should leave it unchanged, and reading (b) lives. If it
advances at capture, (b) loses its mechanism and the zero means no capture was completed.

For 0a: if the volatile-count story is right, a reset should be able to lose an increment.

## Method

Host-side, in the tethering profile, one talker (the `xt1-gphoto2` lock). Baseline read from
**both** instruments, then:

```
xt1-gphoto2 --capture-image                       # capture, download DECLINED
xt1-gphoto2 --get-config shuttercounter
xt1-gphoto2 --wait-event-and-download=20s         # the exp-21 drain, before retrieval
xt1-gphoto2 --get-file 1 --filename DSCF0001.jpg  # retrieval, as evidence
python3 tools/xt1-usb-reset.py                    # then counter either side, twice
```

Logs: `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/`.

## Results

### 1. The counter advanced at capture, before anything was downloaded

```
baseline     : shuttercounter 48861   d154>>16 48861
capture      : exit 0, "New file is in location /store_10000001/DSCF0001.jpg on the camera"
post-capture : shuttercounter 48862   d154>>16 48862      <- download had NOT happened
```

Both instruments moved together, and they moved **before** any retrieval. The frame then sat
in the camera's host-buffer storage:

```
There is 1 file in folder '/store_10000001'.
#1     DSCF0001.jpg   rd   2958 KB   4896x3264   image/jpeg
```

Retrieved with `--get-file`: **3 027 981 bytes**, and its EXIF is a real photograph —

```
ISO             : 1600
ExposureTime    : 1.9
Model           : X-T1
ExposureProgram : Aperture-priority AE
DateTimeOriginal: 2026:11:10 00:22:02
```

**So a frame with no destination still counted.** Counting happens at capture, not at
delivery, at least for a frame the camera completes into its own host buffer. Reading **(b)
loses its mechanism** in the form the fault was described: a frame that "finished nowhere"
would still have incremented the count.

**Confidence: Confirmed** for this path — the count moved, the frame exists, and the order
(capture, then counter, then retrieval) is in the logs with timestamps.

### 2. What that does to F032 — and the hole it leaves

`F032`'s zero no longer needs an uncounted-frame explanation. The simpler reading now has
the support: **the camera was not completing captures at all**, which is reading (a) — a
startup/initialisation fault — and it converges with `F033`'s mechanical gate instead of
merely sitting beside it.

**But it is not Disproved, and the difference matters.** During the fault there was **no
host attached**. This test's frame had a host, an open session and a destination the camera
could address (`store_10000001`). A body that cannot complete `InitiateCapture` with nothing
on the cable could still produce no count. That variant of (b) is untouched, and it is the
one that would apply to a walkaround camera sitting on a table.

So: (b) is **narrowed to the no-host case**, and (a) is now the only reading with evidence.
The fault's own frames remain unobserved.

### 3. The exp-21 drain does not fetch a stored frame

Run **before** retrieval, with the frame demonstrably present:

```
xt1-gphoto2 --wait-event-and-download=20s   -> exit 0, zero files in 20 s
```

Then `--get-file 1` succeeded immediately. So `--wait-event-and-download` sees frames the
camera **pushes as events**, and an object already sitting in host-buffer storage is not one.
It had to be asked for by index.

**This narrows `D056`'s remedy.** Experiment 21's premise is that attaching a host gives a
held frame "somewhere to go" and the body will deliver it. This run shows a frame that is
already stored and waiting is **not** delivered by attaching and waiting — retrieval needs an
explicit request. The remedy may still work for a frame the body is *trying* to push, which is
a different state and is not what this run exercised. **Observed**, n=1, and it is the
mechanism that shrinks here, not the "attach a host" advice.

### 4. `USBDEVFS_RESET` did not lose the increment — and did not re-enumerate either

```
before reset     : 48862   d154>>16 48862
after reset +4 s : 48862   d154>>16 48862
after reset +7 s : 48862   d154>>16 48862
device           : /dev/bus/usb/003/003 -> /dev/bus/usb/003/003   (same number)
```

The reset was issued, the body came back, and **the count is intact on both instruments**.
But the device number did not change, so this is `F034`'s **reset arm only** — the
re-enumeration arm, which is the event that lifted the write blockade on 5 November, was not
produced. `F034`'s distinction stands; nothing here tests it.

**Confidence: Observed**, one run. Consequence: a bare host-side reset is now a poor suspect
for the decrement. Its cause stays **Unknown**, and the untested arm needs a hand on the cable.

### 5. Side observations

- **The release works.** A host-triggered capture completed, so `SHOOT WITHOUT LENS` is
  effectively `ON` — **Inferred from behaviour**, not read from the menu. That unblocks
  Experiment 7 and `exp-20`, which have both been refused at this gate before (`F033`).
- **`expprogram` is `A`**, ISO 1600, `capturemode` still enumerating the single value
  libgphoto2 labels `Self-timer` (`0xD201 = 4`) — unchanged, third session running (`F036`).
- **The clock is still +1 h and now +1 day** — EXIF reads `2026:11:10 00:22:02` at a
  23:22 host timestamp. That is 23:22 + 1 h crossing midnight, consistent with `F036`'s
  measurement, not a new fault.
- **A 3 MB frame is still held** in `/store_10000001`, and it is still listed *after*
  retrieval — re-listed at 23:26 as `#1 DSCF0001.jpg rd 2958 KB`. So `--get-file` copies and
  does not remove: a stranded frame stays stranded until something deletes it. No delete was
  issued, because deletion has never been exercised on this body and is gated.

## Evidence

`protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/`:

| file | what |
|---|---|
| `03-baseline.txt` | 48861 on both instruments, `A`, ISO 1600, `Self-timer` |
| `04-capture-no-download.txt` | capture exit 0, object at `/store_10000001/DSCF0001.jpg` |
| `05-drain.txt` | 20 s wait, nothing delivered |
| `07-counters.txt` | 48861 → 48862 → 48862 |
| `09-list-files.txt` | the frame present in storage before retrieval |
| `10-get-file.txt`, `frames/DSCF0001.jpg` | 3 027 981 bytes |
| `12-exif.txt` | ISO 1600, 1.9 s, Aperture-priority AE |
| `13-usb-reset.txt` | reset issued, same device number |
| `14-reset-counters.txt` | 48862 across the reset |
| `15-list-files-after-get.txt` | the same object still listed after retrieval |

## Confidence

| claim | label |
|---|---|
| an undelivered frame incremented the counter at capture | **Confirmed** |
| reading (b) loses its mechanism for host-attached captures | **Confirmed** for this path |
| reading (b) is Disproved for the no-host case too | **not claimed** — that path is untested |
| `--wait-event-and-download` does not retrieve a stored object | **Observed** (n=1) |
| retrieval copies and leaves the object in storage | **Observed** (n=1) |
| a bare `USBDEVFS_RESET` preserves the count | **Observed** (n=1), same device number |
| the decrement's cause | **Unknown**, and the re-enumeration arm is untested |
| `SHOOT WITHOUT LENS` is `ON` | **Inferred** — the release fired |

## Limitations

- **One capture.** The result is a single host-triggered frame; it was not repeated.
- **Host attached, unlike the fault.** The camera had a session and an addressable
  destination. Nothing here measures a capture attempted with no host on the cable.
- The drain test ran once, 20 s, before retrieval. A longer window, or a body-triggered
  frame, might behave differently — the push path is not what was measured.
- Only the reset arm of `TASKS` 0a is done. Inducing a genuine re-enumeration needs the cable
  re-seated by hand.
- Experiment 7 and `exp-20` still need the owner's presses, and `ask-drive` needs the owner
  present (`D072`). None was attempted here.
- A frame remains on the camera. Deleting it is unexercised and was not done.
- The clock reading is recorded, not explained; `F036` has the measurement.

## Next action

1. **`exp-20`** — actuations per button press against actuations per host trigger. The release
   now fires, so it is runnable for the first time; it needs the owner's presses.
2. **Experiment 7 run 6** — the project's one decisive open question, now unblocked on both
   obstacles that have defeated it (write and release). Needs the owner in the room.
3. **`TASKS` 0a, the other arm** — read either side of a real re-enumeration (unplug/replug,
   device number must change). One hand on the cable.
4. **Ask before deleting** the stored frame; if deletion works it also tests the replacement
   for the dead delete button (`F022` §1), which has never been exercised.
