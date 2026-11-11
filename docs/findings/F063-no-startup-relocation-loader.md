# F063 — There is no startup relocation of pointer tables, and a linear image would not need one

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, seventh bite — the startup loader
- **Status:** **negative.** No camera contact. Read-only static analysis.
- **Headline:** three independent signatures of a boot-time pointer-table copy all came back empty,
  and one of them is **Invalid** rather than negative. Combined with `F060` (one linear space,
  uniform delta) there is a structural reason to expect this: **an image whose pointers are already
  correct in place needs no relocation.** The surviving explanation for 126/132 string slots having
  no per-entry consumer is **base register plus index**, not a copied table.

## 1. What was searched, and what each returned

| test | method | result | verdict |
|---|---|---|---|
| copy loops | `ldmia rN!,{r4-r7}` within 64 B of `stmia rM!,{r4-r7}`, ARM 32-bit masks and Thumb 16-bit masks | **69,914** candidates; top regions all Thumb (`0x390000` 1231, `0x3d0000` 1231) | **Invalid** |
| copied pointer tables | hash 128-byte blocks at 32-byte stride; keep duplicate pairs containing ≥3 dwords that are string vaddrs | 644,315 duplicate blocks, **0** with ≥3 string pointers | **no evidence** (see §2) |
| copy descriptors | `(src, dst, len)` triples where src or dst lands in a slot region and `0x100 ≤ len ≤ 0x200000` | **2**, both nonsense: `src 0x01740174 == dst 0x01740174`, and `len 0x100138` | **no descriptors** |

The copy-loop count is the tell that the instrument is bad: a `0xC8xx`/`0xC0xx` halfword pair is
not rare in data, so 69,914 "copy loops" over a 42 MB image is a noise floor, not a population. The
one thing this row establishes is that it cannot be used to find the loader.

## 2. Why the duplicate test is evidence, and how far it goes

A boot copy that relocated pointers would leave the **same pointer-bearing block twice**: once as
the source image and once as the copy. Across 644,315 duplicate 128-byte blocks, **not one**
contains three or more string vaddrs. Duplication is common in this image (erased flash, repeated
padding, repeated tables), so the test had every chance to fire on a copied pointer table and did
not.

**Limit, stated rather than discovered later:** blocks were compared only within the same
32-byte stride class, so a copy **shifted by a non-multiple of 32 bytes** would not be paired. The
result therefore rules out alignment-preserving copies, which is what a word-aligned pointer table
copy would be — but it is not an absolute proof that no shifted duplicate exists.

## 3. The structural argument, which matters more than the scans

`F060` established a single linear address space: `vaddr = payload_offset + 0x0123ffb8` holds
image-wide, with 208 cross-region pointers against ≈51 expected by chance. In an image whose
pointers are already absolute and correct **in place**, a relocation pass has nothing to fix. A copy
to a *different* runtime address would make copied pointers wrong, and the 208 cross-region
pointers show no such divergence — their targets resolve exactly.

So the hypothesis inherited from `F062` §4 — "the table is copied/relocated at boot, so consumers
index the copy" — is **not supported**, and is unlikely on this evidence.

## 4. What survives, and what it predicts

The other mechanism in `F062` §4 stands: a consumer that **loads a base address once and indexes
it** leaves no per-entry `ldr` site, needs no copy, and is consistent with everything measured. It
predicts a specific, findable shape:

```
ldr  rB, [pc, #imm]        ; base of a pointer table  (target = a slot or its run)
add  rA, rB, rI, lsl #2    ; index by 4
ldr  rA, [rA]              ; the string
```

Finding *that* is a different search from every one tried so far — it looks for a **scaled index**
rather than for a reference to a particular string — and it does not depend on the ISA census being
complete, only on the load-and-scale idiom existing in either encoding.

> **Followed up, 2026-11-11 (`F064`).** The search was run and returned **0 verified instances**:
> of 8 loose matches, one is a multiply-by-9 arithmetic idiom and one is data whose "table" is
> packed ASCII. The prediction above therefore remains a hypothesis, not a mechanism established
> here.

## 5. Confidence

- **Confirmed:** the three result counts (69,914 / 644,315 / 2), and that the two descriptor
  candidates are not descriptors.
- **Invalid:** the copy-loop detector as a way to find the loader.
- **Not supported:** that pointer tables are copied or relocated at startup.
- **Inferred:** that consumers use base-plus-index, from the conjunction of `F060` and the absence
  of duplicate pointer blocks.
- **Unknown:** where the indexing consumer is, and whether the P2P slots are a message table at all
  (`F062` retracted that reading).
- **Not claimed:** that no copy exists anywhere. §2's alignment limit is real, and the image is
  large enough that an unexamined mechanism remains possible.
