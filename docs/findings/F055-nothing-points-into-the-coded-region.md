# F055 — Nothing points into the coded region, so the renderer is not reachable statically

- **Date:** 2026-11-11
- **Milestone:** rung 2 aftermath — tracing `F054`'s records back to code
- **Status:** **negative result.** No camera contact, read-only analysis. Scripts:
  `RangeRefs.java`, `ScalarScan.java` (both committed, both run).
- **Headline:** four independent tests failed to find any static address that reaches the coded
  blob holding `A:\FWUP` and the rest of `F054`'s text. There is no absolute pointer into it, no
  record pointer, no offset constant, and no natural boundary where a table would begin. The blob is
  therefore reached through a **runtime-computed base** — a resource loader — and the loader, not the
  renderer, is the next object to find.

## 1. The four tests, and what each returned

> **Correction, 2026-11-11 (`F057` §2).** Two of these four rows use a search that cannot see the
> thing it looks for. A Ghidra reference query to a data address returns 0 for any region whose
> program is loaded at the wrong base, and a hand-rolled pc-relative search never sees a pooled
> string at all, because ARM loads the *address* from a literal pool. `F057` re-ran the question
> with a chain that passes a positive control and got the same zeros, so the conclusion below
> survives — but it survives on `§2`'s inspection and on `F057`, not on the count of zeros here.

| test | method | result |
|---|---|---|
| References into the region | `RangeRefs.java 0x5f0000 0x620000` over the `0x00700000` carve (1,702 functions) | **0 references.** Ghidra sees no code pointing anywhere in the span |
| Pointers anywhere in the payload | every aligned dword compared against `[0x5f0000, 0x620000]` | 2,794 candidates, **all rejected** on inspection (§2) |
| Pointer to the record itself | dword search for `0x5fc6db` and `0x5fc6e2` | **0 hits** |
| Offset constants | `record − base` searched as `u16`/`u32` for six plausible bases | the same four `u16` offsets appear for **every** base — i.e. chance collisions, not a table |

## 2. Why the 2,794 candidates are not pointers

The six dwords that equal `0x5f0000` exactly look like this:

```
0x82027a  00 00 5f 00 | 00 00 00 00 00 00 00 00 00 00 00 00 00 10 0c 01 00 04 00
0x87bf72  00 00 5f 00 | 00 00 01 00 00 00 01 00 00 00 1f 00 00 00 5f 00 00 00 00 00
```

`00 00 5f 00` is the third and fourth byte of a run of `xx 00 xx 00` 16-bit values, and the
surrounding words step through `0x5e`, `0x5f`, `0x60` — a packed table of small numbers, which is
what an image codec or sensor table looks like. The rest of the 2,794 are the same phenomenon at
other offsets (`5e 00 5f 00` reading as `0x005f005e`). **Not one is a pointer**, and none of the
sites is disassembled code: `DumpDisasm` around `0x00820200` and `0x0087bf00` printed **no
instructions at all** — those addresses are data inside the carve.

## 3. The region is not a discrete table

`F054` called it a message table. That word implied bounds, and no bounds exist:

| block | printable ASCII | bytes ≥ 0x80 | ARM-like words (top nibble `E`/`A`) |
|---|---|---|---|
| `0x580000` | 18.0 % | 51.4 % | — |
| `0x5f0000` | 21.8 % | 50.6 % | **9.7 %** |
| `0x600000` | 21.4 % | 50.1 % | 3.8 % |
| `0x640000` | 32.4 % | 40.4 % | — |
| `0x680000`-range | 16–17 % | ~55 % | — |

Two readings follow. First, the coded stream **runs straight through** `0x5f0000`: the bytes at
`0x5eff00` are the same kind of stream, extending backwards past the window `F054` happened to
choose. Second, **there is no hidden ARM code** in it: 9.7 % "ARM-like" at `0x5f0000` is *below*
the 12.5 % that random bytes produce (two of sixteen top nibbles), so the earlier impression of
instructions in the dump was coincidence at the same rate.

**Corrected scope for `F054`:** the records it decodes are real, but the container is a coded blob
that *contains* text, not a bounded message table with an addressable start.

## 4. The bit-7 test is not a discriminator

A decoder for a `≥0x80` coded stream must test bit 7, so `ScalarScan.java 0x80 0x7f` was run:

| program | instructions naming `0x80`/`0x7f` |
|---|---|
| `carve-0x00700000` (24,216 instructions) | 73, spread over ~27 functions |
| `module-0x0193ffb8-main-app` (192,043) | 517, one function alone accounting for 51 |

`0x80` is an ordinary immediate (halfword masks, buffer sizes), so this filter selects nothing.
**Disproved** as a way to find the decoder.

## 5. What this implies

Every static route to the renderer is now closed:

- a pointer to it — none exists (§1);
- an offset index into it — no such constant (§1);
- a boundary from which to enumerate records — none (§3);
- a distinctive immediate in the decoder — none (§4).

That leaves the blob being located by **arithmetic at run time**: a resource loader that takes a
chunk id, computes `base + offset` from a directory, and hands a pointer to a decoder. So the next
object is the **directory or the loader**, not the renderer, and the search has to start from the
code that reads a chunk table — a different shape of question, and one worth stating precisely
before spending another pass on it.

## 6. Confidence

| Claim | Label |
|---|---|
| No reference in the `0x00700000` carve targets `0x5f0000`–`0x620000` | **Observed** — `RangeRefs` returned 0 |
| No pointer to the `A:\FWUP` record exists in the payload | **Observed** — 0 dword hits for two candidate addresses |
| The 2,794 dword candidates are packed data, not addresses | **Confirmed** — byte context shown for the six exact matches; their sites are undisassembled data |
| The coded stream extends past `0x5f0000` in both directions | **Observed** — `0x5eff00` is the same format |
| There is no hidden ARM code in the region | **Inferred** — ARM-like fraction below the random-byte rate |
| The blob is reached via a runtime-computed base | **Inferred** — the remaining option once the four static routes are closed |
| A `0x80` immediate identifies the decoder | **Disproved** |

## 7. Next action

1. Find the **resource directory**: a table of chunk (id, offset, length) whose entries land on this
   blob. That is a data-shape question first — ascending offsets with plausible lengths — and only
   then a code question.
2. Only after the directory is found does "the renderer" become a well-posed target.
3. Nothing here changes the flashing position: `F053` stands (the field does not cover the header),
   and the payload function is still the open question.

## 8. Second attempt: there is no chunk base to compute

§7's action was carried out. It failed, and the reason it failed is worth more than the action.

| search | result |
|---|---|
| runs of 5 ascending `(offset, length)` pairs landing in `0x50xxxx`–`0x70xxxx` | **0 runs.** The only long aligned-value runs in the payload are *filler*: one address appears repeated several thousand times (`0x593000`), which is a memset region, not a directory |
| page-base immediates `0x580000`, `0x5fc000`, `0x600000`, `0x680000` in either code program | **0 instructions** name any of them |
| those page bases as dwords anywhere, located against `F017`'s code regions | `0x580000`: 84 total, 14 in code; `0x600000`: 348/9; `0x680000`: 318/12 — all inside tables of *sizes*, none in a literal pool. **`0x5fc000` occurs nowhere in the image at all** |

**The premise was wrong, and it was inherited from a word.** "Message table" in `F054` implied a
chunk with a base; `F017` had already recorded that the container carries **no section directory**,
and this extends the same fact to the message data. There is no chunk table, so there is no chunk
base, so a loader cannot be found by hunting for an offset that is never named anywhere.

**Consequence — the order of work changes.** A base only becomes a nameable number *after* the
blob's unit and boundaries are known. So the sequence is: settle what the encoding actually is
(record format, as `F054` proposed, or an LZ stream that merely looks like one) → establish the
blob's edges from that → only then is there a base to look for, and a loader that computes it.

This supersedes §7. The next action is the encoding, not the loader.

| claim | label |
|---|---|
| No `(offset, length)` chunk directory exists in the shape searched | **Observed** — 0 runs; the aligned-value runs are filler |
| No code names the message region's page bases | **Observed** — 0 instructions, both programs |
| There is no chunk base for a loader to compute | **Inferred** — from the two observations above plus `F017`'s absent section directory |
| A resource loader exists and can be found as the next step | **Retracted** — §7's premise; it needs the encoding first |
