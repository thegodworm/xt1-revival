# F024 — The body has not come back to the bus, and that excludes service mode better than the operator's report does

**Date:** 2026-11-08 · **Experiment:** 21 could not run (camera never reached the bus) ·
**Agent:** Lhan (01/06)
**Camera touched:** nothing. No `04cb` device has been present in either personality at
any point today. Nothing was connected, read or written.

---

## Task

The owner answered the Experiment 21 card at 08:11 with **"Plugging it in now"**, plus two
further answers: **"No, nothing fires"** while the screen is black, and the calibration
dump is now on a second disk.

The job was to run Experiment 21 — attach a host so a frame stranded in `PC SHOOT FIXED`
has somewhere to go. That requires the body on the bus. It never arrived.

This finding records why "it never arrived" is itself a measurement, what it rules out,
and the correction it forces on my own Step 0 check.

## Hypothesis

Going in: that the body would enumerate as `04cb:02bf`, Experiment 21 would open a session,
and either a held frame would arrive (strong positive) or nothing would (weak negative, as
the script's own verdict text says).

## Method

Three independent instruments, because a single one could not distinguish "the camera is
absent" from "my detector is broken" — the failure mode that produced three retracted
verdicts in this project (D019, D023, D027, D045).

1. **`lsusb`** — direct enumeration of the live bus.
2. **`/dev/bus/usb` node timestamps** — a node is created when a device enumerates, so the
   newest timestamp bounds the last enumeration on each bus.
3. **`journalctl -k`** — the kernel log, which records every enumeration with vendor id,
   product id and `bcdDevice`.

Instrument 3 needed calibrating before its silence could be trusted, per D038 (an absence
in a derived scan is not an absence in the world). Two calibration checks:

* **Does this log record camera enumerations at all?** Yes — four of them last night, each
  carrying `idVendor=04cb`, the product id, and `bcdDevice= 5.52`, which is this body's
  firmware version. The instrument demonstrably sees the thing being looked for.
* **Is the log live right now?** Yes — it was emitting fresh kernel entries at 09:11:43,
  minutes before this check. So silence is not a stalled logger.

> **Coverage correction, 8 November (D061, [F026](F026-cross-boot-bus-history.md)).**
> Where this finding says "whole log" and "four in total", it means **the current boot
> only** — `journalctl -k` silently scopes to it, and the tool used here passed no boot
> selector. The journal in fact retains five boots, back to 22 October, in which the camera
> appears **40** times.
>
> **Both conclusions below are unaffected and stand**: the camera's absence throughout
> 8 November, and the reconstruction of its 7 November history. Every reading was correct
> and the 7 November events are complete, because that is the boot this window covers. What
> was overstated was the *extent examined*, and only in a direction that made the calibration
> count look smaller than it was. Read "whole log" below as "this boot".

## Results

### The camera has not been on the bus for eleven hours

Every `04cb` event in the entire kernel log, port-independent, whole-log, four in total:

```
nov 07 21:29:22  usb 3-1: idVendor=04cb, idProduct=02bf, bcdDevice= 5.52
nov 07 21:46:18  usb 3-1: USB disconnect, device number 6
nov 07 21:59:03  usb 3-1: idVendor=04cb, idProduct=02bf, bcdDevice= 5.52
nov 07 21:59:18  usb 3-1: USB disconnect, device number 7
nov 07 21:59:35  usb 3-1: idVendor=04cb, idProduct=02bf, bcdDevice= 5.52
nov 07 21:59:48  usb 3-1: USB disconnect, device number 8
nov 07 22:00:05  usb 3-1: idVendor=04cb, idProduct=ff80, bcdDevice= 1.00   <- service mode
nov 07 22:03:20  usb 3-1: USB disconnect, device number 9
```

**Nothing since 22:03:20 on 7 November.** Zero `04cb` events dated 8 November. The other
two instruments agree independently: `lsusb` shows no `04cb` device, and no node under
`/dev/bus/usb` on any bus carries a timestamp from today — the newest is 21:43 yesterday.

One honest qualification on the scope of the negative: **zero USB devices of any vendor
enumerated today**, so today's silence is not a camera-specific observation. It is
consistent with nothing at all having been plugged in, and it is equally consistent with a
camera that was plugged in and did not respond. The log cannot tell those two apart. What
it can say is that *had the body enumerated, this log would have recorded it* — which is
the claim that matters here.

### The last personality the body ever presented was service mode

`04cb:ff80`, at 22:00:05. That is the service ("jig") personality, confirmed on this body
in F009. It was disconnected at 22:03:20 and has not been seen again in either identity.

### What a plugged-in, non-enumerating body excludes

This is the load-bearing inference, and it is mechanical rather than interpretive.

| state | what the bus would show |
|---|---|
| normal imaging personality | `04cb:02bf` |
| service mode | `04cb:ff80` |
| observed | **neither** |

**Both working states enumerate.** Service mode is not a state in which the body goes
quiet on USB — it is a state in which the body comes up as `ff80`, which is precisely how
F009 discovered it. So if the cable is in and nothing appears, the body is not executing
*either* personality.

That matters because it settles, by a positive mechanism, a question the operator's own
report could not: whether the camera is still in service mode. It is not — or if it is, it
is not running it.

## Evidence

* `lsusb` at 09:11:24 — no `04cb` device.
* `find /dev/bus/usb -newermt "2026-11-08 00:00"` — empty.
* `journalctl -k | grep -c "idVendor=04cb"` — 4, all dated 7 November.
* `journalctl -k --since "2026-11-08 00:00" | grep -i 04cb` — empty.
* Calibration: `bcdDevice= 5.52` present in the logged enumerations; kernel log emitting
  current entries at 09:11:43.
* `protocol/usb-ptp/logs/exp-21-pc-shoot-fixed-20261108-090213/` — a **smoke test with no
  camera attached**, self-labelled `NOT-A-RESULT`, verifying the script's `INVALID` path.
  It is not evidence about the body and must not be cited as such.

## Confidence

**Confirmed** — that the body has not enumerated today, and that it was last seen in
service mode at 22:00:05 on 7 November. Three independent instruments, calibrated.

**Confirmed** — that both of the body's working personalities enumerate on USB, so a
non-enumerating plugged-in body is executing neither. This rests on measured behaviour of
this specific body (F004 for `02bf`, F009 for `ff80`), not on inference.

**Inferred, leading hypothesis** — that the body currently has no usable power. Supported
by: repeated battery pulls across 7–8 November; a service-mode session at 22:00 that the
power switch does not terminate, because service mode runs no camera application to handle
it, so a body left in it stays powered; and the X-T1 taking no operating power from the USB
port, so a flat cell leaves nothing to enumerate with. **Not measured.** Competing and
untested: a hung body, or the cable or port.

**Unknown** — whether the body retains the stranded frame. Experiment 21's actual question
is untouched. This is *no answer*, explicitly not a negative, and the verdict file says so.

## Limitations

* Today's zero-enumeration count covers all vendors, so it does not independently
  corroborate that *this* body failed to respond — only that nothing was recorded.
* The power hypothesis is reasoning from circumstance, not a measurement. Nobody has put a
  meter on the cell or tried a known-charged one.
* "Nothing fires" is an operator observation of a black-screen body and cannot be
  cross-checked against `shuttercounter`, which needs the body on the bus.

## The correction this forces on Step 0

`docs/RECOVERY.md` Step 0 offered this as a free check:

> in service mode **the shutter cannot fire** […] So if the camera is still taking
> photographs while the screen is black, it is **not** in service mode.

**Only one branch of that check was informative, and the owner got the other one.** The
answer was "No, nothing fires" — which is consistent with service mode, with a hung body,
and with a flat battery alike, and therefore discriminates nothing. I offered it as a check
that would "close that question for free" without having established what its negative
branch would be worth. It was worth nothing.

The enumeration evidence above does the job the check was supposed to do, and does it
better, because it reads the body's own behaviour rather than asking the owner to infer a
state from a blank screen.

This is a distinct error from the five already recorded. Those were all verdicts drawn from
measurements that could not see what the verdict claimed, and the guards built for them
(D019, D023, D027, D042, D045) all examine a measurement after it runs. **This one is a
diagnostic question whose branches were not costed before it was asked** — a question that
cannot discriminate wastes the owner's only trip to the camera. Recorded as D057.

## Next action

1. **Power, before anything else.** A charged battery in the body. This precedes every
   other step on the recovery page, because the whole page presumes a body that responds,
   and the current one does not respond on any channel. Added as Step 0a.
2. **No coordination is needed any more, and this is a real improvement.** The kernel log
   timestamps every enumeration and survives the session, so the owner can plug in whenever
   they like and I can establish afterwards, to the second, whether the body came up and in
   which personality. Every camera session in this project until now has asked the owner to
   hit a live window. That requirement is gone for the detection step. Recorded as D058.
3. Experiment 21 stays armed and unrun. Its question is open.
