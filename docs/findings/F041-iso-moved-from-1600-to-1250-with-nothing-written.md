# F041 — ISO moved from 1600 to 1250 with nothing written

**Date:** 2026-11-09, between 23:33 and 23:40 · **Experiment:** none — noticed in passing
**Camera:** `PC SHOOT FIXED`, `usb:003,005`
**Writes to the camera:** **none this session.** No property has been written since the
capture in `F037`, which triggers a release and writes nothing else.

---

## Task

Not a task — a reading that did not match its predecessors. The live-view window's title bar
(`F042`) reported `ISO 1250` at 23:40, where every previous read that evening had said 1600.
A setting moved and nobody moved it, which on this body is a claim worth pinning down rather
than shrugging at.

## Method

Three consecutive reads, then the surrounding state, then the camera's own enumeration:

```
xt1-gphoto2 --get-config iso            x3, one second apart
xt1-gphoto2 --get-config expprogram
xt1-gphoto2 --get-config capturemode
xt1-gphoto2 --get-config shuttercounter
xt1-gphoto2 --get-config iso            # Choice list
```

## Results

### 1. It is stable, and it is a legal value

```
iso read 1 : 1250
iso read 2 : 1250
iso read 3 : 1250

expprogram  : A
capturemode : Self-timer
counter     : 48861
```

`1250` is **choice 9** in the camera's own 21-entry list (`0 100` … `9 1250`, `10 1600`).
It is a value one step below where the body was, not a corrupted read.

### 2. We did not write it

Nothing in this session writes a property. The only mutations were a shutter release, a file
retrieval, a bus reset and an object deletion — `F037`, `F039`. `0x500F` (ISO) was last
written on 5 November, with EXIF proof (`F005`).

### 3. The timeline narrows the interval

| time | ISO | what happened |
|---|---|---|
| 23:17 | **1600** | session baseline, `F036`'s exp-26 context |
| 23:33 | **1600** | read alongside `capturemode`, after both re-enumerations |
| 23:34–23:36 | — | two live-view runs, 3 frames each (`F042`) |
| 23:40 | **1250** | title bar of the live-view window |
| 23:48 | **1250** ×3 | confirmed stable |

**The re-enumerations at 23:31–23:32 are before the 1600 read, not after it.** So the
obvious story — "the body came back from a disconnect in a different state" — does not fit
the measurement. What the interval does contain is **three preview sessions**.

### 4. Three candidates, and the one that fits best

**(a) Auto ISO, with the exposure mode on `A`.** `expprogram` reads `A`. If the ISO setting
is on its automatic position — which this project cannot see from the read, because the
property reports the *chosen* value — then the body picks ISO per scene, and 1250 beside 1600
is simply the meter moving. **Inferred, and it is the most likely explanation.** It would also
give the owner's *"random ISO"* report (`F022` §2) a mundane cause: an auto setting, doing its
job, on a body whose dials cannot tell them which mode they are in.

**(b) libgphoto2's preview path writing behind our backs.** The delete trace (`F039`) shows
libgphoto2 firing `0x1016 SetDevicePropValue` for `0xd38c` and `PriorityMode` around a *file*
operation, without being asked. A preview can plausibly do the same. **Not excluded.**

**(c) The body changing state on its own**, as `F022` concluded for Toy Camera. **Not
excluded**, but it is now the last resort rather than the first, because (a) explains the
same fact without inventing a fault.

The finding cannot choose between them, and it would be the same mistake `F022` made to pick
the dramatic one without a test.

### 5. What is unaffected

`F005`'s ISO **write** result stands: those frames carried EXIF ISO 400 and 200 exactly as
written, and EXIF is independent of what the property reports now. The dial-independence
story (`F032`, `F036`) also stands — this is a property changing, not a dial producing a
value.

## Evidence

- Reads quoted above, 9 November 23:33–23:48
- `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/03-baseline.txt` — ISO 1600
- `protocol/usb-ptp/logs/exp-28-delete-object-20261109-232700/02-delete-debug.txt` — the
  unrequested `0x1016` writes
- `protocol/usb-ptp/logs/liveview-20261109-233449/`, `.../liveview-20261109-233604/`

## Confidence

| claim | label |
|---|---|
| ISO reads 1250 at 23:40 and 23:48, stable | **Confirmed** |
| ISO read 1600 at 23:33 | **Confirmed** |
| this project wrote no property in between | **Confirmed** — no write was issued |
| 1250 is a legal value for this body | **Confirmed** — camera's own enumeration |
| auto ISO explains it | **Inferred** — most likely |
| libgphoto2 writes properties during preview | **Unknown** |
| the body moves ISO by itself | **Unknown** — not needed to explain this |

## Limitations

- **Two points, no trace.** No debug trace was captured across the change, so any write
  would have left no record. That is the gap this finding cannot close.
- The interval is bounded to seven minutes by other reads, not observed directly.
- A single transition. Whether ISO drifts routinely or once is unknown.

## Next action

1. **Trace one preview.** `xt1-gphoto2 --capture-preview --debug`, then grep for `0x1016`
   and `0x500f`. If the host writes during preview, (b) is settled in one run. Free.
2. **Write a fixed ISO and watch it.** Set `iso=1600` (`F005` establishes it is writable),
   run three previews, read again. If it holds, (a) is excluded and (b) or (c) remains; if it
   moves, auto ISO is confirmed and the owner's "random ISO" has its cause.
3. Until then: **any claim of the form "the camera is at ISO X" carries a timestamp**, and
   every finding that records an ISO records the time beside it.
