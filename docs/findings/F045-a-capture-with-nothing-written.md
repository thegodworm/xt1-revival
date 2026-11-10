# F045 — a capture with nothing written: the raw capture was not accepted

**Date:** 2026-11-10, 01:3x · **Experiment:** `exp-37` · **Camera:** `PC SHOOT FIXED`, `usb:003/014`
**Writes to the camera:** **none.** No `SetDevicePropValue` was sent at any point, which is what
makes this different from every capture this project has made before.

---

## Task

`F044` §6 leaves one reading separating a healthy body from a stuck one: `0xD207` is `1` when
the body is fine and `2` when it is frozen, and two ordinary gphoto2 sessions do not move it. So
something in the capture moves it — but libgphoto2 writes `0xD207 = 2` at session open (`F002`),
and that write has been in front of *every* capture recorded here. "The write causes the freeze"
and "the capture causes the freeze" had never been separated.

## Method

`xt1-ptp.py capture`, new: one `0x100E InitiateCapture` per attempt, no property read turned
into a write, no download, no libgphoto2 process anywhere in the sequence. Two attempts three
seconds apart, so the second asks the question the frozen body has always answered `0x2019`.
`0xD207` is read (read-only) before and after.

gphoto2 is used **once, last**, for the shutter counter — and only last, because it writes
`0xD207 = 2` on open and would otherwise put back the write this run exists to exclude.

## Results

```
device        : 003/014
0xD207 before : 1
capture 1     : refused
capture 2     : refused
0xD207 after  : 1
counter after : 48861      (reference: 48861 at exp-36, 01:18)
```

**Invalid for the causal question.** The first `0x100E` was not accepted, so this run
cannot say whether a capture freezes a body. It does record something else about this body: a
bare host `InitiateCapture` is refused in `PC SHOOT FIXED`, which is why every capture in this
project has gone through libgphoto2.

### What the property did

**It did not move** (`1` → `1`). So this capture did not set `0xD207`, and if the body is stuck anyway then the `2` in `F044` came from libgphoto2's session open rather than from the freeze — which would make the one reading that separated the two states a coincidence of ordering.

### Was a frame actually taken?

Counter `48861` against a reference of `48861`. It did not move. A body that answers `0x100E` and counts nothing may have accepted the operation without releasing anything, in which case this run is about a capture that never happened — that has to be settled before the verdict is trusted.

## Evidence

- `protocol/usb-ptp/logs/exp-37-raw-capture-20261110-012511/01-holders.txt` — nothing else on the camera (D073)
- `protocol/usb-ptp/logs/exp-37-raw-capture-20261110-012511/02-before.txt`, `04-after.txt` — the property either side, read only
- `protocol/usb-ptp/logs/exp-37-raw-capture-20261110-012511/03-capture.txt` — both `0x100E` exchanges, timings, full transcript
- `protocol/usb-ptp/logs/exp-37-raw-capture-20261110-012511/05-summary.txt`, `09-verdict.txt` — the reading as recorded at the time

## Confidence

| claim | label |
|---|---|
| no property was written during this run | **Confirmed** — `capture` sends `0x100E` only, transcript in the log |
| a frame was taken | **Unknown** — counter `48861` vs `48861` |
| a host capture freezes the body without any property write | **Unknown** |
| the freeze is caused by libgphoto2's `0xD207 = 2` | **Unknown** |
| the body sets `0xD207 = 2` itself during a capture | **Disproved** |

## Limitations

- **Two releases is the smallest sample that can show a freeze.** A body that freezes on the
  third would look healthy here, and this body has surprised this project before.
- The frame was left on the camera, never fetched. A *downloaded* capture involves more
  operations and is untested, and that is the shape the accessory would actually use.
- One session, one body state, one lens position.

## Next action

1. Authority is out as the cause. `F043` §9 keeps candidate 1 (terminate the open capture) as the only lever left.
2. Counter `48861` has to agree with a frame before anything is built on this.
3. Repeat once: a single result on this body has been wrong before.
