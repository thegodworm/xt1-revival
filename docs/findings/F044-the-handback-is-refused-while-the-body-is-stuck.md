# F044 — the handback is refused while the body is stuck

**Date:** 2026-11-10, 01:13–01:15 · **Experiment:** `exp-35` · **Camera:** `PC SHOOT FIXED`, `usb:003/012`
**Writes to the camera:** one `SetDevicePropValue` for `0xD207`, **refused by the camera**
(`0x2019 DeviceBusy`). Nothing was accepted.

---

## Task

Does handing authority back with `0xD207` after a capture let the body take a second
photograph? That is `F043` §9's second candidate, and the better of the two: unlike
terminating a capture, the property is documented, writable, already on the client's
allowlist, and the thing `D053` says every session must do anyway.

## Method

`exp-35`, in order: fire once; confirm a second capture fails; read `0xD207`'s own
descriptor; write each value the camera advertises (1 first, because the codec documents
Camera=1 / USB=2 and enumeration order says nothing about meaning); retry the capture after
each write; restore the original value.

## Results

### 1. The body came back able to capture — and the replug cost an increment

```
00:47:28  USB disconnect, device number 8
01:13:35  New USB device number 12
00:44     counter 48862
01:14     counter 48861      <- one less, across the re-enumeration
          capture         -> exit 0, 2699448 bytes, counter 48861 -> 48862
```

That is `F040` a third time: the count goes with the re-enumeration, and a capture puts back
exactly one.

Whether the **battery was pulled** is not recorded. The body was off the bus for 26 minutes
and returned able to photograph, which is more than 60 seconds of idling inside a session
managed at 00:44 (`F043` §7). Cause of the recovery: **Unknown**, and it is the one fact
tonight's experiment did not need but the accessory will.

### 2. The freeze recurred on the very next capture — third occurrence

```
capture 1  -> exit 0, frame delivered
capture 2  -> refused in 0.2 s, 0x2019 PTP Device Busy, no frame
```

Ninth November (`F038`), 00:37 (`F043`), 01:14 (here). `F043` §9's prediction 3 —
*"a second capture in a fresh session re-freezes the body"* — is **Confirmed**. One host
capture per session is now a measured property of this body, not a suspicion.

### 3. The stuck body reads `0xD207 = 2`, which is also its factory value

The camera's own descriptor, read while stuck:

```
property   : 0xd207  Fuji PriorityMode
datatype   : UINT16
current    : 2
factory    : 2
enum       : 1, 2
```

`ptp.py` documents the pair as **Camera=1 / USB=2**, so a stuck body reporting `2` looks like
a body still under host authority. **It is not evidence of that**, and the reason is in the
same table: `factory = 2`. If `2` is where the property sits when nothing has happened, then
reading `2` after a freeze says nothing about what the freeze did. The reading is **Confirmed**;
the inference from it is not, and this finding declines to make it.

### 4. The handback cannot even be delivered

```
SetDevicePropValue 0xD207 <- 1   ->  0x2019 DeviceBusy
read back                         ->  2
```

So the answer to the question as asked is **no**: writing `1` does not get a second
photograph, because the write never lands. This is exactly the branch `exp-35` was built to
distinguish, and it moves the candidate from *after* the capture to *before* it.

### 5. What this does and does not establish

- **Does:** the capture engine's busy state swallows property writes of every kind, including
  one on the write allowlist that the driver itself has used all along. That is consistent
  with `F043` §9's "capture in flight" mechanism and adds a third blocked verb to it
  (`InitiateCapture`, preview, and now `SetDevicePropValue`). The `InitiateCapture` half of that
  list is weaker than it looked: `F045` shows a healthy body refuses it too, so only the
  property write and the preview are actually saying anything about the frozen state.
- **Does not:** show that authority is the cause. §3's reading is the factory value.
- **Does not:** show what `1` would do *before* a capture. If `1` means the camera owns
  itself, the host may not be able to trigger a capture at all — which would itself be an
  answer, but a different one.

### 6. The resting value, measured: `0xD207` is `1` when nothing has happened

`exp-36`, first contact after the body re-enumerated (`003/014`), taken with our own read-only
client **before any gphoto2 session had opened** — which matters, because libgphoto2 writes
`0xD207` at session open (`F002`).

```
current: 1      enum: 1 2      counter: 48861
```

The healthy body rests at `1` (camera authority) and the **stuck** body reads `2` (§3). That is
a real change of state caused by the session, and it is the first actual support candidate 2
has had. The prevention arm now has something to test: write `1` before the capture, or restore
`1` after it while the body is still answering.

It is still not proof of causation — a body that freezes for another reason could also flip
this property — but the reading is no longer the uninformative factory value §3 warned about.

**And two plain sessions did not move it.** After two ordinary gphoto2 sessions
(`--get-config` twice, no frame, counter still `48861`), `0xD207` still read **`1`**. So an
ordinary session open/close does *not* leave the body at USB authority, and the `2` measured at
01:14 (§3) was not libgphoto2's residue — it belongs to the frozen state. That is the strongest
support candidate 2 has had, and the confound is now excluded rather than argued away.

## Evidence

- `protocol/usb-ptp/logs/exp-35-handback-20261110-011417/`
  - `01-baseline.txt` — counter 48861, program `A`
  - `02-capture-1.txt`, `cap-1.jpg` — the frame that worked
  - `03-stuck.txt` — the refusal, and the counter either side of both attempts
  - `04-desc-0xd207.txt` — the descriptor quoted in §3, straight from the camera
  - `05-write-1.txt` — `0x2019`, read back `2`
  - `09-verdict.txt` — the verdict as written at the time
- `protocol/usb-ptp/logs/exp-35-handback-20261110-011420/`, `...-011421/` — the client's own
  per-call transcripts for the descriptor read and the refused write
- Kernel log: `01:13:35 New USB device number 12`; counter reads from `F040`'s context

## Confidence

| claim | label |
|---|---|
| the body recovered enough to take a photograph at 01:14 | **Confirmed** — exit 0, frame on disk |
| what cleared it | **Unknown** — battery pull not recorded; 26 minutes off the bus preceded it |
| the re-enumeration cost one counter increment | **Confirmed** — 48862 → 48861 → 48862 |
| a second capture in the same session is refused | **Confirmed** — third occurrence |
| the stuck body reads `0xD207 = 2` | **Confirmed** — camera's own descriptor |
| `2` means USB authority | **Inferred** — codec comment, not a controlled experiment |
| the stuck body was left holding USB authority | **Not established** — `2` is also the factory value |
| `D207 <- 1` is refused while stuck | **Confirmed** — `0x2019`, read back unchanged |
| a handback before the capture prevents the freeze | **Unknown** — untested, and the next run |

## Limitations

- **One sample.** The recovery in §1 and the refusal in §4 are each a single observation.
- **The descriptor was read after two failed captures.** A clean-session read is what would
  say whether `2` is simply the resting value — and §3's factory column already warns that it
  probably is.
- The body started this run **unstuck**, so `exp-35`'s "already stuck at start" path — added
  thirty seconds before the run for exactly this case — is still untested.
- Whether the owner pulled the battery is not recorded, and it is the difference between "the
  cable fixed it after 26 minutes" and "power fixed it".

## Next action

1. **Read `0xD207` in a clean session, before any capture.** If it reads `2` there too, the
   property does not track the freeze and candidate 2 loses its only supporting observation.
   Free, and it needs a recovered body, not a new experiment.
2. **Prevention arm: write `1`, then fire twice.** If two frames come back, authority is the
   lever after all. If the *first* capture is refused, `1` means the host has given up
   capture control — a different and equally useful answer.
3. **Record whether the battery comes out.** One word from the owner converts §1's
   `Unknown` into the difference between a 26-minute cable wait and a power cycle, and that
   decides whether the accessory can promise a 30-second recovery or a 5-minute one.
