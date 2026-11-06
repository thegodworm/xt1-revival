# F014 — The main application's virtual load base is 0x0193ffb8, and absolute pointers now resolve

**Date:** 2026-11-06 · **Experiment:** 16 · **Agent:** Lhan (01/05/06)
**Camera touched:** **no.** Static analysis of the official firmware image only.
Nothing was connected, read, written or flashed.

---

## Task

[F013](F013-bootrom-captured-arm32-confirmed.md) closed the architecture question and
then named the next obstacle in the same breath: the carve is loaded in Ghidra at
base = its payload file offset, which is a **traceability convention, not the
firmware's real virtual base**. Under a wrong base, absolute pointers inside the image
point at unmapped memory, so the standard move — find a string, follow its references —
cannot work. Every [F011](F011-isomenu-same-table-407-slots.md) lead was parked behind
it.

Find the real base, or establish that it cannot be found from the image alone.

## Hypothesis

Stated before measuring: a raw binary with no headers, no symbols and no relocation
table usually forces the base to be *estimated* — pick the value that makes the most
pointers land somewhere plausible, and live with a soft answer. The expectation was a
best-fit with a confidence interval, not an exact value.

That expectation was wrong in the project's favour, for a specific structural reason
given below.

## Method

The image contains an **equation with one unknown**, and both of its measured terms are
already present. An ARM compiler emits a dense `switch` as:

```
    cmp     Rn, #N
    ldrls   pc, [pc, Rn, lsl #2]     <- indexed load into PC
    b       <default>                <- PC-RELATIVE: base-INDEPENDENT
    .word   target0 ... targetN      <- ABSOLUTE: base-DEPENDENT
```

The default branch is computable from the image alone. The table entries are absolute.
Compilers routinely aim unused table slots at that same default label, so whenever an
entry *is* the default case:

```
    base = entry_value - default_target_offset
```

No inference step — subtraction between two measured quantities. Each table that does
this votes once, independently of every other table.

Because entries that are *not* the default also vote, and vote wrong, the vote has a
peak plus a skirt of noise. Per **D039** a single anchor type is not a result, so a
second, structurally unrelated anchor was run: under the correct base, words that are
**function pointers land on function prologues**; under a base wrong by 4 or 8 bytes
they land mid-prologue, which is a different instruction. That test knows nothing about
jump tables.

Tool: `tools/fw-find-base.py`. One command reproduces every number below.

## Results

**base of the main ARM module = `0x0193ffb8` at payload offset `0x00700000`**

```
    vaddr = payload_offset + 0x0123ffb8
```

| anchor | kind | result |
|---|---|---|
| jump tables (code) | 560 tables scanned | `0x0193ffb8`, **1937 votes vs 127** for the runner-up = **15.3×** |
| function pointers (data) | 4518 hits | `0x0193ffb8`, **15.4× chance**; at ±4 bytes it collapses to **0.0×** |

Two independent anchors, two different kinds of evidence, same answer.

**A third corroboration, structural and free:** the carve's first 0x48 bytes are zero,
and the first non-zero word sits at offset `0x48`. Under the code-derived base,
`0x0193ffb8 + 0x48 = 0x01940000` — the padding ends exactly on a round address. Nothing
in the method aimed at that; it is a consequence.

### The mechanism, demonstrated rather than argued

Re-importing the module into Ghidra at `0x0193ffb8` (headless, 37 s analysis):

| | old carve, convention base | full module, real base |
|---|---|---|
| size | 1.25 MiB | 3.99 MiB (3.19×) |
| instructions | 24 216 | **192 043** (7.93×) |
| functions | 1 702 | **10 455** (6.14×) |
| byte coverage | 7.4 % | **18.4 %** |

Coverage per byte is **2.5× better**, which is the point: at the right base Ghidra can
follow absolute pointers to code it previously could not see.

And on the exact function F013 quoted, Ghidra now independently does what it could not
before:

```
  01940018  ldrls pc,[pc,r1,lsl #0x2]   -> 01940088     <- resolves the indexed jump
  0194001c  b 0x01940058
  [ 01940020..0194003c treated as DATA — the jump table ]
  01940040  cmp r0,#0x1
```

Two things to notice. The indexed jump now **resolves to a target**. And the table is
now classified as **data**; at the old base Ghidra had misparsed those eight words as
instructions. Both were decided by Ghidra's analyser, not asserted by us — and the five
distinct targets it found (`0x01940040/58/68/78/88`) are exactly the five predicted by
hand from the vote before Ghidra was ever run.

Pointers resolving to human-legible content, read out of literal pools in the module:

| from payload | resolves to | content |
|---|---|---|
| `0x007016f4` | `0x0082b3e0` | `DFShaper` |
| `0x0070dbf0` | `0x0082d7b0` | a tag table — `TNOF`, `EZIS` (little-endian `FONT`, `SIZE`) |
| `0x007f8f44`…`54` | `0x00831af4` +0x5c each | five consecutive pointers onto a constant 0x5c struct stride |

### Extent: the module is 3.2× larger than the region analysed so far

Tables agreeing with this base span payload `0x00700060`–`0x00ae1720`
(vaddr `0x01940018`–`0x01d216d8`). Content continues to `~0x00afc140`, where the first
64-byte zero run begins. So the module is roughly **4 MiB** — the 1.25 MiB carve behind
F013 and the earlier census covered about **31 %** of it.

### The F011 leads do not survive this

With references finally resolvable, all five were checked (`tools/fw-xref.py`,
artifact `reverse-engineering/reports/f011-leads-xref.txt`):

| slot | absolute refs | PC-relative ADR refs |
|---|---|---|
| `ISOMENU` | 0 | 0 |
| `DRVMENU` | 0 | 0 |
| `RECS1LOCKISO` | 0 | 0 |
| `ISODIAL` | 0 | 0 |
| `ISOAUTOSET` | 0 | 0 |

Both reference kinds were searched deliberately: an absolute-pointer search alone would
have turned a PC-relative reference into a false negative. Four raw ADR encoding matches
did appear — all four located *inside the name table itself*, i.e. data bytes matching
an instruction encoding by chance. The tool flags that rather than counting them.

This **weakens** the F011 leads considerably, and that direction is the honest one. It
is also consistent with what F010/F011 already concluded about this table being a
generated namespace shared across Fujifilm's line — with `IRDACONNECT` sitting in it on
identical footing on a body that has no infrared port.

## Evidence

- `reverse-engineering/reports/base-address-solve.txt` — full anchor output
- `reverse-engineering/reports/f011-leads-xref.txt` — all five lead searches
- `reverse-engineering/ghidra/reports/module-0x0193ffb8-main-app.txt` — the re-import
- `tools/fw-find-base.py`, `tools/fw-xref.py` — regenerate everything above
- `module-0x0193ffb8-main-app.bin`, sha256
  `98b6191f465a74896b2f83e8a72b584b91a88db02e5aeae8161cee44c4186190` (not committed,
  per SAFETY rule 8's practice in this repo; hash in MANIFEST)

## Confidence

- Base `= 0x0193ffb8`: **Confirmed.** Two independent anchor types at 15.3× and 15.4×
  separation, a structural corroboration nothing aimed at, and a mechanism-level
  demonstration — Ghidra's own analyser resolving indexed jumps and reclassifying the
  tables as data, matching a hand prediction made first.
- Module is ARM32 across its full 4 MiB: **Observed**, upgraded from F013's
  single-carve result — 10 455 functions now span the whole region rather than 31 % of it.
- Module extent `~0x700048`–`0x00afc140`: **Observed.** Lower bound from table
  agreement, upper bound from where content stops.
- `ISOMENU` / `DRVMENU` / `RECS1LOCKISO` / `ISODIAL` / `ISOAUTOSET` unreferenced:
  **Observed**, with the limits below. Not "Disproved as leads" — see limitations.

## Limitations

1. **"No references" means "none from code whose base is known."** Only the main ARM
   module's base is solved. A pointer to these names from a *different* module would be
   stored relative to that module's base and would hold a different numeric value, so
   the search cannot match it. Other modules in the 42.6 MiB payload remain unbased.
2. **Runtime-computed addresses are invisible to static search** — a table base held in
   a register, arriving as an argument, or indexed arithmetically. A negative here is
   evidence, not proof.
3. **18.4 % byte coverage is a floor, not a score.** In a raw binary with no symbols the
   analyser only works outward from entry points it can find itself.
4. **The Ghidra log carries decompiler warnings** (`Unable to resolve constructor`) at
   assorted addresses — regions where instruction decoding failed. Consistent with
   interleaved data, and possibly with Thumb code. Not investigated; recorded so it is
   not later presented as a discovery.
5. The upper bound of the module comes from a zero run, which is weaker than a sentinel.
   **D037** applies: the extent is reported with what stopped the walk at each end.

## Next action

1. The F011 leads are weakened but the *question* is not closed — attack it from the
   other side. `FUJI_ReleaseMode 0xD201` enumerates exactly **one** legal value on this
   body ([F005](F005-iso-write-confirmed.md)); the code that builds that enumeration is
   now in addressable, disassembled territory. That is the DRIVE objective's real lead,
   and the operator already chose firmware-RE as DRIVE's route.
2. Solve bases for the other modules with the same tool — it needs no camera and no new
   method.
3. Supersedes the "expect the base address to be the next blocker" warning in `TASKS.md`.

The base-address blocker named at the end of F013 is resolved. It was the shortest-lived
blocker in this project, and the only one so far that the image answered by itself.
