# F073 — The emulator can test a drive-menu patch; the reachability trigger hits the unmapped modules

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — Route B, patch construction
- **Author:** agent (Opus 4.8)
- **Status:** static + emulated, desk-only. Nothing flashed.
- **⚠️ The "wall" in this finding is RESOLVED by `F074`:** the `0x009059c8` call is a ROM/OS helper,
  not menu logic. Stubbing it lets the menu path emulate, and a one-instruction repoint patch opens
  the drive menu. The secondary-base solve this finding called for turned out unnecessary. Read
  `F074` for the current state; §2–3 below are kept as the record of how the wall looked before it
  came down.
- **Headline:** `xt1emu.py` now applies a candidate patch (`--patch VADDR=HEXBYTES`) before running,
  and it is **validated** — patching the drive controller's `mov r0,#0x16` to `#0x0a` flipped its
  dispatch from DRVMENU(22) to ISOMENU(10) in emulation. The drive menu is fully patch-testable. But
  the **reachability trigger** — what makes a surviving control open the menu — runs through code the
  emulator cannot execute and the analysis cannot base: the ADV menu path calls an absolute address
  `0x009059c8` **below the main module**, in the secondary region whose base is unsolved (`F059`,
  `F060`). That is the wall, and it is well-defined.

## 1. What now works (Confirmed)

- **Patch-testing in emulation.** `--patch` writes bytes into the loaded image before the call.
  Validated on a clean in-module path: `0x01aed6d4` `e3a00016` → `e3a0000a` made the drive
  controller dispatch slot 10 instead of 22. The before/after is deterministic and hardware-free —
  the loop Route B needs to try a patch before flashing.
- **The drive menu is the easy half.** DRVMENU, its controller `0x01aed690`, and the dispatcher are
  all in the mapped main module and emulate cleanly (`F069`/`F070`). A patch *to the drive menu or
  its controller* can be written and proven here today.

## 2. The wall (Confirmed)

The hard half is **reachability** — making a working control open the menu. Every route tried runs
into code outside the analysable main module:

- **The menu path.** The ADV-filter menu (reachable per the owner) is driven by a thunk
  `0x01adb580` whose body **calls `0x009059c8`** — an absolute address below `0x0123ffb8`, i.e. in
  the secondary module whose base `F059`/`F060` could not solve. The emulator faults there
  (`UC_ERR_FETCH_UNMAPPED`), because that module is not at the main module's linear delta. So menu
  navigation handlers cannot be executed or confidently patched.
- **The input path.** The producer of the drive event code is not in the main module and is reached
  by an indirect pointer (`F071`); the camera does not expose the code (`F072`, SILENT).
- **Repoint vs add.** A clean in-module trigger could be *repointed* to the drive controller (the
  `--patch` mechanism proves that is a one-instruction change), but every reachable trigger located
  so far belongs to a function the owner uses (ADV, auto-ISO) **and** its path leaves the mapped
  region. Adding a new menu item needs the display-list/descriptor structure, which also indexes
  into shared regions the base work has not resolved.

## 3. What this means for Route B

The drive menu is proven and patch-ready; the blocker is **upstream**, in the navigation/input
layer, and it reduces to a prerequisite the project already has on its board: **solve the base of
the secondary code module** (`F059` next action). Until that module is at a known base, its
functions cannot be read, emulated, or safely patched — and the reachable menu/navigation paths run
through it. This is not a new dead end; it names which existing open problem gates the patch.

## 4. The one patch that needs none of that (and its cost)

A drive trigger can be made today by **repointing a reachable trigger's thunk** to the drive
controller with `--patch` (a single `bl`). It is provable in emulation for any trigger whose path
stays in-module. Its cost is that it **sacrifices** whatever that trigger did (e.g. an ADV or
auto-ISO menu entry), and triggers whose paths leave the mapped region cannot be fully emulated
first. So it is a real option, not a clean one.

## 5. Evidence

- `reverse-engineering/emulation/xt1emu.py` — `--patch`; the validated slot-22→10 flip.
- `0x01adb580` thunk body calling `0x009059c8` (below `0x0123ffb8`) — the fault address.
- `F059`/`F060` — the secondary base is unsolved; `F071`/`F072` — the input routes.

## 6. Limitations

- The `--patch` validation shows the emulator reflects a byte change; it does **not** show the real
  updater accepts the image or the body runs it. Flashing gates (`G3`, `F047`) are untouched.
- "The menu path leaves the mapped region" is shown for the one ADV thunk traced; other menu paths
  were not each walked, but all share the same framework and the same unmapped modules.

## 7. Next action

The clean path is blocked on **the secondary-module base** (`F059` §8) — solving it would make the
navigation handlers readable and emulatable, and a reachable *add* patch provable. The alternative is
the **sacrificial repoint** (§4), which needs no base solve and is emulation-provable for in-module
triggers, at the cost of one existing menu function. Which to pursue is a direction call for the
owner.
