# The one remaining choice: writing patched firmware through service mode

**For:** the camera's owner · **Asks:** whether to attempt the only route left to the drive dial, now
that the normal update route is closed · **Not a re-consent:** you have already accepted an
unrecoverable body (`D075`) — this asks *when and on what evidence*, not *whether you care*.

> **Decided: B**, recorded as [`D077`](../DECISIONS.md) on 2026-11-15, with the owner's reasoning
> quoted there. The authorization is a **ladder** — read-only, then RAM, then code execution from RAM;
> a persistent flash is a separate decision and is **not** covered.

## What changed, in one paragraph

The camera's own updater refuses a firmware file whose **payload** — the actual code — differs from
stock, even when its checksum field is exactly right. Five separate attempts, one of them with the
checksum verified preserved to the byte, all refused (`F081`). So the menu patch cannot be delivered
by the SD-card update: that door is shut, and it is shut for any code change, not just ours.

One door is left. Holding **Shutter + Up** at power-on puts this body into Fujifilm's **service
("jig") mode** (`04cb:ff80`), confirmed on this camera in `F009`. It does not go through the updater's
acceptance at all — which is why it is the only route left, and why it is a different kind of risk.

## What service mode would and would not give you

| | |
|---|---|
| **Would** | a way to write changed code, bypassing the check that refuses the updater path |
| **Would not** | any verification that the image is good, any way back if the write fails, any evidence that writing works on this model at all |

That last row is the important one. The project has **read** through `ff80` — config data, boot ROM —
but has **never written** through it. The public tool that can (`fffw`) carries a firmware-upload
command that is barred here (`D074`) and has no X-T1 write on record.

## What is known, and what is not

| claim | state |
|---|---|
| This body enters `04cb:ff80` | **Observed**, first attempt, 5 Nov (`F009`) |
| `ff80` reads RAM / boot ROM here | **Observed** (`F009`, `F013`) |
| `ff80` has ever written firmware on an X-T1 | **No record** — not by this project, not publicly on this model |
| A failed write can be recovered | **No.** `F008` §7; the recovery tool is abandoned |
| A bricked body still answers `ff80` | **No** — the X-T1 in `F047` never appeared on `ff80` again. Service mode is an alternative write route, **not** a lifeline |
| Our menu patch boots | **Emulated only** (`F074`, `F077`). Nothing has run it on hardware |

## What could go wrong, plainly

1. **The write is refused** — nothing is lost. This is the best case and cannot be relied on.
2. **The write starts and stops part-way** — the body does not boot. There is no recovery.
3. **The write completes, the image is bad** — the body does not boot. There is no recovery.
4. **It works** — the drive menu becomes reachable from the REC menu, and the dial stops mattering.

No honest probability can be attached. The one comparable public datapoint, on this model and this
firmware version, is a camera that reported a successful update and never booted again (`F047`).

## What you already decided, and what this adds

`D075` records your words: *"I accept the risk of flashing. anyway the camera is good as dead if we
cant fix it, because the same price for repair is a better camera in second hand."* That settled the
policy question, and it is why the version-bump flashes were allowed to run.

What it did not settle is this: those rungs were **proven sequences** — a container the body accepts,
changed one byte at a time, with a way to read the result. The service route has no accepted-container
step, no verification that the write landed, and no way to read the result if the body stops booting.
The risk is the same body; the **evidence behind the attempt** is much thinner.

## Three options

| | choice | what it costs | what it buys |
|---|---|---|---|
| **A** | Stop here | the drive dial stays dead | the camera stays a working camera |
| **B** | Attempt the service write now | the body, on an unproven path | the only remaining route to the dial |
| **C** | Get a second body (or a documented X-T1 write path) first, and prove the write there | money, or time | converts an unproven route into a tested one **before** the only body is spent on it |

## Recommendation

**C, then B on the test body; if no second body is bought, A.**

The reasoning is not caution for its own sake. `D075` made the risk *acceptable;* it did not make it
*small*. A and B differ by one dead dial versus one dead camera, and no amount of desk work moves
that — only C does, because it is the only option that puts the write path's first attempt on a body
that does not matter.

If B is chosen anyway, it should be with the following in place, because each one is cheap and each
one removes a way to lose the camera for no information:

- a written procedure: entry sequence, exact command, exact image, hash, power state, who is present;
- the exact bytes to be written, verified against the emulator run that proves the patch;
- no calibration writes (`cfgdata write`/`save` stay barred — `D075`);
- the serial and pre-write state recorded, so the attempt is auditable afterwards;
- the updater's own artefacts kept untouched: if the body survives, the SD path must still work.

## The decision

Record one line in `DECISIONS.md`, dated, with the option letter:

- **A** — stop; the drive dial is not restorable without risking the body.
- **B** — attempt the service write, accepting that a failure is final.
- **C** — defer until a second body or a documented X-T1 write path exists.

**Recorded 2026-11-15: B**, and the tooling audit done the same night changed what B can deliver.
`fffw`'s only firmware-upload function is **disabled in source and unfinished** — it prints *"Easy way
to brick the camera -- do not use!!!"* and returns (`F082`). So:

- **B can prove the patch** on real hardware by patching **RAM**, which a power cycle erases;
- **B cannot make it persist.** The camera would need re-injection from a PC every session;
- a persistent repair means **implementing the upload protocol** ourselves — a separate decision, and
  the same class of action as the one that bricked the X-T1 in `F047`.

So the honest choice in front of the owner is no longer A/B/C but: **RAM proof only**, **implement the
upload** (a new project with the same body at stake), or **A**. Nothing irreversible has been run;
rung 1 is still read-only and the camera is in normal PTP mode.
