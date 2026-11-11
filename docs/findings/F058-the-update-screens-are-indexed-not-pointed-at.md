# F058 — The update screens are enum names with no pointer, so the update machine is not string-reachable

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, second bite
- **Status:** **negative result**, and one more instrument rule learned. No camera contact. Tool
  `tools/fw-strref.py` used throughout; its self-test passes.
- **Headline:** the `UPDATE*` screens are entries in the UI-state enum, addressed **by index**, and
  **no dword anywhere in the image holds the table's base or any entry's address**. The single
  address in that window that *does* repeat leads to a **font/DPS token dispatcher**, not the
  updater. What the update path does with the card file therefore cannot be read off statically
  through strings, and is recorded as **Unknown** rather than guessed at.

## 1. The enum run, and why the chain returns zero

Walking 30-byte records around `0x83017a` gives a contiguous run:

```
0x830030 .. 0x830918   77 slots, stride 0x1e (30)
  first: FUNCLOCK          last: MAX
```

That is `F010`/`F011`'s UI display-state enum again — same stride, `MAX`-terminated — so the update
screens are **state names**, not strings the update code passes to a file API. The chain applied to
the five anchors:

| anchor | payload | slots | sites |
|---|---|---|---|
| `UPDATEPOWERATTENTION` | `0x830210` | 0 | 0 |
| `UPDATEPROCESSING` | `0x83022e` | 0 | 0 |
| `UPDATERETRYING` | `0x83024c` | 1 | 0 |
| `UPDATEINITERROR` | `0x830288` | 0 | 0 |
| `UPDATEYES` | `0x8301f2` | 0 | 0 |
| run base / run end | `0x830030` / `0x830918` | 0 | 0 |

`UPDATERETRYING`'s single slot (`0x6658f0`) has **no load site**, and a specific 32-bit value turns
up by luck in 10.6 M words about 0.25 % of the time, so it is coincidence — as `F057` §5 predicted
before the run.

## 2. Everything pointing into the enum window: 13 values, 12 unique

| value | payload | count | what is there |
|---|---|---|---|
| `0x01a6d768` | `0x82d7b0` | **2** | a 16-byte-record table (`FONT`, `SIZE`, `CHARS`, …) |
| `0x01a70402` | `0x83044a` | 1 | `DPSPRINTERPRECEDENCE` |
| `0x01a70204` | `0x83024c` | 1 | `UPDATERETRYING` — the coincidence above |
| others | — | 1 each | single-word accidents |

The only repeated address is the font table. Its two loaders are payload `0x70db30` and `0x70e6e4`,
and only one of them is code.

## 3. The font/DPS table, examined because it fired

`0x82d7b0` is 16-byte records, each `{name pointer, reversed name + length, length as u32}`:

```
0x82d7b0  -> <FONT>   'TNOF' 4      0x82db00  -> <COMMENT>  'MMOC' 7
0x82d7c0  -> <SIZE>   'EZIS' 4      0x82d880  -> <METRICSSET> 'RTEM' 10
0x82d7d0  -> <CHARS>  'RAHC' 5      0x82d8b0  -> <FONTBOUNDINGBOX> …
0x82d7e0  -> <BITMAP> 'MTIB' 6      0x82d8c0  -> <STARTPROPERTIES> …
```

followed by colour temperatures (`7700K` … `2700K`) and then the enum itself at `0x82d984`
(`RECSTART`). So the region `F054` called a message table and `F010` called a UI enum are the same
body of data, and it starts with a **BDF font keyword table**.

The function that loads it (payload `0x70e6e4`, real: Ghidra disassembles it from `0x0194e69c`) is a
**token dispatcher**:

- copies bytes from an input string into `[r0+0x40]` until a `0x20` space (`F058` §3, body at
  `0x0194e6d0`–`0x0194e6ec`);
- compares the 4-byte token against two pointers holding `"2.2"` and `"2.1"` (pool slots
  `0x0194f6f0`/`0x0194f6f4`), returning bytes `0x21`/`0x22`;
- binary-searches the table by **token length** (`add r5,r7,r8` / `asr #1` / `add r0,r10,r5,lsl #4`
  — `r5*16` into the table, compare `[entry+8]`), then dispatches:

```
0194e8a0  cmp r12,#0x15
0194e8a4  ldrls pc,[pc,r12,lsl #0x2]    -> 22 cases
```

A length-keyed token lookup that answers with `"2.2"`/`"2.1"` and ships a 22-way jump table is a
**font/protocol parser**, not a firmware-update state machine. The update screens appeared in the
same data window only because the enum sits immediately after the font table.

## 4. Instrument rule learned: a slot is not proof of code

Of the two "loaders" §2 reported, Ghidra disassembles **nothing at `0x0194dae8`**; the first
instruction after it is `0x0194dc7c`. That site is a data word that happens to match a
`ldr rd,[pc,#imm]` encoding — the same trap `F055` §2 caught for pointers, now for instructions.
`fw-strref.py` prints a reminder that the second hop must be confirmed by disassembly
(`DumpDisasm`), and `F057`/`F058` both use only confirmed sites.

## 5. What this answers, and what it does not

- **Answered:** the update screen names are indices into a UI enum. Nothing in the image holds their
  address or the table's base, so they cannot be followed to code, and the card-file question cannot
  be answered by walking from them.
- **Not answered:** what the updater does with the card file, or where the open/read/compare lives.
  This is the fourth static route that has terminated — string, adjacency, pointer-count, base scan —
  and all four terminate at the same wall: **the data region's addressing is not absolute in this
  image**.
- **Consequence for the plan:** the next attempt should come from the **behaviour** side — the body
  refuses our containers on demand, so the update path is reachable in time, not only by address —
  or from the boot/secondary code at `0x000000` (747 prologues), which is the other place a
  card-reading loader plausibly lives.

## 6. Confidence

- **Confirmed:** the 30-byte run `0x830030..0x830918` and its `MAX` terminator; the update names are
  entries in it; the `0x82d7b0` table's record layout and keyword set; that `0x0194e69c` is a real
  function with a length-keyed binary search and a 22-case jump table.
- **Observation-backed:** 13 dwords value into the enum window, 12 of them singletons; the only
  repeated value is the font table's address.
- **Invalid:** the `0x70db30` loader (`0x0194dae8` is not an instruction).
- **Unknown:** the updater's code, its file open, and what it reads from the card.
- **Not claimed:** that no code anywhere reaches the enum. A register-computed base is invisible to
  every scan used here, and this is the same limitation `F057` recorded.
