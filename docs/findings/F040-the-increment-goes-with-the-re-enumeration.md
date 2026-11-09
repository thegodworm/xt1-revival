# F040 — The increment goes with the re-enumeration, not with the reset

**Date:** 2026-11-09, 23:23–23:32 · **Experiment:** `TASKS` 0a · **Camera:** `PC SHOOT FIXED`
**Writes to the camera:** none. One host-side `USBDEVFS_RESET`; two re-seats of the cable
that this project did not perform.

---

## Task

On 5 November the actuation counter was seen going **48860 → 48859** across an interval
that contained *both* a `USBDEVFS_RESET` and a spontaneous re-enumeration. `F034` recorded
the decrement and could not attribute it. `TASKS` 0a asked for the two arms to be separated:
read the counter either side of a reset, then either side of a re-enumeration.

Tonight both arms occurred, in that order, by accident.

## Method

Nothing was designed. The session's own instrument was used: `shuttercounter` (`0x5000`
derived) cross-checked against `0xD154 ShotCount >> 16` (`F036`), read between operations.

## Results

### Arm 1 — a bare reset preserves the increment

```
before reset     : 48862   d154>>16 48862
after reset +4 s : 48862   d154>>16 48862
after reset +7 s : 48862   d154>>16 48862
device           : 003/003 -> 003/003        (same device number)
```

The reset was issued and confirmed in the kernel log (`reset high-speed USB device number
3`) and the body returned **without re-enumerating**. The count was intact on both
instruments. A host-side reset is therefore **excluded** as a cause of the decrement.

### Arm 2 — the body re-enumerated twice, and the increment was gone

```
23:31:01  usb 3-2: USB disconnect, device number 3
23:31:11  usb 3-2: new high-speed USB device number 4
23:31:18  usb 3-2: USB disconnect, device number 4
23:32:16  usb 3-2: new high-speed USB device number 5
```

First read afterwards: **48861**. It stayed at 48861 for every later read in the session —
at least six reads across twenty minutes — and `d154>>16` agreed each time.

So the sequence is unambiguous:

| event | counter |
|---|---|
| capture 23:21 | 48862 |
| `USBDEVFS_RESET` 23:23, same device | **48862** |
| two disconnect/re-enumerate cycles 23:31–23:32 | **48861** |

**The increment is lost with the re-enumeration and not with the reset.**

### What this means for every counter-based result in the project

The counter is not a monotonic witness across an enumeration. Any experiment that reads it
before and after a gap in which the body may have re-enumerated can report a **false
negative of one actuation** — which is exactly the shape of `F032`'s zero-argument, and
exactly the kind of error `D019`/`D042` exist to prevent.

Practical rule, and it belongs in the session checklist: **record the device number with
every counter read.** A read at `003/003` and a read at `003/005` are not a comparison.

## Evidence

- `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/14-reset-counters.txt`
- `journalctl -k`, 9 November 23:17–23:33 (quoted above)
- Read-backs at 23:32–23:48 in the same session, both instruments agreeing at 48861
- `F034` — the original 48860 → 48859 observation
- `F036` — the `0xD154 >> 16` decode used as the second read path

## Confidence

| claim | label |
|---|---|
| a bare `USBDEVFS_RESET` preserves the count | **Confirmed** for this body, n=1 |
| the count dropped by one across a re-enumeration | **Confirmed** — observed and stable afterwards |
| the reset did not cause the earlier decrement | **Observed** — the reset arm is now measured |
| the counter is monotonic across an enumeration | **Disproved** |
| *why* the increment is lost | **Unknown** — see Limitations |
| whether the two re-seats involved a power cycle | **Unknown** |

## Limitations

- **Power and enumeration are confounded.** A re-seat may also have interrupted power.
  `F034`'s hypothesis is that the count lives partly in volatile memory, which predicts the
  loss under either. Nothing here separates "the body powered down" from "the USB
  enumeration restarted", and doing so needs a deliberate test: re-seat with the body held
  awake, then power-cycle it deliberately, and read after each.
- **n = 1** for each arm.
- The re-seats were not performed by this project and their cause is unknown (`F038`).
- One decrement was observed, not a rate. Whether a second re-enumeration costs a second
  increment is untested.

## Next action

1. **Deliberate repetition**, two arms, by hand: (a) unplug/replug with the body awake and
   the screen on, read, then (b) switch off and on, read. That separates power from
   enumeration and would close `F034` entirely.
2. Add the device number to the counter-reading contract in `AGENT-GUIDE` §7 and to
   `exp-26-counter-crosscheck.sh`'s output, so a stale comparison cannot be made silently.
