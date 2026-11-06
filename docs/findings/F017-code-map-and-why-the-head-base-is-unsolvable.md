# F017 — Where the code actually is, and why only one module's base is solvable

**Date:** 2026-11-06 · **Experiment:** 17 (static) · **Agent:** Lhan (01/05/06)
**Camera touched:** **no.** Static analysis of the official, publicly distributed
firmware image only. Nothing was connected, read, written or flashed. The camera was
not on the USB bus at any point during this work.

---

## Task

The board selected `other-bases` as the firmware workstream's next step, from
[F014](F014-main-module-load-base-solved.md)'s own next-action list: *"solve bases for
the other modules with the same tool — it needs no camera and no new approval."*

That action turned out to have an unexamined prerequisite, and finding it is most of
this report.

## Hypothesis

Stated before measuring: the payload contains several ARM modules; `fw-find-base.py`
is general, so pointing it at each one in turn yields each one's base, and F014's
limitation ("other modules in the 42.6 MiB payload remain unbased") closes.

**The hypothesis contained an assumption I had not noticed I was making: that "the
other modules" were known objects.** They were not. The container has no section
directory — `fw-unpack.py`'s header documents every header field, and there is no
module table. Nobody had ever located a second module. The plural in F014's own
limitation was an assumption, not an inventory.

So the real first question was *where is the code*, and the honest answer to
`other-bases` depends on it.

## Method

### 1. The scan I tried first, and why it is wrong in both directions

The obvious move is to scan for the anchor `fw-find-base.py` already relies on — the
`ldrls pc,[pc,Rm,lsl #2]` switch dispatch, encoding `0x979FF10m`. 720 matches, all
inside payload `0x00160000`–`0x00b00000`, and since the known module starts at
`0x00700000`, that nominated `0x00160000`–`0x00700000` as "module 2".

**That nomination was wrong, and the scan is unsound in both directions:**

- **False positives.** Of the 133 raw matches below `0x00700000`, `fw-find-base.py`'s
  structural validation accepted **3**. The other ~130 are data bytes that happen to
  encode that instruction.
- **False negatives, which is the worse failure.** The head code region
  (`0x40000`–`0xb0000`) contains **zero** jump tables, so this scan never saw it at
  all. Small early-boot code need not contain a single dense `switch`.

An absence in a derived scan is not an absence in the image — that is `D038`, and I
walked into it with a new instrument.

### 2. The measure actually used

Three ARM idioms that compiled code emits constantly and data emits rarely —
`push {..,lr}` (`e92d____`), `bx lr` (`e12fff1e`), `str r11,[sp,#-4]!` (`e52db004`) —
counted per 64 KiB bucket. Implemented as `tools/fw-code-map.py`, so the map is
reproducible rather than a transcript of ad-hoc commands.

The threshold (20 idioms per 64 KiB) is **a choice, not a measurement**, so the tool
tags any island resting on it `MARGINAL` instead of quietly counting it. Every island
a claim is made about below is 6×–18× above the cut.

## Results

### The code is 9% of the payload, and 30 MiB of it contains none

| region (payload offsets) | size | idioms/MiB | reading |
|---|---|---|---|
| `0x00040000`–`0x000b0000` | 0.25 MiB | 2168 / 5520 / 5520 | **head code, 3 islands** |
| `0x00160000`–`0x00700000` | 5.62 MiB | 136 | **data** — the refuted "module 2" |
| `0x00700000`–`0x00b00000` | 4.00 MiB | 2064–5951 | **main module** (base known) |
| `0x00b00000`–`0x01800000` | 13.00 MiB | **0** | data |
| `0x01800000`–end | 16.62 MiB | 0.3 | data |

**3.69 MiB of code in a 40.6 MiB payload (9.1%).** The 29.6 MiB tail contains
essentially zero ARM function idioms — 5 matches in 16.62 MiB, versus 10238 in the
main module's 4 MiB. So the bulk of a Fujifilm firmware image is resources, not code.

The "module 2" nomination is **refuted**: 136 idioms/MiB against the known module's
3815 is a data region, and the base solver agreed independently (below).

### There are exactly two code regions, not several

Head islands: `0x40000`–`0x60000`, `0x80000`–`0x90000`, `0xa0000`–`0xb0000`, separated
by 64–128 KiB runs containing **zero** idioms. The main module spans
`0x700000`–`0xb00000` with internal data gaps, consistent with F014's extent
(`~0x700048`–`0x00afc140`) and refining it: within that 4 MiB, the code-dense part is
~3.25 MiB.

### The base solver refused both non-main regions, and said so itself

Run against the refuted "module 2" carve (`0x160000`–`0x700000`):

```
usable tables : 3
peak / next-highest = 1/1 = 1.0x
anchor 1 (code, jump tables)       : 0x0094aa58
anchor 2 (data, function pointers) : 0x0094aa4c (1.4x chance)
two independent anchors agree      : NO
Anchors disagree. This is NOT a result. Do not quote a base from this run.
```

Run against the head module (`0x40000`–`0xb0000`):

```
usable tables : 0
VERDICT: no usable tables found. Nothing concluded.
```

Compare the known module: **1937 votes against 127 for the runner-up, 15.3×**, with the
independent data anchor agreeing exactly and collapsing to 0.0× at ±4 bytes.

The tool's guards worked. Neither run produced a number to be tempted by.

### Why the head module's base cannot be anchored — the measured reason

Not "the tool failed". The precondition both anchors share is **a population of
absolute pointers**, and the head module does not have one.

Aligned words bucketed by top byte, `0xEx` excluded (`0xEx` is the ARM *always*
condition code, so unconditional instructions otherwise drown the pointers):

| region | dominant buckets |
|---|---|
| main `0x700000`–`0x7b0000` | **`0x01......`: 6029** |
| main `0x860000`–`0xa30000` | **`0x01......`: 4041** |
| head island A | `0xff`:108, `0x00`:66 — no spike |
| head island B | `0x13`:196, `0x03`:127 — instruction encodings |
| head island C | `0x13`:196, `0x03`:127 — instruction encodings |

`0x01` is the top byte of the main module's own address space under base
`0x0193ffb8`. **The main module is saturated with absolute self-pointers; the head
module has none.** Both anchors need them, so neither can work here — a property of
the region, not of the method.

This is also what made the first data-anchor attempt on the head return candidates like
`0xe3452e9c` with peak/next = 1.0×: with no pointers present, it was differencing
`MOVT`/`MSR` *instruction encodings* against code offsets. Noise wearing plausible hex.

I am **not** claiming the head is position-independent code. That is the tidy
explanation and the evidence argues against it: PC-relative load density is
73–192/MiB in the head versus 96–165/MiB in the main module — comparable, not
elevated. Mechanism unknown.

### Two hypotheses formed and refuted in this same session

**"Head islands B and C are duplicate copies."** Their aggregate statistics are near
identical — 5520 idioms/MiB both, 192 PC-relative/MiB both, bucket counts 196/196,
127/127, 53/53. Direct byte comparison: **57.2% of bytes differ, starting at offset 0.
Disproved.** Opcode-class correlation is 40.2% at the same index, against 2.6% for an
unrelated code region and 18.8% for B against itself shifted — so they are *related*
kinds of code (Inferred), not copies.

I nearly reported a "byte-identical 9240-byte shared tail" as evidence of common
content. It is 9240 **zero** bytes — block padding to 64 KiB, carrying no information.

**"The three MARGINAL regions are pointer tables into the main module."** The profile
made this look strong: 612/674/730 words with top byte `0x01` in regions with almost no
code. Tested properly, it fails on arithmetic. The main module occupies 4 MiB of the
16 MiB `0x01` address space, so **~25% of any uniformly distributed `0x01` words would
land inside it by luck.** Observed: **18%, 19%, 22% — at or below chance.** Landing on
a function prologue: 2.5–3.1% against a 1.21% chance level, ~2.3× on ~110–160 samples,
which is too thin to carry a claim. **Not supported.** What those words are is
unexplained, and recorded as unexplained.

## Evidence

- `tools/fw-code-map.py` — the island map, reproducible, thresholds exposed
- `reverse-engineering/reports/code-island-map.txt` — this run's output
- `fw-find-base.py` runs against both non-main regions, verdicts quoted above verbatim
- Firmware payload sha256 `3d47f944…ce2665`, unchanged and matching `MANIFEST.sha256`

## Confidence

- Code occupies 3.69 MiB of 40.6 MiB; the 29.6 MiB tail holds no ARM code:
  **Observed** (threshold-dependent; the tail's count is 0–5, so no plausible
  threshold changes it)
- `0x00160000`–`0x00700000` is not a code module: **Observed**, two independent
  measures (idiom density 136/MiB; 3 usable tables with no peak)
- The head module's base is not solvable by either anchor on this image:
  **Confirmed** — the tool's own refusal is the claim, no inference step
- The reason is the absence of an absolute self-pointer population: **Observed**
- Head islands B and C are byte-level duplicates: **Disproved**
- B and C are related kinds of code: **Inferred** (40.2% vs 2.6% / 18.8% baselines)
- MARGINAL regions are main-module pointer tables: **Disproved** (at chance)
- Head module is position-independent: **Unknown**, and argued against

## Limitations

1. The 20-idioms threshold is a choice. The four `MARGINAL` islands are tagged, not
   trusted; they are not re-measured at other thresholds in this report.
2. The idiom measure detects *ARM32* code. A region of Thumb-2, a different ISA, or
   compressed code would read as data and be missed — the same false-negative class
   this report catches the jump-table scan committing. The 29.6 MiB tail is called
   "no ARM code", **not** "no code".
3. Island boundaries are 64 KiB-quantised, so each is accurate to ±64 KiB, not to a
   sentinel. `D037` wants both ends explained; these ends are threshold crossings.
4. `0xa90000`–`0xb00000` is tagged MARGINAL only because one bucket in it is weak; at
   3504 idioms/MiB overall it is plainly code. The tag is per-weakest-bucket and is
   conservative here.
5. Nothing here advances objective #1 or #2.

## Next action

1. **The head module needs a third anchor**, since both existing ones are structurally
   inapplicable. The candidate worth trying: an ARM exception vector table — eight
   words at a known architectural layout — which would fix the base without needing any
   pointer population. Not attempted.
2. Re-run the island map at thresholds 10 and 40 and keep only boundaries that do not
   move.
3. Identify what the 29.6 MiB of non-code payload is. It is 73% of the image and
   entirely uncharacterised; the film-simulation lookup data plausibly lives there,
   which would connect to Milestone 06.
4. **Report to the board that `other-bases` is answered in the negative** and that the
   firmware workstream has no further base-address work available to it. The honest
   recommendation is that this workstream has reached the end of what static analysis
   buys cheaply.
