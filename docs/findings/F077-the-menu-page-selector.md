# F077 — The menu page selector: id word, page index, and the slot it dispatches

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — the menu framework, toward attributing a repoint target (`F075` §8)
- **Author:** agent
- **Status:** static + emulated, desk-only. Nothing flashed. **Attribution still not complete.**
- **Headline:** The menu screens' `T1` entries are **thunks**, and they write a *page-id word* at
  `0x018bc38c+0x6e` — **2** SETUP, **3** EXFUNC, **4** RECQMENU, **5** RECMENU. The page state
  machine (`0x1af0bb0`, and `0x1af2e5c` for the other chain) reads the input context at
  `0x018bb99c`, writes a **page index** to `0x018ed63c+0x72`, and dispatches **slot 57 (`0x39`)** —
  or **slot 81 (`0x51`)** from the EXFUNC chain. Both were executed in the emulator: clean returns,
  zero peripheral pages. The item list is therefore reached *through those two words*, not through a
  table base — which is why the direct base/pointer searches in `F075` came back empty.

## 1. What the T1 menu entries actually are (Confirmed, disassembly)

| slot | name | T1 | body |
|---|---|---|---|
| 229 | `RECMENU` | `0x01adca58` | `mov r2,#5; strh r2,[0x18bc38c+0x6e]; return 0` |
| 238 | `RECQMENU` | `0x01adcbb0` | `bl 0x1af0bb0; if (r0==0) {page-id 4; bl 0x1b06028}` |
| 235 | `SETUP` | `0x01adcb08` | `bl 0x1af0bb0; if (r0==0) page-id 2` |
| 236 | `EXFUNC` | `0x01adcb44` | `bl 0x1af2e5c; if (r0==0) page-id 3` |

The word at `+0x6e` is **not** the `+0x66` word the `F075` action entries write: those are two
different state fields in the same UI object, and conflating them would make any future patch
argument wrong.

## 2. The page state machine (Confirmed, disassembly)

`0x1af0bb0` is a diorama of the input layer:

```
ldrh r3,[0x018bb99c]      ; context word — the same object F070/F071 identified
cmp  r3,#0x101 -> page 0 ; store index at [0x018ed63c+0x72], r0=0x39, bl 0x1ac7f50
cmp  r3,#0x102 -> page 1 ; same dispatch, index 1
cmp  r3,#0x134..0x136    ; sub-code selects 0..3 from [0x018bb99c+0x44]
cmp  r3,#0x1410          ; page 4 or 5 from [0x018bb99c+0x220]
```

So **page index** (0..5) and **page id** (`+0x6e`) are separate: the index selects within the
report/display family, the id selects which menu (REC/Q/SETUP/EXFUNC). Both are halfwords in known
globals, which means a future test can *poke* them instead of trying to derive them.

## 3. Executed, in the emulator (Confirmed)

| call | poked state | result |
|---|---|---|
| `0x1af0bb0` | `0x018bb99c = 0x101` | dispatch **57**, clean return, 0 peripheral pages |
| `0x1af0bb0` | `0x018bb99c = 0x102` | dispatch **57**, clean return, 0 peripheral pages |
| `0x1af0bb0` | `0x018bb99c = 0x1410` | dispatch **57**, clean return, 0 peripheral pages (also calls `0x1adfc18`) |
| dispatcher `r0=57` | page index 0 | clean return; **no item-table access** |
| dispatcher `r0=81` | page index 0 | clean return; **no item-table access** |

The last two matter: dispatching the page slot directly does **not** walk the item list in this
sandbox, because the renderer branches on UI state that is zero-filled here. That is the same class
of limit `F070`/`F071` hit — a path that needs live state diverges, and the divergence is visible.

## 4. What this changes

- The searches in `F075` §4.2 were looking for a **table base** reachable from code. The framework
  instead reaches items through **two halfword globals** (`+0x6e`, and `[0x18ed63c+0x72]`), so a
  pointer hunt was the wrong instrument — not a wrong conclusion.
- The next attribution attempt should hold the *state* constant: poke page id 4 (Q menu) and page
  index 0, then dispatch 57 and log in-image reads inside the item-table region to see which entries
  it touches. That needs the emulator to log reads in a chosen range, which it does not do yet
  (`F075` §7 limitation, same one).
- Nothing here selects IMAGE SIZE or IMAGE QUALITY, and **no patch was built**. The owner's target
  is still unattributed.

## 5. Evidence

- Disassembly of `0x01adca58`, `0x01adcbb0`, `0x01adcb08`, `0x01adcb44`, `0x1af0bb0`, `0x1af2e5c`
  (this finding's §1–2).
- Emulator runs in §3: `xt1emu.py --call 0x1af0bb0 --poke 0x018bb99c=0x101:2` and the two dispatcher
  runs; stop reason, call targets and peripheral log are quoted as printed.

## 6. Limitations

- The `+0x6e` id values are **Observed** for four screens; whether the full id space is 0..5 is
  **Unknown** (the `F075` action entries write 0/1/2/6/8/9 to `+0x66`, a different word).
- Slot 57's handler did not reach the item list without state; this finding says nothing about what
  it would do with real UI state.
- No hardware contact, so `C` (`5.59-stock-field`) is untouched by this.

## 7. Next action

1. Add a bounded read-logger to `xt1emu.py` (`--watch-reads LO HI`), then dispatch slot 57 with
   page id 4 and index 0 and record which in-image addresses the renderer touches — that is the item
   table, by execution rather than by pointer guess.
2. In parallel, `C` remains ready: `controls/5.59-stock-field` is staged-verified and its logbook
   block is pre-filled. It is waiting on the card and the body, not on this analysis.
