# F054 — The message table is tokenised, and there is no literal `FWUP` string to follow

- **Date:** 2026-11-11
- **Milestone:** rung 2 aftermath — how to find the code that checks the container
- **Status:** read-only, offline. No camera contact; nothing flashed. Tool: `tools/fw-strings.py`
  (self-test passes).
- **Headline:** `grep -a FWUP` finds nothing in the payload, but the updater's card path is in
  there. The firmware's strings are stored as records of
  `[code ≥ 0x80][attribute][length][length bytes of ASCII]`. Decoded, the region around
  `0x005fc6db` yields a family of card-path templates beginning `A:\FWUP`, alongside
  `\FAUPxxxx`, `FPUPDATE.`, `FwVupInfo`, `Version` and `Drive path is not specified`. The text is
  real; there is still **no literal to grep and no pointer to follow**.
- **Scope correction, added after `F055`:** the word "table" overstated the structure. Nothing points
  into the region statically and no boundary exists (§4 of this finding assumed an addressable
  table; `F055` disproves that). What is established here is the **encoding** and the text it yields,
  not a bounded table with a discoverable start.
- **Grammar retracted, added after `F056`:** the `[code][attr][len][literal]` form described below
  **fails its falsification test**. It parses **0 of 135** bytes of the `A:\FWUP` record from that
  record's own start, and scores worse than a two-byte shift of the same bytes. The length-byte
  agreement quoted in §2 was produced by a parser that chose its own alignment, so it is an artefact
  of the search rather than a property of the data. The **text fragments are real**; the *encoding*
  is Unknown. `tools/fw-strings.py` is a scraper, not a decoder.

## 1. Why the naive search failed

`strings` over `0x5f0000..0x620000` returned 671 runs and almost all of them were nonsense, which
was read at first as "this region is compressed". It is not. The text is interleaved with one- and
two-byte codes, so a run of ASCII stops mid-word:

```
0x005fcf62  'indershutter:CLOSE'        <- tail of "findershutter:CLOSE"
0x005fd2e5  'INDERSHU'                  <- head of the same word, split by a code
```

A `grep` for `checksum`, `verify` or any whole message therefore cannot match, whatever the message
says. That is a property of the encoding, not evidence about the content.

## 2. The format, from the bytes

Three-byte form: `[code 0x80-0xFF][attr][len]` then `len` bytes of printable ASCII. Two-byte form:
`[code][attr]` with no literal. Records are NUL-terminated and hold a whole message or template.

| payload offset | bytes | decoded |
|---|---|---|
| `0x005fc6e0` | `81 03 07` `41 3a 5c 46 57 55 50` | `{81:03}A:\FWUP` |
| `0x005fc6ea` | `a4 73 05` `31 2e 44 41 54` | `{a4:73}1.DAT` |
| `0x005fc6f5` | `86 85` | `{86:85}` — two-byte code, no text |
| `0x005fc6f7` | `81 43 04` `58 46 55 50` | `{81:43}XFUP` |
| `0x005fc703` | `81 4f 09` `5c 46 41 55 50 78 78 78 78` | `{81:4f}\FAUPxxxx` |

The length byte checks out on every case above (`0x07` → `A:\FWUP`, `0x05` → `1.DAT`, `0x09` →
`\FAUPxxxx`), which is what makes the parse credible rather than coincidental. The two-byte codes
sit *between* literals and are what split `findershutter` in §1.

## 3. What it recovers

| offset | decoded | reading |
|---|---|---|
| `0x005fc6db` | `8{80:a3}{83:53}*{81:03}A:\FWUP{a4:73}1.DAT{86:85}{81:43}XFUP{80:f3}E{81:4e}TC{81:4f}\FAUPxxxx…` | card paths sharing a `FWUP` prefix; `\FAUPxxxx` is plainly a wildcard form (**Inferred**) |
| `0x005fdb9d` | `…\DDISCVRY.DPS{85:04}FPUPDATE.{80:53}{81:04}{8a:53}PRINT.MRK…` | `FPUPDATE.` — a second update-related filename stem |
| `0x00601570` | `…DevelopMent{81:c4}{8c:84}{83:48}Version{81:75}…{83:b5}FwVupInfo{81:c3}…` | `Version` and `FwVupInfo` in one record — a firmware-version structure name |
| `0x006020b9` | `EYEFI{80:83}Drive path is not specified{85:cb}…card. OS …` | an actual diagnostic message, sentence-cased |

`FwVupInfo` is the first *name* in this project's hands that describes where a firmware version
lives, and it bears directly on `F051` §4's open question. It is a name in a string table, not a
consumer: nothing here shows what reads it.

## 4. What it does not give, and one thing it rules out

**No code anchor.** Following a literal to its references was the plan; there is no literal. The
records are data in a table, and the table's own base offset is not yet located.

**The header-offset scan is spent.** Searching both analysed programs (24,216 instructions / 1,702
functions in the `0x00700000` carve; 192,043 / 10,455 in the main-app module) for instructions
naming `0x208`, `0x20c`, `0x210`, `0x214` or `0x218` returned 82 hits. The two most promising,
adjacent in `FUN_01bb188c`, are a generic sorted-list remove/insert: a count decremented at `+0x204`,
a function pointer called via `blx` from `+0x208` with the argument at `+0x20c`, list head at
`+0x200`. Those are fields of a list object, not a container header. **Disproved** as an anchor —
the same offsets are ordinary struct fields, so their presence proves nothing.

## 5. Retraction

Earlier in this session the region was described as a **"compressed token pool"**. That is
**Retracted**: no compression was observed. The records are plaintext with inline codes, and the
"garbage" that prompted the word was the codes plus ASCII read at the wrong alignment. The
practical correction is the same either way — no greppable literal — but the mechanism matters for
anyone who tries to decompress it.

## 6. Confidence

| Claim | Label |
|---|---|
| Messages are stored as `[code][attr][len][literal]` records | **Disproved** — `F056` §2: 0 of 135 bytes parse from the record's own start, and real scores below its own 2-byte shift. The fragments are real; the grammar is not |
| The updater's card path is a template beginning `A:\FWUP`, not a literal filename | **Confirmed** for the bytes; **Inferred** for the meaning |
| `\FAUPxxxx` uses `x` as a wildcard | **Inferred** from the shape; unverified against code |
| The region is a message/UI table, not updater logic | **Inferred** — sentence-cased diagnostics and UI names throughout |
| `FwVupInfo` names the structure holding the reported version | **Inferred** from co-location with `Version`; no consumer seen |
| The region is compressed | **Retracted** |
| Header offsets identify the container parser | **Disproved** — §4 |

## 7. Next

1. Locate the table's base and its stride, then find code that indexes it: a `bl` into a string
   renderer taking a record pointer is the anchor that a `grep` cannot provide.
2. `F053`'s discriminator has now been answered on the body (accepted), so the remaining question is
   the payload function — worth pursuing in code, not by more guessing.
