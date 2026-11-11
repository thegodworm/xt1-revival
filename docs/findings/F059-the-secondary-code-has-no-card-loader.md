# F059 — The secondary code is real, but neither it nor the header-offset scan yields a card loader

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, third bite — the `0x000000` region
- **Status:** **negative result**, one instrument retired before it could produce a false positive.
  No camera contact. Carve: `reverse-engineering/firmware/carves/carve-0x00000000-0x00100000.bin`
  (git-ignored).
- **Headline:** the secondary code exists and is smaller and more scattered than the main module
  (exactly **747** function prologues in the first MiB), but it contains **no card or update
  strings at all**, its base is **unsolved** (no jump tables to anchor on), and the header-offset
  cluster scan that was meant to find the parser instead found **stack frames**.

## 1. Where the `747` prologues actually are

| bucket | prologues | ldr-pc | reading |
|---|---|---|---|
| `0x000000`–`0x03ffff` | 0 | 0 | zeros, `0xff`, `fd75ffdf`-style pattern bytes — **not** a vector table |
| `0x040000` | 100 | 29 | code |
| `0x050000` | 89 | 71 | code |
| `0x060000`–`0x07ffff` | 0 | ≤ 20 | data / gaps |
| `0x080000` | 279 | 292 | code |
| `0x0a0000` | 279 | 293 | code |
| `0x0b0000`–`0x0fffff` | 0 | ≤ 53 | data |

100 + 89 + 279 + 279 = **747**, so the figure quoted for "the secondary code" is this: two small
blocks around `0x040000`/`0x050000` and two around `0x080000`/`0x0a0000`, in the first MiB only.
The head of the region is **not** an ARM vector table — the first non-zero bytes are `ff ff ff ff`
then a repeating `df ff 75 fd` — so this image is not entered at offset 0.

## 2. No strings of interest, so the string route is closed before it starts

Scanning `0x000000..0x200000` for `FWUP`, `.DAT`, `UPDATE`, `CARD`, `A:\`, `SD`, `FAT`, `FONT`
returns **0** printable hits. Whatever a card loader in this region is called or does, it does not
name the card file in text, and the chain in `fw-strref.py` has nothing to anchor on here.

## 3. The base is unsolved, and this tool says so instead of guessing

`fw-find-base.py` over the 1 MiB carve: **0 usable jump tables**, verdict "nothing concluded". That
is the correct output — the main module's base was solved by jump-table-plus-prologue agreement
(`F014`), and this region has no indexed-PC switches to vote with. Without a base, absolute
pointers into `0x040000..` cannot be resolved, and the region cannot be searched for references to
the card-path pool.

## 4. The header-offset scan, and why its best answer was wrong

A card loader must read the container header, so instructions were counted whose immediate is one
of `{0x1F4, 0x204, 0x208, 0x20C, 0x210, 0x214, 0x218}`:

| filter | count |
|---|---|
| loose (`bits 27:26 = 01`, `P=1`, `Rn≠pc`) | 893 |
| of which `U=0` — i.e. **negative** offsets | **431** |
| strict (`cond=AL`, `U=1`, `B=0`, `W=0`, `Rn≠pc`) | 227 |

Clustering accesses within `0x400` and keeping windows that touch ≥3 distinct header offsets gave
16 loose clusters, and the two strongest — `0x998be4` and `0x9d46a4`, each touching **six or seven**
of the seven offsets with 23 accesses — looked like exactly the parser this hunt wanted.

They are not. Ghidra disassembles those windows as:

```
01bd8b9c  str r1,[r11,#-0x204]
01bd8ba0  str r2,[r11,#-0x208]
01bd8ba8  ldr r0,[r11,#-0x204]
```

**Negative stack-frame displacements.** A frame that reserves `0x204` bytes produces accesses to
`[r11,#-0x204]`, `[r11,#-0x208]`, … — which mirror the header offsets *by construction*. The loose
scan could not tell `+0x204` from `-0x204`, so it reported a stack frame as a DAT parser; 431 of 893
loose hits are negative for this reason.

Under the strict filter the clusters collapse to **7**, none touching more than four offsets:

| window | offsets |
|---|---|
| `0x753b4c` | `0x210`, `0x214`, `0x218` |
| `0x9718ec` | `0x204`, `0x208`, `0x20c` |
| `0xa9d5f4` | `0x204`, `0x214`, `0x218` |
| `0xaa50a8` | `0x208`, `0x20c`, `0x210` |
| `0xaa58c0` | `0x204`, `0x208`, `0x20c` |
| `0xaa5ed0` | `0x208`, `0x20c`, `0x210`, `0x214` |
| `0xae734c` | `0x208`, `0x210`, `0x214` |

These are **leads, not identifications**: `0x208`/`0x20C`/`0x210` are adjacent small integers that
any struct with an array at `0x200` would produce. None has been disassembled far enough to show a
file open.

## 5. Answer to the question asked

**Is the card-reading loader in the secondary code?** Not found, and this region is now a worse
candidate than it looked: no strings to identify it by, no base to follow pointers from, and code
clustered away from the region's head. The honest state is **Unknown**, with the secondary code
**characterised** (§1) rather than swept.

Cheap next steps, in order of cost:

1. Extend `fw-find-base.py` to a `0x000000..0x300000` carve — the jump tables may simply fall
   outside the 1 MiB block chosen here. Costs minutes and would make the region searchable.
2. Disassemble the strict clusters `0xaa5ed0` and `0xae734c` (the only ones touching `0x214`,
   the payload start) far enough to see whether a file handle appears in the same function.
3. Come at the update path from behaviour, which needs no addresses.

## 6. Confidence

- **Confirmed:** the 747-prologue census and its four blocks; **0** card/update strings in
  `0x000000..0x200000`; the first non-zero bytes are not a vector table; the two loose "parser"
  clusters are `[r11,#-0x…]` stack-frame accesses as decoded by Ghidra.
- **Disproved:** that the loose header-offset cluster scan identifies a header parser (it matches
  stack frames); that the secondary code names the card file in printable text.
- **Unknown:** the secondary region's load base; whether the card loader is in it at all.
- **Not claimed:** that the strict clusters are parsers. They are candidates for disassembly, and
  `0x208`/`0x20C`-shaped offsets are common enough that being listed here is not evidence.
