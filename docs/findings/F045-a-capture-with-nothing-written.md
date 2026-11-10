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

`0xD207` read `1` before and `1` after. Nothing moved it, because nothing was ever accepted:
both releases were refused before the body did anything.

### Was a frame taken?

No. Counter `48861` before, `48861` after, against a reference of `48861` from `exp-36`. The
body answered `0x100E` with an error and released nothing.

### The refusal is the result, and it is not what the earlier experiments assumed

A **healthy** body — reading `0xD207 = 1`, counter unchanged, having captured normally through
gphoto2 forty minutes earlier — refuses `0x100E InitiateCapture` with `0x2019 PTP Device Busy`
in 2 ms, twice.

So `0x2019` on `InitiateCapture` is **not** a marker of the frozen state. `exp-31`, `exp-32`,
`exp-33` and `exp-34` all used a refused `InitiateCapture` as evidence that the body was still
stuck. This run produces the same refusal from a body that is demonstrably fine. Those probes
could not distinguish the two states, and every conclusion that rested on them alone has to be
re-read as "the host could not fire", not "the body is frozen".

That does **not** retract the freeze. `F038` and `F043` observed the body failing to *deliver a
frame* through libgphoto2, and that stands. It retracts the *probe*.

### What is actually missing

libgphoto2 writes `0xD207 = 2` — USB authority — before it fires, and this run, by design, did
not. A body at `1` is the camera holding its own shutter, and it refuses the host's release
exactly as a camera holding its own shutter should. So a capture with no write at all is not a
capture this body will accept, and the experiment cannot be posed that way.

To separate the write from the capture, the write that must stay is the authority one; what has
to come out is everything libgphoto2 does around it.

## Evidence

- `protocol/usb-ptp/logs/exp-37-raw-capture-20261110-012511/01-holders.txt` — nothing else on
  the camera (D073)
- `.../02-before.txt`, `.../04-after.txt` — `0xD207 = 1` either side, read only
- `.../03-capture.txt` — both `0x100E` exchanges, 2 ms each, full transcript
- `.../05-summary.txt`, `.../09-verdict.txt` — the reading as recorded at the time

## Confidence

| claim | label |
|---|---|
| no property was written during this run | **Confirmed** — `capture` sends `0x100E` only; the transcript is in the log |
| a frame was taken | **Disproved** — counter `48861` → `48861` |
| a healthy body in `PC SHOOT FIXED` refuses a bare host `0x100E` | **Confirmed** — twice, `0x2019`, 2 ms |
| a refused `0x100E` indicates the frozen state | **Disproved** — a healthy body answers identically |
| a capture with no property write at all freezes this body | **Unknown** — the body never accepted the capture |
| `D207 = 2` is required before the host may fire | **Inferred** — it is the one thing this run removed and libgphoto2 always does |

## Limitations

- **One body state, two attempts.** But the body's health here is well supported: `0xD207 = 1`,
  counter stable, and it had delivered a frame at 01:14.
- The refusal is at the PTP layer. Whether the body is refusing because of `0xD207`, because
  `PC SHOOT FIXED` needs the host to take authority another way, or because `0x100E` wants
  different parameters is **not** distinguished. Parameters `(0xFFFFFFFF, 0)` are what
  libgphoto2 sends, but that is an inference from the trace, not a measurement.
- This run does not show the freeze is absent — only that this probe cannot see it.

## Next action

1. **`exp-38`: take authority (`0xD207 <- 2`), then fire `0x100E` twice from our own client.**
   One write, on the allowlist, advertised by the camera. If capture 1 is accepted and capture 2
   is refused, the freeze is reproduced without libgphoto2 anywhere in the path, and candidate 2
   in `F043` §9 becomes not "did the handback fail" but "the body never lets go afterwards".
2. **Re-label the earlier rounds.** `exp-31`–`exp-34` treated a refused `InitiateCapture` as proof
   of the frozen state; `F043` §7's "no software wake works" and `exp-35`'s stuck-confirmation
   both lean on it. The freeze itself is still supported by the frame failures; the probe is not.
3. If `exp-38`'s first capture is refused too, the missing piece is something else libgphoto2
   does before firing, and the trace is the place to look for it.
