# F046 — The body enters panorama and ADV on its own

- **Date:** 2026-11-10
- **Milestone:** fault characterisation — **owner's report, no host session**
- **Status:** **OBSERVED, BY REPORT.** I did not touch the camera for this finding. Everything
  below rests on the owner's account, quoted where the wording matters.
- **Headline:** the body produces **input events nobody asked for**. It sometimes switches
  itself into panorama or advanced-filter modes. That gives a rival cause for the freeze and
  for the ISO drift in `F041`, and it sets a ceiling on what any firmware patch can be said to
  establish.

## 1. What was reported

- **Menu checks:** *"all works"* — which rows of `docs/MENU-ROUTE-CHECK.md` passed, and whether
  ISO was settable from a menu, is **not yet written down**. §6 asks.
- **The control cluster:** *"the whole left part is destroyed."*
- **Spontaneous mode entry:** *"it can sometimes jump into other mode such as panorama or adv."*
- **The freeze:** *"the camera freezes after taking a photo and after you think you're giving
  control back."*

## 2. Why spontaneous mode entry matters more than it looks

### 2.1 It is input no host produced

The mode changes are happening with no PTP client, no capture, and no write. So the state
machine is being driven by its own damaged inputs. That is a different kind of fault from the
one this project has spent most of its sessions on, and it means every observation of "the
camera did X" now has a second possible author.

### 2.2 It supplies a rival cause for the freeze (`F043`–`F045`)

`F045` established that a **healthy** body refuses our bare `0x100E` with `0x2019` in 2 ms —
so the host never actually fired a frame in those runs, and the freeze signature we chased was
the body refusing, not the capture engine dying.

But the owner's description — frozen *after taking a photo* — is about the body, not our
refusals. If a shorting control drives the body into panorama or ADV, that is a mode transition
in progress, and a mode transition is exactly the state in which a capture path can be
unavailable and PTP can answer `Device Busy`. Recorded as **Inferred**: the freeze and the mode
jumps may be one fault with the capture refusals as its symptom, not two faults.

### 2.3 It supplies a rival cause for `F041`'s ISO drift

`F041` recorded ISO moving 1600 → 1250 with nothing written, and attributed it to **automatic
ISO in program `A`** (Inferred). A damaged cluster that can emit a mode change can also emit an
ISO or mode contact. Both explanations predict ISO drift; they differ in what they predict
about *when* it happens:

| cause | predicts |
|---|---|
| auto-ISO in `A` (F041's current Inferred cause) | drift tracks the scene and the exposure meter; happens with the body untouched |
| shorting control (new rival) | drift is erratic, uncorrelated with the scene, and should accompany other spurious events |

`F041`'s verdict is **not** overturned — no measurement here bears on it — but it now has a
competitor that a single observation could separate. That is worth knowing before it is cited
as settled.

## 3. What this does to the firmware plan

1. **A patch cannot remove input that should not exist.** A modified build still receives the
   spurious events; if they are what freezes the body, the patch changes nothing about the
   freeze. This does not argue against patching — it argues against *expecting* the patch to
   fix the freeze.
2. **"A firmware we know how it responds" is not establishable on this instrument.** The point
   of a known build is a deterministic body. This body injects its own events, so an unexplained
   behaviour after a flash could not be attributed to the patch, the fault, or the flash
   procedure. `SAFETY.md` rule 10 — *do not use the physical camera as an uncontrolled test
   environment* — is aimed at exactly this and now has hardware evidence behind it.
3. **A dial-binding patch is only sound if the dead control is the thing that would emit the
   event.** If a shorting control is emitting it, the binding still fires — at random.

## 4. The cheap test that settles the first part of it

No host, no cable, no writes. Ten minutes, hands off:

1. Body on, card in, lens on, on a flat surface. **Do not touch it.**
2. Watch the rear screen and the viewfinder for the whole interval. Note every mode change and
   its time.
3. Then check the shutter counter (or take one deliberate frame afterwards and compare): if it
   moved while nobody touched the body, that is decisive.

| outcome | reading |
|---|---|
| jumps happen with nobody touching it | the damaged cluster is the author; treat the body as non-deterministic until it is electrically isolated |
| jumps only when the damaged side is touched / the body is flexed | an intermittent contact, still hardware, but predictable enough that a "hands off" session is clean |
| no jumps in ten minutes at all | the earlier jumps were triggered by something specific — ask what was being done at the time before concluding anything |

## 5. Confidence

- **Observed (report):** spontaneous panorama/ADV entry; the cluster is destroyed; the freeze
  follows a frame.
- **Inferred:** a shorting or intermittent contact is the source of the jumps; the jumps, the
  freeze and the `0x2019` refusals may share one cause.
- **Unknown:** whether jumps occur at rest; which controls still make contact; whether the freeze
  is the same fault; whether any menu route to ISO was found (§6).
- **Disproved:** nothing here. In particular this does **not** overturn `F045` — a healthy body
  refusing our `0x100E` stands, on its own measurements.

## 6. Open questions for the owner

1. Which of the five `MENU-ROUTE-CHECK` rows passed, and **was ISO settable from a menu?**
2. Did the panorama/ADV jumps happen while the body was sitting still, or while it was being
   handled?
3. After the freeze, does the body recover on its own, or does it need the battery pull recorded
   in `RECOVERY.md`?

## Next action

Owner runs §4. If the jumps occur at rest, the next question is not a firmware question at all —
it is whether the damaged cluster can be electrically isolated so that the body can be observed
deterministically. Everything firmware-side stays offline and gated meanwhile
(`docs/FIRMWARE-MENUS.md` §2, §6).
