# F066 — The `NEW` bit is not in the record; the one sentence that looked like it was a prediction

- **Date:** 2026-11-12
- **Milestone:** the update path, archaeology rather than experiment
- **Status:** **negative**, with one near-miss caught. No camera contact, nothing written.
- **Headline:** every log, finding, ledger and git revision was searched for whether `NEW 5.5x` was
  displayed on the four refused rungs. **Nothing observed is there.** The only sentence that appeared
  to record it — *"the version screen still offers `NEW 5.54` from the card"* — sits inside a list
  labelled **Predictions:**, written to say what one *hypothesis* would imply. Citing it would have
  manufactured the missing datum.

## 1. What was searched

| source | result |
|---|---|
| `docs/findings/*.md`, `TASKS.md`, `DECISIONS.md`, `docs/*.md` | offer text exists only for **accepted** images |
| `protocol/usb-ptp/logs/versions.tsv` | four rows, all rung 1 — see §3 |
| `logs/` (two session directories, 2026-11-06) | unrelated (`exp-07`, `exp-18`); no flash content |
| git history, `-S` on every wording variant (`NEW 5.5`, `still offers`, `refused in seconds`) | **9** revisions of `F052`/`F053` inspected line by line |
| file mtimes on 2026-11-11 | bounds build times, not flash times |

**Observed offer records, and what they cover:**

- `F051` §3 — `5.53`: screen offered `CURRENT 5.52` / `NEW 5.53` before confirmation. **Observed.**
- `F051` §5 — same card, not confirmed: the screen offers `5.52 → 5.53` again. **Observed.** This is
  the only recorded instance of the offer being re-displayed from a card, and it is for the image
  that was *accepted*.
- `F053` §3 — `5.58`: "offered as `NEW 5.58`". **Observed**, accepted.

There is **no equivalent sentence for `5.54-stub`, `5.55-label-probe`, `5.56-model-probe` or
`5.57-bad-field`.** `F052` §2 says so in as many words: *"Unknown: what the update screen said"* —
written the same evening, while the memory was fresh.

## 2. The near miss, quoted so it cannot happen again

Commit `f39653f` introduced, under **reading (A)**:

> **(A) The updater rejected the image.** … **Predictions:** no clock/language reset, no completion
> message, **and the version screen still offers `NEW 5.54` from the card.**

Read as a standalone line by a text search, that is a sentence about what the body does. It is
actually a sentence about what a hypothesis *would* imply — the colon and the word "Predictions"
are three lines above it. Commit `910a7e4` later removed the line, not because it was false but
because the whole (A)/(B) discriminator was rewritten when the settings-reset evidence collapsed.

**This finding exists mainly to mark that trap.** A `git -S` hit is not a witness. The project has
already paid for this class of mistake twice — `F019`'s "flattest-looking number was an artefact" and
`F061`'s table-walker reading, retracted. A third instance was available here for the price of not
reading two more lines of context.

**Convention adopted:** predictions are written with *would* and never with the present tense
(`the screen **would** still offer NEW 5.54`), so a search for observed behaviour cannot land on one.

## 3. The structural reason the bit is missing

`versions.tsv` — the ledger `xt1-version-snapshot.sh` appends to — holds **four rows**:

```
2026-11-10T21:14  5.53-before   <no 04cb device>   no device        76
2026-11-10T21:17  5.53-before   0552               one source only   1
2026-11-10T21:19  5.53-before   5.52   5.52  yes  0
2026-11-11T11:09  5.53-after    5.52   5.52  yes  0
```

Every row belongs to **rung 1**. Rungs 2, 3, 4 and the `5.57` control have **no snapshot pair at
all**, and `FIRST-FLASH`'s step 0 — which requires a labelled pair per rung — was written after rung 1
ran. So the gap is not carelessness on the night: the instrument that would have recorded the run
did not yet exist for those rungs, and no other instrument replaced it.

This is the same shape as `F065` §3: the four refusals are observations without attribution because
nothing was recorded that could attribute them. Two independent repertoires (screen, snapshot) each
missing the same four runs.

## 4. What follows, stated as narrowly as the evidence allows

- The `NEW` bit **cannot be recovered by archaeology.** It must be asked.
- When it is answered from memory it is **Observed (retrospective report)** — never Confirmed. No
  instrument saw it, and this finding is the proof that none did.
- The answer is still worth having: it splits two firmware designs (`F065` §5) and it costs a
  question. It just cannot be dressed as recorded evidence afterwards.
- The duration question is *not* affected: it can be **measured fresh** on the `5.57` control
  (`EXPERIMENTS.md` item 13), which is why it outranks the ladder.

## 6. The sweep, and the check that came out of it

Having found one instance, the class was swept rather than the instance patched. `D076` records the
rule; `tools/doc-tense-check.py` enforces it over `docs/findings`.

| attempt | outcome |
|---|---|
| detect present-tense body claims generally | **useless** — 656 flags, nearly all ordinary descriptive prose |
| restrict to hypothetical paragraphs (`Predictions:` etc.) | caught the real case, but treated a whole bullet list as one paragraph, so an observation in `F052` §8 was condemned by a marker in a later bullet |
| add a `rung + present verb` detector | **retired** — 4 of 4 hits were honest present-state observations (the screen still *offered* `5.53`, which requires the file to be there) |

Two defects were in the checker itself and both are recorded in it:

1. `no` was treated as a conditional marker, so *"no completion message, and the screen still
   offers NEW"* passed its own self-test's known-bad case for the wrong reason.
2. The self-test's known-bad case was a **rewritten** version of the sentence (`refuses` instead of
   the real `offers`). The tool therefore passed while the historical file walked straight through
   it — caught only by running the checker against `git show f39653f:` rather than against its own
   fixture. **A self-test built from a paraphrase of the bug tests the paraphrase.**

Current state: the checker fires on the historical revision at the exact line, and is silent on the
working tree, `EXPERIMENTS.md`, `FIRST-FLASH.md` and `FLASH-LOGBOOK.md`. Six self-test cases (one
verbatim known-bad, four negative controls, one bullet-isolation case) all pass.

## 7. Confidence

- **Confirmed:** the three observed offer records and their rungs; the absence of any offer record
  for the four refusals; the four-row ledger; that `f39653f`'s sentence is inside a "Predictions:"
  list and that `910a7e4` removed it.
- **Disproved:** that the record preserves the `NEW` bit for any refusal.
- **Unknown:** whether `NEW` was displayed on any refusal — still, and now provably not recoverable
  from anything on disk.
- **Not claimed:** that the owner's memory is unreliable. It is the only remaining source, and it is
  a good one; it simply is not a record, and the difference matters when a firmware design decision
  is made on it.
