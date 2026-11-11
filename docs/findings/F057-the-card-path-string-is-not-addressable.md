# F057 — The card-path string is data with no pointer to it, and the search that said so was blind

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, taken seriously for the first time
- **Status:** **negative result for the opener**, plus **two instruments retired**. No camera
  contact. Tool: `tools/fw-strref.py` (self-test passing).
- **Headline:** the `A:\FWUP` family is **not code** and **nothing absolute points at it**. The
  two methods previously used to look for references were incapable of finding one, so this had
  to be re-established with a chain that passes its own positive control. The code that opens the
  card file is **not located**, and the reason is now specific rather than a shrug.

## 1. The neighbourhood is data, and the payload has exactly one big code module

Function-prologue census per megabyte of de-obfuscated payload, and `ldr rd,[pc,#imm]` density in
the same buckets:

| bucket | prologues | ldr-pc | reading |
|---|---|---|---|
| `0x000000` | 747 | 751 | boot/secondary code |
| `0x100000`–`0x600000` | 39–221 each | 2.0k–3.2k | **not code** — sparse at every megabyte |
| `0x700000` | 2,770 | 4,700 | main module begins |
| `0x800000` | 5,616 | 1,823 | main module |
| `0x900000` | 6,757 | 2,585 | main module |
| `0xa00000` | 3,131 | 1,601 | main module |
| `0xb00000` and above | **0** | ≤ 891 | data, never code |

> **Qualified, 2026-11-11 (`F062` §2).** "Prologue" here means **ARM** prologue, and the image is
> **mixed ISA**: `0x5f0000..0x600000` has 8 ARM pushes and **37 Thumb ones**. So the figures below
> establish "no ARM prologues", not "no code". The region is still not shown to be code, but this
> census could not have shown it either way.

The important number is for the window this project has spent three passes on: **0 ARM prologues in
`0x5fc000..0x600000`**, 3 in `0x5f0000..0x5f4000`. Whatever the `A:\FWUP` records are, they are not
instructions and there is no code interleaved with them. `F056`'s "14,215 ARM prologues" belong to
the **LZSS-decoded** stream, not to this region in place — the two must not be conflated.

## 2. Both previous reference searches were blind, and the control proves it

`FindUpdatePath.java` and `RangeRefs.java` ask Ghidra for references **to** a data address. That
question has an answer only when the containing program is imported at its real base. For a region
whose base is unsolved, they return 0 whether references exist or not. `F055`'s "0 references" is
therefore **weaker than it reads**: it is consistent with the region being unreferenced *and* with
the instrument being unable to see.

The replacement search was also blind, and this is the part worth keeping:

| test | result | verdict |
|---|---|---|
| pc-relative `adr`/`ldr` whose **target is the string** | **2** hits in the main module — 4 MiB of code, 23,000 printable strings | **blind** |
| string → dword slot holding its vaddr → `ldr` whose target is that slot | sqlite control has **1 slot, 1 site**; every sqlite string probed behaves the same | **sound** |

ARM compilers do not put string addresses in instructions. They put them in a literal pool and load
the *address* from the pool, so the pc-relative target is the pool slot and never the string. A
search for string-landing instructions is structurally incapable of finding string references, and
it was used here as though it could. `fw-strref.py` now carries the sound chain and a self-test that
asserts both halves — that the control fires, and that the pc-relative route returns 0 for the same
string.

## 3. The base scan that was supposed to rescue this is INVALID, not negative

With the chain sound, the card-path anchors were queried under the shared-base assumption
(`vaddr = payload + 0x0123ffb8`, exact inside the main module, **Inferred** outside it): **0 slots
for all eight anchors** — record start, `A:\FWUP`, `1.DAT`, `\FAUPxxxx`, `UTPRINT.MRK`, and the two
addresses `FindUpdatePath` was pointed at.

To test whether the shared base even reaches that region, a scan over candidate bases was run. It
produced 49 bases with ≥2 anchors present, and its fine pass produced a **plateau**:

```
0x0163bda8  10/10 anchors
0x0163bce8  10/10 anchors
0x0163bcbc  10/10 anchors
0x0163bcb8  10/10 anchors
0x0163bcb4  10/10 anchors
```

A real base is a **point**: shifting it by four bytes must break the match. A plateau means the
dword values involved are dense — 2,228,820 distinct values across 10,632,235 words — so the test
satisfies itself by coincidence at neighbouring offsets. **INVALID.** No base is claimed, and the
`0 slots` of the previous paragraph is a statement about one assumed base, not about the image.

## 4. The anchor itself deserves less trust than it has been given

The strings around `A:\FWUP` are:

```
0x5fc794  UTPRINT.MRK
0x5fc727  -u -c 192.168.1.111 -p 5 ... K -t 90
0x5fc85d  BUFFER_FULL      0x5fc876 SIGNA      0x5fc884 DOUBLE
0x5fc709  \FAUPxxxx        0x5fc6e5 A:\FWUP     0x5fc6ef 1.DAT
```

`UTPRINT.MRK` and a command line carrying a print-server address are **DPS/printer** strings, and
`A:\FWUP` and `1.DAT` are *separate* printable runs with other bytes between them — not one
template. The `FWUP0005.DAT` name is `FWUP` + four digits + `.DAT`, and four digits is a model
number, so the real filename is plausibly assembled at run time from fragments rather than existing
as one string. **`F054`'s premise — that this record is the updater's filename — is downgraded from
Inferred to Unknown.** The records are real text; that they belong to the update path is not shown.

## 5. What is actually left to pull on

The update **screens** are in the main module, at payload `0x83017a..0x8302a6`
(`UPDATEYES`, `UPDATENO`, `UPDATEPROCESSING`, `UPDATERETRYING`, `UPDATEEND`, `UPDATEINITERROR`,
`UPDATEPOWERATTENTION`, `UPDATEACATTENTION`, `UPDATEACBATTERYATTENTION`, `UPDATECANCEL`). Their
vaddrs are `+ 0x0123ffb8`, inside a module whose base is **Confirmed**, so the sound chain can be
run on them without any new base work. One probed string (`UPDATERETRYING`, `0x83024c`) resolves to
a single slot at `0x6658f0` — and a single specific vaddr has a ~0.25 % chance of appearing by luck
in 10.6 M words, so that hit is **not yet evidence** of a pool.

That is the next object: the update *state machine* in the main module, reached by string, rather
than the card path reached by adjacency.

## 6. Confidence

- **Confirmed:** 0 function prologues in `0x5fc000..0x600000`; the payload's code is concentrated in
  `0x700000..0xa00000`; string references land via literal pools, not pc-relative instructions (the
  control fires for sqlite strings and returns 0 for the pc-relative route).
- **Disproved:** that a pc-relative search can find references to a pooled string; that the
  `0x5fc000` neighbourhood contains interleaved code.
- **Invalid:** the candidate-base scan (§3) — a plateau, so no base claim.
- **Downgraded:** `F054`'s identification of the `A:\FWUP` record as the updater's filename
  (Inferred → Unknown), because its neighbours are printer strings and the name fragments are
  separate runs.
- **Unknown:** whether the card path is addressed relatively, by index, or assembled at run time;
  where the file-open and header-read code is.
- **Not claimed:** that `F055` is wrong. Its §2 inspection of the 2,794 candidates stands on its own
  evidence. What changes is that its headline "nothing points into the coded region" is a statement
  about *searches that could not have seen a pointer* as much as about the region.
