# F011 — `ISOMENU` and `ISODIAL` are in the *same* table, and that table is 407 slots, not 232

- **Date:** 2026-11-06
- **Milestone:** 07 (static analysis — no camera involved)
- **Status:** **RUN** — static analysis of the publicly distributed vendor update image.
  The camera was not touched and was not on the bus.
- **Artifacts:** `reverse-engineering/reports/ui-state-enum-407.tsv` (407 rows),
  `tools/fw-table-walk.py`
- **Headline:** Resolves F008 §5's last unverified claim — and resolves it as **wrong**.
  `ISOMENU` is index 10 and `ISODIAL` index 319 of **one** 407-slot enum, so F008's
  "`ISOMENU` sits among capture events, `ISODIAL` among settings" described a single
  table twice. **Also corrects F010's own measurement**: it reported 232 slots because
  its walk was truncated at index 174, 175 slots short of the start.

## Task

F010's next action #1, and D033's standing obligation: *"Bound the `ISOMENU` table the
same way, and re-examine F008 §5's claim about it."* Picked up because the camera is off
the bus with the Experiment 14 watcher armed, and this needs neither the camera nor an
approval.

## Hypothesis

Expected to bound a second, separate table at `0x82dab0` and find out whether F008's
characterisation of it as a capture-event table held. Expected F010's own 232-slot result
to stand, since it was recorded as Confirmed and directly measured.

Both expectations were wrong, and in the same direction.

## Method

Built `tools/fw-table-walk.py` — D033 in executable form, so bounding a table costs a
command rather than a session of hexdump reading. It measures stride from the anchor's
neighbours (requiring **both** directions to agree), walks outward while slots remain
valid name slots, and reports bounds, membership, trailer bytes and sentinels. It
interprets nothing.

**Before using it on a new table, it was run against F010's already-measured one.** That
regression is the only reason any of the following was caught.

### Three truncations of one table

| Walk | Slots | Reported start | Stopped by |
|---|---|---|---|
| F010 (by hand) | 232 | `WLANSEARCHING` `0x82ee06` | `0x20` trailer on `PHOTOBOOKRESETOK`, rejected by its predicate |
| `fw-table-walk.py` v1 | 131 | `WLANERROR` `0x82efc8` | `0x09` trailer — looked for **after** the NUL when it is **before** it |
| v2 | 391 | `SELFTIMERMODE` `0x82db64` | leading digit of `3D2RECSEQUENCE`, which the tool's own comment had anticipated and the regex did not allow |
| **v3** | **407** | **`RECSTART` `0x82d984`** | **`MAX` sentinel, then NUL fill — the data** |

The v1 bug is worth stating precisely because it is the same byte F010 could not explain.
The stray `0x09` sits **inside the name field**, between the last letter and the NUL — the
stored string is literally `"ISOAUTOSET\t"`. v1 took `field = raw[:raw.find(NUL)]`, which
therefore included the `0x09`, failed the name regex, and rejected the slot.

That also supplies the explanation F010 declined to offer for those three bytes: `0x09` is
**TAB**, and `0x20` is **space**. Fifteen slots carry a trailing space and six a trailing
tab. These read as stray whitespace in whatever source table generated the names — a
build artifact, not a flag. Offered as the leading explanation, not as established.

### Convergence, not a single measurement

Per D037, the extent was re-derived from three independent anchors inside the table:

```
ISOMENU  @ 0x82dab0  (index  10)  →  0x82d984 .. 0x830918, 407 slots
DRVMENU  @ 0x82dc18  (index  22)  →  0x82d984 .. 0x830918, 407 slots
ISODIAL  @ 0x82fee6  (index 319)  →  0x82d984 .. 0x830918, 407 slots
```

All three agree. `MAX` is the final slot at index 406; everything after `0x830936` is NUL
fill. The forward boundary is therefore data-determined, not predicate-determined.

The backward boundary is **weaker** and is labelled as such below: `RECSTART` at
`0x82d984` is preceded by structured non-name bytes (`0c 0c 0c 0c 0c 0c 00 ... 1e 0c 18
01 00 01 ...` at `0x82d950`–`0x82d983`), not by padding and not by a sentinel.

## Results

### 1. F008 §5's two tables are one table

F008 §5 wrote that `ISOMENU` sat among capture events and `ISODIAL` among settings, and
offered the contrast as the shape of a lead. They are indices **10** and **319** of the
same 407-slot array, 30-byte stride, single `MAX` terminator. There is no second table.
The apparent thematic contrast is just the enum's internal ordering: rec states early,
play states in the middle, Wi-Fi/PC states later, PictBridge and IrDA last.

F010 had already retracted the `ISODIAL` half. **This retracts the `ISOMENU` half, which
D033 had flagged unverified.** F008 §5 is now fully resolved and nothing of its lead
survives.

### 2. F010's measurement was 175 slots short, and its own arithmetic proves it

F010's start, `WLANSEARCHING` `0x82ee06`, is index **175** of the real table. 407 − 175 =
**232**, exactly F010's count. F010 placed `ISODIAL` at index 144; 175 + 144 = **319**,
exactly its absolute index. And the three `0x09` trailers F010 recorded as unexplained are
**precisely the subset of 21 trailers at index ≥ 175**:

```
21 trailers total:  15 × 0x20 (space),  6 × 0x09 (tab)
at index ≥ 175:      WLANNAMESET(189), ISOAUTOSET(321), SHUTTERCOUNTER(329)   ← F010's three
immediately before:  PHOTOBOOKRESETOK(174), trailer 0x20                      ← what stopped it
```

Every number in F010 is internally consistent with a table starting at index 175. Its
count, its indices and its anomaly list were all correct *relative to a start boundary
that was an artifact of its own walk predicate*. Self-consistency was no protection:
the whole frame was shifted.

F010's **membership-based interpretation survives** — rec/play/menu/display-state names,
`MAX`-terminated, generated — and is strengthened by the 175 recovered slots, which are
more state names of the same kind. What does not survive is the Confirmed extent.

### 3. The enum describes Fujifilm's product line, not this camera

The recovered front section makes this unmissable, and it is the most consequential
result here. Present in the X-T1's **own** 5.52 image:

| Name | Hardware or feature | On an X-T1? |
|---|---|---|
| `IRDASELECT`, `IRDACONNECT`, `IRDASENDRECV`, `IRDAOK`, `IRDAERR` | infrared transfer | **no IR port** |
| `DPSSTART` … `DPSCLEAR` (13 slots) | PictBridge direct print | no |
| `COPYOK`, `COPYMODE`, `COPYERROR`, `COPY_MENU` | card-to-card copy | single slot |
| `3D2RECSEQUENCE` | 3D shooting | no |
| `PETSEARCH`, `SELFTIMERLOVEMODE`, `SELFTIMERPERSONMODE`, `MANNERMODE` | FinePix compact features | no |

So membership proves the string is in the binary and nothing more. Recorded as **D038**,
with `IRDACONNECT` as the standing counter-example.

This **weakens F010's "map of hidden screens"** claim. `SHUTTERCOUNTER`, `FUNCLOCK` and
`OSDOFF*` remain worth chasing — `SHUTTERCOUNTER` independently so, since we have read a
shutter count over PTP — but their presence in this enum is much weaker support than F010
implied, because `IRDACONNECT` sits on identical footing with no hardware behind it.

### 4. A separate 116-slot table exists next door, and the walk separates them

Anchoring past the NUL gap finds `0x830adc .. 0x831856`, 116 slots, `CLOCKMARKON` …
`MAX`. A distinct table with its own sentinel. Worth stating because the obvious worry
about this method is that it merges adjacent same-stride tables: here it does not,
because the data separates them. Where data does not separate them, it would — which is
why D037 requires the stopping *cause* to be reported, not just the stop.

### 5. New names, flagged as leads only

Recovered in the front 175 slots, and relevant to the objectives:

- **`RECS1LOCKISO`** (index 4) — reads as "on S1 (shutter half-press), lock ISO".
- **`ISOMENU`** (10) and **`DRVMENU`** (22) — an ISO menu screen and a drive-mode menu
  screen, on a body where both are dial-only with no menu path.

The temptation is to read `ISOMENU`/`DRVMENU` as proof that a menu route to ISO and DRIVE
exists in this firmware and merely needs reaching. **D038 forbids that reading on this
evidence**, and `IRDACONNECT` is why: these names are in the shared namespace on exactly
the same footing as a feature whose hardware does not exist. Logging them as leads with
no weight attached, because the alternative is the F010 mistake with a new noun.

What would give them weight: a disassembled caller that dispatches to `ISOMENU` on this
build, or a reachable path to it. Both need Ghidra, still not installed.

## Evidence

- `reverse-engineering/reports/ui-state-enum-407.tsv` — 407 slots with payload offsets
  and trailer bytes, extraction parameters in the header
- `reverse-engineering/reports/ui-state-enum.tsv` — F010's 232-slot version, **kept** so
  the correction is auditable rather than overwritten
- `tools/fw-table-walk.py` — reproduces all of the above; the three truncations are
  recoverable from its git history
- Source image hash: `reverse-engineering/firmware/official/MANIFEST.sha256`

## Confidence

**Confirmed** — the table is a 407-slot, 30-byte-stride, `MAX`-terminated name array
whose last slot is `0x830918`, and `ISOMENU` (10) and `ISODIAL` (319) are both in it.
Three independent anchors converge; the forward end is a sentinel followed by NUL fill.
Directly measured, no interpretation.

**Observed** — the backward boundary at `RECSTART` `0x82d984`. It is bounded by non-name
structured bytes rather than by a sentinel or padding, so per D037 it cannot be called
Confirmed. If those bytes are themselves a short name-like array, the table could begin
earlier. Nothing downstream depends on this: `ISOMENU` is index 10 either way, and the
front-section membership that drives D038 does not move.

**Observed / strongly inferred** — that the enum is the UI display-state enum
(inherited from F010, membership-based, unchanged by this work).

**Inferred** — the `0x09`/`0x20` trailers are stray whitespace from the generating source.

**Retracted** — F008 §5's `ISOMENU` claim, and F010's 232-slot extent with its
`WLANSEARCHING` start and its 144 index for `ISODIAL` (the relative index was right; the
absolute one is 319).

**Weakened** — F010's "map of hidden screens" (point 2), per D038.

**Unknown, unchanged** — D010. Whether ISO is stored or derived is still untouched from
the firmware side. `ISOMENU` does not bear on it.

## Limitations

- No disassembly. Still an enum with no observed consumers. Ghidra remains uninstalled,
  and nothing here can become a usable lead without it.
- The backward boundary is unproven; see Confidence.
- Enum index order is assumed to match the values the firmware uses. Normal for generated
  arrays, unverified here. Inherited from F010.
- `fw-table-walk.py` locates named anchors by **substring** search, so `RECSTART` reports
  8 occurrences (7 of them inside `AUSG_REC_RECSTART_EVF_H` and similar) and the tool
  refuses the anchor. It refuses rather than guessing, which is the right failure, but it
  means some legitimate anchors must be given as offsets.
- **Nothing here advances objective #1 or #2.** Three retractions, two corrected
  findings, a reusable tool and a recording rule. Worth having; not progress on the
  camera.

## Next action

1. Apply `fw-table-walk.py` to the remaining generated tables **before** characterising
   any of them — including the 116-slot run at `0x830adc`.
2. Settle the backward boundary by decoding the structured bytes at `0x82d950`.
3. Ghidra. Every firmware-side lead now terminates in "needs a disassembler", and that is
   the binding constraint on this workstream, not analysis effort.
4. Audit the remaining F008 claims that rest on neighbour-reading, now that two of two
   examined have failed.
