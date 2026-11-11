# F060 — The secondary base cannot be solved, but the image is one linear space, which is better

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, fourth bite — a base for `0x000000..0x300000`
- **Status:** base **not solved** (two methods, one Invalid); **the assumption underneath every
  earlier search is now supported by measurement**, which retires the "wrong arithmetic" caveat.
  No camera contact.
- **Headline:** there are **no jump tables** anywhere in the first 3 MiB, so `F014`'s method has
  nothing to vote with there, and the prologue-pointer substitute produces a plateau and is
  **Invalid**. But the same scan answers a more important question: **208 dwords outside the main
  module resolve to main-module string addresses under `delta = 0x0123ffb8`**, against ≈51 expected
  by chance. The whole payload is **one linear address space**, so `vaddr = payload_offset +
  0x0123ffb8` applies image-wide, and the zero hits for the card path under that delta are a real
  negative rather than a coordinate error.

## 1. The control came back exactly as required

Before touching the target, `fw-find-base.py` was run on `0x700000..0x8c0000`, where the answer is
already known (`F014`):

```
usable tables : 339
peak / next-highest = 1349/86 = 15.7x
two independent anchors agree : YES
vaddr of image byte 0 = 0x0193ffb8
```

15.7× separation on 339 tables and both anchors agreeing — the tool is not the problem.

## 2. The target has no jump tables at all

`0x000000..0x300000` (3 MiB, 919 prologues):

```
usable tables : 0
rejected 26 : no CMP bound-check on the same register
rejected  7 : no default branch between LDR and table
rejected  1 : entry count out of plausible range
VERDICT: no usable tables found. Nothing concluded.
```

"Nothing concluded" is the correct output and the reason this is a negative rather than a failure:
the region contains no indexed-PC switch idiom to anchor on.

## 3. The substitute anchor is Invalid, and here is the failure mode

Without jump tables, the prologue anchor was run standalone over a delta grid — count dwords whose
value lands on a function prologue, which is `F014`'s second anchor:

| pass | result |
|---|---|
| coarse, step `0x1000`, `delta < 0x02000000` | 385 deltas scoring ≥6 |
| fine, step `4`, ±`0x2000` around the leader | 4,090 deltas scoring ≥6, top 47 |

Chance expectation per delta was ≈0.1, so every one of these is far above chance — and that is the
point: with **320,007 distinct dword values in 3 MiB**, any delta satisfies many prologue matches.
A real base is a point (`F014`'s peak was 1349 against 86). A field of 4,090 candidates is a
**plateau**, exactly the artefact `F057` §3 caught in the base scan and `F059` §4 caught in the
header-offset clusters. **Invalid. No base is claimed.**

## 4. What the same data does establish: one linear space

The question the base was for is "what numbers do stored pointers hold". That can be tested without
solving any base, because the main module's base **is** known. Take every dword located *outside*
`0x700000..0xafd000` and ask whether its value equals `string_offset + 0x0123ffb8` for a string
inside the main module:

| quantity | value |
|---|---|
| main-module string starts (≥6 printable bytes) | 23,000 |
| dwords outside the main module | ≈ 9.6 M |
| expected by chance, `23000 × 9.6M / 2³²` | **≈ 51** |
| **observed** | **208** (4.1×) |

And the hits are *structured*, not scattered:

```
slot 0x167d24 -> 0x0a38e70  'P2P: Peer entered PIN on K'
slot 0x168020 -> 0x0a38858  'P2P: Pick best 5 GHz chann'
slot 0x1722f4 -> 0x0a398dc  'P2P: Too short Query Respo'
slot 0x180b58 -> 0x0a38388  'P2P: * Listen Channel: Reg'
slot 0x18ffa8 -> 0x0a38388  'P2P: * Listen Channel: Reg'
slot 0x190cd0 -> 0x0a38054  'P2P: Attribute %d length %'
```

The slots sit at payload `0x16xxxx`–`0x19xxxx`; every target lands in the **P2P/WiFi string block**
around `0xa38xxx`. That is a literal-pool table referencing a specific subsystem's strings, which
coincidence does not produce: 208 isotropic accidents could be anywhere in 23,000 strings × 42 MiB,
not aligned on one subsystem's message set.

**Therefore (Inferred, not Confirmed):** `vaddr = payload_offset + 0x0123ffb8` for the whole image.

## 5. Consequences, stated flatly

1. **The card-path zeros are real.** `F057` searched for `0x5fc6db`, `0x5fc6e2`, `0x5fc6ef`,
   `0x5fc709`, `0x5fc794` plus the record start under this delta and found **0** slots. If the space
   were per-module, that zero would have been an artefact. It is not: the delta is measured, so
   **nothing in the image holds an absolute pointer to those strings.** The update code must build
   the path, use an offset/index, or reach it at run time.
2. **The "wrong arithmetic" caveat is retired.** Every earlier search that used this delta — the
   string chain, the pool searches, the card-path query — was using the right numbers. What was
   wrong in earlier passes was the *search shape* (`F057` §2, `F055` §1's correction), not the base.
3. **The secondary region is the network stack, not a card loader.** Its own pools reference P2P
   strings from `0x16xxxx`–`0x19xxxx`, and its code blocks (`0x040000`, `0x080000`) sit beside a
   WiFi/P2P message set. A firmware-update reader living there is now **unlikely**, which is a
   stronger statement than `F059` could make.

## 6. Confidence

- **Confirmed:** the control solve (`0x0193ffb8`, 15.7×) and that `0x000000..0x300000` has no usable
  jump tables.
- **Invalid:** the standalone prologue-anchor grid — 4,090 candidate deltas, a plateau.
- **Inferred (strong):** one linear space with delta `0x0123ffb8` image-wide — 208 cross-region
  pointers vs ≈51 chance, clustered on one subsystem's strings.
- **Disproved:** that a per-module base difference explains the card-path zeros.
- **Unknown:** what opens the card file, still. But it is no longer hidden behind a coordinate
  question, and it is not in the network stack.
