# F065 — Behaviour first: the refusal screen is a closed vocabulary of twelve states, and one confound was never excluded

- **Date:** 2026-11-12
- **Milestone:** the update-path hunt, from the behaviour side
- **Status:** static work only — no camera contact, no card written. Three retrospective gaps in our
  own record found, one of them a **possible false refusal**.
- **Headline:** the update UI's own state vocabulary is **twelve entries** (`F058`'s 30-byte record
  table), and it contains **`UPDATEINITERROR` and `UPDATEERROR` as separate states** but **no state
  that names a container defect** — no `UPDATECHECKSUM`, no `UPDATEFILE`, no `UPDATEVERSION`. So the
  screen can tell us *which phase* refused, never *which field*. Meanwhile the records of five
  flashes never captured (a) whether `NEW` was displayed, (b) any duration, (c) the power state — and
  `UPDATEACBATTERYATTENTION`/`UPDATEPOWERATTENTION` mean the last one is a **live confound for every
  refusal we have**.

## 1. The vocabulary, read out of the record table

Each entry is a 30-byte record at `0x830030 + 30k` in the payload (`F058`). The update block:

| payload offset | key | what it is |
|---|---|---|
| `0x83017a` | `UPDATEACBATTERYATTENTION` | pre-write warning: AC/battery too low |
| `0x830198` | `UPDATEACATTENTION` | pre-write warning: AC |
| `0x8301b6` | `UPDATECANCEL` | operator cancelled |
| `0x8301d4` | `UPDATENO` | operator declined |
| `0x8301f2` | `UPDATEYES` | operator confirmed |
| `0x830210` | `UPDATEPOWERATTENTION` | pre-write warning: power |
| `0x83022e` | `UPDATEPROCESSING` | the write is running |
| `0x83024c` | `UPDATERETRYING` | retry |
| `0x83026a` | `UPDATEEND` | completion (the message rung 1 reached) |
| `0x830288` | `UPDATEINITERROR` | **failure before programming starts** |
| `0x8302a6` | `UPDATEERROR` | **failure, generic** |
| `0x8302c4` | `UPDATETARGETSELECT` | the `BODY` / lens choice |

A thirteenth record sits elsewhere: `0x831694 UPDATEPROGBLINKRENEW` (progress display), and
`0x8303xx` onwards is the DPS printing block — not update flow.

## 2. What that does and does not buy us

**Confirmed (static):** the update flow's own names distinguish *pre-programming* failure
(`UPDATEINITERROR`), *generic* failure (`UPDATEERROR`), and *completion* (`UPDATEEND`).

**Confirmed (static):** there is **no container-specific state**. Whatever rejects a bad `1.DAT`
must report `UPDATEERROR` — or report nothing and return to the menu. This is the ceiling on
behavioural inference: the screen cannot name the gate, so *no future reading of the screen, however
careful, will tell us which header bytes the body disliked.* It can only tell us **how far the flow
got**, and "how far" is exactly what we need, because the phases are ordered.

**Inferred (weak, and labelled):** the order of the records is plausibly execution order —
target select → power attention → confirm → processing → end — because `F058` established the table
is ordered by name-family and the flow names fall in a readable sequence. I would not build a gate
model on this; it is here so the next measurement can confirm or kill it cheaply.

## 3. The confound that was never excluded

`UPDATEACBATTERYATTENTION` and `UPDATEPOWERATTENTION` exist as states the *refusal* can be. All four
refusals (`5.54-stub`, `5.55-label-probe`, `5.56-model-probe`, `5.57-bad-field`) were recorded as
"refused in seconds" with **no power state written down** for any of them. A body that shows a power
attention and stops would look exactly like a body that refused a container: fast, no write, screen
message, camera healthy afterwards.

This does not overturn `F053` — `5.58` was accepted on the same body days later with the same battery,
so the body *could* accept a container. But it does mean the four refusals are **not individually
attributable** without that one field, and any future refusal is worthless unless the screen text is
captured. `F053`'s label for those rows ("refused") is correct as an observation and **too strong as
an attribution**; I am qualifying it, not retracting it.

## 4. Three things our own record did not capture

| # | missing bit | what it decides | cost to recover |
|---|---|---|---|
| 1 | **Was `NEW 5.5x` shown before the error?** | Whether the gate sits before or after the version offer (`F051` shows the offer is displayed pre-confirmation for a good file) | **free** — the owner saw the screens; this is a memory question, not a camera one |
| 2 | **Any duration, measured** | Whether the field is checked over 42.6 MB (read) or over the header (no read) | one stopwatch, next flash |
| 3 | **Power state / screen text** | The §3 confound | one line in the log, next flash |

Bit 1 is the highest-value open question on the behaviour side and it costs nothing. It also has a
clean logical shape, worked out below.

> **The record was searched for it, 2026-11-12 — see `F066`.** No log, ledger row, finding or git
> revision preserves whether `NEW` was displayed on any refusal. The one sentence that appeared to
> (`F052` at `f39653f`: *"the version screen still offers `NEW 5.54` from the card"*) is inside a
> list labelled **Predictions:** — a hypothesis's implication, not an observation. So the question
> can only be *asked*, and an answer from memory is **Observed (retrospective)**, never Confirmed.

## 5. What the accepted runs already pin down, and what the refusals leave open

**Confirmed by `5.53` and `5.58`:** before the operator confirms anything, the body has already
(1) found the file at the card's update path, (2) parsed the header far enough to read `0x208`, and
(3) compared it against its own version and rendered `CURRENT` / `NEW`. So the **version gate
precedes the operator's confirmation**.

**Both `5.57` and `5.58` carry a version above `5.52`.** Apart from the version byte each of them
moves (`0x208`), they differ in exactly four bytes, at `0x20C` — the checksum field. So `5.57`'s
rejection is *certainly* caused by those four bytes, and it must occur at a stage that reads `0x20C`. That is all the refusals prove. Where in the sequence that
stage sits is the open question, and it is **exactly** what bit 1 answers:

- **If `NEW 5.57` was displayed** → the field gate is *after* the version gate and after
  confirmation. The body had already parsed a header it liked and only then refused. Consequence: the
  field check is a *late* gate, adjacent to programming, and the "read the whole payload" branch
  becomes much more likely — a late gate is where a payload read belongs.
- **If only `CURRENT` was displayed** → the field gate is *inside the scan/parse stage*, before any
  offer. Consequence: the body rejects on header arithmetic alone and never touches the payload,
  which would mean `F053` §2's explanation 2 (separate payload integrity) is the only way a payload
  edit could ever be refused — and rung 1's acceptance becomes unremarkable rather than lucky.

These are genuinely different firmware designs, and the difference is sitting in the owner's memory,
not in the binary.

### Measured on disk, 2026-11-12 (`F065` premise, verified rather than quoted)

All five containers are **42,599,472 B** and each was hashed in this pass:

| image | sha256 (first 12) | header vs stock | payload vs stock |
|---|---|---|---|
| stock | `4cf56ba6abb4` | — | — |
| `5.57-bad-field` | `fa52a73df12d` | `0x208` = `0x57`; field `21 7a 9a 7b` = stock + `0x1000` | **byte-identical** |
| `5.58-version-only` | `0b38321d1040` | `0x208` = `0x58`; field **= stock** | **byte-identical** |
| `5.54-stub` | `c6a685bdf7ff` | `0x208` = `0x54` | 22 bytes differ, inside the 24-byte stub at `0x009f9244` |
| `5.53-version-only` | `0ba90a70d84a` | `0x208` = `0x53` | **byte-identical** |

`5.57` and `5.58` differ at exactly two header offsets: `0x208` (version) and `0x20D` (the second
byte of the field). That is the strongest form of the premise in §5 — the two images the body treated
in opposite ways are **42,599,472 bytes long, payload-identical, and one byte apart in the field**.
The `22 of 24` count for `5.54` is not a contradiction of `F052`'s "24 bytes only": the edit *region*
is 24 bytes and two of them already matched stock.

## 6. The next refusal, as a decision table

Keyboard: read the **literal wording** off the screen and match it against §1's twelve keys.

| screen | reading | next probe |
|---|---|---|
| `UPDATEERROR` after `YES` | gate is late; the flow reached programming | **first re-time the `5.57-bad-field` control** (`EXPERIMENTS.md` §"Risk and cost", item 13) — a 2–4 s pause means the 42.6 MB was read. The **truncation ladder** is only for the residual case, because it is the one experiment here that hands the body a container unlike anything it has seen |
| `UPDATEINITERROR` | failure in initialising the target, not in judging the file | the gate may be *after* everything we care about; read the file-size/staging stage instead |
| `UPDATEPOWERATTENTION` / `UPDATEACBATTERYATTENTION` | **the §3 confound, live** | recharge, repeat unchanged — and discard the earlier run rather than reinterpreting it |
| no `NEW`, back to menu | gate is in scan/parse, header-only | field arithmetic is the whole story; stop looking for a payload read |
| `UPDATECANCEL`/`UPDATENO` | operator path, not a gate | nothing; the run is void |

## 7. Confidence

- **Confirmed:** the twelve records and their offsets; the absence of any container-specific state;
  that `5.53`/`5.58` displayed `NEW` before confirmation; that `5.57` and `5.58` differ only at
  `0x20C` (+ version), so `5.57`'s refusal is caused by the field bytes.
- **Inferred:** that the record order reflects execution order (weak); that a late gate is more
  likely to read the payload (plausible, not measured).
- **Unknown:** whether `NEW` appeared on any refusal; every duration; the power state of any run;
  which of the twelve states each refusal actually was.
- **Qualified, not retracted:** `F053`'s four "refused" rows — the observation stands, the
  attribution to a container gate does not survive §3 on its own.
- **Not claimed:** that the vocabulary is complete for all firmware revisions, or that rendered text
  for these keys exists anywhere I have looked (lookup of key → displayed string is **Unknown**;
  `F054` established the message table is tokenised, and the `0x5f0000` region yields only generic
  `ERROR` / `FAIL` / `invalid` runs).
