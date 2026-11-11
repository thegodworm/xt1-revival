# F064 — The scaled-index idiom was searched and not found; both candidates are false positives

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, eighth bite — the last mechanism
- **Status:** **negative**, with two detector bugs found and named. No camera contact.
- **Headline:** searching for `base = pool; index*4; load` produced **8 candidates**, and both that
  were checked are wrong — one is a **multiply-by-9 arithmetic idiom** (`add r1,r1,r1,lsl #2`) inside
  a number parser, the other is **data**, and its "table" is packed ASCII rather than pointers.
  **Zero verified instances** of the idiom onto a string-pointer table. The consumer of the P2P
  strings is still **Unknown**, and the honest next step is a stricter version of this search, not
  another looser one.

## 1. What was searched

Three encodings of "load a table base, then index it by four":

```
ARM    ldr  rB,[pc,#imm]          ; base
       ldr  rA,[rB,rI,lsl #2]     ; indexed load          (mask 0x0FF00FF0 == 0x07900100)
       add  rA,rB,rI,lsl #2       ; or address arithmetic  (mask 0x0FE00010 == 0x00800000, shamt 2)
THUMB  ldr  rB,[pc,#imm8*4]
       lsl  rI,#2  +  ldr rA,[rB,rI]                      (0x0080 pattern, then 0x5800)
```

The scan required the pool slot's **value** to look like a table (≥4 string vaddrs within 0x80
bytes) before accepting a site, which is what was supposed to make it selective.

## 2. Candidate 1 — `0x70de3c`, and why the detector fired

Real code in the main module (ARM, base confirmed), containing:

```
0194def8  add r1,r1,r1, lsl #0x2      ; r1 <- r1*9
0194de88  cmp r2,#0x20                ; ' '
0194decc  cmp r1,#0x2d                ; '-'
0194de2c/34/3c  cmp r6,#0x8 / #0xa / #0x9
0194de28, 0194df20  bl 0x01a5a4bc     ; called twice
```

That is a **numeric parser**: sign handling on `'-'`, whitespace on `' '`, digit range checks, and
`x*9` as the digit-accumulation step. The detector matched `add rd,rn,rm,lsl #2` **without requiring
`rn ≠ rm` or that `rn` is the register the base was loaded into**, so "multiply by 9" looks exactly
like "base + index". **Bug 1.**

## 3. Candidate 2 — `0x21c1c4`, and why its table was not a table

The one candidate pointing into the P2P string region:

- the region `0x21c000..0x220000` has **1 ARM push and 3 Thumb pushes** per 64 KiB, and the nearest
  Thumb prologue is **3,800 bytes back** — it is not plausibly code;
- the "table" at `0xa382a0` holds `0xa7325, 0x5f703270, 0x69766564, 0x6e5f6563 …`, i.e. little-endian
  **ASCII** (`p2p_`, `device_name`…), not pointers.

The table test had an `or` term comparing `offset + DELTA` against the string-vaddr set — a
comparison between an offset and a virtual address, which is meaningless and admits text regions as
"tables". **Bug 2.**

## 4. Result, stated as narrowly as the evidence allows

| claim | label |
|---|---|
| 8 sites match the loose idiom | **Confirmed** (the count is reproducible from the masks above) |
| either checked candidate indexes a string-pointer table | **Disproved** ×2 |
| the idiom exists anywhere in this image | **Unknown** — zero verified instances, not zero instances |
| the P2P string consumer uses base+scaled-index | **Unknown**, unsupported by anything measured |

So the mechanism remains *plausible* — it needs no copy (`F063`) and leaves no per-entry site
(`F062`) — but this search did not demonstrate it, and I am not going to let a loose match count as
evidence in the same session that `F061`'s table-walker reading had to be retracted.

## 5. The stricter spec, for the next attempt

Any future pass must satisfy all three, or it will reproduce today's noise:

1. **`rn ≠ rm` and `rn` is the destination of the `ldr rB,[pc,#imm]`** — this alone kills the
   multiply-by-9 family.
2. **The base's *content* must be validated**: the 4-byte words at `base..base+n` must be string
   vaddrs (`string_offset + 0x0123ffb8`), checked as values, not by mapping the offset and comparing
   it to a vaddr set.
3. **The site must be disassembly-confirmed** in the right ISA (`DisassembleRange.java`), because
   data matches both the load and the index masks.

## 6. Confidence

- **Confirmed:** the 8 hits; the two candidate bodies quoted above; the ASCII-not-pointers content at
  `0xa382a0`.
- **Disproved:** that those two candidates are table indexers.
- **Unknown:** whether the idiom occurs at all; what consumes the P2P string pointers; whether those
  strings are a message table (`F062` retracted that).
- **Not claimed:** that the search space is exhausted. It is exhausted for *these* masks at *this*
  selectivity, which is a narrower statement and the only one the data supports.
