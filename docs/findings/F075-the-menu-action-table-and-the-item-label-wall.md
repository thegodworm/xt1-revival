# F075 — The action-entry table around the proven patch site, and why IMAGE SIZE / IMAGE QUALITY could not be repointed

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — Route B, choosing the entry to repoint
- **Author:** agent
- **Status:** static + emulated, desk-only. Nothing flashed. No patch was produced this turn.
- **Headline:** The owner named **IMAGE SIZE** and **IMAGE QUALITY** as menu items they never use,
  which was to be the non-sacrificial repoint target. This turn mapped the code around the proven
  patch site and **could not establish which handler belongs to either item**, so no repoint was
  built. What it did establish: the proven ADV thunk sits in a **16-entry action list at
  `0x01c93fa0`**, and only two of those entries dispatch a UI slot (53 and 54). The other fourteen
  are direct state setters. The list is **not** the shooting menu's item table, and no label or
  property constant ties an entry to image size or quality.

## 1. Task

`F074` proved the mechanism: repointing one `bl` at `0x01adb588` from the ADV controller
(`0x01af07ec`) to the drive controller (`0x01aed690`) makes a reachable menu entry dispatch slot 22
(DRVMENU), verified in the emulator. That POC spends the ADV-filter entry, which the owner uses.
The owner's answer to "name a menu item you never use" was **image size and image quality** — both
never touched, always maximum quality plus RAW. This turn was to repoint one of those two and prove
it in the same emulator run.

## 2. Hypothesis

Before looking: that the 16 pointer entries immediately around `0x01adb580` are the menu's item
handlers for one screen, that each maps in order to a drawn label, and that image size/quality
would appear in that order with a recognisable property write (`0x5003`, `0xD018`). **Did not hold**
for the identification half.

## 3. Method

- Table and descriptor reads from `FWUP0005-payload-xor.bin` (decoded; `vaddr = offset + 0x0123ffb8`).
- `tools/fw-uistate-dispatch.py` for the literal `bl 0x01ac7f50` population (712 literal sites,
  reproducing `F068`).
- Emulation of every candidate thunk with `xt1emu.py` (ROM helpers stubbed `bx lr`), recording the
  dispatched slot and the return.
- Constant searches for the two property codes, in three forms: `movw #imm16`, 4-byte literal words,
  and the code that reads them (`movw #0x5003` = 0 hits; `movw #0xd018` = 2 hits; literal words = 0
  hits each).
- Label search for the two item names as ASCII, and for the option values they would show.

## 4. Results

### 4.1 The run around the patch site is an action list (Confirmed, emulated)

| entry | thunk | what it does under emulation | dispatch |
|---|---|---|---|
| 0 | `0x01adb510` | calls `0x01af0654` (slot-53 controller) | 1×53 |
| 1 | `0x01adb580` | calls `0x01af07ec` (slot-54 ADV controller) — **the proven patch site** | 1×54 |
| 2–15 | `0x01adb5f0` … `0x01adb900` | set `u16 [0x018bc38c+0x66]` to 9/8/8/8/1/0/0/0/2/6 and call UI helpers; entry 13 calls both controllers | none |

The fourteen non-dispatching entries are therefore **state setters** (a popup/menu state word at
`0x018bc38c+0x66`), not screen dispatches. Evidence: `trace-menu-actions-siblings.txt`.

### 4.2 The run is not a per-screen sub-table (Confirmed, static)

`T1`/`T2` for all 407 slots were compared against every run base in the region
(`0x1c93f44`, `…f74`, `…f8c`, `…fa0`, `…028`, `…064`, `…088`, `…110`, `…140`). Only
`T2[49] = 0x01c93f74` (CUSTOMWB) and `T2[51] = 0x01c93f8c` (CUSTOMSAVEOK) land inside it. So the
region **interleaves per-slot handler sub-tables with action lists**; it cannot be walked as one
table, and the 16-entry run is not any slot's descriptor-indexed handler set.

### 4.3 No label or property constant identifies image size/quality (Disproved as a shortcut)

- **Option value labels exist in plain ASCII** in the UI module: `FILM SIM.` `0x1a635bc`,
  `WHITE BALANCE` `0x1a63650`, `FINE` `0x1a63680`, `ADVANCED FILTER` `0x1a63804`, the ISO ladder at
  `0x1a63c0c`. These are **values**, drawn by the settings renderer around `0x0197e***`.
- **The two item names do not exist as literals.** The only `IMAGE SIZE` string in the image is
  `OBJECT TOTAL IMAGE SIZE` at `0x0156a2e0`, an updater/file diagnostic. `IMAGE QUALITY` is absent.
  This is consistent with `F054`/`F056`: item labels come from the tokenised message region
  (`0x14b7xxx`–`0x14d5xxx`), where `IMA`+code+`QUALITY` and `IMAGE`+code+`SIZ` fragments appear.
- **The property codes are not usable as an anchor.** `movw #0x5003` occurs **0 times** in the whole
  image and `0x00005003` occurs **0 times** as a word; `movw #0xd018` occurs twice — once in a
  capability probe (`0x01bde290`, which ORs a flag for `0xd00c`/`0xd018`/`0xd020`) and once in the
  property-change redraw switch (`0x01c606f0`, with `0x5001/0x5003`, `0x500c`, `0x5010` cases).
  Neither is a menu item action, and `F019` already records that the property-code table is not
  located.

## 5. What this means

The repoint mechanism is not in question — `F074` proves it, and this turn adds the exact
fingerprints of every sibling entry. What is missing is **attribution**: nothing yet connects a
handler to the *label the owner sees*. Building a patch on a guess would spend an entry whose
function I cannot name, which is worse than the ADV POC it would replace.

The owner's naming of image size/quality remains the right target; it just needs one more identifier
than this session had.

## 6. Evidence

- `reverse-engineering/emulation/trace-menu-actions-siblings.txt` — per-entry emulation, the run
  layout, and the T2 comparison.
- `reverse-engineering/emulation/trace-menu-repoint-poc.txt` — the unchanged proven patch
  (`0x01adb588`: `97 54 00 eb` → `40 48 00 eb`, dispatch 22).
- Constant and label scans are reproducible with the commands in §3; the negative results are
  counts, not impressions.

## 7. Limitations

- **The item→handler mapping is Unknown**, and that is the whole reason no patch was produced.
- Entry 1 still stops with `UC_ERR_INSN_INVALID` at `pc=0x010c036c` after dispatching 54 — the same
  behaviour `F074` recorded unpatched. It does not affect the patched result, which returns cleanly.
- The 16-entry run's *purpose* (which screen lists these actions) is **Inferred** from the call
  targets; no screen controller was traced to it this turn.
- Desk-only. `G3`/`F047` still gate any flash; nothing here changes that.

## 8. Next action

Two bounded ways to get attribution, in cost order:

1. **Find the REC-menu item table by following the menu screen controller.** Take the `RECMENU`
   screen's `T1` descriptor and `T2` sub-table, disassemble its handler, and read the item table it
   walks — the table should pair a message id with an action pointer, which turns §4.2's action
   lists into named items. This is the cheap version and it is desk-only.
2. **If that fails, time-box the message-id route**: decode the tokenised records around
   `0x14c24ad` (`IMA`+`QUALITY`) and `0x14d4d3e` (`IMAGE`+`SIZ`) far enough to recover their ids,
   then find the item table that references those ids.

Only after one of those lands does the `0x01adb588`-style rewrite move from the ADV POC to the
owner's own entry.
