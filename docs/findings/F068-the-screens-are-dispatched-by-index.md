# F068 — The UI screens are referenced by slot index, not by name, and the dispatcher is located

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — and it reopens the dial-revival route the firmware
  workstream was retired from
- **Author:** agent (Opus 4.8)
- **Status:** static, desk-only. No camera contact.
- **Headline:** `0x01ac7f50` is a Ghidra-confirmed 252-byte function that takes a UI-state
  **slot number** in `r0` and indexes six parallel per-slot tables to run that screen.
  `DRVMENU` (slot 22) is dispatched from **15** literal call sites; `ISOMENU` (10) from 3.
  The 407-slot enum entries are reached by **integer index**, which is the addressing mode
  `F014` did not search — so `F014`'s "zero references" is **explained, not contradicted**,
  and the firmware route to the dead dials has a concrete target for the first time.

## 1. Task

The owner's objective is to make the dead drive-dial functions (`S`, `CL`, `CH`, `BKT`,
`Adv`, `Pano`), plus erase and album, reachable from the menu system. The firmware
workstream had been retired from that objective (`TASKS.md`, "Not in the queue on purpose")
because `F011`/`F014` found **zero code references** to `ISOMENU`, `DRVMENU`, `RECS1LOCKISO`,
`ISODIAL`, `ISOAUTOSET`, searched as absolute pointers and PC-relative `ADR` to the string
addresses. If nothing references a screen, there is nothing to re-bind. This finding asks
whether the screens are referenced some *other* way.

## 2. Hypothesis

Before looking: that the enum slots are dispatched by their **index**, not by the address of
their name string — a jump/dispatch table keyed on the slot number. If so, `F014`'s null is a
true statement about the wrong addressing mode, and the real reference population is a set of
`mov r0,#slot ; bl dispatcher` sites plus parallel per-slot tables. This was a guess; it held.

## 3. Method

Image: `reverse-engineering/firmware/official/module-0x0193ffb8-main-app.bin`
(sha256 `98b6191f…`), the main module relocated to its true base `0x0193ffb8` (`F014`, `D041`),
so every address below is a real virtual address.

1. `tools/fw-uistate-dispatch.py` (new, this finding): ranks `bl` targets by how many distinct
   in-range slot indices reach them as a literal `r0` (ARM `mov r0,#imm` **or** `movw r0,#imm16`,
   back-scanning ≤5 instructions, stopping at any branch or any other write to `r0`). A
   back-scan under-counts (register-computed indices are invisible) and does not over-attribute
   (a clobbered `r0` ends the scan) — same discipline as `D045`.
2. Ghidra **12.2**, headless, `-processor ARM:LE:32:v7`, `-noanalysis`, then
   `DisassembleRange.java 0x01ac7f50 0x01ac8560` (force-disassemble, follow flow) and
   `DumpDisasm.java`. Output saved to
   `reverse-engineering/ghidra/reports/fn-01ac7f50-dispatcher-v7.txt`.
   The processor is **v7, not v5t** — see §7.
3. The six table bases the dispatcher loads were read straight out of the module and their
   entries classified (code pointer / zero / small int).

Re-run:

```
python3 -I tools/fw-uistate-dispatch.py \
    reverse-engineering/firmware/official/module-0x0193ffb8-main-app.bin
```

## 4. Results

### The dispatcher, disassembled (Confirmed)

Ghidra v7 applied 389 instructions over the window and recognised `FUN_01ac7f50` as a
**252-byte function**. Its opening (verbatim from the dump):

```
01ac7f50  stmdb sp!,{r4,r5,r6,r7,r8,r9,r10,r11,lr}
01ac7f54  add   r11,sp,#0x20
01ac7f58  sub   sp,sp,#0xc
01ac7f5c  cpy   r5,r0                 ; r5 = slot index (saved)
01ac7f60  movw  r3,#0x38d0
01ac7f64  movt  r3,#0x1c9             ; r3 = 0x01c938d0   (T1)
01ac7f68  ldr   r6,[r3,r0,lsl #0x2]   ; r6 = T1[index]
01ac7f6c  movw  r3,#0x1dc0
01ac7f70  movt  r3,#0x1c9             ; r3 = 0x01c91dc0   (T2)
01ac7f74  ldr   r9,[r3,r0,lsl #0x2]   ; r9 = T2[index]
01ac7f78  movw  r3,#0x4ed0
01ac7f7c  movt  r3,#0x1c9             ; r3 = 0x01c94ed0   (T3)
01ac7f80  ldr   r3,[r3,r0,lsl #0x2]   ; r3 = T3[index]
...                                   ; T4/T5/T6 read as u16 at index*2
01ac7fb0  cmp   r6,#0x0               ; if T1[index]==0:
01ac7fb4  moveq r0,#0x0
01ac7fb8  beq   0x01ac8044            ;    return 0  (no screen)
...
01ac7fd8  ldrb  r3,[r6,r4,lsl #0x1]   ; walk the T1[index] descriptor
01ac7fdc  ldr   r3,[r9,r3,lsl #0x2]   ; -> fn pointer from T2[index] sub-table
01ac7fe0  cmp   r3,#0x0
01ac7fec  blx   r3                    ; call the screen's handler
```

It is a **UI-state dispatcher**: given a slot number, it loads that slot's descriptor and
geometry from six parallel tables and executes the screen's handlers. (**Confirmed** for the
mechanism; the role of each individual table in §4-tables is **Inferred** from how the
dispatcher uses it.)

### The reference population the string search missed (Confirmed)

`0x01ac7f50` is called **721** times. **712** of those pass a literal slot index (95 distinct
indices); 9 compute it in a register. For the slots in the owner's request that route through
this dispatcher:

| slot | name | literal dispatch sites |
|---|---|---|
| 22 | `DRVMENU` | **15** |
| 54 | `ADVFILTER` | 7 |
| 53 | `CAFCONTINUOUS` | 7 |
| 10 | `ISOMENU` | 3 |
| 39 | `PANORAMASTART` | 2 |
| 0 | `RECSTART` | 8 |

So the screens `F014` reported as unreferenced are referenced 15, 7, 3… times — by index. The
two statements are compatible: `F014` searched for pointers **to the name string's address**;
these sites carry the **slot number** and never mention the string.

### The per-slot tables (T1 Confirmed populated; roles Inferred)

| table | base | 407 slots: content |
|---|---|---|
| T1 | `0x01c938d0` | 369 non-zero, **259 are in-module pointers** — the per-screen entry (see note) |
| T2 | `0x01c91dc0` | 401 non-zero, 113 in-module pointers — handler sub-table base the descriptor indexes |
| T3 | `0x01c94ed0` | 389 non-zero, 121 in-module pointers — second sub-table base |
| T4 | `0x018ed63c` | u16 per slot (geometry/count) — **below the module base**; needs the full image |
| T5 | `0x01c96ffc` | u16 per slot |
| T6 | `0x018bc38c` | u16 per slot — also below the module base |

`DRVMENU` (22) and `ISOMENU` (10) each have a **non-zero T1 entry** — a real screen, not a zero
slot. T1 entries are **heterogeneous**: some point to handler **code** (`DRVBKT` 257 →
`0x01ac9e6c`, a `push {r11,lr}` prologue; `MODE_SELECT` 261 → `0x01ad164c`, likewise), others to a
**descriptor byte-array** (`DRVMENU` 22 → `0x01c93674`, bytes `02 01 03 01 03 01 04 01…`) that the
dispatcher walks. So "259 in-module pointers" is confirmed; whether each targets code or descriptor
data is per-slot, not uniform. (`PLAYSTART` 96 is zero in T1, consistent with it routing through a
different dispatcher — see Limitations.)

## 5. What this changes

The firmware route to the dial revival was retired on the premise that the screens are
unreferenced. That premise is now **false as a general statement**: the drive/ISO/adv/pano/cont
cluster is dispatched by index, and both the dispatcher and the per-slot handler table are
located, disassembled, and in known-base territory. **Route B** (patch the binding — `FIRMWARE-MENUS.md`
§3) now has a concrete shape: a surviving control's input handler must be made to call
`0x01ac7f50` (or the relevant dispatcher) with the wanted slot, or a reachable menu's descriptor
(T1 entry) must be made to list the wanted child screen. This is a handful of words, not a new UI
framework — exactly the "smallest firmware change" Route B was described as.

It does **not** lower the flashing gates: `G3` (no recovery) and the `F047` brick prior stand
regardless. This is a desk result that makes a *patch* designable; whether it is ever flashed is
the owner's call under `D075`, and nothing here should be read as advice to flash.

## 6. Evidence

- `reverse-engineering/ghidra/reports/fn-01ac7f50-dispatcher-v7.txt` — the Ghidra v7 disassembly,
  389 instructions applied, `FUN_01ac7f50` = 252 bytes.
- `tools/fw-uistate-dispatch.py` — the ranker; reproduces the 721/712/95 counts and the per-slot
  site table above.
- `reverse-engineering/reports/ui-state-enum-407.tsv` — the slot→name map (`F011`).
- Table contents read from `module-0x0193ffb8-main-app.bin` at the six bases in §4.

## 7. A correction carried out of this finding — the core is ARMv6T2+, not v5t

`F013`/`F014` recorded the processor as `ARM:LE:32:v5t`, and the Ghidra project imported the main
module at v5t. This function uses `movw`/`movt` immediate pairs (`0x01ac7f60`:
`movw r3,#0x38d0` / `movt r3,#0x1c9`), which **do not exist before ARMv6T2** — on a strict v5t
core those encodings are undefined, and a v5t disassembly misreads them (my own first pass showed
them as `.word`). Loaded at `ARM:LE:32:v7`, Ghidra decodes them coherently and the whole function
resolves.

- **Confirmed:** the module executes `movw`/`movt`, so the core is **at least ARMv6T2**; the
  main module should be analysed at v7.
- **Not a retraction:** `F013`'s ARM32-little-endian result and `F014`'s base solve are unaffected
  (v5t is a subset of v7; the common instructions decoded correctly, which is why `F014` still found
  10,455 functions). What changes is that a v5t import **silently breaks** every function whose
  prologue loads a pointer via `movw/movt` — a re-analysis at v7 will recover those. The Ghidra
  README is updated in the same commit (`D048`).

## 8. Limitations

- **Implemented ≠ reachable (D038 still applies).** A non-zero T1 handler is far stronger evidence
  than a string in an enum, but it proves the screen is *built*, not that any **surviving** control
  can cause it to be dispatched on this body. The objective's real question — what input path emits
  index 22 without the dead drive dial — is **Unknown** and is the next action.
- **Erase and album go through a different dispatcher.** At `0x01ac7f50`, slots `ERASEMODE` (138),
  `DIRECTERASE` (131), `PLAYSTART` (96), `PLAYMODE` (97), `PLAYMENU` (231) and `MODE_SELECT` (261)
  have **0** literal sites. The ranker shows `PLAYSTART`/`DIRECTERASE` reaching `0x01d04e54`
  instead. So this finding covers the drive/ISO cluster; the playback/erase half of the request
  needs the same treatment applied to that second dispatcher. **Not yet done.**
- **The literal-site counts are a floor.** 9 calls here, and an unknown number at other
  dispatchers, pass the index in a register; the back-scan cannot see them. The 15 `DRVMENU` sites
  are a lower bound on how many places dispatch it.
- **Table roles T2–T6 are Inferred** from the dispatcher's use of them, not independently confirmed.
  Only T1-holds-in-module-pointers and the dispatcher mechanism are Confirmed.

## 9. Next action

Trace the callers of the 15 `DRVMENU` dispatch sites back to an **input/event handler** — the map
from a physical control (or a menu item's selection) to slot 22. That is the exact byte Route B
would patch, and it is the first time the project has had a nameable target for it. Camera-free,
Ghidra at v7. Second, run the same locator against `0x01d04e54` to cover erase/album.
