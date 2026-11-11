# F062 — The image is mixed ISA, and the logger hunt that found it

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, sixth bite — the P2P consumer
- **Status:** **logger not found**; **a bigger result displaced it.** No camera contact. New tool:
  `reverse-engineering/ghidra/scripts/DisassembleRange.java` (range disassembly with a Thumb mode).
- **Headline:** following the one P2P slot that had a load site led nowhere — that site is data.
  Widening to Thumb found 6 of 132 candidates and none of them is code either. But the widening
  measured something that invalidates three earlier conclusions: **the image mixes ARM and Thumb**.
  The WiFi stack and sqlite are Thumb; the main application is ARM. Every "no prologues", "not
  code" and "no load site" figure in `F057`, `F059` and `F061` was produced by an **ARM-only** scan.

## 1. The consumer hunt, in order, with each step's verdict

| step | method | result | verdict |
|---|---|---|---|
| 1 | the one slot (`0x18ffa8`) with an ARM `ldr` site at `0x18f4e8` | function `0x189f64` | **not code** |
| 2 | ARM disassembly of `0x189f64` | `stmdb`, `add r11`, `mov`, `bl` — then `smlabb`, `eorhis`, `andpl` | decode collapses after 4 instructions |
| 3 | repo had no range disassembler, so `DisassembleRange.java` was written | 133 instructions "applied" | tool works, region still wrong |
| 4 | re-scan including Thumb `ldr rX,[pc,#imm8*4]` | **6 of 132** slots get a candidate | better, not conclusive |
| 5 | Thumb disassembly of the top candidate `0x1fb81e` | `push {r0,r1,r2,lr}` then `strh`, `lsl`, `udf`, and a 4-byte `pop {…,pc}` | **not code** |

Step 5 fails on an architectural detail worth recording: `pop {r1,…,pc}` as a **32-bit** encoding is
**Thumb-2**, and this core is **ARMv5T**, which has no Thumb-2. Ghidra printed it as one 4-byte
instruction, i.e. the decode is not trustworthy there either. A byte pattern that starts with
`0xB5` is a Thumb prologue *shape*, and in a data region it occurs constantly.

**Conclusion:** 0 verified consumers of the P2P string pointers. The sites found are data matching
instruction encodings, in both ISAs.

## 2. What the hunt exposed: per-region ISA census

Counting 16-bit `push {..,lr}` (`0xB5xx`) against 32-bit `push {..,lr}` (`0xE92Dxxxx`):

| region | ARM push | Thumb push | ISA |
|---|---|---|---|
| `0x040000` | 86 | 0 | **ARM** |
| `0x080000` | 186 | 1 | **ARM** |
| `0x180000` | 2 | **69** | **Thumb** |
| `0x1c0000` | 13 | **97** | **Thumb** |
| `0x500000` | 17 | **81** | **Thumb** |
| `0x5f0000` | 8 | **37** | **Thumb-leaning** |
| `0x700000` | **231** | 10 | **ARM** (main app) |
| `0x800000` | **182** | 10 | **ARM** |
| `0xa00000` | **736** | 19 | **ARM** |
| `0xa80000` | 151 | **495** | **Thumb** (sqlite) |

So the `0x000000`–`0x6FFFFF` region is not one ISA: its head (`0x040000`, `0x080000`) is ARM and the
WiFi/P2P body from `0x180000` is Thumb. The main application is ARM throughout, with **sqlite
compiled Thumb** inside it.

## 3. Three earlier conclusions that this invalidates or qualifies

1. **`F057` §1 / `F059` §1 — "0 prologues, therefore data."** The card-path window
   `0x5f0000..0x600000` has 8 ARM pushes but **37 Thumb pushes**. "No ARM prologue" does not
   establish "no code". The region is still not *established* as code, but the claim was made with
   an instrument blind to half the image's code.
2. **`F061` §4 — "119/120 slots have no load site, therefore a table walker."** Under an
   ARM-only scan that figure is an artefact of the scan. Including Thumb it is 126/132 still
   without a consumer, so the *observation* survives — but the mechanism story does not:
   `F061`'s own data shows the largest run of adjacent slots is **3 entries**, and **no dword
   points at that run**, so there is no table to walk. The correction is in `F061`.
3. **`F061` §2's region map** is unaffected: it is built from pointer *values*, which do not care
   what ISA wrote them. That is now the one result in this series that does not depend on the
   decoder being right.

## 4. What this says about "what consumes the P2P strings"

Nothing verified. The two candidate mechanisms that remain, both consistent with 126/132 slots
having no pc-relative consumer:

- ~~the pointer table is **copied/relocated at boot** and consumers index the copy~~ — **not
  supported**; `F063` searched three signatures of a boot copy and found none, and a linear image
  needs no pointer relocation at all, or
- the slots are **not a message table at all** but individual `const char *` globals initialised
  from a data section, consumed through a **base loaded once and indexed** (no per-entry site).

Distinguishing them needs the loader that copies data at startup, not more string scanning. That is
a different object from the one this hunt started with, and it is where I would go next.

## 5. Confidence

- **Confirmed:** the per-region ARM/Thumb census (§2); that `0x189f64` and `0x1fb81e` disassemble to
  nonsense in their own ISA and are therefore not code; that `DisassembleRange.java` applies and
  produces instructions (133 and 368 respectively) so the empty result is not a tooling failure.
- **Disproved:** that the one ARM `ldr` site identifies a P2P consumer; that a `0xB5xx` byte
  pattern in this image is evidence of a Thumb function.
- **Qualified:** every ARM-only census in `F057`, `F059` and `F061` — see §3.
- **Unknown:** what consumes the P2P string pointers; where the startup relocation/loader is.
- **Not claimed:** that the mixed-ISA discovery explains the card-path zeros. Those zero *slots*
  were always ISA-independent, because they count pointer values, not code.
