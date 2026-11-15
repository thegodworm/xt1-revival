# F074 — The menu path emulates with ROM stubbing, and a one-instruction patch opens the drive menu

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — Route B, a proven patch
- **Author:** agent (Opus 4.8)
- **Status:** static + emulated, desk-only. Nothing flashed.
- **Headline:** `F073`'s wall came down. The absolute calls into `0x008–0x009` are **ROM/OS
  helpers**, not the menu logic — stubbing them (`bx lr`) lets the reachable ADV menu path execute to
  completion and **dispatch slot 54 (ADVFILTER)** in emulation. The menu logic is in the patchable
  main module. And a **one-instruction patch** — repointing that menu entry's `bl` from the ADV
  controller to the drive controller — makes the same reachable entry **dispatch slot 22 (DRVMENU)**,
  proven in the emulator. Route B has a working, testable patch.

## 1. Task

`F073` found the reachable menu path calls `0x009059c8`, below the main module, and concluded the
reachability patch was blocked on the unsolved secondary-module base (`F059`). This turn tested that
conclusion by (a) trying to solve the base with a new anchor, and (b) checking whether the called
code is even menu logic.

## 2. Hypothesis

That `0x009059c8` is a generic ROM/OS helper (draw / task / memory), not the menu's own logic — in
which case it can be stubbed and the menu path, which lives in the main module, emulated anyway.
Held.

## 3. Method

- **Base solve attempted and set aside.** A new anchor — the main module's 252 cross-module `bl`
  targets in the `0x008–0x009` runtime range, voted against the 433 ARM prologues in the secondary
  payload — produced a **plateau** (peak 7/252, ratio 1.2×), i.e. the called code is **not linearly
  present in the payload**. Meanwhile the payload-`0..0x200000` module's *internal* `bl`s land on its
  own prologues **36.8 %** of the time (far above chance), so it is a real ARM module — just not the
  one these calls reach. Conclusion: the `0x008–0x009` targets are **ROM/RAM-resident helpers the
  update file does not contain**, which is why no base aligns them.
- **Stub, don't solve.** `xt1emu.py` now maps any fetch below the image base as a `bx lr` page and
  continues (logging it), instead of faulting. This treats an absent ROM helper as "returns at once."
- **Patch test.** `--patch` (from `F073`) applies the candidate `bl` rewrite before the run.

## 4. Results (Confirmed, emulated)

Evidence: `reverse-engineering/emulation/trace-menu-repoint-poc.txt`.

- **The menu path runs.** Calling the reachable ADV menu thunk `0x01adb580` with ROM stubbing reaches
  the ADV controller `0x01af07ec` and **dispatches slot 54 (ADVFILTER)**. Exactly **two** helper
  pages were stubbed (`~0x00905000`, `~0x010c0000`). So the menu navigation is emulatable; the gap
  was only the ROM helpers.
- **The patch works.** Repointing that entry's `bl` at **`0x01adb588`** (payload `0x89b5d0`) from the
  ADV controller (`0x01af07ec`, bytes `97 54 00 eb`) to the **drive controller** (`0x01aed690`, bytes
  `40 48 00 eb`) makes the **same reachable menu entry dispatch slot 22 (DRVMENU)** — and the patched
  run returns cleanly to the sentinel. One instruction, reachable from a working button, opens the
  drive menu.

## 5. What this means for Route B

The reachability problem is **solved in principle and testable on the desk**: a reachable menu
trigger can be made to open the drive menu with a single `bl` rewrite, verified in emulation before
any flash. The secondary-module base is **moot** for this — the menu logic was never in it.

The remaining question is **product, not feasibility**: which trigger to use.
- **Repoint (shown):** rewrite one reachable entry's `bl`. Cost: that entry's old function. The POC
  repoints the ADV-filter entry, which the owner uses, so a better target is wanted.
- **Add (next):** now that menu paths emulate, the menu's item list can be studied to **add** a drive
  entry rather than replace one — the non-sacrificial version, newly tractable.

Flashing gates are untouched (`G3`, `F047`): this makes the patch designable and desk-provable, not
safe to flash.

## 6. Evidence

- `reverse-engineering/emulation/xt1emu.py` — ROM-helper stubbing; `--patch`.
- `reverse-engineering/emulation/trace-menu-repoint-poc.txt` — unpatched (slot 54) vs patched
  (slot 22), the stubbed helper pages listed.
- Base-solve plateau and 36.8 % internal-consistency measurements (§3), reproducible from the module
  and payload.

## 7. Limitations

- **Stubbing returns `r0` unchanged.** A menu path whose control flow depends on a helper's return
  value would diverge; here the dispatched slot is a literal `mov r0,#imm` in the controller, so it
  does not. A path that branched on a stubbed return would need that helper modelled.
- **The POC repoints a used entry (ADV).** It proves the mechanism, not the final patch. The
  non-sacrificial "add an item" version is not yet built.
- **Emulation is not the updater.** Nothing here shows the modified image is accepted or runs on the
  body; `G3`/`F047` stand.

## 8. Next action

Study the shooting-menu item list (now emulatable) to **add** a "Drive" entry that dispatches slot 22,
rather than repointing a used one — then prove it in the emulator the same way. If adding proves
hard, fall back to repointing a genuinely spare/unused menu entry the owner names.
