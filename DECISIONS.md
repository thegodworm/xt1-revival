# Decision log

Newest first. Each entry records what was decided, why, and what would reverse it.

## D078 — One JIG key event, as the last attempt to see the RAM patch

**Date:** 2026-11-16 · **Status:** **spent** — the one event was sent at 00:50:02 and the firmware
refused it (`F087`) · **Not a standing permission**

`F085` closed the RAM rung: the service personality runs no camera application, so there is no menu to
open, and its only exit is a power cycle that reloads RAM. The one remaining door is the firmware's own
key/mode channel. The tool already carries it — `ffjlib.debug_send_key()` is documented as *"Send a key
or change mode"* and sends the text `"<NAME> <state>\n"` — and its key map names `0x33f` `JIG`. The
parser `xe2 jig status|on|off` existed with no handler.

**Authorised:** implement the handler as a thin call to that existing channel, and send **one**
`JIG off` event, behind `XT1_ALLOW_JIG_OFF=1` in the guard, which refuses `on`, `status` and every
other argument. The handler implements all three; the gate authorises one.

**Expected mechanics:** a key/mode event is a runtime action, not a config write, so the guard treats
it as a write but this decision does not expect it to persist. If the body honours it, it stops being
`04cb:ff80` without a reset, and the patched RAM is still there for the camera application to use.

**What it would prove:** that this firmware implements the JIG mode event, and — if the application
starts without a reset — that the RAM patch is observable. **What it costs if wrong:** one jig cycle.
A body that ignores the event is unchanged; a body that resets lands in normal mode, which is where it
would go anyway.

**Stops the RAM route if:** the body ignores the event or resets. Then the only observation left is a
persistent write, which stays a separate decision.

**Reverses if:** the event turns out to write storage, or to leave the body in a state that a power
cycle does not clear.

**Outcome (2026-11-16 00:50:02, `F087`):** the event was sent once, from a body whose patch bytes read
back `404800EB`, and the firmware **refused it** — `{'_mem': '0x200001', 'err1': '0x1',
'err2': '0x3'}` — leaving `04cb:ff80` on the bus. The "stops the RAM route" branch is the one that
happened: there is no hand-back in this firmware, and the advertised `jig` command is only as good as
what the firmware does with the event. The decision is spent, and a second event would need a new
decision with no new mechanism behind it.

## D077 — The owner chose B: the service personality is opened as a staged ladder, RAM before flash

**Date:** 2026-11-15, late · **Status:** accepted on the owner's explicit instruction · **Amends the
scope of D074/D075; leaves D029's calibration bar intact**

Owner's words: *"lets go then B its win win situation. I can use again the camera or I stop spending my
 time on it because it costs less buying is second hand lol"*

The reasoning is recorded as the owner's, not as an engineering judgement (the distinction D074 drew):
a working body is the win; a dead one ends the project at a cost below the time already spent. For the
full statement of what is known, unknown and irreversible, see
[`docs/OWNER-DECISION-service-write.md`](docs/OWNER-DECISION-service-write.md).

**What is now authorised, one rung at a time, each with its own approval and its own log:**

1. read-only `ff80` commands against the body in jig mode (`info`, `ping`, `cfgdata read/dump`,
   `bootrom`) — no new risk, and they establish that the tooling works on this host at all;
2. **`ram write`** — a write to live RAM, erased by the next power cycle. This is the first rung that
   can change behaviour and the first that is fully reversible;
3. **code execution from RAM** (`xe2 hack load/exec`) — lets a patched routine run on the real body
   without touching flash, which is the only way to test the menu repoint on hardware before
   committing it to storage.

**What it does not authorise:** `xe2 firmware` (firmware upload), `cfgdata write`/`save`, `rtc
write/reset`, or any calibration write. Those stay barred; a persistent flash is a **separate decision**
that may only be put after rung 3 has shown the patch running, and only once it is established that a
write path for **this model** exists at all.

**Why a ladder and not a switch.** The guard (`tools/ff80-guard.sh`) exists because one binary holds
both the read-only diagnostics and the irreversible commands, and a typo must not cross that line
(`D030`). The owner's yes is to the goal; it does not make the first irreversible step the first step.

**Material fact discovered while installing the tooling, same night:** the public tool **cannot flash at
all**. `ffjlib.firmware_upload()` — the only firmware-upload implementation — is a stub that prints
*"Easy way to brick the camera -- do not use!!!"* and returns, with its protocol left as TODOs
(`F082`). So rung 2/3 can **prove** the patch on hardware from RAM, but nothing public can make it
persist. A persistent repair would require implementing that protocol — a separate decision, and the
same class of action as the `F047` brick. The owner's win (a usable camera after power-off) is
**not** delivered by this decision as the tooling stands; the discrepancy is recorded here rather
than resolved by optimism.

**The gate, implemented 2026-11-16:** `ram write` stays in the guard's `BARRED` map, and **one tuple is
carved out of it** — `ram write 0x01adb588 404800EB` (`F084`), behind `XT1_ALLOW_RAM_PATCH_SITE=1`.
Any other address or data is refused before the tool starts, with the authorised tuple printed back.
The gate is an exact match, not a permission, so it cannot be reused for a different write or a
second one without a new decision.

**Known limit (2026-11-16, `F085`):** rung 2 can write the four bytes but cannot *show* them. Service
mode runs no camera application, so there is no menu to open in it, and leaving it is a power cycle
that reloads RAM from flash. The ladder's middle rung therefore tests the write path only; anything
observable is the persistent rung, which this decision keeps as a separate approval. The one command
that advertises a hand-back (`xe2 jig off`) is unimplemented in the tool (`F085` §3), so there is no
soft exit to borrow.

**Reverses if:** the owner withdraws it; or rung 1 shows no usable write path for the X-T1, in which
case B is not executable by this project and A is the honest close.

---

## D076 — Predictions are written in the conditional, and a search hit is not a witness

**Date:** 2026-11-12 · **Status:** accepted · **From:** `F066`

Searching the record for whether `NEW 5.5x` was displayed on the four refused rungs turned up one
sentence that looked like the missing observation, in `F052` at `f39653f`:

> Predictions: **no** clock/language reset, **no** completion message, and the version screen still
> offers `NEW 5.54` from the card.

It is not an observation. It is the second clause of a list introduced by *Predictions:* — what one
hypothesis would imply. Quoting it would have manufactured the datum, in a project whose whole
method is built on not doing that.

Rules adopted:

1. **Predictions take the conditional.** `the screen **would** still offer …`, never `the screen
   still offers …`. An indicative sentence about the body is a claim about something that happened.
2. **Observations take the past tense** (`refused`, `offered`, `read`) or an explicit `Observed:`
   label. Present tense is reserved for states that were themselves read ("the screen reads 5.52").
3. **Quotations live in blockquotes**, including quotations of our own earlier findings. A
   blockquoted sentence is never admissible as a claim, and this is why: the two places that quote
   the sentence above do so deliberately, as an example of the trap.
4. **`tools/doc-tense-check.py` is a standing check** over `docs/findings`, with a self-test that
   carries the verbatim sentence above and four negative controls. It exits 1 on a hit.

**Why a decision and not a note.** This is the third instance of one failure class: a number that
looked like a result (`F019`'s flattened control), a mechanism that looked demonstrated (`F061`'s
table-walker, retracted), and now a sentence that looks like an observation. Each was caught by
reading one line further of context. A rule that depends on someone remembering to do that has
already failed twice.

**Reverses if:** the check produces more false positives than real hits on new findings. The
response is to narrow it — its first version flagged 656 ordinary sentences and its second had a
self-test built on a *rewritten* version of the bug, which passed the real case. Both are recorded
in the tool so the narrowing is not undone by accident.

---

## D075 — The owner accepts the risk of an unrecovered body; flashing becomes an owner's decision, not an engineering gate

**Date:** 2026-11-10 · **Status:** accepted on the owner's explicit instruction · **Satisfies gate G4 of D074**

The owner's words: *"I accept the risk of flashing. anyway the camera is good as dead if we cant
fix it, because the same price for repair is a better camera in second hand."* That is the explicit
acceptance D029's reversal clause and D074's third condition required. It is recorded as **the
owner's decision**, not as an engineering judgement — the distinction D074 drew deliberately.

**What this unblocks.** A flash of a modified image is no longer barred by policy. Nothing else in
the safety rules moves: rule 3 (no writes to unidentified addresses) and rule 10 (not an
uncontrolled test environment) still govern *how*, and rules 8 and 9 (keep hashes, document
modifications) still govern *what is kept*. `cfgdata write`/`save` and `xe2 firmware` stay barred
for the reason in `RECOVERY.md` — calibration memory is not a risk-appetite question.

**What acceptance does not supply.** Two of D074's three facts are still missing, and agreeing to
lose the body does not create either:

- **G2, an injection point.** There is no X-T1 model header, so there is as yet nothing to patch
  and nowhere to put it. A flash cannot happen until an image exists.
- **G3, recovery.** The acceptance is precisely that there is none.

**What it permits today** is therefore not a code patch but the smallest modified container that
can be built: the version-bump-only image, 5.52 → 5.53, **exactly one byte** different at `0x208`,
with the payload, the model allowlist and the checksum field bit-identical. That separates "does
this body accept a container we built?" from every question about payload content, and it is the
cheapest experiment that can retire the question. Procedure and decision tree:
`docs/FIRST-FLASH.md`.

**Reverses if:** the owner withdraws the acceptance; or recovery is demonstrated (`G3`), at which
point flashing becomes reversible and the only remaining gate is `G2`.

---

## D074 — Firmware modification is now a workstream; flashing stays gated on three facts plus an explicit acceptance

**Date:** 2026-11-10 · **Status:** accepted on the owner's instruction · **Amends D029**

The owner asked to change approach: *"lets modify firmware to accommodate additional menus to
change dial mode and iso via menu plus custom recipes."* That is an instruction to lift
D029's bar on firmware work, so D029 is **amended** rather than quietly ignored.

**Now allowed**, with no camera contact: static analysis, disassembly, diffing the vendor
image, building repack tooling, drafting patches, and any offline verification that can be
constructed. `tools/fw-checksum-probe.py` is the first artifact of this phase.

**Still barred:** `xe2 firmware`, `cfgdata write`/`save`, and any flash of modified code. The
gate is not reluctance; it is three facts and a sentence, and none of the three facts are in
place (`docs/FIRMWARE-MENUS.md` §2):

1. **The container checksum is unsolved.** 91 algorithm/span/endianness combinations were
   tried against `0x7b9a6a21`; none reproduce it. (294 with the deep sweep later the same day —
   `docs/FIRMWARE-MENUS.md` §6a.) A repack would carry a guessed field.
2. **No recovery path exists for this model.** `F008` §7 unchanged: `ffre` unfinished,
   X-T1 absent from FujiMod's dual-boot support, one public X-T1 5.52 datapoint bricked.
3. **The owner has not accepted an unrecoverable body.** D029's own reversal clause requires
   this explicitly, and it should be said with `F008` §2 — a real X-T1 on our exact firmware
   version, dead in a closed issue — in front of them.

**Also recorded:** the request's premise is partly superseded by the firmware itself. `ISOMENU`
(slot 10) and `DRVMENU` (slot 22) already exist in the 407-slot UI table at `0x82d984`; the gap
is reaching them without the dead dials, not building them. See `docs/FIRMWARE-MENUS.md` §1.

**Reverses if:** the checksum algorithm is reproduced **and** a recovery path is demonstrated
(then only the owner's go remains); or the owner accepts the risk explicitly, in which case
flashing becomes their documented decision rather than an engineering one.

---


---

## D073 — Enumerate everything on the host that holds the camera, before interpreting what the camera does

**Date:** 2026-11-09 · **Status:** accepted

**Decision.** Before drawing any conclusion about the camera's behaviour, establish what on
this host currently holds its USB interface — not just what *this project* is running. The
check is three commands and it goes in the session preamble:

```
pgrep -ax gvfsd-gphoto2
ls -l /proc/<pid>/fd | grep usb
ls -1d /run/user/1000/gvfs/gphoto2*
```

A session may not be interpreted as "the camera is under our control" until that returns
nothing.

**Why.** On 9 November the desktop's `gvfsd-gphoto2` was found holding
`/dev/bus/usb/003/003` with an open PTP session, four minutes after the camera enumerated,
with no agent running and no experiment in flight (`F035`). In the `PC SHOOT` modes the
camera hands authority to whichever host owns the session — so for much of this project the
tethering host has been the file manager's photo service, which takes authority and then
never drives the camera.

This is a new error class and the existing guards do not reach it. `D019`, `D023`, `D027`,
`D042`, `D045`, `D061` and `D069` all interrogate *our own* instrument: did the write land,
did the invocation run, did the scan examine what it claimed, could the pattern match. Every
one of them presumes we are the only party talking to the camera. None asks **who else is
holding it.**

The symptom is the dangerous kind: it produces no error. It produces camera behaviour that
looks like the camera's own, measured through a correct instrument, while a second host owns
the session.

`D012` recorded this same software on 2026-11-04 as a *nuisance* — the cause of
`Could not claim the USB device` — and the remedy was to kill it and carry on. What was
missed is that its hold is not only an obstacle to us; it is an input to the camera.

**Reverses if:** `tools/80-fujifilm-no-automount.rules` is installed and verified, at which
point the desktop stops grabbing this body and the check becomes a formality rather than a
gate. Keep the check regardless — a future host or desktop service reintroduces it.

---

## D072 — No DRIVE write while the owner is away, authorisation notwithstanding

**Date:** 2026-11-09 · **Status:** accepted

**Decision.** `tools/xt1-ptp.py ask-drive` is not to be run unless the owner is present and
has said so for that session. Being built, tested and selected as a workstream does not
authorise an unattended run. The read-only descriptor path (`desc 0xd201`) stays free.

**Why.** The hazard is specific to this body and it is asymmetric. `0xD201` is the drive
mode, and **this camera's drive dial is dead** — so a value that lands cannot be turned back
by hand. The owner's only remedy is `SHOOTING MENU RESET`, a menu they have twice reported
as unreachable while the body was faulting. And one of that property's plausible values is
the **multiple-exposure** mode that sits at the centre of the two-frame story in `F029`.

So the downside of an unattended run is re-creating, with no supervision, the fault the owner
spent two days clearing — and leaving them without the control that would undo it. The upside
is arriving at an answer a few hours earlier. That trade is not close.

This is not a retreat from the experiment. It is the whole remaining route to objective #2
and it should run. It needs a person in the room, which is a scheduling constraint rather
than a technical one.

**Reverses when:** the owner is present for a session, or the drive dial is repaired, or a
reliable non-menu route out of an arbitrary drive mode is established.

---

## D071 — Before naming a cause, ask what it predicts for every quantity already measurable

**Date:** 2026-11-09 · **Status:** accepted

**Decision.** A candidate cause may not be offered to the owner until it has been checked
against the instruments already in hand. For each quantity this project can already read,
state what the hypothesis predicts, then go and read it. A candidate that contradicts an
existing measurement is reported as contradicted, or not reported.

**Why.** `F031` proposed the **interval timer** as the leading cause of the self-firing
body, and called it *"the candidate I should have thought of first"*. An interval timer takes
real exposures. The camera keeps its own actuation count, this project had already read that
count nine times and trusted it enough to build two experiments on it — and it had **not
moved** across the entire fault episode (`F032`). The hypothesis predicted a number that was
already obtainable, and the number came back against it.

Nothing was published wrongly to the owner's cost here: the message that proposed it also
asked them to go and look at the menu, which is cheap. But the ranking handed to them was
built without consulting evidence already on disk.

**Distinct from `D070`.** That one is about re-deriving a *recorded fact* less accurately
than the record holds it. This one is about a *new* hypothesis never being costed against
existing measurements before it is ranked. `D070` is a memory failure; this is a missing
step in forming the hypothesis.

**Distinct from `D033`/`D038`** too — those govern what an absence in a derived scan means.
This governs what a proposed mechanism owes the data before it is allowed to lead.

---

## D070 — "It survives a battery pull" excludes volatile state only, never a stored setting

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Persistence across a battery removal may **not** be offered as evidence that a
fault is physical, or as evidence against a settings-based cause. On this body it excludes
exactly one thing: state held in volatile memory. Any claim of the form *"it survived a
battery change, therefore hardware"* must either name the storage it is excluding, or be
labelled Unknown.

Where a cause is being ranked, the symptom is to be scored against **flash-stored settings**
as well as hardware, because on this camera they are indistinguishable by this test.

**Why.** `F029` ranked the already-repaired shutter button as the leading cause of the
double release, and listed among its supporting rows: *"survives battery changes — it's a
physical fault, not a setting."*

That inference was already contradicted by this project's own record, published **six hours
earlier the same day**. `D059` establishes the split on this body by measurement: the clock
and language live on a failing backup cell and are lost on every battery pull, while
`PC CONNECTION MODE`, the drive mode and the shooting menu live in flash and survive one —
observed directly when the body held `PC SHOOT FIXED` across the 6–7 November battery change
while losing time and language.

So a *setting* that fires the shutter by itself would survive every battery change too. The
symptom discriminated nothing, and it was being counted as support for one side of the very
question it cannot answer. The practical cost: it argued the owner's problem onto a
workbench, when the owner then cleared it from the camera's own buttons (`F031`).

**The pattern this is the third instance of.** Not a new error class so much as a habit with
an identifiable mechanism: re-deriving a fact the repository already holds, from a tool's
current output or from my own most recent message, and getting it less right than the
recorded version. The other two were the self-timer delay (the capability matrix had already
flagged that label as a libgphoto2 mis-mapping) and the battery level reported as `100%`
when `F004` had recorded a 0-to-3 scale (`D068`). In all three the authoritative statement
was already on disk and was not consulted.

**What follows from it, procedurally:** before a symptom is used to rank a cause, grep the
decision log for that symptom. The guards this project already has (`D019`, `D023`, `D027`,
`D042`, `D045`, `D067`) all police whether a *measurement* supports its verdict. None of
them police whether an inference contradicts an earlier finding, which is what happened
here and what `D048` only half covers.

**Reverses if:** this body is shown to have no flash-stored shooting state — which `D059`'s
measurement already contradicts — or if a cause is found whose persistence genuinely cannot
be explained by a stored setting, in which case the argument may be made explicitly for that
cause rather than from the symptom alone.

---

## D069 — A verdict branch is re-labelled when evidence makes its ambiguity false

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Experiment 21's `AMBIGUOUS` branch — frames delivered *and* the actuation
counter moved — is now `SELF-RELEASED`, and reads as a positive result. The branch text
names the evidence that changed it.

**Why.** The branch was written on the premise that a moving counter during a hands-off
step was equally consistent with the operator having pressed the shutter. On 8 November
the owner reported: *"no pressing it does it 'automatically' once turned on"*. The body
releases with no press. So a counter that moves hands-off is the fault reproducing itself
in front of an instrument — the most informative outcome available, previously labelled
as noise.

A verdict branch encodes a belief about what an observation could mean. When that belief
is falsified, leaving the label alone silently converts the best outcome into a discarded
one. The distinction the branch still preserves: frames taken *during* the step cannot be
attributed to a pre-existing buffer, so cause 4 is neither supported nor weakened — that
part was right and is kept.

**Reverses if:** the self-release turns out to be intermittent in a way that makes a
hands-off counter movement genuinely unattributable again.

---

## D068 — Battery level is a four-step scale; `100%` is libgphoto2 arithmetic

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** No claim in this project may rest on battery *precision*. The camera's own
`GetDevicePropDesc(0x5001)` reports `UINT8, READ-ONLY, current 3, range 0..3 step 1`.
`gphoto2`'s `Current: 100%` is 3 divided by 3.

**Why.** A percentage implies a resolution the body does not have. Power has already been
one of this project's two faults (F024, F028), and a future reading of `66%` would mean
"2 of 4", not "two thirds". Recording the scale now prevents a quantitative claim being
built on a rendering.

**And the scale was already recorded.** F004 wrote `0x5001 = 3 of 3` on 4 November. Four
days later `Current: 100%` was read off the tool and reported to the owner anyway. So the
failure this decision guards against is not ignorance of the scale — it is reading the
tool's rendering instead of the finding, which is the identical slip as F015's self-timer.
The rule is therefore phrased about the *claim*, not about the fact: no battery claim
without the 0..3 scale stated alongside it.

**Reverses if:** a vendor property with a finer gauge is found in a tethering profile.

---

## D067 — A claim resting on a count of zero must show the same pattern finding a known positive

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Any finding whose evidence is *"this search returned zero"* must carry, in
the same finding, the identical search finding a case known to be present. Without that
positive control the absence is labelled **Unknown**, never Disproved or Confirmed.

**Why.** F020's central evidence was `grep -c 'SetDevicePropValue' -> 0`. libgphoto2 never
prints that string; it prints `Set device property value`, 11 times in the same file. The
count was guaranteed zero whatever the camera did.

F020's conclusion happened to be correct, and re-measuring it properly made it stronger —
the property code of every `0x1016` request shows `0xd207` and `0xd38c` and no `0xd201`,
while the ISO trace from the same session shows `0x500f`, which is the positive control.
But the conclusion being right was luck, and the quoted instrument measured nothing.

This is not covered by the existing guards. D019 checks the result, D023 the action, D027
ordering and duration, D042 the counter witness, D045 whether the invocation ran, D038
whether a scan's *scope* matched its claim. This one is **pattern validity**: a correct,
complete dataset searched with a pattern that cannot match. And its symptom is the worst
available — a zero, which reads as a strong negative and invites a Disproved label.

**Reverses:** never. A zero without a positive control is not a measurement.

---

## D066 — Host-side value validation is tri-state; "no grounds to check" is not a refusal

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** `PropertyValue.accepts(value)` returns `True`, `False` or **`None`**, and
`None` — the property offered neither a choice list nor bounds — means *send it and let the
camera answer*. No caller may collapse `None` to either of the other two. `parse.py` now
also captures `Bottom`, `Top` and `Step`, which it previously matched and discarded.

**Why.** Four of the eight film-recipe parameters — HighLightTone, ShadowTone, ColorMode,
Sharpness — are `RANGE` widgets with **no choice list at all**. Every host-side check in
the package was of the form *is this value in the choices*, which for those four is
vacuously true for any value. Half the recipe surface would have reached the camera
unexamined, and `highlight: 5` — wire 50, off both the range and the step grid — would have
been sent.

The tri-state is the other half. Collapsing `None` to `False` invents a refusal this
machine has no grounds for and attributes it to the camera, which is `D049`'s mistake with
a new mechanism. Collapsing it to `True` claims the camera approved a value it was never
asked about.

**Reverses if:** a future backend can interrogate the camera's `GetDevicePropDesc` form
factor directly, in which case `None` should become rare rather than tolerated.

---

## D065 — The CLI's parse-error exit code must not collide with a camera outcome

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** `xt1bridge`'s argument parser exits **6 (usage)**, not argparse's default
**2**, which this CLI documents as *the camera refused — it answered, with a PTP response
code*. Asserted by a test that checks the code is not `EXIT_CAMERA_REFUSED`.

**Why.** The shell experiment scripts branch on these codes. Before this change, a typo in
an invocation — a missing argument, a renamed subcommand, an extra word — exited 2 and so
**claimed a camera answer from a process that never opened a session.**

That is the `D045` error class, and `D045` exists because exit 127 from a missing wrapper
was read as a camera answer and produced a verdict that had to be retracted on 6 November.
Present in the first increment at `99a718a` and found while measuring the recipe commands'
exit codes one at a time — the mistake was *in* the instrument this time, rather than in
the measurement of it (`F025` §6).

**Reverses if:** never. If the code table is renumbered, usage must stay outside the range
that carries a claim about the camera.

---

## D064 — A mock enumeration is copied from a log, never from a prose summary of one

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Any enumeration hard-coded in `mock.py` is transcribed from the camera's own
recorded output with the file and line cited, and a test compares each member against that
file verbatim. Prose summaries elsewhere in this repo are not a source.

**Why.** The mock's film-simulation list carried `+Ye Filter`, `+R Filter`, `+G Filter`.
The camera prints `Black & White+Ye Filter` — one choice string, no space around the `+`
(`protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:143`). The short
forms came from `protocol/usb-ptp/capability-matrix.md`, which abbreviated them in prose;
both are now corrected.

The consequence was specific: a recipe naming the camera's **real** value would have been
refused host-side as *"not in the enumeration the camera offered"* — a refusal invented by
the mock, for a value the camera accepts. The mock's whole claim is that it replays this
body's recorded state; a paraphrase of that state is a different artifact wearing its name.

**Reverses if:** nothing. This is the same rule as `D039`'s anchoring requirement, applied
to fixtures.

---

## D063 — A recipe parameter with no established UI mapping is refused, never approximated

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** A recipe field whose property has `ui_scale = None` is an **error at
validation** — nothing is sent — and the explicit `<field>_wire` form, taking one of the
camera's own enumerated values, is the named alternative. Currently that is
`noise_reduction` / `noise_reduction_wire`.

This makes the directive's §6 example recipe un-appliable as written. That is the correct
outcome and the example is kept verbatim at `recipes/examples/directive-example.json` to
document it.

**Why.** `NoiseReduction` enumerates five members in steps of **4096**; its four
neighbours take ±20 in steps of 10. Converting it by the neighbours' rule has been tried on
the camera: writing `0` produced `+2 (strong)` in EXIF where the rule predicts
`0 (normal)` (`F005`).

The decisive property is the **shape of the failure**: it does not raise. A recipe asking
for low noise reduction is accepted, reports no error, and photographs with strong noise
reduction. That is directive §3.3's prohibition verbatim — *never display a setting as
successfully changed until the camera confirms it* — reached by a route that looks like
success at every step.

**Reverses when measured:** five writes and five EXIF reads in one live session establish
the mapping for all five members, after which `ui_scale` gets a number and this refusal
disappears on its own.

---

## D062 — A recipe is applied all-or-nothing by default, and PARTIAL is a reported outcome

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** `recipe.apply()` refuses before sending anything if any parameter is
inapplicable. `--allow-partial` must be asked for explicitly, and when some parameters land
and some do not the result is `RecipeOutcome.PARTIAL`, naming each miss — counting *never
sent* and *written but not confirmed* together, because to the photograph they are the same
thing. Of the four aggregate outcomes only `ALL_CONFIRMED` means the camera holds the
recipe, mirroring `D060` for single writes.

**Why.** A half-applied recipe leaves the camera in a state matching **no recipe** — not
the one requested, and no longer the one it held before — so a frame taken in it is
attributable to nothing.

On this body specifically, that cannot be noticed: the **playback and delete buttons are
among the dead controls** (`F022`), so a wrong look cannot be caught by reviewing a frame.
The owner would find out when the files came off the card. The usual argument for
best-effort application — the user can see what happened and fix it — does not hold here.

**Reverses if:** a parameter turns out to be reliably refused on this body for a benign
reason, making all-or-nothing block otherwise-good recipes. The override exists for that
case already.

---

## D061 — A log-reading tool states which boots it read

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Any tool in this project that draws a conclusion from the systemd journal
must select its boot span explicitly and print which boots it covered.
`tools/xt1-bus-history.sh` now passes `--boot=all`, probes that the option is accepted
rather than assuming it, and falls back to the current boot **with a printed warning**
rather than silently narrowing.

**Why.** `journalctl -k` defaults to the **current boot only**. The tool passed no boot
selector and then labelled its window `whole log`. On 8 November that label covered
16 hours of a journal retaining **17 days** — back to 22 October — and the calibration
figure it printed was `4` when the true count was `40`.

Both of F024's conclusions are unaffected and still stand: the camera's absence on
8 November, and the reconstruction of its 7 November history. The defect was in stated
coverage, not in the readings. But it is the same class of error this project has now
caught repeatedly in other guises — **a label asserting more than the measurement saw** —
and it matters more here than in most, because the entire purpose of this tool is to make
an *absence* trustworthy. An absence is only as wide as the window actually examined, and
the window was about a hundred times narrower than the words printed above it.

What the fix recovered is recorded in
[F026](docs/findings/F026-cross-boot-bus-history.md): 40 enumerations rather than 4, two
different USB ports used successfully, and three of the four service-mode entries followed
by a return to the normal personality.

**Reverses if:** the journal stops retaining prior boots (`Storage=volatile`, or
`journalctl --list-boots` showing only boot 0), in which case the fallback branch is
already the correct behaviour and announces itself.

---

## D060 — A write API returns an outcome, never a boolean

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** No function in `host/python/xt1bridge` returns `bool` for a write. Every
write returns a `WriteResult` carrying one of eight `Outcome` members, and `CONFIRMED` —
the camera reads back the requested value — is the only one that means the setting took
effect. The CLI's exit code 0 is reachable only from `CONFIRMED`; there is deliberately no
code meaning "probably fine".

**Why.** Milestone 02's acceptance criteria require "no false success reporting", and this
project has retracted three verdicts and corrected nine claims, every one of the same
shape: *a downstream observation read as evidence about an upstream action that never
happened*. A boolean cannot carry that distinction. Of the eight outcomes, three would have
been reported as a bare `False` and two as a bare `True` — `MISMATCH` (the camera accepted
a value and holds a different one, which is how the noise-reduction error in F005 got into
a table of matches) and `UNVERIFIED` (sent, nothing contradicted it, read-back never
arrived).

The six guards in `docs/AGENT-GUIDE.md` §1 map onto the enum one-to-one, so the guards are
enforced by the type rather than by the caller remembering them.

**What would reverse it.** Nothing foreseeable. If a caller wants a boolean it can write
`result.outcome is Outcome.CONFIRMED` and the narrowing is then visible at the call site.

---

## D059 — What a power interruption clears is stated by storage class, not by anecdote

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Claims about what the camera loses across a battery change name the storage
class and the measurement behind them. A single settings-loss event is not evidence that
settings are lost on every power interruption.

**Why.** `docs/RECOVERY.md` Step 3 asserted that three setup settings "revert to factory
defaults whenever the battery comes out". **Unsupported.** It generalised one event — the 6
November settings loss, which arrived with a date/time prompt — into a rule, and the
project's own record contradicts the rule: the body held `PC SHOOT FIXED` from 6 to 7
November across a battery change, and the owner reported losing "time and language" on 7
November, not the shooting settings.

The correct split, which the camera demonstrates itself:

* **backup cell** — clock, language. Lost on battery removal; observed twice (6, 7 Nov).
  The cell is failing, which is ordinary on a body this age.
* **flash** — `PC CONNECTION MODE`, drive mode, shooting menu. Survive power interruption.

This is not pedantry about a doc. The owner asked whether pulling the battery clears the
camera as clearing CMOS resets a BIOS, and the wrong rule gives the wrong answer: it
implies the body could be freed from `PC SHOOT FIXED` by a power cycle. It cannot. The
reachable remedies are in Step 2 and Step 4 and both need the menu — which is precisely
the state the body is currently in and cannot get out of.

**The useful negative it yields.** The double release persisted across battery changes. A
transient hang would not have. So something persistent re-creates it, which keeps all three
Step 5 causes alive and excludes only "it hung once".

**What would reverse it.** A measured instance of a flash-stored setting reverting across a
battery change with no reset invoked. That would be a finding about the body's NVRAM, and
worth having.

---

## D058 — Detection of camera presence is read from the kernel log, not from a live window

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Whether the camera appeared, when, and in which personality is established
from `journalctl -k` rather than from a script that must be running at the time. The owner
is never asked to hit a window merely so presence can be *detected*.

**Why.** The kernel log records every enumeration with vendor id, product id and
`bcdDevice`, timestamped to the second, and it survives the session. F024 reconstructed the
body's entire 7 November history — four enumerations, four disconnects, and the fact that
the last personality presented was service mode — hours after the fact, with no watcher
running at the time.

Nearly every camera session in this project has asked the owner to coordinate with a live
script, and windows missed for unrelated reasons have cost whole sessions (Experiment 7
runs 1–4). That cost was avoidable for the detection step.

**Scope, and this is the limit that keeps it honest.** This covers *presence*. It does not
cover anything requiring an open PTP session — a property write, a held tether, a frame
delivery. Those still need the body on the bus while a script runs. What changes is that
the owner can now plug in on their own schedule and be told afterwards what happened,
instead of being asked to be present for a probe.

**Calibration is still required.** A log's silence counts only once the log is shown to
record the thing being looked for and to be live at the time of reading (D038). F024 does
both before drawing its negative.

**What would reverse it.** A kernel configuration that stops logging USB enumerations, or
log retention shorter than the gap between sessions.

---

## D057 — A diagnostic question gets both of its branches costed before it is asked

**Date:** 2026-11-08 · **Status:** accepted

**Decision.** Before asking the owner a question about the camera, state what each possible
answer would establish. If any answer leaves the situation unchanged, the question is not
asked, or it is asked alongside something that does discriminate.

**Why.** `docs/RECOVERY.md` Step 0 offered a check described as closing a question "for
free": in service mode the shutter cannot fire, so if the body still takes photographs
while the screen is black, it is not in service mode. The "yes" branch is decisive. The
"no" branch is consistent with service mode, a hung body and a flat cell alike — it
discriminates nothing. On 8 November the answer was "no, nothing fires", and the question
returned no information while consuming a trip to the camera.

The owner has a small number of trips to the body per day, and each is the project's
scarcest resource. A question that cannot move the diagnosis spends one for nothing.

**How it differs from the guards already in place.** D019, D023, D027, D042 and D045 all
examine a measurement that ran, and ask whether its result supports the verdict drawn from
it. This one applies *before* anything runs, to a question's information content. The
existing guards could not have caught it: the check was correctly reported, correctly
labelled, and genuinely useless.

**Also: prefer questions answerable from the body's own behaviour.** The replacement check
in Step 0 reads the USB personality, which both working states announce, instead of asking
the owner to infer a state from a blank screen. A question put to the hardware beats a
question put to a person looking at an unresponsive object.

**What would reverse it.** Nothing foreseen; it costs one sentence per question.

---

## D056 — When a remedy and its measurement need the same setup, they are one session, not an ordering question

**Date:** 2026-11-08 · **Status:** accepted

The owner asked to fix the camera before measuring it (answer `fixfirst`, 8 Nov 07:53),
and in the same card reported that the menu is unreachable: *"cant navigate menu, actions
arent coming through the black screen."*

Those two answers together are unsatisfiable as stated. Of the three candidate causes
still live after the bright-light check excluded cause 3, the remedies are: a workbench
(cause 1, the repaired button), `SHOOTING MENU RESET` (cause 2, and the dead dial may put
it out of reach anyway), and `PC CONNECTION MODE` (cause 4). **Two of the three need the
menu, and the third needs a soldering iron.** So "fix first" had no reachable content, and
saying so while offering nothing would have left the owner stuck holding a broken camera.

The resolution is not to argue the owner out of the ordering. Cause 4 has a remedy that
needs no menu — attach a host, so the withheld frame has a destination — and that remedy
needs **exactly** the setup Experiment 20's measurement needs: this body, this cable, a
tether profile. Therefore:

- a remedy that shares its physical setup with the measurement is run **in the same
  session, remedy first**, and the owner is not asked to choose an order;
- the remedy step must not disturb the measurement's evidence. Experiment 21 writes no
  property and triggers no release, specifically so it cannot add actuations to the count
  Experiment 20 reads, and it records the counter either side so that is checkable rather
  than asserted.

Also decided here: **service mode is not a recovery tool and is now documented as
actively counterproductive for this symptom.** Asked directly whether jig mode was wanted
(8 Nov 07:58), the answer is no — not merely because the only commands that could change
stored state are barred (`cfgdata write`, `cfgdata save`), but because service mode runs no
camera application, so it removes both things the useful work depends on: a readable
`shuttercounter` and a shutter that can fire.

**Reverses if:** Experiment 21 returns `NOTHING-PENDING` *and* Experiment 20 shows the
body rather than the button doubling, at which point cause 2 is the live hypothesis and it
has no menu-free remedy — the ordering genuinely blocks, and the honest answer becomes a
service visit or the top-plate replacement the project was started to avoid.

---

## D055 — An owner-facing procedure states its own preconditions, and has an entry point for the broken state

**Date:** 2026-11-08 · **Status:** accepted

`docs/RECOVERY.md` was written on 7 November for an owner whose camera was misbehaving. It
opened with *"work down this page in order"* and its first real step was a four-level menu
navigation. The owner's answer on 8 November: *"cant navigate menu, actions arent coming
through the black screen."*

**The document assumed the one capability the reported fault takes away.** It was written
from the diagnosis outward — here are the four causes, here are their remedies — rather
than from the owner's situation inward, which is *the screen is black and nothing works*.
A recovery procedure whose first instruction requires the camera to be working is not a
recovery procedure.

Worse, it misstated a dependency in the direction that blocks the owner. Step 5 said
Experiment 20 *"needs the camera on the cable in `PC SHOOT AUTO`"* — a menu change. The
script accepts `PC SHOOT FIXED` by explicit argument and had done since it was written
(`exp-20-double-actuation.sh:5,67`). **The one measurement that could separate the
surviving causes was available throughout, and the document told the owner it was
blocked.** That is the same class of error as [D051](#d051): a next step was assigned a
prerequisite without the prerequisite being checked against the tool. D051 made that a rule
for *agent* next-actions; it did not cover prose written for the owner.

So, for any procedure written for the owner to execute:

1. **State the preconditions at the top**, and give a path for the case where they do not
   hold. The unresponsive state gets the *first* step, not an appendix.
2. **Order the first steps by cost, not by likelihood**, when a zero-cost check exists —
   and say which it is, so the ranking is not mistaken for a diagnosis. Ruling out service
   mode costs one power-cycle and, if it is the answer, nothing was ever broken.
3. **Every required mode, setting or capability is verified against the tool that needs
   it** before it is written down as a requirement.
4. **A step that costs the owner something irreversible-ish gets a stop condition.** Each
   battery pull on this body wipes the clock and three set-up settings (F023 §6), so
   "try it again" is not free and is capped at once.

**Reversed by:** nothing. A procedure that cannot be entered from the failure state it
addresses is not shortened by this rule, it is unfinished.

---

## D054 — A symptom reported in prose gets measured before it gets a cause

**Date:** 2026-11-08 · **Status:** accepted

The owner reported the camera firing twice from one press. Four mechanisms fit it
([F023](docs/findings/F023-double-actuation-and-the-full-write-audit.md) §4) with four
different remedies, one of them hardware — and the instinct was to pick the most plausible
and act on it. Acting on (d) means a menu change; acting on (a) means telling the owner
their repaired shutter button has failed. Those are not interchangeable.

This project already has the rule that *"I pressed it and it fired"* is an attempt and not
an actuation ([D042](#d042)), and the witness that settles it — `shuttercounter`, the
camera's own count. D042 was written to stop a **verdict** being drawn from an unwitnessed
press. It did not stop a **cause** being assigned to a symptom that had never been
witnessed at all, which is the same error one step earlier.

So: **a fault described in prose gets a measurement designed for it before it gets a
diagnosis.** Specifically, when several mechanisms fit, the experiment is chosen for its
power to *separate* them, not for its power to confirm the favourite. Experiment 20
compares actuations-per-button-press against actuations-per-host-trigger because that one
contrast excludes three of the four candidates in a single reading.

The ranking in F023 §4 stays in the record, written before the measurement, so it can be
scored against the result rather than quietly revised to match it.

**Reversed by:** nothing about this one. A symptom no available instrument can observe is
labelled Unknown and left there, not assigned a cause.

---

## D053 — The project owns the camera's connection mode between sessions, and hands it back

**Date:** 2026-11-08 · **Status:** accepted

The X-T1 was left in `PC SHOOT FIXED` across every disconnect since 4 November. The owner's
own documentation, supplied on 6 November, says of the tether modes: *"you do not want to
leave your camera in a tethering connection mode once you are finished. Put your camera
back to USB card reader mode so that it acts and functions normally"* — and of `FIXED`
specifically, that frames are written **only to the tethered device** and that the camera
**stays in tethered mode after the device disconnects.**

[F018](docs/findings/F018-connection-modes-and-first-session-writes.md) §2 recorded the
save-to-card half of that and drew only the *future product-shape* conclusion from it. The
immediate one was available in the same sentence and was not taken: with no host attached,
a frame taken in `FIXED` has nowhere to go. That is a candidate cause of the fault the
owner reported the next day (F023 §5).

[D052](#d052) made the *accessory* responsible for restoring camera state on disconnect.
This extends the same obligation to **us, now, with no accessory built**:

1. A session that asks the owner to set a connection mode **ends by asking them to set it
   back** to `MTP(PTP)`. Every camera-touching experiment script prints that reminder.
2. `PC SHOOT AUTO` is preferred over `FIXED` for any experiment that does not specifically
   require `FIXED`, because `AUTO` still writes frames to the card.
3. Any recovery procedure for this body restores `SHOOT WITHOUT LENS = ON`,
   `AUTO POWER OFF = OFF` and `MOUNT ADAPTOR SETTING` explicitly — the backup cell no
   longer holds (F023 §6), so every battery removal reverts them, and the first of those
   silently disables the shutter (F016).

**Reversed by:** evidence that `FIXED` does not strand a frame when the host is absent, in
which case rule 1 survives on the documentation alone and rules 2–3 stand regardless.

---

## D052 — The controller owns camera state across disconnects, and the shooting mode goes in the log

**Date:** 2026-11-07 · **Status:** accepted

[F022](docs/findings/F022-wider-damage-map-and-the-disconnect-state.md): the owner reports
that **disconnecting while in a PC connection mode leaves the camera in Toy Camera at a
random ISO** — and that the **album and delete buttons are dead too**, so they cannot even
review a frame to discover a filter was applied.

That combination changes the accessory's failure mode. A controller that loses power does
not leave the camera inert; it leaves it **shooting filtered JPEGs at an ISO nobody chose**,
with no way for the owner to see it from the camera. Silently wrong pictures, not no
pictures.

So, as a **Milestone 03/04 acceptance requirement rather than a polish item**:

1. The controller **restores a known shooting mode and ISO on disconnect**, or refuses to
   release the session without doing so.
2. The controller **displays the state it believes the camera is in**. This settles the
   open Milestone 03 question of whether its screen duplicates the camera's readout: it
   does not — the camera's readout is what the owner can no longer navigate to.
3. **Shooting mode is recorded at session start**, as an argument, alongside the
   connection-mode label [D050](#d050) already requires. No experiment in this project
   ever recorded it, so any session begun after a disconnect began from an unrecorded
   state (F022 §6). A gap in the record, closed prospectively.

**Not yet decided:** the mechanism. `expprogram` (`0x500E`) is Confirmed writable for
`M`/`A`/`S` and is the likely lever, but it is untested from the toy-camera state and its
enumeration is dynamic (D043). Checking it from a healthy state would prove nothing.

**Reversed by:** the disconnect behaviour failing to reproduce under logging — it is
currently a single owner observation (F022 limitations) — or a camera-side setting that
makes the revert not happen.

---

## D051 — A proposed next action is a hypothesis until the mechanism is checked; and confidence labels are per-clause, not per-row

**Date:** 2026-11-07 · **Status:** accepted

Two defects, found in the same session, both about claims that were never checked.

**1. A named route is not an available route.**
[F020](docs/findings/F020-drive-refusal-was-host-side.md) wrote down two ways to ask the
camera about `0xD201` — `--set-config-index`, and `0x1016` via `/main/actions/opcode` —
and both went into the matrix and the task queue as the next DRIVE test. Neither was
checked. **Both are closed**
([F021](docs/findings/F021-no-cli-route-can-ask-the-camera-about-drive.md)): the first is
bounded by the same enumeration it was supposed to bypass, and the second has no data-OUT
phase, under an explicit `FIXME` in the driver. Had this run with the owner in the room it
would have failed in front of them, and the stall would have looked like the camera's
fault — a fifth way to manufacture an unattributed failure, which is exactly what D049
exists to prevent.

So: **a next action that depends on a tool capability names the function or flag that
provides it, verified in the installed version, or it is labelled Unknown.** Costs minutes
against a source tree; costs a session when skipped.

**2. Confidence labels are per-clause.**
The `expprogram` row read *"yes (`M`, `A`, `S`; `P` refused)"* and was labelled
**Confirmed**. `M`/`A`/`S` are properly sourced to F005. The `P` clause has **no evidence
anywhere** — no log, no finding, no attempt. It rode the row's label without earning it,
and it sat in the Milestone 01 deliverable.

This is not [D049](DECISIONS.md). D049 is evidence that names the wrong machine; this is a
claim with no evidence at all, protected by its neighbours. **Every clause carrying its own
assertion needs its own support, or it is split out and labelled separately.** The
parenthetical is the dangerous shape — it reads as a detail and asserts a result.

**Reversed by:** nothing for (2). For (1), a toolchain whose capabilities are documented
reliably enough that reading them is redundant — not this one, which documents a data-OUT
gap as a `FIXME`.

---

## D050 — A mode-dependent verdict requires the mode label in the log, as an argument

**Date:** 2026-11-07 · **Status:** accepted

The 2026-11-06 23:17 session produced clean write evidence and **cannot answer the
question it was run for**, because nobody recorded which `PC CONNECTION MODE` the camera
was in ([F020](docs/findings/F020-drive-refusal-was-host-side.md) §4). The mode was the
entire variable.

This is [D009](DECISIONS.md) — "draw no verdict on a property from a session whose mode is
unknown" — re-learned at the cost of a session. D009 stated the rule; it did not make the
rule unfailable. The difference now: `tools/exp-19-mode-write.sh` takes the mode label as
a **required positional argument** and exits with usage text if it is missing. A mode-
dependent experiment cannot run without recording its own independent variable.

**Reversed by:** a reliable way to read the connection mode over PTP, which would make the
operator-supplied label redundant. No such property is known on this body.

---

## D049 — "The write failed" is not a finding until the refusing machine is named

**Date:** 2026-11-07 · **Status:** accepted

gphoto2 prints the same sentence whether the camera rejected a write or libgphoto2 never
sent one:

```
Failed to set new configuration value Single for configuration entry capturemode.
```

Six DRIVE refusals were recorded as camera behaviour on the strength of that line. A debug
trace shows `0x1016 SetDevicePropValue` was **never issued** — libgphoto2's own table
lookup failed first ([F020](docs/findings/F020-drive-refusal-was-host-side.md)). The camera
has never been asked.

**The rule:** a refusal is attributed to the camera only on a response code the camera
raised — `0x2019`, `0x200a`, `0x2006` — read out of an opcode trace or an error string
that carries it. Absent that, the finding is *"the host did not send it"*, which is a
statement about this machine and not about the X-T1.

This is the sixth instance of the project's recurring error class, and the first on the
**attribution** axis rather than the ordering, action, result or invocation axes that
[D019](DECISIONS.md), [D023](DECISIONS.md), [D027](DECISIONS.md), [D042](DECISIONS.md) and
[D045](DECISIONS.md) cover. All of those guards passed on the DRIVE refusals: a write was
requested, a read-back was compared, the invocation demonstrably reached the camera. None
of them asked *who said no*.

**Consequence:** any capability-matrix row whose only evidence is that printed sentence is
unattributed and must be re-tested or re-labelled.

**Reversed by:** nothing foreseeable. Distinguishing host behaviour from camera behaviour
is load-bearing for every conclusion this project draws.

---

## D048 — Human-facing and agent-facing documentation are separate artifacts

**Date:** 2026-11-06 · **Status:** accepted

The owner's observation, and it is correct: *"most of what you did was fast and
automatic"*, and the record had become something only its author could read. Seventeen
findings, forty-seven decisions and a capability matrix are a complete record and a poor
explanation. Worse, `README.md`'s status table still said ISO writability was **Unknown**
— answered **Confirmed** on 5 November, two days of work earlier. The one document a
reader meets first was the most stale thing in the repo.

The failure is not missing documentation. It is **one audience assumed where there are
three**, each needing a different thing from the same facts:

| Audience | Document | Wants |
|---|---|---|
| The owner, and anyone else | [`docs/OVERVIEW.md`](docs/OVERVIEW.md) | what is broken, what works now, what it will feel like to use, what is still unknown. **No jargon, no PTP codes.** |
| A technical reader | [`docs/RESEARCH.md`](docs/RESEARCH.md) | the whole picture with the reasoning and the measurements, synthesised across findings |
| An agent | [`docs/AGENT-GUIDE.md`](docs/AGENT-GUIDE.md) | the rules, the traps, the tooling invariants, the session checklist. **Procedure, not findings.** |

`README.md` becomes a router to those three and stops carrying state of its own.

Three rules follow, and they are the part that has to be enforced:

1. **Findings and decisions remain authoritative.** The three documents above are
   *derived*. Where a synthesis and a finding disagree, the finding wins, and the
   synthesis is the thing that is wrong.
2. **A conclusion that changes for a human must be propagated in the same commit.** The
   stale-README failure happened because a finding was the only place a change landed.
   This is now a session-checklist item in `AGENT-GUIDE.md` §7.
3. **Do not answer the owner out of `AGENT-GUIDE.md`, and do not send them there.** It
   is procedure written for a machine; handing it over is how a question about a camera
   gets answered with a lock protocol.

Why a rule rather than just doing it: every previous recording rule (D019, D023, D027,
D037, D039, D042, D045, D046) governs **whether a claim is true**. None governs **whether
anyone can read it**. A project whose correctness discipline is excellent and whose
legibility is poor still fails the owner — and legibility decays silently, because the
author can always read their own notes.

**Reverses if:** the split produces drift — three documents disagreeing — faster than it
produces comprehension. The fallback is a single technical document plus a short
plain-language summary at its head, accepting worse separation for less duplication.

---

## D047 — The USB port is pinned, and there is one implementation of the wrapper

**Date:** 2026-11-06 · **Status:** accepted

`gphoto2` enumerates **any** mass-storage device containing a `DCIM` folder as a camera,
and sorts by port. A mounted Ventoy install stick on this host sorted *ahead* of the
X-T1, so with no explicit `--port` every command in a session went to the flash drive:

```
$ xt1-gphoto2 --get-config iso
*** Error *** This camera does not provide any configuration options.
```

That is a flash drive correctly reporting it has no settings. Read as a camera answer it
is **indistinguishable from the `MTP(PTP)` storage profile** — so the obvious next step
would have been to send the owner back to a menu they had already set correctly, which is
exactly the round trip that cost a session on 4 November (F004, D009).

So `tools/bin/xt1-gphoto2`:

- resolves the `04cb` device from `lsusb` and injects `--port usb:BBB,DDD`;
- leaves a caller-supplied `--port` alone;
- and **refuses to run at all** when no `04cb` device is present, rather than letting
  gphoto2 choose something else. A missing camera must not be answerable.

Verified in both directions before use.

The second half of this decision is the more general one. The fix worked from an
interactive shell and the experiment scripts **still talked to the flash drive**, because
`tools/xt1-env.sh` carried a *second, independent implementation* of the wrapper as a
bash function — and a function shadows an executable for anything that sources the env.
One behaviour, two implementations, so the fix landed on one and silently missed the
other.

**The function is now a thin delegate to the executable.** There is one implementation.

This is a sibling of D044 (the wrapper must be a real executable so `timeout`/`env`/
`nohup` can exec it) and the two together mean: **one entry point, reachable the same way
from an interactive shell, a sourced script and an exec'd child.** When fixing any
wrapper in this project, grep for other copies of it first.

**Reverses if:** pinning ever selects the wrong `04cb` device — e.g. two Fujifilm bodies
on one host. The port resolution would then need the serial, not just the vendor ID.

---

## D046 — A base-address claim requires an absolute-pointer population to exist first

**Date:** 2026-11-06 · **Status:** accepted

`fw-find-base.py` carries two anchors and D039 requires them to converge. Both share an
unstated precondition: **the region must contain absolute pointers.** The jump-table
anchor differences a table entry against a PC-relative default; the function-pointer
anchor needs words that are pointers. Neither can function in a region that stores none.

The head module (payload `0x40000`–`0xb0000`) stores none, and it is measurable rather
than arguable: aligned words bucketed by top byte, `0xEx` excluded, show **6029 and 4041
words in `0x01......`** in the main module's two dense regions — its own address space
under base `0x0193ffb8` — and **no comparable spike anywhere in the head** (F017).

Why this needs to be a rule and not a footnote: with no pointers present, the data
anchor does not fail loudly. It returns confident-looking hex — `0x8662ab2c`,
`0xe3452e9c` — produced by differencing `MOVT`/`MSR` *instruction encodings* against
code offsets. The numbers look exactly like the real answer. Only peak/next-highest
= **1.0×** distinguishes them from the main module's **15.3×**.

So: before quoting or chasing a base, report the region's self-pointer population. If
there is no spike, the correct output is "not anchorable by these methods, for this
reason" — not a best-effort number, and not "the tool failed".

This is the same family as D037 (report what stopped the walk, not just where) applied
one level up: **report what the measurement rests on, not just what it returned.** D037
governs extents; this governs bases.

**Reverses if:** a third anchor is found that does not require absolute pointers — an
ARM exception vector table is the obvious candidate. The precondition then applies to
the two pointer-based anchors only, and the rule stands with narrower scope.

---

## D045 — A verdict is gated on proof the invocation reached the camera

**Date:** 2026-11-06 · **Status:** accepted

Experiment 16 recorded `OUTCOME: STILL INHIBITED` at 10:57 on evidence that the shutter
counter had not moved. The counter had not moved because **gphoto2 was never started**
(D044): exit 127, nothing sent, no camera addressed. The script logged that exit code on
the line above and then branched without consulting it.

So the rule: before any verdict, establish that the measurement **happened**. An exit
code alone cannot do this, because gphoto2 exits non-zero on a camera-side refusal —
which is a real and informative result. The discriminator is **positive evidence that
the tool spoke to the camera**: a property value it read back, or a PTP response code
the camera itself raised. Absent both, the outcome is `INVALID` — a distinct outcome
from `STILL INHIBITED`, carrying no information about the camera at all.

Exit 127 (command not found), 126 (not executable) and 75 (our own lock reporting the
camera busy, D024) force `INVALID` regardless of file contents, because in each the
camera provably was not addressed.

**This is the fifth instance of one recurring mistake and the existing guards did not
cover it.** D019 compares requested against observed; D023 checks the action landed;
D027 fixes read ordering and duration; D042 requires the shutter counter as the witness.
Every one of them reasons about a measurement that *ran*. None asks whether it ran at
all. D035 is the nearest relative — the guard logging `tee`'s exit status instead of the
tool's — and it is the same family: **the plumbing beneath a conclusion is part of the
conclusion's evidence.**

Verified both directions rather than asserted: replaying the actual 10:57
`host-capture.txt` yields `INVALID`, and the real 11:01 refusal log — which contains the
camera's own `0x2019 PTP Device Busy` — still yields a genuine result. A guard that
turned real refusals into `INVALID` would be worse than the bug.

**Reverses if:** never. Scope may widen — every experiment script that concludes from an
absence should carry this gate, not just exp-16.

---

## D044 — `xt1-gphoto2` is a real executable on PATH, not only a shell function

**Date:** 2026-11-06 · **Status:** accepted

`xt1-gphoto2` — the wrapper that takes the exclusive camera lock (D024) and releases the
camera from gvfs (D012) — existed only as a **bash function** in `tools/xt1-env.sh`. A
shell function is invisible to any program that execs its argument directly, and
`timeout` does exactly that. So every call site shaped like

```
timeout 90 xt1-gphoto2 --capture-image-and-download
```

exited **127** without ever reaching the camera, while looking — to a script reading only
the shutter counter — identical to a camera refusing to fire. `export -f` does not help:
it populates the environment of bash *children*, and `timeout` is not bash.

`tools/bin/xt1-gphoto2` is now a real executable with behaviour identical to the
function, and `xt1-env.sh` prepends `tools/bin` to `PATH`. `timeout`, `env`, `nohup`,
`xargs`, `watch` and `sudo` now all behave as an interactive shell does.

The function is kept for interactive use. It also gained `XT1_LOCK_HELD=1` so a nested
invocation inherits an ancestor's lock instead of blocking on it for `XT1_LOCK_WAIT`
seconds and then failing — which would have presented as a busy camera rather than a
bug.

**Cost of not noticing:** one retracted verdict ([exp-16 at
10:57](protocol/usb-ptp/logs/exp-16-release-unblock-20261106-104902/RETRACTED.txt)) and
one wasted operator shutter press.

**Reverses if:** never. Any camera-touching wrapper this project adds must be an
executable on PATH, for the same reason.

---

## D043 — Objective #2's "Disproved" label is downgraded to Unknown

**Date:** 2026-11-06 · **Status:** accepted

F005 recorded DRIVE/`capturemode` (`0xD201`) as **Disproved** on the reasoning that the
camera's own enumeration offered **exactly one** legal value and refused six writes. The
refusal was real. The reasoning attached to it was not.

Today three unrelated properties behave identically in the same session:

```
capturemode   Current: Self-timer   Choice: 0 Self-timer     (only legal value)
focusmode     Current: Manual       Choice: 0 Manual         (only legal value)
expprogram    Current: M            Choice: 0 M              (only legal value)
```

Three unrelated properties cannot all be hard-wired single-valued firmware constants.

The decisive evidence is `expprogram`, because this repo has it measured twice. On
2026-11-05 it was written **successfully to `M`, `A` and `S`** — three accepted values,
recorded in the capability matrix and labelled Confirmed. Today it enumerates **one**.
The enumeration is therefore **dynamic**: it reports what the body will currently accept,
not a fixed set. So "one legal value" is a *symptom of the camera's present state being
mirrored back*, not evidence that a setting is unreachable.

**A premise I used earlier today was wrong, and is withdrawn:** I claimed `capturemode`'s
single value had changed from single-frame to self-timer and argued from the change. It
had not. The capability matrix already recorded that libgphoto2 labels this body's single
value `Self-timer` (`0xD201 = 4` via its `fuji_releasemode` table) on 2026-11-05, while
noting the dial sits at `S` and `capturedelay` is `0.0s`, so the label is probably a
mis-mapping for single-frame. Today's `capturedelay: 0,000s` **corroborates that earlier
reading** rather than contradicting it. The value did not move; I misread my own record.
`expprogram` carries this decision instead.

**So objective #2 is Unknown, not Disproved.** Per D007 it remains last in priority and
the physical dial is stuck in a benign position, so this changes sequencing not at all —
but a Disproved label that rests on withdrawn reasoning is worse than an Unknown one,
because it stops anyone looking again.

**Reverses to Disproved if:** a re-test establishes refusal by a mechanism that does not
depend on the enumeration's cardinality — e.g. a `SetDevicePropValue` refused with a
specific error while the camera's displayed release mode is known and the requested value
is one the body is physically in a position to accept.

---

## D042 — A refused *release* is never reported as an Experiment 7 result

**Date:** 2026-11-06 · **Status:** accepted

Experiment 7 asks whether a frame triggered by the **camera's own shutter button**
honours a host-written ISO. It has three preconditions, and until today only two were
guarded:

1. the mode gate is open — guarded since D009;
2. the ISO write actually landed — guarded since D023;
3. **the shutter actually fired** — not guarded, until now.

Today the user pressed the body shutter inside two open windows and reported *"nothing
happens"*. The ISO write **had** landed (readback 320). Read naively that is the
project's worst outcome: the body ignores host-written ISO, product becomes a tethered
rig, ESP32 go-recommendation reverses.

It was none of those. `shuttercounter` stayed at **48849** across five independent
release attempts, including two host-side ones — the release never actuated at all, on
any path. See [F015](docs/findings/F015-release-inhibited-on-all-paths.md).

**Rule:** the experiment's verdict is gated on the camera's own `shuttercounter`
incrementing. If it does not, the outcome is `INVALID — release did not fire`, a distinct
outcome from `NOT HONOURED`, and the user's report of pressing the button is treated as
*an attempt*, not *an actuation*. A user saying "I pressed it" is not evidence that the
shutter fired; the counter is.

**Why this is a fourth rule and not a restatement:** D019 guards the result against the
request, D023 guards the verdict on the write landing, D027 guards read ordering and
duration. All three passed today. None of them asks whether the physical event under
study occurred. The counter is the only witness to that, and it is free to read.

**Corollary:** before concluding anything about the *body* button, confirm the *host* can
fire the shutter. A host-side release attempt costs one command, needs nobody present,
and distinguishes "this button is inert" from "this camera is not releasing".

---

## D041 — Addresses in the main module are quoted as real virtual addresses, not carve offsets

**Date:** 2026-11-06 · **Status:** accepted

The main application's virtual base is now **Confirmed** as `0x0193ffb8` at payload
offset `0x00700000` — two independent anchor types at 15.3× and 15.4× separation
([F014](docs/findings/F014-main-module-load-base-solved.md)). So the convention that
`fw-carve.py` established, and that this repo has used since, is **retired for this
module**:

```
    vaddr = payload_offset + 0x0123ffb8
```

New carves of the main module are loaded in Ghidra at their **real** base, so a Ghidra
address is a firmware address and absolute pointers resolve. The carve filename now
carries the base rather than the payload offset (`module-0x0193ffb8-main-app.bin`),
because the base is what a reader needs in order to translate back, and it is no longer
the same number as the offset.

**Why not re-base everything retroactively:** earlier findings (F008, F010, F011) quote
payload offsets, and payload offsets remain this repo's lingua franca precisely because
they survive a base being wrong. They are unchanged and still correct. What is new is
that a virtual address is now *also* legitimate for this module, where previously only
the boot ROM had real addresses.

**Scope, deliberately narrow:** this covers the main ARM module, payload
`0x00700000`–`~0x00afc140`. The other modules in the 42.6 MiB payload have **not** been
based. A pointer value is only meaningful alongside the module it was read from, so
`fw-xref.py` reports any hit from outside the known module as probable coincidence
rather than as a reference.

**Reverses if:** a future anchor contradicts `0x0193ffb8`. Both anchors are recorded with
their separation ratios so a challenge has something specific to beat, and
`tools/fw-find-base.py` re-derives the answer from the image in one command.

---

## D040 — Project files live under `~/Projects/XT1-Revival/`, tooling stays where it is

**Date:** 2026-11-06 · **Status:** accepted

The operator asked for the project's files to be consolidated under `~/Projects` rather
than scattered across the top level of their home directory. Three directories had
accumulated there, two of them within the last hour:

```
~/xt1-calibration-backup/    the irreplaceable cfgdata dump
~/xt1-ghidra/                the Ghidra project (18 MiB database)
~/Téléchargements/ghidra…/   an 885 MiB Ghidra install sitting in the download folder
```

plus the repo itself, which lived seven directory levels deep inside the Paperclip
workspace.

**Layout now:**

```
~/Projects/XT1-Revival/
├── xt1-revival/      this git repo
├── calibration/      the cfgdata dump — outside the repo, never committed (D031)
├── ghidra-projects/  XT1.gpr + XT1.rep — binary DB, deliberately outside the repo
├── tools -> ~/.local/xt1-tools    symlink; see below
└── IDEA.md           the operator's own seed note for this project, 3 Nov
```

`~/Projects` already existed and already held one directory per project in this style,
including an empty `FujiFilmFirmware/` placeholder containing that seed note — the same
project under an earlier name. It was folded in and the empty directory removed.

**Three things deliberately *not* under `~/Projects`:**

1. **`~/.local/xt1-tools/`** — the rootless `gphoto2` prefix, the `fffw` clone and its
   venv. This is third-party tooling, not project material; `~/.local` is its
   conventional home; it is hidden, so it is not the clutter being complained about; and
   **D035 exists precisely because these were moved once already**, after evaporating
   from an ephemeral `$HOME`. Eleven references across the repo resolve to that absolute
   path. Re-homing it would trade a real breakage risk for no visible gain. A symlink at
   `~/Projects/XT1-Revival/tools` makes it discoverable without moving it. Say so if you
   want it moved anyway and the references move with it.
2. **Ghidra itself** → `/opt/ghidra_12.2_PUBLIC`, per the operator's instruction and
   normal practice for a system-wide application. See `tools/install-ghidra-opt.sh`.
3. **The calibration dump and the Ghidra project** are *inside* `~/Projects/XT1-Revival`
   but *outside* the repo, one level up. Both are large per-body binaries that must never
   reach a pushable tree. `.gitignore` already excludes them; keeping them out of the
   working tree entirely means that exclusion is not the only thing protecting them.

**The repo moved out of the Paperclip workspace, not merely sideways.** A symlink is left
at the old workspace path so prior absolute references still resolve. The move is an
improvement on its own terms: per D035 the workspace is managed by the host runtime,
whereas `~/Projects` is the operator's own durable space. It also shortens the path that
made D034 necessary in the first place.

**Reverses if:** the operator prefers a different root, or wants `~/.local/xt1-tools`
consolidated too. Both are a `mv` plus a reference sweep.

---

## D039 — A bulk read is accepted only on determinism plus an identity anchor from another protocol

**Date:** 2026-11-06 · **Status:** accepted (recording rule)

`cfgdata dump` returned 4.125 MiB on the first attempt with high byte entropy. Size and
entropy are exactly what a working read and a misaddressed read of unrelated memory have
in common, and D035 had already established that a failed operation can produce a
plausible-looking artifact. Neither of the project's existing guards covers it: D019
compares requested against observed, which a bulk read has no "requested value" for, and
D037 governs walking a table, not reading a region.

Two checks are now required before any bulk read off the camera is called captured:

1. **Determinism** — read it twice, independently, and compare hashes. Two full reads
   agreeing bit-for-bit excludes transport noise, short reads and buffer residue.
2. **An identity anchor obtained through a different interface** — some value inside the
   image that is already known from elsewhere. For [F012](docs/findings/F012-calibration-data-captured.md)
   this was the serial at `0x11b`, matching the PTP `DeviceInfo` serial captured a day
   earlier over a separate protocol stack. This is the check that distinguishes *data
   from this camera* from *data*.

Anchors that are attempted and fail are reported as failures. F012 looked for this body's
known shutter count and did not find it; that is recorded in the finding rather than
dropped, because reporting only the anchor that landed is how a convergence claim gets
manufactured.

**Reverses if:** a cheaper decisive check appears — e.g. a published reference layout for
X-T1 `cfgdata`, which would let a region map serve as the anchor instead.

---

## D038 — Membership in a firmware name table is not evidence the feature exists on this body

**Date:** 2026-11-06 · **Status:** accepted (recording rule)

The 407-slot UI state enum in the X-T1's own 5.52 image contains `IRDASELECT`,
`IRDACONNECT`, `IRDASENDRECV`, `IRDAOK`, `IRDAERR` — an **infrared transfer** feature.
The X-T1 has no infrared port. It also contains `PETSEARCH`, `SELFTIMERLOVEMODE`,
`3D2RECSEQUENCE` (3D shooting), `MANNERMODE`, thirteen `DPS*` PictBridge direct-print
states, and four `COPY*` card-to-card copy states on a single-slot body.

So this enum is a **shared namespace** carried across Fujifilm's compact and X lines, not
an inventory of this camera. A name being present establishes that the string is in the
binary. It establishes nothing about whether the screen is reachable, the feature is
compiled in, or the code path exists on this hardware.

This **weakens F010's point 2** ("a map of hidden screens"). `SHUTTERCOUNTER`, `FUNCLOCK`
and `OSDOFF*` are still worth chasing, but their presence in the enum is much weaker
evidence than F010 implied, because `IRDACONNECT` is present on exactly the same footing
and there is no infrared hardware to reach.

Rule: any claim that a firmware string indicates a usable feature must name a second,
independent line of evidence — a reachable menu path, a responding property, a
disassembled caller, or observed behaviour. `IRDACONNECT` is the standing counter-example
to cite when tempted.

**Reverses if:** disassembly shows this enum is indexed only by code paths compiled for
this body, which would make membership meaningful after all.

---

## D037 — A stride-and-sentinel walk is bounded by its own predicate until a sentinel says otherwise

**Date:** 2026-11-06 · **Status:** accepted (recording rule, strengthens D033)

D033 required stride and bounds to be recorded with any claim about a firmware table.
Both F010 and the first run of `tools/fw-table-walk.py` complied with D033 and were
**still wrong about the bounds**, in the same way and for the same reason.

A walk stops where its *predicate* fails. That is only the table's edge if the data says
so — a sentinel, or padding/non-slot bytes. Otherwise the stop is an artifact of the
predicate, and reporting it as an extent is the D033 error wearing a tape measure.

Concretely, three truncations of one table:

| Walk | Slots | Stopped by |
|---|---|---|
| F010 | 232 | `0x20` trailer on `PHOTOBOOKRESETOK`, rejected by its predicate |
| `fw-table-walk.py` v1 | 131 | `0x09` trailer, looked for after the NUL instead of before it |
| `fw-table-walk.py` v2 | 391 | leading digit of `3D2RECSEQUENCE`, which its own comment anticipated |
| **v3** | **407** | `MAX` sentinel, then NUL fill — **the data** |

Rules now in force:

1. Report **what stopped the walk** at each end, not just where it stopped. The tool
   prints `sentinels : none — extent is bounded by the predicate, not by the data` when
   it cannot tell, and that line must be quoted in any finding that relies on it.
2. An extent without a sentinel or a padding boundary at both ends is **Observed at best,
   never Confirmed**.
3. Converge from **several independent anchors** inside the table. Three anchors agreeing
   on 407 is what gave this result its confidence; a single anchor cannot distinguish a
   boundary from its own blind spot.

**Reverses if:** never. This is strictly additive to D033.

---

## D036 — The `ff80` guard read tee's exit status, not the tool's

**Date:** 2026-11-06 · **Status:** accepted (bug fix)

The guard logged `=== exit 0 ===` for every one of the eight `info` attempts at
20:11–20:15, each of which actually failed with `LIBUSB_ERROR_ACCESS [-3]`. Cause:

```sh
… "$PYTHON" "$FFFW/ff80" "$@" 2>&1 | tee -a "$LOG"
rc=${PIPESTATUS[1]}     # tee, which always succeeds
```

Index 0 is the tool; index 1 is `tee`. So the audit log recorded success for every
invocation regardless of outcome — in a log whose entire purpose is to be the record of
what the tool did to the camera.

This is the same family as D019/D023/D027 (claiming something the measurement could not
see), reached by a different route: not a mis-read observation but a **mis-wired** one.
The guards built for those three would not have caught it, because none of them inspects
the guard's own plumbing.

It did not corrupt a finding. Experiment 14 gates on the *text* of the probe
(`grep LIBUSB_ERROR_ACCESS`) and on dump content, never on the exit code, so its
"no access yet" verdicts were correct and arrived by a path the bug did not touch. Fixed
to `PIPESTATUS[0]`; all refusal exits (2/3/4) re-verified afterwards.

**Reverses if:** never.

---

## D035 — Anything that must outlive a run goes under the real user's home, not `$HOME`

**Date:** 2026-11-06 · **Status:** accepted

The agent's `$HOME` is a **per-run temp directory** —
`/tmp/paperclip-ai-…-<random>` — destroyed when the run ends. The `fffw` clone and its
venv were created at `$HOME/.local/xt1-tools/`, so both vanished with the run that made
them, and the next run's guard died with `fffw not found`.

It looked like durable setup because D001's gphoto2 staging uses the same-shaped path and
*did* survive — that one resolved to the real `/home/thegodworm/.local/xt1-tools`.

Both now live at an absolute `/home/thegodworm/.local/xt1-tools`, overridable with
`XT1_TOOLS_DIR`. Re-clone verified to land on **`ccee949`** — byte-for-byte the commit the
guard's allowlist and the read-only/write analysis of `cfgdata dump`, `bootrom` and
`syslog` were written against, so none of that review has to be redone.

Still no `sudo`, still nothing in the system Python (D001's constraint holds).

**Reverses if:** the runtime ever guarantees a stable agent `$HOME`.

---

## D034 — Every command handed to the operator is absolute-path and copy-pasteable

**Date:** 2026-11-05 · **Status:** accepted (recording rule)

The udev install line was given twice as `sudo install -m 644 tools/60-fujifilm-jig.rules
…`, qualified in prose with "run from inside `xt1-revival/`". The operator's shell was at
`~`, so it failed with `Aucun fichier ou dossier de ce nom` — which reads exactly like
*the file was never created*, when in fact it was committed and present.

The repo lives at a path nobody would be sitting in by chance:

```
/home/thegodworm/.paperclip/instances/default/projects/bd41c0f3-418f-4f03-b39f-0f371ab8d57c/e64affa3-6bac-456f-8b09-f7f195f1304d/_default/xt1-revival
```

> **2026-11-06 (D040):** the repo now lives at `~/Projects/XT1-Revival/xt1-revival`, with
> a symlink left at the path above. The rule below is unchanged — a short path is still
> not a path the operator happens to be sitting in — but the pasted commands are now
> readable, which is worth something on its own.

A relative path is therefore never a reasonable default for an operator command. Worse,
the failure is **indistinguishable from a real defect** in our own work, which costs a
round trip and spends trust on nothing.

**Rule.** Any command written for the operator to paste uses **absolute paths** for every
file argument, and assumes **no working directory and no prior command**. Where the
content is short enough to inline (a one-line config file), prefer a self-contained
heredoc/`tee` form that depends on no path at all. A `cd` precondition stated in prose is
not a substitute. This is distinct from commands *I* run, where relative paths inside the
repo are fine.

**Reverses if:** never.

---

## D033 — A firmware table is never characterised from its neighbours; bound it first

**Date:** 2026-11-05 · **Status:** accepted (recording rule) · **Retracts part of F008 §5**

[F008 §5](docs/findings/F008-firmware-image-and-the-dump-circularity.md) claimed `ISODIAL`
sat in a **settings table**, and offered that as a lead on objective #1. It is the
camera's **UI display-state enum** — 232 slots, 30-byte stride, `MAX`-terminated. The
lead is retracted; see [F010](docs/findings/F010-ui-state-enum.md).

The claim was made from six adjacent names that looked configuration-ish. The table's
extent was never established. Measuring the stride and walking to the sentinel took about
ten minutes and showed `ISODIAL` sitting between two Wi-Fi password screens.

**Rule.** Before any claim about what a firmware table *is*: establish its **stride** and
its **bounds** (sentinel, or the first slot that fails the slot predicate), and record
both with the claim. A table characterised from neighbours alone is labelled **Unknown**,
not Inferred. This applies retroactively — F008's description of the `ISOMENU` table at
`0x82dab0` rests on the same method and is now **unverified** until it gets the same
treatment.

Noted as a **new error class**, distinct from the three retracted verdicts. D019, D023
and D027 all guard against *a downstream observation read as evidence about an upstream
action*. This one is *generalising from a local sample to a structure whose boundaries
were never checked*, and none of those three guards would have caught it.

**Reverses if:** never — it is cheap, mechanical, and it is what distinguishes a measured
structure from a guessed one.

---

## D032 — Jig mode is confirmed; the gate's second step is requested, not assumed

**Date:** 2026-11-05 · **Status:** accepted · **Advances D030**

Experiment 13 **confirmed** that this body enters Fujifilm's service mode: holding
Shutter + Up at power-on makes it enumerate as `04cb:ff80` with a vendor-specific
interface (class `255/33/255`), 53 seconds after the probe started, first attempt. See
[F009](docs/findings/F009-jig-mode-confirmed.md).

The script **broke out of its watch loop on detection** rather than continuing, and no
`ff80` command was run, because the board's answer to the gate was explicit: *"None yet —
report what jig mode says and stop."* D030 staged this on purpose; a confirmation is not
a licence to proceed, and the same tool holds `cfgdata dump` (read-only) and
`xe2 firmware` (uploads firmware).

Two things recorded as decided rather than left implicit:

1. **Enumeration is not capability.** That the device appears does not establish that
   `fffw` can talk to it, nor that `cfgdata dump` works on the X-T1 — which is *not* in
   that command's tested-model list, unlike the boot-ROM command. The next approval buys
   `info`/`ping` first for that reason: the cheapest possible test of the transport,
   before anything tries to read megabytes.
2. **The permission mechanism is `TAG+="uaccess"` scoped to `04cb:ff80` alone**
   (`tools/60-fujifilm-jig.rules`), not `MODE="0666"` and not running the tool as root.
   The rule cannot match the camera's normal PTP personality, so it cannot alter tethering
   behaviour, and it grants access to the logged-in seat rather than to every account and
   service on the host. It also writes nothing to the camera — a udev rule only decides
   who may open a device node.

**Reverses if:** the transport fails to respond once permitted, in which case jig mode is
confirmed but unusable with current tooling, and the recovery-path dependency under D029
stays unresolved.

---

## D031 — The asset worth backing up is the calibration data, not the firmware

**Date:** 2026-11-05 · **Status:** accepted (reframe) · **Amends D028**

[F008 §7](docs/findings/F008-firmware-image-and-the-dump-circularity.md) corrected D028's
central premise. D028 said a safety dump cannot precede the risk it insures against. That
was generalised from FujiHack alone and is **wrong**: `tiredboffin/fffw` implements
Fujifilm's stock-firmware service ("jig") protocol, which reads RAM and boot ROM with no
firmware modification, and whose `cmd_bootrom()` names the **X-T1 explicitly**.

But correcting the mechanism exposed a better question — *what* should be backed up:

- **The firmware does not need a backup.** It is publicly redistributable, we hold 5.52
  with its hash, and Fujifilm serves it on demand. It cannot be lost.
- **The per-body calibration and adjustment data cannot be re-downloaded.** It is unique to
  this sensor and this shutter, it lives in NVRAM, and no vendor download restores it.

**Decision.** The safety artifact this project will seek is a **calibration/adjustment-data
backup** (`ff80 cfgdata dump`), read-only, taken **before** anything further happens to
this camera — including before further PTP write experiments. Boot ROM and `syslog` dumps
follow as read-only extras.

With one honesty constraint attached, because it would otherwise be discovered late:
**a backup that has never been restored is a hypothesis, not a backup.** The only way to
verify a restore is `cfgdata write`, which writes calibration NVRAM and is therefore in
the forbidden column. So the artifact must be described as *"an unverified copy of the
calibration data"* and never as *"a restore point"*, in this repo and to the board.

**Reverses if:** `cfgdata dump` fails on the X-T1 (it is not in the tool's tested-model
list), or the data proves to be model-generic rather than per-body, in which case it is no
more irreplaceable than the firmware.

---

## D030 — Probe jig mode on the *working* camera, before it is ever at risk

**Date:** 2026-11-05 · **Status:** proposed, awaiting board approval
**Risk:** none for the probe itself; see the staged gate below
**Revised** the same day after F008 §7 — the combination is now known, not guessed

Fujifilm bodies expose a service ("jig") USB interface from stock firmware. Per
[F008 §7](docs/findings/F008-firmware-image-and-the-dump-circularity.md) the entry
sequence is **documented**, not guessed: power off → connect USB → power on holding
**Shutter + Up** → the camera enumerates as **`04cb:ff80`** instead of `04cb:02bf`.

The one public attempt to use it
([FujiMod issue #12](https://github.com/justjake/fujimod/issues/12)) tried exactly this on
a camera that was **already bricked**, and saw nothing. That result is uninformative by
construction: a null cannot distinguish *wrong combination* from *camera too dead to
answer*. We now know the combination was right, which means their null says nothing about
the X-T1 and everything about their camera.

**Decision — step 1 only, and it is just a look.** Hold Shutter + Up at power-on and watch
`lsusb`. Nothing is written, no memory is touched, no tool is run, no protocol is spoken.
The camera either enumerates as `04cb:ff80` or it does not.

The payoff is asymmetric:

- **Enumerates** → the X-T1 has a vendor service interface on stock firmware. That unlocks
  the read-only calibration backup (D031), a boot-ROM dump the tool explicitly supports on
  this model, and native debug logging — and it means a recovery path plausibly exists,
  which is the dependency D029 is blocked on.
- **Does not** → established *before* risking anything that there is no safety net. That is
  itself the answer to "can we ever flash safely?", and it is worth knowing cheaply.

**Staged gate.** Approval to *probe* is not approval to *run commands*. Step 2 — running
`ff80` at all — is a separate decision, needs its own approval, needs a `udev` rule (one
`sudo`) or root, and is restricted to the read-only column of F008 §7. The write column
(`cfgdata write/save`, `ram write`, `xe2 firmware`, `rtc write`) is barred under D029 and
is not on the table. The same tool holds both; that is precisely why the gate is staged.

Per D027, a null must be reported `INCONCLUSIVE` — "did not enumerate on the attempts we
made" — never "the X-T1 has no service mode". Retry across a few power cycles and a fresh
battery first: this body has been dropping off the bus all day (F006, F007), so a single
null is weak evidence.

**Reverses if:** the board would rather not power-cycle the body repeatedly, or prefers to
hold the camera untouched until the ESP32 work is further along.

---

## D029 — No firmware flashing on this body. The recovery strategy the directive requires does not exist for the X-T1

**Date:** 2026-11-05 · **Status:** accepted, binding · **Supersedes nothing; hardens safety rules 1, 2 and 8**

Directive Milestone 07: *"Do not proceed to firmware flashing without a proven recovery
strategy."* [F008](docs/findings/F008-firmware-image-and-the-dump-circularity.md)
establishes there is no proven recovery strategy for this model:

- The safe mechanism exists — FujiMod's **dual-boot from SD card**, which leaves internal
  firmware untouched; its own headline is "DO NOT FLASH CUSTOM FIRMWARE TO YOUR CAMERA
  WITHOUT DUAL BOOTING FIRST". But per its model table the **X-T1 is at static-analysis
  only**, with camera integration minimally progressed. So dual-boot is not available for
  this body today.
- The unsafe path has exactly one public datapoint, and it is **an X-T1 on firmware 5.52 —
  our body, our version — bricked and never recovered.** USB service mode, SD-card boot
  and several button combinations all failed.

**Decision.** Milestone 07 proceeds as **static analysis only**, on the desk, against the
vendor's public update image. No flashing, no repacking, no writes to camera memory. This
holds even if a patch looks safe, because the failure mode is an unrecoverable camera and
the board's chosen product shape is a camera they carry.

`tools/fw-unpack.py` is deliberately one-directional: it cannot write a `.DAT`. The
checksum algorithm is also unknown (F008 §4), which independently blocks repacking — but
the gate is the decision, not the missing algorithm.

**Amended the same day, F008 §7.** Recovery is no longer "no path known". `fffw`'s `ffre`
runs the firmware updater from SD card and its author states it "can be made to work on
other cameras with EXR, EXR Pro and EXR-II SoC" — and the X-T1 is an **EXR Processor II**
body, the same SoC generation as the X-E2, which is the one model `ffre` was partially
tested on.

That does **not** satisfy this decision. "Partially tested on a different body, put on
hold, unpublished" is not a *proven recovery strategy*. But the status changes from dead
end to **unfinished dependency**, which is worth tracking rather than dismissing.

**Reverses if:** FujiMod dual-boot reaches working support for the X-T1; **or** `ffre` is
published and demonstrated on an EXR-II body; **or** a boot-ROM recovery path is confirmed
on this body (D030, D031); **or** the board knowingly accepts the risk of an unrecoverable
brick and says so explicitly. The last is the board's call to make, not mine, but it should
be made with F008 §2 in front of them — a real X-T1 on this exact firmware version is
sitting dead in a closed GitHub issue.

---

## D028 — The board's firmware request splits into three different feasibilities

**Date:** 2026-11-05 · **Status:** accepted, but its **central premise is retracted** —
see D031 and [F008 §7](docs/findings/F008-firmware-image-and-the-dump-circularity.md).
The split below stands; the stated reason for (a) being blocked does not.
**Origin:** board request, 2026-11-05 10:58

The board asked for a firmware dump "for safety", plus a manipulable copy, plus
customization for custom commands and debug features. Research
([F008](docs/findings/F008-firmware-image-and-the-dump-circularity.md)) shows these have
three different feasibilities, so they are tracked as three items rather than one.

The blocking fact: **on Fujifilm bodies a ROM dump is delivered *by* a firmware patch.**
FujiHack's dump capability is its PTP debugger patch, and "the only way to run Fujihack is
with a patched firmware". So obtaining the backup requires performing the operation the
backup was meant to insure against. The ordering the request assumes is unavailable.

**Decision.** Split as:

| Request | Status (updated after F008 §7) |
|---|---|
| (a) a dump "for safety" | **Reachable, and reframed.** Not circular after all — the jig interface reads boot ROM and RAM on stock firmware, and names the X-T1. But the asset worth saving is the **calibration data**, not the firmware. Gated on D030, then D031. |
| (b) official image + manipulable copy, checked against observations | **Done** — acquired, verified 5.52, de-obfuscated, already corroborating F005 |
| (c) custom commands / debug features | **Partly reachable without flashing.** `ff80 syslog` enables native debug logging, and stock firmware contains `OSD DEBUG MODE SCREEN SELECT` / `C:\DEBUG`. Custom *commands* still need firmware modification and stay barred by D029. |

And a naming rule, because the distinction is load-bearing and easy to lose: what we hold
is the **vendor update image**, never called a "dump" in this repo. It is not a restore
image. A future reader finding `FWUP0005.DAT` in `reverse-engineering/firmware/` must not
mistake it for a backup of this body — `fw-unpack.py` prints that caveat on every run.

**Reverses if:** (a) becomes reachable via D030, or the board obtains a hardware flash
reader, which would make a true pre-risk backup possible and unblock the original plan.

---

## D027 — A perturbation test must prove its observation postdates the perturbation

**Date:** 2026-11-05 · **Status:** accepted, binding on every experiment script

**Context.** `exp-10-unblock-watch.sh` ran the 3-stop shutter-speed test at 11:44:34 and
emitted `ISO HELD at 6400 … latched Auto-ISO is DISPROVED`. **Retracted the same day** —
see `logs/exp-10-unblock-20261105-113932/VERDICT-RETRACTED.txt` and
[F007 §6](docs/findings/F007-the-320-write-did-land.md).

It satisfied both existing guards and was still wrong. D019 was satisfied: requested
(`1/15`) was compared against observed (`1/15`). D023 was satisfied: the write genuinely
landed. What neither guard required is that the **measurement happen after the thing it
measures, with time for a response**. The `iso` read sat in the *same* gphoto2
invocation as the `shutterspeed` write, the whole test took **one second**, and
libgphoto2 enumerates properties at session open — possibly *before* the write. So
"ISO did not move" was equally consistent with three different worlds, only one of
which was the conclusion drawn.

It was then contradicted outright: under read-only polling ISO travelled
`6400 → 1600 → 1250` over the next three minutes with every write refused. A stored,
inert value cannot do that.

**Decision.** An experiment that perturbs the camera and then measures must:

1. take the measurement in a **separate invocation** from the perturbation, so session-open
   enumeration cannot serve a pre-perturbation value as a post-perturbation reading;
2. **sample repeatedly over a window** long enough for the camera to respond, not once;
   a single sample can only ever show "not yet", never "not at all";
3. state in its verdict **which rival explanations the measurement actually excludes**. If
   a null result is consistent with "the camera does not do X" *and* with "the camera had
   not done X yet", the permitted outcome is `INCONCLUSIVE`, never `DISPROVED`.

This is the third invalid verdict of the project and the third variation of one mistake:
**treating an observation as evidence about something the measurement path could not
see.** D019 covered the result, D023 covered the action, D027 covers the ordering and
duration. Logged together deliberately, because the next one will be a fourth variation
and the pattern is the thing to recognise.

**Reverses if:** never.

---

## D026 — Prefer experiments that need no writes over experiments that wait for writes

**Date:** 2026-11-05 · **Status:** accepted

**Context.** F006 §4 nominated a 3-stop `shutterspeed` write as the decisive test of
whether the ISO this camera reports is live-metered. That test has been blocked since
11:28 by D022 and there is no host-side way to unblock it, so the question sat behind a
blocker for the rest of the session while a watcher polled for a write that never came.

The same metering loop can be tested by changing the **scene** instead of the **exposure
parameter** — the operator's hand over the lens, and reads only.
[`exp-11-metering-probe.sh`](tools/exp-11-metering-probe.sh), see
[F007 §4](docs/findings/F007-the-320-write-did-land.md).

**Decision.** When a question can be reached either by perturbing the camera or by
observing it, prefer observing. A read-only experiment is better on three counts beyond
mere availability: it cannot be invalidated by a failed write (D023), it cannot wedge the
camera (D025), and it tests the camera's own behaviour rather than our ability to
perturb it.

Concretely: before parking a question behind a blocker, state what the question would
look like asked with reads alone. Often there is a version, and it is the better
experiment.

**Reverses if:** never as a preference. It does not apply where the write *is* the thing
under test — Experiment 7 cannot be done read-only, and should not be attempted that way.

---

## D025 — A tethered session must be closed cleanly, and the wedge must be reported, not retried

**Date:** 2026-11-05 · **Status:** accepted

**Context.** [F007 §1–3](docs/findings/F007-the-320-write-did-land.md) establishes the
sequence: `iso=320` was written and read back successfully at 11:22:48; the tethered
capture holding that session then died abnormally ~90 s into a 600 s window with
`PTP I/O Error (-7)`; every property write since has been refused with
`0x2019 PTP Device Busy` while every read has succeeded.

Leading explanation, **Inferred**: an abnormally terminated tethered capture leaves the
body's property layer wedged — serving reads, refusing writes — until it is power-cycled.
The operator did not put the camera in this state. **Our tooling did**, by crashing
mid-tether.

**Decision.** Three consequences.

*For the experiments:* no script may hold a long tethered window without a trap that
closes the session on exit, and a script that finds writes refused must report the
blockade and stop. Polling a wedged camera for twenty minutes produces nothing; D026 says
find the read-only version of the question instead.

*For the product (Milestone 02):* the Python bridge owns session lifetime explicitly —
context manager, `finally`-closed, with a bounded tether window it always closes itself
rather than letting a capture call run to its own timeout. On `0x2019` it must **surface
the wedge** — "camera needs a power cycle" — and must **not** retry into it. A retry loop
against a wedged body is indistinguishable, from the operator's chair, from a dead
accessory.

*For the product (Milestone 03/04):* a physical accessory whose camera can be wedged by a
dropped USB session, recoverable only by removing the battery, is not a walkaround
camera — which is the product shape the board chose. So **session robustness is a
Milestone 04 acceptance requirement**, not a polish item: the bridge must either survive
re-enumeration without wedging the body, or detect the wedge and say so plainly on the
OLED.

**Reverses if:** writes return without a power cycle — which would disprove the wedge and
point at something transient. That is the test, and it is the operator's power cycle.

---

## D024 — One camera, one talker: camera access is serialised by an exclusive lock

**Date:** 2026-11-05 · **Status:** accepted, binding on every script that touches the camera

**Context.** On 2026-11-05 two experiment scripts were in flight against this body inside
the same ten minutes: `exp-07-watch.sh` opened a 600 s tethered window at 11:22:48 and
`exp-07-rearm.sh` started at 11:28:09, inside it. A PTP session is exclusive and a
tethered capture holds it for its whole window. See
[F007 §5](docs/findings/F007-the-320-write-did-land.md).

Whether they overlapped at the USB layer is **not established** and is not the point. The
point is that two writers make the camera's state **unattributable at exactly the moment
a verdict depends on it**. This project has already emitted two false verdicts by
reasoning about an upstream step that never happened (D019, D023); an unattributable
camera is that same hazard one level down, and no amount of verdict-gating fixes it.

Aggravating factor: experiment scripts **outlive the agent run that launched them**. An
orphan from a previous run can be holding the camera during the next one, which is a
failure mode no amount of care *within* a run can prevent.

**Decision.** `tools/xt1-env.sh` gains two things, and every script goes through them:

1. **`xt1-gphoto2` takes an exclusive `flock`** for the duration of each invocation. The
   wait is **bounded** (`XT1_LOCK_WAIT`, default 900 s) and a caller that cannot get the
   camera **fails with exit 75** and says so. It must never queue silently behind an
   orphan and then report whatever it eventually sees as a result.
   The lock path is fixed at `/tmp/xt1-revival-camera.lock` and deliberately **not**
   derived from `$TMPDIR`: agent runs get a per-run scratch `TMPDIR`, so a `$TMPDIR`-based
   lock would give every run its own lock and serialise nothing.
2. **`xt1-reap-orphans`** kills stray `gphoto2` processes left by dead runs. Called
   **explicitly** at script startup, never implicitly — killing a process another script
   is deliberately running would be this same bug wearing a different hat.

Both use `pgrep -x` / `pkill -x` on the exact process name. `-f` is forbidden here: it
matches any shell whose command line merely mentions the pattern, including the script
doing the killing. That has now cost two self-inflicted kills — `pkill -f gvfsd-gphoto2`
during Experiment 2 (D012), and `pkill -f exp-10-unblock-watch.sh` while implementing
this decision.

**Carries into the product:** Milestone 02's bridge is the single owner of the camera
handle, and the ESP32 talks to the bridge rather than to the camera. The directive's §3.3
already implies this; D024 makes it a correctness requirement rather than a layering
preference.

**Reverses if:** never. The lock costs nothing when uncontended.

---

## D023 — A verdict is gated on the write under test having landed. INVALID is not NEGATIVE.

**Date:** 2026-11-05 · **Status:** accepted, binding on every experiment script

**Context.** `exp-07-rearm.sh` printed `OUTCOME: NOT HONOURED` on a run whose ISO write
had failed with `PTP Device Busy`. Ten frames came back at the camera's own ISO, the
script compared them against the requested value, saw a mismatch, and called it a
negative result — on a camera that had never been told what to do. See
[F006 §2](docs/findings/F006-write-blockade-and-retracted-verdict.md).

Had that verdict stood, the project's central question would have been recorded as
answered in the negative, and D018's go-recommendation for the ESP32 build would have
been reversed on no evidence whatsoever.

This is the same error class as the two D019 was written for: treating a downstream
observation as evidence about an upstream step that never happened. D019 required
requested-vs-observed comparison of the *result*. It did not require checking that the
*action* occurred. This does.

**Decision.** Every experiment that tests the effect of a write must, before emitting any
verdict, establish that the write landed — by two independent checks:

1. the tool did not report a failure for that specific config entry, and
2. an in-session read-back equals the requested value.

If either fails, the only permitted outcome is **`INVALID`**, with the reason recorded
and the question stated as still open. `INVALID` and `NOT HONOURED`/`DISPROVED` are
different outcomes and must never collapse into each other. Frames or readings collected
during an invalid run are still logged — they may carry other findings (this run proved
physical-press delivery) — but they may not be cited on the question under test.

Retractions are written **beside** the original log, not over it:
`VERDICT-RETRACTED.txt`. The wrong verdict stays on disk so the error is auditable.

**Reverses if:** never. A test that cannot tell "the camera said no" from "nobody asked
the camera" is not a test.

---

## D022 — Property writes are state-dependent, and the accessory must assume they can fail

**Date:** 2026-11-05 · **Status:** accepted

**Context.** F005 wrote `iso`, `shutterspeed`, `expprogram` and eight recipe parameters
successfully on 2026-11-04. On 2026-11-05 at 11:28–11:35 **every** write — `prioritymode`,
`iso`, `shutterspeed` — was refused with `0x2019 PTP Device Busy`, while every read on
the same properties answered immediately and correctly. Same camera, same mode, same
cable, same tooling. See [F006 §3](docs/findings/F006-write-blockade-and-retracted-verdict.md).

The capability is real and the earlier evidence stands. What is now known is that its
**availability depends on camera state nobody has characterised** — candidates include
image review or playback on the LCD, an open menu, AF activity and power. The body also
re-enumerated three times this morning (`006` → `007` → `010`), consistent with a low
battery or marginal cable.

**Decision.** Two consequences, both binding.

*For the experiments:* no experiment that depends on a write may report a result without
first demonstrating the write landed (D023). A run that finds writes blocked reports the
blockade as its finding and stops, rather than producing a verdict.

*For the product (Milestone 02 / 03 / 04):* the host bridge treats a write as an
operation that can fail at any time and must be confirmed, never as an assignment. Every
`set_*` returns the camera's read-back, not an acknowledgement, and the ESP32 shows a
pending state until the camera confirms — which is the directive's §3.3 rule arrived at
from the opposite direction, and is now a reliability requirement rather than a
nicety. Milestone 02's "no false success reporting" criterion is the one that matters
most here, and `0x2019` is the concrete reason why.

**Reverses if:** the blockade turns out to have a single identified cause that the bridge
can detect or prevent (a power-up sequence, exiting playback, a fresh battery). The
confirm-every-write discipline stays regardless; only the severity estimate changes.

---

## D021 — `shuttercounter` is the independent witness that a physical press happened

**Date:** 2026-11-05 · **Status:** accepted, binding on every experiment involving the
physical shutter

**Context.** Experiment 7's original design had a hole it could only paper over with the
label `INCONCLUSIVE`: if no frame was downloaded, the script could not distinguish

- the operator never pressed the shutter, from
- the operator pressed it and the release refused to fire, from
- the release fired and the frame never reached the host.

Three very different findings, collapsed into one non-answer. The script was careful to
refuse to call it a negative — correct, but it meant a failed run produced no information
at all.

`/main/status/shuttercounter` is readable in `PC SHOOT FIXED` and resolves all three. In
this session it read `48815`, and `48816` ninety seconds later — which is how it became
known that the operator's press *had* registered even though no frame arrived and the
session had already died. Without that counter the run would have been a total loss.

**Decision.** Any experiment that depends on a physical shutter press reads
`shuttercounter` before and after, and reports the delta as a first-class outcome:

| Frame | Counter | Conclusion |
|---|---|---|
| arrives | — | compare EXIF against the request (the real verdict) |
| absent | unchanged | not pressed, or the release refused to fire |
| absent | incremented | **pressed, and the frame did not reach the host** — the release works, tethered delivery does not |

The third row is the one worth the trouble: it is a genuine finding about the delivery
path, and it was previously indistinguishable from operator error.

**Corollary.** A press that lands outside an open session still leaves its frame on the
card. That frame is recoverable evidence, not a lost run — but its EXIF answers a
*different* question, because a host-written value is not known to survive a reconnect.
Label such frames by which session they belong to, or they will be read as answering the
question under test when they do not.

**What would reverse it.** Nothing likely. Reading the counter is free and read-only.

---

## D020 — Camera-touching experiments must be reconnect-tolerant, not long-window

**Date:** 2026-11-05 · **Status:** accepted, binding on Milestone 02 onward

**Context.** During Experiment 7 the X-T1 left and rejoined the USB bus repeatedly —
observed at device `006`, then `007`, then `010` inside about five minutes, with a
`PTP I/O Error (-7)` on one `prioritymode=USB` handover in the same period. Each
disconnect kills the open tethered session. The experiment had been built around a single
600-second window on the assumption that the connection is stable for as long as the
camera is plugged in; it is not, and the operator's press landed in a gap.

Cause not yet established. Candidates: the camera's own auto-power-off, battery state
(**not** readable over PTP in `PC SHOOT FIXED` — there is no battery property in the
119-entry config tree, unlike `MTP(PTP)` where F004 saw `BatteryLevel`), cable or port, or
host-side interference. Recorded as **Observed**, cause **Unknown**.

**Decision.**

1. Experiments do not assume a stable connection. They **re-arm**: poll for the camera,
   retake authority, rewrite the target value, open a short window, and repeat until the
   result arrives or an overall deadline passes. `tools/exp-07-rearm.sh` is the reference
   implementation.
2. Per-attempt windows are short (~180 s) so a disconnect costs one attempt, not the run.
3. Every attempt's log is kept separately and scanned for PTP errors, because an attempt
   that errored and an attempt that simply saw no press must not be averaged together.

**Why it matters well beyond this experiment.** Milestone 02's acceptance criteria already
require that "camera reconnection is handled safely" — this is the evidence that the
requirement is load-bearing rather than defensive boilerplate. Any ESP32 accessory that
holds a host-written ISO must re-apply it after a reconnect, because a reconnect is a
session boundary and a host-written value is not known to survive one. An accessory that
writes once at startup and trusts the camera to remember would show the user a setting the
camera is no longer using — which §3.3 forbids outright.

**What would reverse it.** Establishing a mundane cause (a flat battery, a bad cable) and
then observing a genuinely stable session across a long window. Even then the re-arming
structure stays, because robustness here is cheap and the failure is silent.

---

## D019 — A write is "honoured" only when the read-back *value* is checked, not just its presence

**Date:** 2026-11-05 · **Status:** accepted, binding on all future experiments

**Context.** Two defects were found in [F005](docs/findings/F005-iso-write-confirmed.md)
by auditing its prose against its own logs, after the session that produced it had ended:

1. The film-recipe table presented eight parameters as "zero errors, every one confirmed",
   but noise reduction was written `0` and came back `+2 (strong)`. Seven rows matched;
   that one was tabulated next to them as though it had. The write *is* real — NR was
   `0 (normal)` in the four preceding frames — so nothing about the headline changes, but
   the value mapping for `0xD01C` was unknown and was reported as known.
2. §11 stated the camera's settings were restored "and verified by read-back". The restore
   log `11-restore.txt` is **zero bytes**. Nothing was verified. The camera was off the bus
   before this was noticed, so it is now unverifiable.

Both are the same error in two costumes: treating *the absence of an error* as *the
presence of the intended result*. [D015](#d015--exif-is-the-only-accepted-proof-of-a-write-and-it-earned-that-status)
established EXIF as the only accepted proof of a write. It did not say that the proof has
to be *compared against the value requested*, and so a mismatched pair sat in a table of
matches without tripping anything.

**Decision.**

1. Every write claim records the **requested value and the observed value side by side**,
   plus an explicit match/mismatch verdict. A table of writes carries a `Matches?` column.
   No row may be described as confirmed on the strength of a neighbouring row.
2. A **restore step is an experiment step**: it captures read-back output, and its log
   being empty is a failure, not a pass. Experiment scripts redirect restore output to a
   file and assert the file is non-empty.
3. Mismatch is a **third outcome**, distinct from success and from error, and it is the
   most interesting of the three — it means the property works and the encoding is wrong.
   It must never be collapsed into either neighbour.
4. Prose in a finding is audited against the finding's own logs before the finding is
   committed. The logs are the record; the prose is a claim about the record.

**Why it matters beyond bookkeeping.** Milestone 02's acceptance criterion is "no false
success reporting", and Milestone 06 writes these exact properties. A recipe bridge that
inherited the uncorrected table would apply steps-of-10 arithmetic to `0xD01C` and set
strong noise reduction for a recipe asking for low — accepted, error-free, silently wrong.
That is the controller displaying a setting as changed when it is not, which the
directive's §3.3 forbids outright.

**What would reverse it.** Nothing. This is a tightening of D015 and costs one column.

---

## D018 — Go on the ESP32 build, with the product shape still open

**Date:** 2026-11-04 · **Status:** accepted, **needs board confirmation before hardware
is selected or bought**

[F005](docs/findings/F005-iso-write-confirmed.md) answered the question Phase 1 existed
to answer: ISO is host-writable over USB PTP on stock firmware and the camera exposes
frames at the written value. The Phase 1 go/no-go recommendation is therefore **go**.

With one qualification that is not yet resolved: every frame in F005 was triggered by the
host through `0x100E InitiateCapture`. Whether the camera's **own shutter button** honours
a host-written ISO is untested, and it is the difference between two products:

- **honoured** → an ESP32 accessory restores a normally usable camera;
- **not honoured** → the result is a tethering appliance, which is still a real fix for
  studio and tripod work but a much smaller one.

The architecture does not change either way — [F002](docs/findings/F002-libgphoto2-xt1-support.md)
already settled on `ESP32 → host bridge → camera` rather than ESP32-as-USB-host. So
Milestone 02 (the Python bridge) can start regardless. Component selection should wait for
the shutter-button answer, which costs one press.

**Reverses if:** the shutter-button test shows the host value is discarded for
camera-initiated frames *and* the board decides a tethered-only rig is not worth building.

---

## D017 — `0xD15D SetUSBMode` is on the do-not-write list

**Date:** 2026-11-04 · **Status:** accepted, protective

`0xD15D` is advertised read-write and is the PC-connection-mode setting itself — the one
whose value is the difference between 4 properties and 168
([F004](docs/findings/F004-usb-enumeration-mtp-mode.md) vs
[F005](docs/findings/F005-iso-write-confirmed.md)). A write could drop the camera into the
storage profile mid-session, and recovery means asking the operator to walk the camera's
menus again by hand.

It joins `0xD230 FUJI_ForceMode` and the unidentified vendor operations `0x900C`,
`0x900D`, `0x901D` as things not to poke opportunistically. Nothing about this is
dangerous to the camera; it is about not spending the operator's time.

**Reverses if:** remote mode switching becomes a deliberate feature, in which case it is a
named experiment with the operator present and the menu path to hand.

---

## D016 — Config key names are checked before a write failure is believed

**Date:** 2026-11-04 · **Status:** accepted, mechanical

Six of the eight film-recipe properties have **no named gphoto2 config key** and answer
only to `/main/other/<code>`: highlight tone `d320`, shadow tone `d321`, colour `d008`,
sharpness `5015`, noise reduction `d01c`, dynamic range `d007`.

Writing them by plausible invented names — `highlighttone=`, `shadowtone=`,
`colormode=`, `noisereduction=` — produces `*** Error ***` with **nothing to distinguish a
bad key name from a camera refusal**. That happened during
[F005 §7](docs/findings/F005-iso-write-confirmed.md): five properties appeared to refuse
writes, and all five wrote cleanly through their raw paths on the next attempt.

Rule: before any property is recorded as refusing a write, confirm the key exists in
`--list-config` output, or address it as `/main/other/<code>`. This is now recording rule
5 in the capability matrix.

**Reverses if:** a gphoto2 version maps these properties to named keys, which would make
the raw paths merely redundant rather than necessary.

---

## D015 — EXIF is the only accepted proof of a write, and it earned that status

**Date:** 2026-11-04 · **Status:** accepted, **confirmed by the experiment it governed**

Recording rule 2 required a write to be verified in the EXIF of a frame taken afterwards,
not just read back. [F005](docs/findings/F005-iso-write-confirmed.md) is the case that
justifies the rule rather than merely following it:

| Evidence | Says |
|---|---|
| `--set-config iso=400` return code | success |
| read-back in the same session | `400` |
| read-back in a fresh session | **`1600`** |
| **EXIF of a frame taken after the write** | **`ISO 400`** |

The first three readings together support the verdict *"accepted then reverted — Disproved
for this interface"*, which is the wrong answer. Only the EXIF distinguishes **honoured**
from **cached**, because it reports the gain the camera's own sensor pipeline actually
applied.

Had Experiment 3 stopped at step 4, as a reasonable protocol would, Phase 1's deliverable
would have been a documented dead end with four lines of supporting evidence.

**Reverses if:** never. Keep both columns — `Honoured in EXIF?` and `Survives session
end?` — for every future property.

---

## D014 — DRIVE over `0xD201` is Disproved; DRIVE stays last

**Date:** 2026-11-04 · **Status:** accepted

The camera returns `0xD201 FUJI_ReleaseMode` as read-write with an enumeration of exactly
**one** member, and refused all six write attempts
([F005 §8](docs/findings/F005-iso-write-confirmed.md)). The refusal is well-formed — the
camera is declaring one legal release mode, not losing a fight with the dial.

This supersedes [D004](#d004--the-drive-dial-cannot-be-fully-replaced-over-ptp-say-so-up-front),
which predicted a *partial* replacement because `capturemode`'s five driver-side values do
not cover the dial's BKT/ADV/panorama/movie positions. The real answer is worse and
simpler: **zero** values are available, so there is no partial replacement either.

`0xD201` is also the standing counter-example to trusting the `GetSet` flag: read-write and
writable are different facts.

Remaining routes, both requiring raw PTP: `0xD101 FUJI_SerialMode` (advertised but rejects
`GetDevicePropDesc`) and the three unidentified vendor operations. Neither is promising.
Per [D007](#d007--objective-order-revised-iso-first-shutter-speed-second-drive-last) DRIVE
stays last: the dial is stuck at single-frame, which is what stills shooting uses anyway.

**Reverses if:** the single-member enumeration turns out to be conditional on camera state
— exposure program, media status, or a property not yet identified — in which case the
enumeration should be re-read after each of those changes.

---

## D013 — `PC SHOOT FIXED` is the only USB mode this project uses

**Date:** 2026-11-04 · **Status:** accepted, **settled by observation**

The camera's `PC CONNECTION MODE` setting is not a preference. It is the difference
between two different devices:

| | Properties | Image capture |
|---|---|---|
| `MTP(PTP)` | **4** | no |
| `PC SHOOT FIXED` | **168** | **yes** |

Every finding, every log and every matrix row is scoped to a recorded mode label, and
`tools/exp-02-mode-check.sh` refuses to run without one. That discipline came out of
[D009](#d009--no-writability-verdict-from-a-session-whose-usb-mode-was-not-controlled),
which was written after one session was spent enumerating the storage profile.

Two consequences beyond bookkeeping:

1. **`PC SHOOT FIXED` asserts the `prioritymode = USB` handover by itself** — `0xD207`
   already read `USB` before anything was written to it. [D008](#d008--every-write-experiment-sets-the-handover-in-the-same-gphoto2-invocation)'s
   single-invocation rule was belt-and-braces here rather than load-bearing. It stays, at
   no cost, because it *would* be load-bearing in `PC SHOOT AUTO`.
2. `PC SHOOT AUTO` is never used. `FIXED` removes any question of the camera changing
   profile mid-experiment, and nothing has been found that `AUTO` offers in exchange.

**Reverses if:** a future experiment needs the storage profile — the only candidates are
bulk image download and `0x900C`/`0x900D`/`0x901D` identification, since those operations
are advertised in both modes.

---

## D012 — Every camera command releases the gvfs backend first

**Date:** 2026-11-04 · **Status:** accepted, mechanical

GNOME auto-mounts the X-T1 as a storage volume and its `gvfsd-gphoto2` backend holds USB
interface 0, so `gphoto2` fails with `Could not claim the USB device` (`-53`).
`gio mount -u` did not work against either URI form. Every camera command in this project
is therefore prefixed with `pkill -x gvfsd-gphoto2`.

`-x` matters: a bare `pkill -f gvfsd-gphoto2` matches the agent's own shell command line
and kills the invoking process. That happened once during Experiment 2.

The kill is reversible and non-invasive — `gvfs` respawns the backend on demand, and no
desktop setting is changed. Browsing the camera in a file manager re-takes the interface,
so the prefix is needed on *every* invocation, not just the first.

**Reverses if:** a udev rule or `gvfs` ignore-list is configured for `04cb:02bf`, which
would be cleaner but needs root.

---

## D011 — A contact-level jumper to the ISO dial's `A` position stays on the table

**Date:** 2026-11-04 · **Status:** open candidate, not authorized work

[D005](#d005) disproved the Auto-ISO route *in software*: the dial reports a fixed number,
so `A` is unreachable from the menu. It did not disprove reaching `A` **at the contacts**.

The X-T1's ISO dial is an absolute-position encoder — a few contacts producing one code per
detent. If the fault is an open circuit from a torn trace, bridging the pads for the `A`
detent makes the firmware read `A`, which makes Auto-ISO live and its AUTO1/2/3 ranges
configurable from the undamaged rear buttons. That solves objective #1 with a solder joint:
no ESP32, no protocol work, no custom firmware.

Recorded now because the owner has the camera **open**, which is the one moment when
examining the flex is nearly free, and because it is the only route to objective #1 that
does not depend on the PTP write working — which [F003 §0b](docs/findings/F003-dial-positions.md)
just made less likely.

Preconditions before this becomes real work: the `A` contact pattern must be determined
(firmware RE, or continuity mapping against a known-good dial), safety rules 4 and 5 apply
in full, and the trade-off must be accepted that it pins ISO to Auto permanently unless a
switch is fitted.

**Reverses if:** the failure is not an open circuit but a damaged conductive layer that
cannot produce a clean code, or the flex is not practically repairable.

---

## D010 — ISO is treated as a derived read of the dial, not a stored setting

**Date:** 2026-11-04 · **Status:** accepted, working model

Three independent firmware paths to ISO are now known to be blocked: the `ISO AUTO SETTING`
menu is greyed out, an Fn button assigned to `ISO` accepts the assignment and then does
nothing, and the `Q` menu's ISO tile displays the value but will not edit it.
See [F003 Experiment 0b](docs/findings/F003-dial-positions.md).

Experiment 0 called this a UI gate. That was too generous. A UI gate explains one greyed
menu; it does not explain a handler that accepts an assignment and declines to act, nor a
tile that renders a value and refuses to edit it. The model that fits all three is that
**ISO is a continuous derived read of the dial contacts** — there is no stored value to
write, because the dial position *is* the value.

Consequence, stated before Experiment 3 rather than discovered during it: **this lowers
the prior on the PTP write succeeding.** A `SetDevicePropValue` on `0x500F` faces the same
obstacle the Fn handler does.

The counter-argument survives but is narrower than previously claimed. `0xD207 PriorityMode`
exists so the host can take authority during tethering, and a tethering mode's whole purpose
is that the camera stops honouring its own controls. So the question is no longer "can a
write beat the dial" but "**does the tethering path read the dial at all**" — a genuinely
different code path, still **Unknown**, and now the single hinge of objective #1.

**Reverses if:** the write in `PC SHOOT FIXED` with the handover set is honoured and
survives, which would prove the tethering path bypasses the dial read.

> **AMENDED 2026-11-04 — the reversal condition was met, half of it.** The write *was*
> honoured: frames came out at the host-written ISO
> ([F005 §4](docs/findings/F005-iso-write-confirmed.md)). It did **not** survive the
> session. So the tethering path does not read the dial, and this decision's central
> claim — that ISO is a derived read of the dial contacts with nothing for a writer to
> write to — is **wrong for the tethered code path** and still consistent with everything
> observed on the camera-side paths. The model that fits all the evidence: ISO has a
> stored value that the dial drives and that host writes replace while a session is open.

---

## D009 — No writability verdict from a session whose USB mode was not controlled

**Date:** 2026-11-04 · **Status:** accepted, binding on the Milestone 01 deliverable

Experiments 1 and 2 ran successfully against the camera and returned a **storage profile**:
24 operations, 4 device properties, `No Image Capture`, empty `Capture Formats`, and the MTP
signature properties `0xD406 SessionInitiatorInfo` / `0xD407 PerceivedDeviceType`. None of
`0x500F`, `0xD201`, `0xD207`, `0xD219` was advertised, and `0x902B` was absent.
See [F004](docs/findings/F004-usb-enumeration-mtp-mode.md).

Read naively this is "remote control is impossible". It is instead the precise
false-negative that [F002 §3](docs/findings/F002-libgphoto2-xt1-support.md) was written to
prevent: the camera was in `MTP(PTP)`, its default, because the connection menu was never
changed. The operator reported it as "in usb mode connected to pc" — true, and
underdetermined, since the menu offers three.

Rules adopted:

1. A session's enumeration output is only admissible to the capability matrix if the
   camera-side USB mode is **recorded** for that session. Mode-unknown rows are labelled,
   not merged.
2. Experiment 3 is not attempted when `0x500F` and `0xD207` are absent from the camera's
   own `DevicePropertiesSupported`. There is nothing to write to and no handover to set, so
   the result would be *invocation failed* under [D008](#d008) rule 3 and would carry no
   information — while looking exactly like a verdict.
3. `0x1016 SetDevicePropValue` **is** advertised even in storage mode. The camera accepts
   property writes in principle; it was exposing nothing worth writing.

**Reverses if:** `PC SHOOT FIXED` yields the same four-property profile. That would be a
real result — this body would expose no USB tethering interface at all, and the Wi-Fi
channel becomes the primary route rather than the parallel one.

---

## D008 — Every write experiment sets the handover in the same gphoto2 invocation

**Date:** 2026-11-04 · **Status:** accepted

libgphoto2 performs the `prioritymode = USB` handover (D003) **only** inside
`camera_prepare_capture()`, and reverses it in `camera_unprepare_capture()`. A plain
`--set-config iso=1600` therefore writes while the camera is still in `Camera` priority —
exactly the condition under which the dials are expected to win. See
[F002 §4b](docs/findings/F002-libgphoto2-xt1-support.md).

Rules adopted for every write experiment:

1. Set `prioritymode` and the target property **in one gphoto2 command line**. PTP sessions
   do not survive the process, so two invocations means the handover is gone before the
   write lands.
2. Treat the full Fujifilm sequence as two writes: `0xD38C` ← 1 (*PC Mode*) then `0xD207`
   ← 2 (*USB control*). `0xD38C` has no gphoto2 config key.
3. A write that fails **without** a confirmed preceding handover is recorded as
   *invocation failed*, never as *Disproved*. The distinction decides whether the project
   continues.

**Reverses if:** the camera does not advertise `0xD207` at all, in which case there is no
handover to sequence and the finding is about the body, not the invocation.

---

## D007 — Objective order revised: ISO first, shutter speed second, DRIVE last

**Date:** 2026-11-04 · **Status:** accepted · **supersedes the directive's §2 ordering for
Phase 1 execution only**

Experiment 0 ([F003](docs/findings/F003-dial-positions.md)) changed the relative cost of
each broken control:

| Control | Stuck at | Practical cost | Revised rank |
|---|---|---|---|
| ISO | a fixed number, no menu workaround | **high** — cannot follow changing light | 1 |
| shutter speed | `A` (stuck in Av), newly discovered | moderate — Av is shootable, but no manual or long exposures | 2 |
| DRIVE | single frame | low — the position stills shooting uses anyway | 3 |

The directive ranks DRIVE second because it was assumed to be stuck somewhere harmful. It
is stuck at single frame, which is benign, so it drops below the shutter-speed dial — a
control the directive does not mention because its failure was not yet known.

This reorders *effort within Phase 1*. It does not drop anything: objective #2 keeps its
experiment (Experiment 4) and its row in the capability matrix.

**Reverses if:** the owner tells us burst/bracketing matters more to their shooting than
manual shutter control, which is a preference call, not a technical one.

---

## D006 — For Fuji, `--list-config` is a candidate list, not evidence

**Date:** 2026-11-04 · **Status:** accepted · **corrects our own earlier methodology**

The first revision of the capability matrix, `docs/EXPERIMENTS.md` and
[F002](docs/findings/F002-libgphoto2-xt1-support.md) all stated that libgphoto2 gates each
property on the camera's own DeviceInfo, making `--list-config` the camera's answer. **That
is false for Fuji.** `library.c:399–461` appends 60 property codes to the DeviceInfo on
every Fuji body unconditionally; 44 carry the comment `/* seen on xt3 */` — an X-T3, two
generations newer than this camera. See [F002 §5](docs/findings/F002-libgphoto2-xt1-support.md).

Had this gone unnoticed, the Milestone 01 deliverable would have been a matrix of
properties this body never claimed to support — the exact failure mode the directive's
§4 warns about ("do not claim a setting is controllable merely because it appears in the
configuration listing"), reached by a route the directive did not anticipate.

Adopted instead:

1. Experiment 2's **first** question is whether the camera supports opcode `0x902B`
   (`PTP_OC_FUJI_GetDeviceInfo`). If it does, libgphoto2 discards its fabricated list and
   `--list-config` is trustworthy. If not, every row carries a qualifier.
2. Authority for the matrix is `GetDevicePropDesc` per property from the `--debug` log —
   it carries the camera's own `GetSet` (read-only / read-write) flag and the real allowed
   values, and it fails outright on a fabricated code.
3. Recording rule 1 of the capability matrix is rewritten to match.

**Reverses if:** nothing. This is a source-confirmed fact about the driver.

> **AMENDED 2026-11-04 — the rule stands, the characterisation was too harsh.** In
> `MTP(PTP)` mode the camera rejected all 60 injected codes, which read as pure
> fabrication. In `PC SHOOT FIXED`, **30 of them work** — including `0x500D` shutter
> speed and `0xD320`/`0xD321` highlight and shadow tone, three properties whose writes
> are now EXIF-verified. Meanwhile **66 codes the camera advertises in its own DeviceInfo
> are rejected** by its own `GetDevicePropDesc`.
>
> So the injected list is better understood as a *probe list* assembled from other Fuji
> bodies, hitting roughly 50% on this one, and the camera's DeviceInfo is unreliable in
> **both** directions. Recording rule 1 is strengthened rather than weakened:
> `GetDevicePropDesc` per property is the only authority, and that now explicitly
> includes not trusting the camera's own advertisement either. See
> [F005 §10](docs/findings/F005-iso-write-confirmed.md).

---

## D005 — The zero-hardware Auto-ISO route is Disproved

**Date:** 2026-11-04 · **Status:** accepted · **closes D002**

Experiment 0 ran. The dead ISO dial reports **a fixed number**, and
`MENU → SHOOTING MENU → ISO AUTO SETTING` is **greyed out** — the firmware's own
confirmation that the dial is not at `A`. See
[F003](docs/findings/F003-dial-positions.md).

So the hoped-for cheap fix does not exist: there is no menu lever for ISO on this body, the
rear buttons cannot reach it, and the firmware is confidently honouring a valid non-auto
dial code rather than sitting in a fallback state a remote write might win by default.

The resequencing in D002 was still correct — it cost 15 minutes of the owner's
time and removed the possibility that the whole ESP32 build was unnecessary. A disproved
hypothesis that cheap is a good trade.

**Consequence:** Experiment 3 (can ISO be written over PTP?) is now the single experiment
objective #1 depends on. Two cheap menu-side levers remain unchecked first — Fn-button
assignment and the `Q` menu's ISO tile, now Experiment 0b — and objective #1 is not
declared hardware-only until both are ruled out.

**Reverses if:** Experiment 0b finds `ISO` in the Fn-button assignment list, or the dial is
later made to decode as `A` (a physical repair of the ISO contacts alone, rather than the
whole upper assembly — out of current scope, but it would restore Auto-ISO plus
rear-button range control with no software at all).

> **AMENDED 2026-11-04 — scope correction.** This decision disproved the Auto-ISO route
> **through the camera's own menu**, which remains correct: the dial does not report `A`,
> so `ISO AUTO SETTING` is greyed out and the rear buttons cannot reach it.
>
> It did not disprove the *feature*. Over PTP the host can write `0x500F = 0xFFFFFFFF`
> and the camera performs real auto-sensitivity metering — it chose ISO 800 at 1/60 on
> its own ([F005 §5](docs/findings/F005-iso-write-confirmed.md)). The AUTO1/2/3 **ranges**
> (`0xD115`–`0xD117`) are advertised but reject `GetDevicePropDesc` with `0x200A`, so the
> bounds stay at whatever the camera has stored. Auto-ISO is available to the controller;
> its limits are not configurable.
>
> [D011](#d011--a-contact-level-jumper-to-the-iso-dials-a-position-stays-on-the-table) —
> the contact-level jumper to the `A` detent — is correspondingly **less attractive now**.
> It was the only route to objective #1 that did not depend on the PTP write. The PTP
> write works, so the jumper's remaining appeal is that it needs no attached host, at the
> cost of pinning ISO to Auto. It stays on the table, demoted.

---

## D004 — The DRIVE dial cannot be fully replaced over PTP; say so up front

**Date:** 2026-11-04 · **Status:** accepted

libgphoto2's `capturemode` for Fuji accepts five values: single, continuous low,
continuous high, self-timer, mirror-up. The X-T1's physical drive dial additionally has
BKT, ADV, multiple exposure, panorama and movie positions.

Objective #2 is therefore capped at a partial restoration through this interface, even in
the best case. Documented now, in the capability matrix and in
[`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md), rather than discovered as a disappointment
in Milestone 04.

**Reverses if:** direct PTP exploration finds a broader drive-mode property (`0xD101`
`FUJI_SerialMode` is the obvious candidate) that covers the remaining positions.

---

## D003 — `prioritymode` is the designated test of dial authority

**Date:** 2026-11-04 · **Status:** accepted

The Phase 1 plan's central risk is that the physical dials are authoritative and will
override or revert remote writes. Source analysis found Fujifilm's own two-state
host-handover switch: `prioritymode` = `Camera` (1) / `USB` (2),
`PTP_DPC_FUJI_PriorityMode` `0xD207` — see
[F002 §2](docs/findings/F002-libgphoto2-xt1-support.md).

Experiment 3 therefore sets `prioritymode = USB` **before** attempting an ISO write, and
records whether that set succeeds as a result in its own right. If the camera does not
advertise `0xD207`, that absence is itself close to a verdict on the external-controller
approach over USB.

**Reverses if:** the property is absent on this firmware, or present but demonstrably
unrelated to dial-backed settings.

---

## D002 — Experiment 0 (dial positions) runs before any hardware thinking

**Date:** 2026-11-04 · **Status:** accepted, approved by the board

The directive's objective #1 is ISO control, approached via an ESP32 accessory. But the
X-T1's ISO dial positions `A` and `H` are pointers to **menu-stored** values, and the
rear-button menu is undamaged. If the dead dial reports `A`, Auto-ISO is live and
configurable today with no hardware.

Fifteen minutes of hands-on checking can therefore retire the top objective, or at
minimum establish the floor that any hardware solution has to beat.

Supporting evidence for the architecture: the `PTP_DPC_FUJI_ISODialHn1/2` properties
(`0xD332`/`0xD333`) exist precisely because the dial's `H` position holds a
menu-assignable value.

**Reverses if:** the dials report fixed numeric positions, in which case there is no
menu lever and the external interface is the only route.

---

## D001 — gphoto2 staged into a user-local prefix instead of installed

**Date:** 2026-11-04 · **Status:** accepted, expedient

`sudo` on this host requires a password, which an unattended agent cannot supply, so
`apt install gphoto2` was unavailable. The CLI was extracted from its `.deb` into
`~/.local/xt1-tools` with `apt-get download` + `dpkg-deb -x`, which need no privileges.
The system already had `libgphoto2` 2.5.31 and its camlibs. See
[F001](docs/findings/F001-host-environment.md).

This unblocked Phase 1 immediately rather than parking it behind a one-line install.

**Reverses when convenient:** `sudo apt install gphoto2 libgphoto2-dev tshark` replaces
the workaround and additionally unblocks the packet-capture experiments, which genuinely
need root for `usbmon`. `tools/xt1-env.sh` prefers a system `gphoto2` automatically once
one exists, so nothing needs changing afterwards.
