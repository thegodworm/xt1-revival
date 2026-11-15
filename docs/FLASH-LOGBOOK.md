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

# Planned run — `5.59-stock-field` (NOT performed)

Static fields are filled from the artifact so they cannot be forgotten at the bench; every runtime
field stays blank until it is measured. This block is **void** until each ◆ is written in at the
camera. Read `F065` §3 first: a refusal with no power state is unattributable, and
`UPDATEACBATTERYATTENTION` looks exactly like a container rejection from outside.

| ◆ | field | value |
|---|---|---|
| ◆ | date / local time started | |
| ◆ | image name | `controls/5.59-stock-field/FWUP0005.DAT` |
| ◆ | image `sha256` (first 12) | `a7b344858784` (verified on disk 2026-11-15) |
| ◆ | container `version2` (`0x208`) | `0x59` (stock `0x52`) |
| ◆ | checksum field (`0x20C`) | **stock, unmoved** `0x7b9a6a21` (`21 6a 9a 7b`) — deliberate |
| ◆ | payload | stock except **one** byte at `0xe99aa` (stored `0xce`→`0xc7`): decoded `X-T1`→`X-T8` |
| ◆ | size | 42,599,472 bytes; diff vs stock = **2 bytes** (`0x208`, `0xe99aa`) |
| ◆ | card device + label + bytes | filesystem `/dev/sdb1` after the hub moved to the blue port (was `/dev/sdc1`), **no exFAT volume label** (`--unlabelled`), 62,537,072,640 B (58.2 GiB), reader `05e3:0764` |
| ◆ | `sha256` read back **off the medium** | `a7b3448587848d029d927fc5f37d71f15abd35914f760ed35db187aa7c54cabd` (staged 2026-11-15 23:15, verified across an unmount/remount) |
| ◆ | other files in card root | **none** — card verified empty before the copy |
| ◆ | cable out before the card went in? | yes — no `04cb` device on the bus at staging time |
| ◆ | power state (battery bars, AC in/out, or "unknown") | unknown — to be measured at the camera |
| ◆ | `5.59-before` snapshot taken? | **yes** — `version-5.59-before-20261115-232439`: bcdDevice **5.52**, DeviceInfo **5.52**, the two sources **agree**, exit 0. (First attempt recorded `no 04cb`, exit 76, in `version-5.59-before-20261115-231921`; the camera only enumerated once it was on a root port.) 5.52 is the expected baseline — `version-5.53-after` still read 5.52, `F051`. |
| ◆ | **screen wording, verbatim, in quotes** | |
| ◆ | **`NEW` displayed before confirming?** + its value | |
| ◆ | **seconds from pressing `OK` to the first screen change** | |
| ◆ | final state: did it reach `UPDATEEND`? | yes / no |
| ◆ | outcome | |
| | body behaviour afterwards | |
| | `5.59-after` snapshot taken? | |

### What this run decides

| result | reading |
|---|---|
| **refused in seconds** | The field must track the payload (or a separate integrity gate exists). Payload patching stays blocked until the arithmetic is known. |
| **accepted** | The field is a build stamp, not a checksum. Payload patching works with the stock field. Confirmation: a frame's `EXIF Model` reads `X-T8`. |
| **accepted, `Model` still `X-T1`** | The write happened; the echo point was wrong. Acceptance is still the result. |

Rollback if it misbehaves: `artifacts/5.55-stock-payload/FWUP0005.DAT` (`534168b7…`, stock payload, version byte only).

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
