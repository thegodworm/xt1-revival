# F050 — The first injectable stub: a delay probe, and what it can actually prove

- **Date:** 2026-11-10 · **Milestone:** firmware, offline. **Camera touched: no.** **In no image yet.**
- **Artifact:** `reverse-engineering/patches/xt1-552/stub-delay.S` → 24 bytes, built and verified by
  `tools/fw-build-stub.py`, `sha256 edbc1134…`.
- **Headline:** the stub is built and machine-checked; whether it ever *runs* is the experiment, and
  its only output channel is time.

## 1. What it is

Six instructions at payload `0x009f9244` (runs at `0x01c391fc`, F049 §3):

```
0000  e92d4010  push {r4, lr}
0004  e3004000  movw r4, #0x0
0008  e3404200  movt r4, #0x200        -> r4 = 0x02000000
000c  e2544001  subs r4, r4, #0x1
0010  1afffffd  bne  0x0000000c
0014  e8bd8010  pop  {r4, pc}
```

No load, no store, no literal pool. That is the whole safety argument: a stub that never touches
memory cannot fault on an unmapped or read-only address, which is the one failure mode a first stub
must not have. `r4` is saved and restored, LR is saved so the return address survives, SP stays
8-byte aligned, and it returns to its caller instead of falling through into the 2 564 bytes of stock
code that follow.

## 2. Why a delay, and not a counter or a printout

Both obvious observables are unavailable:

- **Printing** needs `FIRM_RST_WRITE` and friends, which `xt1_552.h` leaves undefined because no
  printing primitive has been identified for this model. A stub that calls a guessed address is the
  thing SAFETY rule 3 forbids.
- **A counter** needs a writable RAM address, and none is known. A guessed store is exactly as
  dangerous as a guessed call, and unlike a call it corrupts state instead of merely crashing.

Time needs neither. One call costs `0x02000000` iterations at roughly 4 cycles each (1 for `subs`,
3 for a taken `bne`), so about 134 M cycles:

| core clock | one call |
|---|---|
| 100 MHz | 1.34 s |
| 200 MHz | 0.67 s |
| 400 MHz | 0.34 s |
| 800 MHz | 0.17 s |

**Inferred**, not measured: the core clock of the EXR Processor II is unknown, and a core with branch
prediction could run the loop in ~2 cycles per iteration, halving every number above. The honest
reading of the table is "tenths of a second if called once", not the exact figure.

## 3. How it is verified, and what that verification covers

`tools/fw-build-stub.py` does not trust a table of bytes typed by whoever typed the source. It
assembles with clang's ARM backend and then **decodes** every instruction with its own decoder,
comparing meaning (mnemonic, registers, immediates, branch target) against what the source claims. It
refuses the build if:

| check | why |
|---|---|
| any instruction outside the six reviewed forms | a hidden absolute branch or address would break under the load delta |
| any relocation in the object | the machine-level statement of "self-contained" |
| the object contains a second `push`, or does not end in `pop {.., pc}` | stack discipline |
| `pop` does not restore exactly `push`'s registers plus `pc`, or `lr` is not saved | the caller must survive |
| a modified register was not saved | same |
| a branch leaves the stub | that is an absolute transfer, which the delta breaks |
| size `>=` `FIRM_IMG_PROPS_MAX` | the patcher itself refuses at `MAX <= asm.length`, so an exact fit is rejected; this matches that rule rather than a looser one |
| the site's stock bytes are not the documented `e92d4800` prologue | a moved site must be refused, not described |

**Confirmed:** the bytes decode to the six instructions above, the object has no relocations, and the
stub is 24 bytes against a 2 560-byte cap. **Not verified:** that it executes, that the clock is what
the table assumes, or that the site is reached by a call instruction rather than a branch with a dead
LR.

### A trap worth recording

The container stores the payload XOR 0xFF (F048), so the site in the **file** reads `ffb7d216`, not
`e92d4800`. My first version of the builder recorded the stored form as "the bytes this replaces" —
which is true of the file and false of the code, and would have looked like the wrong address to
anyone comparing against the disassembly. The builder now records both and asserts the *plain* word
is the prologue before it will describe anything.

## 4. Reading the result

| observation | reading |
|---|---|
| boot slower by the table by a factor of the call count | the site is reached — the first real information about it |
| boot identical to stock | not reached by any hot path, which is the expected outcome for a function no static reference reaches (F049 §2) — or reached with a clock far from the assumption |
| body does not boot at all | something reached it without a call frame (bad LR/SP), i.e. the site is a jump target, not a function entry |

The first two outcomes are both useful and neither is a failure. The third is the bricked case the
owner accepted in D075, and the recovery is the 5.55 rollback image.

## 5. What it costs if the bet is wrong

`0x02000000` is a deliberate middle: long enough that one call is visible on a stopwatch, short enough
that a handful of calls is survivable. If the body takes tens of seconds to come up, the site is warm
and was called repeatedly — pull the battery and reflash the rollback image. Nothing in the stub
writes memory, so a reflash is a return to stock behaviour, not a repair.

## Confidence

- The bytes decode to exactly what the source claims: **Confirmed** (independent decoder, no
  relocations).
- No memory access at all: **Confirmed** by the instruction set; the only stack traffic is the
  push/pop pair.
- The site is the function F049 identified: **Confirmed** — the plain word is `e92d4800`, matching the
  prologue recorded there.
- One call costs 0.2–1.3 s: **Inferred** from an assumed 2–4 cycles per iteration and an unknown
  clock.
- That anything reaches the site: **Unknown**, and that is the point of running it.

## 6. The image, and the one thing about versions that bites

`tools/fw-repack.py --inject STUB --header xt1_552.h` places the stub through the same `apply()` that
every other edit uses, so the field moves by the delta rule rather than being recomputed (F048 §1), and
the stub's plain bytes are stored XOR 0xFF — writing them verbatim would install code nothing can
execute. It refuses an unaligned site, a partial instruction, a length the patcher would reject, a
window past the payload, and — the check that matters most — **any byte outside the stub window and
the field moving**. That last one caught a real bug in this very change: a version bump legitimately
moves `0x208`, and the collateral check initially called it a stray. It now permits version bytes only
when the value actually differs.

| | |
|---|---|
| image | `artifacts/5.53-stub/FWUP0005.DAT` |
| sha256 | `117fc5257a524431a39ee72e40442e5705734a39ff3ace9bf40ebdb439630761` |
| version | 5.53 |
| diff vs `5.53-version-only` | 24 offsets — the stub window and the 4-byte field |
| diff vs stock | 25 — those plus `0x208` |
| K | `0xf7336111`, preserved |

**Read the version ordering twice.** This image and `5.53-version-only` carry the *same* version, so
they are alternatives, not a sequence: once a body has installed 5.53 it will not reinstall 5.53.

```
5.52 stock  ->  5.53 container test  ->  5.54 + stub  ->  5.55 rollback
5.52 stock  ->  5.53 + stub          (skips the container test)
```

Every step is strictly above the one before it, so each is installable on a body that took the previous
step, and the rollback stays above all of them. The two 5.53 images are alternatives for the first step,
not a sequence.

| artifact | what it is | differs from |
|---|---|---|
| `5.53-version-only/` | container test: stock payload, version moved | stock, at `0x208` |
| `5.53-stub/` | 5.53 plus the probe | version-only, at the stub window and the field |
| `5.54-stub/` | the same probe at 5.54 | `5.53-stub`, at `0x208` |
| `5.55-stock-payload/` | rollback: stock payload, none of our code | stock, at `0x208` |

Hashes live in each directory's `MANIFEST.sha256`.

## Next action

Decide which 5.53 variant goes first (`docs/FIRST-FLASH.md` runs the procedure either way), then flash
it. The stub exists so that the container test has a successor that asks a real question, instead of
the next step being payload work with no instrument in it.
