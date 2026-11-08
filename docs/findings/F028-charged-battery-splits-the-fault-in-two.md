# F028 — A charged battery splits the fault in two, and retires service mode by mechanism

**Date:** 2026-11-08 · **Experiment:** none run (camera not on the bus) ·
**Agent:** Lhan (01/06)
**Camera touched:** nothing. No `04cb` device has been present in either personality at
any point on 8 November. Nothing was connected, read or written.

---

## Task

At 14:19 the owner reported, in one message:

> Charged battery in, and the camera is doing something again
>
> the camera isnt plugged to the pc yet, fresh battery does the same two shoots then black
> screen. do you want it in service mode?

Three things to establish from that: what the charged battery settles, what it does **not**
settle, and whether service mode is the right next state for the body.

## Hypothesis

`F024` named power as the leading account of a body that showed **nothing at all** — black
screen, no shutter, power switch ignored, no USB enumeration. It said so as **Inferred**,
and listed the retest's three outcomes in advance (`docs/RECOVERY.md` Step 0a, `D057`).

Going in, the two live possibilities were:

1. power explained the whole picture, including the double release; or
2. power explained only the total unresponsiveness, and the double release is a second,
   independent fault that was merely hidden underneath it.

## Method

No instrument. This is the owner's observation of the body, interpreted against two
claims already in the record:

* `F023 §service-mode` — service mode runs **no camera application**, which is why its
  screen is blank and its controls are inert (`tools/exp-13-jigmode-probe.sh:67`); so in
  service mode **the shutter cannot fire.** Labelled **Inferred** there, and still Inferred
  here.
* `F023` chronology — the double release was first reported at **21:06 on 7 November**,
  while the body was still enumerating normally (`04cb:02bf` at 21:29, 21:59), i.e.
  **before** it entered service mode at 22:00:05 and before the battery went flat.

## Results

### 1. The fault is two faults, and only one of them was power

| | fault | status |
|---|---|---|
| **1** | total unresponsiveness — no shutter, no USB, power switch ignored | **resolved by a charged battery.** `F024`'s inference was correct |
| **2** | one press → two actuations, second frame stranded on a black screen | **outstanding.** Survives *two* battery changes and a charged cell |

The body "doing something again" on a charged cell is the discriminating outcome
`RECOVERY.md` Step 0a wrote down in advance for the battery retest. Power was real, and
power was not the problem.

**Status: Observed** (owner's report, two independent battery states).

### 2. Service mode is excluded — by mechanism, not by inspection

**The camera fires the shutter.** If the shutter cannot fire in service mode, then a body
that fires is not in service mode. It is running its camera application.

That is the branch of `F023`'s free discriminator that *was* informative. On 8 November
morning the owner got the other branch — "nothing fires" — which discriminated nothing and
cost a trip to the camera for no return; `D057` exists because of it. The discriminator has
now paid out, in the direction that closes the question.

Two independent corroborations:

* Getting out of service mode is **battery out, cable out, power on holding nothing** —
  which is exactly what a battery change is. The owner performed it incidentally.
* `F026` recovered this body's full cross-boot USB history: **three of its four service-mode
  entries were followed by a return to normal**, one of them two minutes later.

**Status: Confirmed, conditional on one Inferred premise** — that the shutter cannot fire in
service mode. That premise is not measured, and measuring it would mean deliberately
entering service mode and pressing the shutter, which is not worth a trip. Recorded as the
one load-bearing assumption.

### 3. So: no, the body should not go into service mode

Service mode would **remove** the two instruments the outstanding fault needs:

| | needed for | available in service mode? |
|---|---|---|
| a shutter that fires | Experiment 20 (actuations per press) | **no** |
| `shuttercounter` over PTP | Experiment 20's witness | **no** — no PTP in jig mode |
| an open PTP session | Experiment 21 (drain a stranded frame) | **no** |

And the only service commands that change stored state — `cfgdata write`, `cfgdata save` —
are permanently barred (`D029`), because they write the calibration memory that is this
body's one irreplaceable artifact. Service mode is a **read-only** tool in this project; it
has no repair capability at all.

### 4. What the charged battery did *not* settle, and what is now most actionable

Three causes from `F023 §4` remain live; cause (c) (long-exposure NR) was excluded by the
bright-light check on 8 November:

| | cause | reachable? |
|---|---|---|
| **a** | the repaired shutter button double-contacting | workbench only |
| **b** | stuck in a two-frame drive mode (bracketing, multiple exposure) | needs the menu — **unreachable**, owner reports actions do not come through |
| **d** | stranded in `PC SHOOT FIXED` — frames save **only** to a host, and there is no host | **needs no menu: it needs a destination** |

**Cause (d) is the only remaining actionable one, and the owner has not yet tried it** —
"the camera isnt plugged to the pc yet". In `PC SHOOT FIXED` a photograph is written to the
attached computer and **never to the memory card** — `F018 §2`, which labels this
**Inferred**, not measured: it comes from the owner's connection-mode guide, and that guide
covers the X-T2/X-T3/X-T4, not this body. The mechanism below is therefore only as strong as
that premise. A frame taken in that mode with no computer attached has nowhere to go, the
body will not finish it, and it will not honour the power switch while it believes a capture
is in flight. The body has been in `PC SHOOT FIXED` since 4 November, and that mode lives in
flash — a battery pull cannot clear it (`D059`).

That accounts for the black screen and the ignored power switch. **It does not account for
the number two**, and nothing measured here does. Buffer-depth explanations for "exactly two
frames" are unsupported speculation and are not offered.

A two-fault reading fits the whole record better than any single cause: the repaired button
doubling the actuation (a), *and* the stranded tether having nowhere to put either frame (d).
Experiment 20 separates those by comparing actuations per **button** press against actuations
per **host-triggered** release — the camera cannot tell those apart anywhere except at the
button itself.

## Evidence

* Owner report, 2026-11-08 14:19 (comment `385bfaf8`), and the answered card
  (`battery-state: charged-alive`).
* Owner report, 2026-11-07 21:06 — double release while the body was enumerating normally.
* `F023` §service-mode and §4; `F024` §power; `F026` service-mode return history;
  `F018` on `PC SHOOT FIXED` never writing to the card; `D029`, `D057`, `D059`.
* `tools/exp-13-jigmode-probe.sh:67` — the project's own operator text calling a blank
  screen service mode's designed appearance.

## Confidence

| claim | label |
|---|---|
| the body is alive and running its camera application | **Observed** |
| power explained fault 1 and not fault 2 | **Observed** — two battery states, fault 2 survives both |
| the body is not in service mode | **Confirmed**, on one Inferred premise (§2) |
| service mode cannot help and removes needed instruments | **Confirmed** — from the command set and the absence of PTP |
| cause (d) is the leading actionable cause | **Inferred**, and resting on a further Inferred premise — that `PC SHOOT FIXED` never writes to the card on *this* body (`F018 §2`, sourced from an X-T2/3/4 guide) |
| "exactly two frames" has an explanation | **Unknown** — explicitly not claimed |

## Limitations

* Everything in §1 is the owner's observation. No instrument has seen this body since
  22:03 on 7 November, and `xt1-bus-history.sh` confirms zero `04cb` enumerations on 8
  November.
* "Two shoots" is not yet distinguished between *one press yielding two actuations* and
  *two presses then a hang*. Experiment 20 measures it; it needs the bus.
* The service-mode exclusion rests on an unmeasured premise (§2).

## Next action

1. **Plug the body into this computer with the ordinary cable, normal personality, not
   service mode.** That alone is the remedy for cause (d): Experiment 21 attaches a host so
   a stranded frame has a destination. Nothing to coordinate — presence is read from the
   kernel log afterwards (`D058`).
2. If the body comes back, Experiment 20 runs in the same session with nothing further from
   the owner, and separates (a) from (b)/(d).
3. **Do not press the shutter while Experiment 21 runs** — a frame taken then cannot be told
   apart from one the body was already holding, and that attribution is the whole result.
