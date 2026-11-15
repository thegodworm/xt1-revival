# F069 — The drive menu is entered from RECDISP, and the whole chain runs in emulation

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — the Route-B binding target
- **Author:** agent (Opus 4.8)
- **Status:** static + **executed in a desk emulator**. No camera contact, nothing flashed.
- **Headline:** The 15 `DRVMENU` dispatch sites (`F068`) all live in one controller,
  `0x01aed690`, reached through three thunks stored in the handler sub-table of **slot 21 =
  `RECDISP`** — the live shooting screen. Loaded into a Unicorn unit-emulator, each thunk
  executes **RECDISP-thunk → drive controller `0x01aed690` → dispatch slot 22 (DRVMENU)**,
  with `r0=22` read live at the dispatch and **zero peripheral accesses** along the way. The
  Route-B binding is pure table logic, and it now has a runtime witness, not only a static one.

## 1. Task

`F068` located the dispatcher and showed `DRVMENU` (22) is dispatched from 15 literal sites. The
objective needs the step before that: **what selects the drive menu**, so a surviving control can
be bound to it. And — the project has only ever read this firmware statically; three verdicts were
once retracted for reading a downstream fact as an upstream one (`AGENT-GUIDE` §1). An executable
check was worth building for its own sake.

## 2. Hypothesis

That the 15 sites are the drive menu re-rendering itself during internal navigation (so they are
*not* the entry), and that entry comes from a parent screen's handler table naming the drive
controller. Expected the parent to be a shooting/record screen, since the physical drive dial is
read while shooting. Held.

## 3. Method

Static (main module at base `0x0193ffb8`, `module-0x0193ffb8-main-app.bin`, sha256 `98b6191f…`):
`tools/fw-uistate-dispatch.py` plus a caller/graph walk over `bl` edges and the per-slot handler
tables `T1/T2/T3` from `F068`.

Executed: **`reverse-engineering/emulation/xt1emu.py`** — a Unicorn 2.1.4 unit-emulation harness
(venv at `../.venv-emu`). It maps the **whole decoded image** (`FWUP0005-payload-xor.bin`, which is
the already-decoded payload: it equals the main-module carve at file offset `0x700000`, verified at
load) at the image-wide base `vaddr = file_offset + 0x0123ffb8` (`F060`), gives it a stack, satisfies
any unmapped read with a logged zero page, calls one function with a chosen `r0`, and traces every
`bl`/`blx` — capturing `r0` whenever the target is the dispatcher `0x01ac7f50`. It flashes nothing
and cannot brick anything (the `G3` sandbox). Re-run:

```
../.venv-emu/bin/python -I reverse-engineering/emulation/xt1emu.py --call 0x01aed690 --r0 0
../.venv-emu/bin/python -I reverse-engineering/emulation/xt1emu.py --call 0x01ad0448 --r0 0
```

## 4. Results

### The parent is RECDISP (Confirmed, static)

All 15 literal `DRVMENU` sites are inside the single function **`0x01aed690`** (the drive-menu
controller). It has three callers, each a 2-instruction **thunk** (`0x01ad0448`, `0x01ad0544`,
`0x01ad0818`) that does nothing but `bl 0x01aed690`. Those three thunks are stored as function
pointers in the handler sub-table **`T2[21] = 0x01c95b10`**, at entries +0x10/+0x14/+0x24. Slot 21
is **`RECDISP`** (`0x82dbfa` in the 407-enum). So the drive menu is a sub-state reached from the
live shooting screen's handler table — not from a hardcoded `mov r0,#22` in a dial reader.

```
RECDISP (slot 21, shooting screen)
  │  [drive input event selects a handler-table entry]
  ▼  T2[21] @ 0x01c95b10  →  +0x10 / +0x14 / +0x24
  thunk 0x01ad0448 / 0544 / 0818
  ▼
  0x01aed690  drive-menu controller
  ▼
  dispatch slot 22 (DRVMENU)
```

### The chain executes (Confirmed, emulated)

Evidence file: `reverse-engineering/emulation/trace-drvmenu-chain.txt`.

- **Dispatcher, `r0=22`:** 62 instructions, clean return, **does not take the `T1[22]==0`
  early-abort** → slot 22 has a real descriptor and executes. (Confirms `F068`'s "implemented, not
  just named" by running it.) It fires no screen handler on a bare call, because with input state
  zeroed the descriptor walk selects a null handler slot — expected.
- **Drive controller `0x01aed690`, `r0=0`:** 156 instructions, and it **dispatches slot 22** —
  `r0=22` captured at the call to `0x01ac7f50`.
- **Each RECDISP thunk (`0x01ad0448/0544/0818`):** 183/206/188 instructions, every one traverses
  **thunk → `0x01aed690` → dispatch slot 22**, `r0=22` captured live.
- **Zero peripheral/RAM pages were touched** on any of these runs. The RECDISP→DRVMENU binding is
  pure table + descriptor logic with no hardware dependency, so it is deterministic on the desk.

## 5. What this gives Route B

The binding to patch is now a **named, tested data path**: an entry in RECDISP's handler sub-table
(`T2[21] @ 0x01c95b10`) that reaches the drive controller, selected by an input event while on the
shooting screen. To make the dead drive dial's menu reachable from a **surviving** control, the
change is to that selection — a handler-table entry or the RECDISP descriptor byte that picks it —
not new UI code. And it can be **iterated in the emulator**: edit the table/descriptor in the mapped
image, re-run the thunk or RECDISP, and watch whether a different input now reaches slot 22, all
with no flash. That is the iterative loop the firmware route never had.

It does **not** lower the flashing gates. `G3` (no recovery) and the `F047` brick prior are
unchanged; this is desk work that makes a patch *designable and testable offline*, not a reason to
flash.

## 6. Evidence

- `reverse-engineering/emulation/xt1emu.py` — the harness (Unicorn 2.1.4).
- `reverse-engineering/emulation/trace-drvmenu-chain.txt` — the five executed traces quoted above.
- `reverse-engineering/reports/fn-01ac7f50-dispatcher-v7.txt` — the dispatcher disassembly (`F068`).
- Table reads (`T2[21] → 0x01c95b10`, thunk words at +0x10/+0x14/+0x24) from
  `module-0x0193ffb8-main-app.bin`.

## 7. Limitations

- **The input-event → handler-byte selection is not yet confirmed.** The chain *from the thunk
  onward* is executed; *what makes RECDISP pick that thunk* (which drive-dial event maps to table
  offset +0x10/+0x14/+0x24) is still static. That map is the actual byte Route B rebinds, and it
  needs `0x01aed690`/the RECDISP input handler disassembled. **Next action.**
- **The emulator has no peripheral models.** These particular paths touched no peripherals, so the
  result is clean; a path that reads hardware state would diverge, and the harness logs when it
  does. A clean run here is strong *because* the access log is empty, not assumed.
- **A bare dispatcher call fires no handler** (null descriptor slot under zeroed input). That is
  why the controller/thunk entry points, not the dispatcher alone, were used to exercise the chain.
- **Erase/album unaddressed here.** They route through a different dispatcher (`0x01d04e54`,
  `F068` §8); the same method applies but has not been run.

## 8. Next action

Disassemble `0x01aed690` and the RECDISP input handler to read the **control-event → handler-table
offset** map — the single rebindable byte for Route B — then verify a candidate rebind *in the
emulator* (change it, re-run, confirm a surviving-control event reaches slot 22) before any patch is
written.
