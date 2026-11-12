# Flash logbook — one page per run

**Why this exists.** Five rungs have gone onto this body and not one of them recorded the screen's
own wording, a duration, or the power state. That is why `F065` had to label four refusals as
observations *without attribution*, and why the single most valuable open question (`NEW` shown or
not) is now a memory test. This page exists so the next run cannot produce that gap.

**The rule:** a run missing any **◆** field is **void** — record it, but it cannot be cited as
evidence for or against a gate. Better to write "not recorded" than to reconstruct it later.

---

## Run block

| ◆ | field | value |
|---|---|---|
| ◆ | date / local time started | |
| ◆ | image name | |
| ◆ | image `sha256` (first 12) | |
| ◆ | container `version2` (`0x208`) | |
| ◆ | checksum field (`0x20C`) | |
| ◆ | card device + label + bytes | |
| ◆ | `sha256` read back **off the medium** after remount | |
| ◆ | other files in card root | must be **none** |
| ◆ | cable out before the card went in? | yes / no |
| ◆ | power state (battery bars, AC in/out, or "unknown") | |
| ◆ | `5.5x-before` snapshot taken? | |
| | operator present | |
| ◆ | **screen wording, verbatim, in quotes** | |
| ◆ | **`NEW` displayed before confirming?** + its value | |
| ◆ | **seconds from pressing `OK` to the first screen change** | |
| ◆ | final state: did it reach `UPDATEEND`? | yes / no |
| ◆ | outcome (one of the words below) | |
| | body behaviour afterwards | boots / shoots / LCD / other |
| | `5.5x-after` snapshot taken? | |
| | notes | |

### The only legal words for the screen (match exactly, `F065` §1)

`UPDATETARGETSELECT` · `UPDATEYES` · `UPDATENO` · `UPDATECANCEL` · `UPDATEPROCESSING` ·
`UPDATERETRYING` · `UPDATEEND` · `UPDATEINITERROR` · `UPDATEERROR` · `UPDATEACBATTERYATTENTION` ·
`UPDATEACATTENTION` · `UPDATEPOWERATTENTION`

The screen is **rendered text**, not these identifiers — write what the LCD said, then map it. If it
matches none of the twelve, that is itself a finding: say so and photograph it.

### Timing, done so the number is usable

Start the stopwatch **as the `OK` press finishes**, stop it at the **first change** on screen. Write
one decimal. This single number is what separates "the 42.6 MB was read" (≈2–4 s) from "the header
decided" (<1 s) — `EXPERIMENTS.md` item 13, and the reason the truncation ladder can stay unbuilt.

---

<div style="page-break-after: always"></div>

# Appendix — two filled examples

*Nothing below this line belongs on the form. It is here to show what a filled row looks like, and
what the absence of these fields cost.*

**`5.58-version-only` — accepted, and still thin** (2026-11-11)

| field | value |
|---|---|
| image / sha256 | `5.58-version-only` / `0b38321d1040` |
| `version2` / field | `0x58` / **stock** `0x7b9a6a21` |
| power state | **not recorded** |
| screen wording | completion message seen; **not written down** |
| `NEW` before confirming | **yes — `NEW 5.58`** (the one bit that survived) |
| duration | **not measured** ("~90 s" is the procedure's expectation, not a datum) |
| outcome | `UPDATEEND`; body works; screen still `5.52` |
| snapshots | **none** — this run has no `-before`/`-after` pair |

**`5.57-bad-field` — refused, and unattributable** (2026-11-11)

| field | value |
|---|---|
| image / sha256 | `5.57-bad-field` / `fa52a73df12d` |
| `version2` / field | `0x57` / stock **+`0x1000`**, deliberately wrong |
| power state | **not recorded** |
| screen wording | **not recorded** |
| `NEW` before confirming | **not recorded** ← the whole open question |
| duration | "some seconds" — no stopwatch |
| outcome | refused; body healthy |

Read the two blocks together: the difference between them is four header bytes, and the *record* is
too thin to say which gate noticed. Every ◆ above is a field whose absence created that.

---

## Before the card goes in — 60 seconds

1. `tools/xt1-stage-card.sh --write` — refuses anything that is not this card, hashes off the medium.
2. Cable **out**. The updater wants the body to itself (`F065` §1; a host session during a write is
   the one thing the procedure must not have).
3. Batteries: fresh or AC. `UPDATEACBATTERYATTENTION` is a refusal that looks exactly like a
   container rejection from outside — the confound in `F065` §3.
4. `5.5x-before` snapshot, then card in, power on holding `DISP/BACK`.

## After — 60 seconds

1. Write the ◆ fields **before** touching anything else; memory reconstructs, and reconstruction is
   how `5.57`'s screen wording was lost.
2. `5.5x-after` snapshot.
3. Append the run here and, if it changes a conclusion, propagate it in the **same commit** (`D048`).

## Do not

- Paraphrase the screen. `"it said error"` cannot distinguish `UPDATEERROR` from `UPDATEINITERROR`,
  and those two place the gate in different phases.
- Write **refused** without the wording — that is the sentence that turned four observations into an
  unattributable set.
- Reuse a card without re-reading its `sha256` after a remount.
- Start a run to "see what happens". Every rung gets a question written down first.
