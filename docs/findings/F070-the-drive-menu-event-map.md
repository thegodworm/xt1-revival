# F070 — The drive menu's event→handler map, located and executed

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — the Route-B rebind target, now a named address
- **Author:** agent (Opus 4.8)
- **Status:** static + **executed in the desk emulator**. No camera, nothing flashed.
- **Headline:** The drive-menu controller `0x01aed690` opens `DRVMENU` (slot 22) by reading an
  **event code** from a global struct at **`0x018bb99c`** — guard `u16 @ +0 == 0x11f`, event
  `u32 @ +0x34` — and switching on it: codes **`0x89`, `0x88`, `0x12`, `0x2d`, …** each dispatch
  slot 22. The event field is **written by `0x01b24b10` and `0x01b24b50`** (the input-posting
  layer). In the emulator, poking a mapped code dispatches DRVMENU and an unmapped code (`0x99`)
  does nothing. This is the control-event → drive-menu binding Route B rebinds.

## 1. Task

`F069` executed the chain thunk → controller → `DRVMENU` but left one link static: *what input
makes the shooting screen open the drive menu.* That input is the exact thing a surviving control
must be bound to, so it had to be a real address, not an inference.

## 2. Hypothesis

That the controller reads a current key/event code from a global and compares it against drive-event
constants, dispatching slot 22 on a match — and that the physical drive dial writes that code
through an input layer that a surviving control could be redirected to. Held.

## 3. Method

Disassembly: Ghidra 12.2 headless, `ARM:LE:32:v7`, main module at base `0x0193ffb8`. Functions
`0x01aed690` (controller, 413 instructions applied) and `0x01af8d08` dumped to
`reverse-engineering/ghidra/reports/fn-01aed690-drive-controller-v7.txt` and
`…/fn-01af8d08-context-save-v7.txt`.

Writer search: scan the module for `movw #0xb99c ; movt #0x18b` (building `0x018bb99c`) followed by
a store, classified store vs load and by offset.

Execution: `reverse-engineering/emulation/xt1emu.py` with a new `--poke ADDR=VAL:size`. Set the guard
and one event code, call the controller, observe whether slot 22 is dispatched. Evidence:
`reverse-engineering/emulation/trace-event-map.txt`. Re-run:

```
../.venv-emu/bin/python -I reverse-engineering/emulation/xt1emu.py --call 0x01aed690 \
    --poke 0x018bb99c=0x11f:2 --poke 0x018bb9d0=0x89:4
```

## 4. Results

### The map (Confirmed, disassembly)

`0x01aed690`, verbatim structure:

```
r3 = u16 @ 0x018bb99c ; cmp #0x11f ; bne 0x01aed7a0     (guard: current context == 0x11f)
r3 = u32 @ [0x018bb99c + 0x34]                           (the event code)
  cmp #0x89 → strh 0, [0x018ed63c+0x2c] ; mov r0,#0x16 ; bl 0x01ac7f50   (DRVMENU, sub-state 0)
  cmp #0x88 → strh 1, …                 ; mov r0,#0x16 ; bl 0x01ac7f50   (sub-state 1)
  cmp #0x12 → strh 2, …                 ; mov r0,#0x16 ; bl 0x01ac7f50   (sub-state 2)
  cmp #0x2d → …                                         ; bl 0x01ac7f50
  … (further codes, each dispatching slot 22 with its own sub-state)
```

So the drive menu is a **context-gated event switch**: only when the current-context word at
`0x018bb99c` is `0x11f` does a drive event code open it, and the specific code selects the drive
sub-state. (`0x01af8d08`, which `F069` left unnamed, turned out to be a **context-save** — it stores
the dispatcher's `(index, state, T4)` args into a global at `0x01898074`; it is **not** the event
reader. Corrected here.)

### The producers — ⚠️ CORRECTED by F071

> This section first claimed `0x018bb99c+0x34` is written by `0x01b24b10`/`0x01b24b50`, read as
> "the drive event producers." **That is wrong and is retracted (`F071`).** Those two functions are
> **slot-39 (PANORAMASTART) handlers**: they write the shared event struct with *panorama* codes
> (`0x7f`/`0x98`/`0xa8`) under contexts `0x140`/`0x116`, not the drive code `0x89` under `0x11f`.
> The error was reading "the only *inline-base* `+0x34` writers" as "the writers." A whole-function
> scan finds **no** main-module code that writes a drive code to `+0x34` or `0x11f` to `+0`: the
> drive producer reaches the struct through an **indirect pointer** (the input/event layer), which a
> static base scan cannot see. The struct is the input→UI hand-off boundary; its producer side is
> not in the mapped main application. See `F071`.

### Executed (Confirmed, emulator)

`trace-event-map.txt`, controller called with the guard set to `0x11f`:

| event `+0x34` | slot 22 dispatched? |
|---|---|
| `0x89` | **yes** |
| `0x88` | **yes** |
| `0x12` | **yes** (and completes cleanly, 131 insns) |
| `0x2d` | **yes** |
| `0x99` (control) | **no** — 26 instructions, clean return, zero calls |

A mapped code opens DRVMENU; an unmapped code does not. The `0x89/0x88/0x2d` runs fault *after* the
dispatch, when the DRVMENU screen renders against state this harness did not set up — which is
downstream of the mapping and does not bear on it (the dispatch is captured before the fault).

## 5. What this gives Route B

The binding is now a named, tested target:

- To open the drive menu from a **surviving control**, its input must put a drive event code (e.g.
  `0x89`) into `0x018bb99c+0x34` while the context word is `0x11f`. Where that posting happens is
  **not** `0x01b24b10`/`0x01b24b50` (see the correction above); it is in the input layer, reached by
  an indirect pointer (`F071`). The cleaner patch target is therefore the **consumer**: the
  controller `0x01aed690` is in mapped, emulatable territory, so adding a `cmp +0x34,#<surviving
  control's code> → dispatch slot 22` there rebinds the menu without needing the producer — provided
  a surviving control's event code is known.
- Either candidate can be **tried in the emulator first** (poke the struct / patch the controller,
  re-run, confirm slot 22), exactly as the `--poke` runs above did, before any image is built.

Flashing gates are unchanged (`G3`, `F047`). This makes the patch *designable and offline-testable*;
it is not a reason to flash.

## 6. Evidence

- `reverse-engineering/ghidra/reports/fn-01aed690-drive-controller-v7.txt` — the controller.
- `reverse-engineering/ghidra/reports/fn-01af8d08-context-save-v7.txt` — the context-save (not the
  event reader; corrects `F069`'s open label).
- `reverse-engineering/emulation/trace-event-map.txt` — the five poked runs.

## 7. Limitations

- **Which physical control posts which code is not yet read.** `0x01b24b10`/`0x01b24b50` are the
  writers; what calls *them* with a drive code (the drive dial's scan path) is the next step up, and
  it is the surviving-vs-dead-control question the objective turns on. **Unknown**, next action.
- **The `0x11f` context value is Inferred to be the shooting/RECDISP context** from `F069`'s chain,
  not independently decoded. It is a guard the rebind must satisfy either way.
- **The emulator does not render the full DRVMENU screen** — three of the five runs fault downstream
  of the dispatch. The mapping (event→dispatch) is what is confirmed; the screen draw is not.
- **The event codes are the drive set; the full list past `0x2d` was not enumerated here** — the
  controller continues with more `cmp`/dispatch pairs (413 instructions). The four tested are a
  sample proving the mechanism, not the complete code set.

## 8. Next action

Superseded by `F071`: the producer is not in the mapped module, so the trace-up dead-ended on the
right side (honestly). The live target is now the **consumer-side rebind** — patch the controller
`0x01aed690` to dispatch slot 22 on a surviving control's event code — which needs the **input
key-map** (control → code), the subject of `F071` §8.
