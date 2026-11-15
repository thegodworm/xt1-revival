# F071 — The drive event is produced outside the main module; patch the consumer, not the producer

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — bounds where Route B's patch can live
- **Author:** agent (Opus 4.8)
- **Status:** static, desk-only. No camera, nothing flashed. **Corrects `F070`.**
- **Headline:** Tracing up from the event struct `0x018bb99c+0x34` does **not** reach a drive-event
  producer in the main application. The two functions `F070` named (`0x01b24b10`/`0x01b24b50`) are
  **PANORAMA-screen handlers** that post *their* codes; no main-module code writes a drive code
  (`0x89`/`0x88`/`0x12`/`0x2d`) to `+0x34` or `0x11f` to `+0`. The producer reaches the struct through
  an **indirect pointer** — the input/event layer, not the mapped UI. Consequence: Route B should
  patch the **consumer** (`0x01aed690`, which is mapped and emulatable), not hunt the producer.

## 1. Task

`F070` showed the controller `0x01aed690` opens `DRVMENU` on event code `0x89` (etc.) under context
`0x11f`, and *claimed* `0x01b24b10`/`0x01b24b50` were the producers. The task was to trace up those
producers to the physical-control scan, so a surviving control could be rebound — and, on the way,
to check whether that producer claim actually held.

## 2. Hypothesis

That `0x01b24b10`/`0x01b24b50` read a physical control and post the drive code, so climbing their
callers would reach the drive-dial scan. **This was wrong**, and finding that out is the result.

## 3. Method

Static, main module at base `0x0193ffb8`:
- Callers of `0x01b24b10`/`0x01b24b50`: both are `bl`-called only from `0x01ad7944`, which is itself
  not `bl`-called but stored as a pointer at `0x01c955ec` = **`T2[39]`+2** (slot 39 = `PANORAMASTART`).
- Disassembly of the two functions (Ghidra v7): they set the event struct themselves.
- A **whole-function base-register scan**: for every function, track any register loaded with
  `0x018bb99c` (via `movw 0xb99c`/`movt 0x18b`) and record every `str/strh [reg,#off]`, with the
  stored immediate — so a write far from the base load is still caught.
- A full-image search for the drive codes and context as immediates, and for where `0x018bb99c` is
  built.

## 4. Results

### The traced functions are panorama, not drive (Confirmed)

`0x01b24b10` and `0x01b24b50` disassemble to:

```
0x01b24b10:  … ; strh 0x140 -> [0x018bb99c+0]   ; event = (==0x7f ? 0x7f : 0x98) -> [+0x34]
0x01b24b50:  … ; strh 0x116 -> [0x018bb99c+0]   ; (==0x7e …) ; 0xa8 -> [+0x34]
```

Contexts `0x140`/`0x116`, codes `0x7f`/`0x98`/`0xa8` — **not** the drive controller's context `0x11f`
or codes `0x89`/`0x88`/`0x12`/`0x2d`. Their only caller `0x01ad7944` is a **slot-39 (PANORAMASTART)
handler** (`T2[39]`+2). So they post panorama events into the shared struct. `F070` mistook "the only
*inline-base* writers of `+0x34`" for "the writers of the drive code."

### No main-module code produces the drive event (Confirmed)

Whole-function base-register scan of the entire main module:

- Functions writing `0x018bb99c+0x34`: **three** (`0x01b249bc`, `0x01b24b10`, `0x01b24b50`), values
  `0x2c`/`0x7f`/`0x98`/`0xa8`. **None writes `0x89`/`0x88`/`0x12`/`0x2d`.**
- Functions writing `0x018bb99c+0` the value `0x11f`: **zero.**
- The struct base `0x018bb99c` is built (via `movw/movt`) **only inside the main module** (0 builders
  elsewhere) — so the struct itself lives in main-app space, but the drive producer must address it
  through a **pointer held in a register** (passed in or loaded from a global), which an inline-base
  scan cannot see. That indirect-pointer pattern is the signature of the lower input/event layer.
- The drive codes are `≤ 0xff` (so `mov #imm8`, which the scan handles); their only matches as
  immediates image-wide fall in the **data tail** (`F061`: fonts/sqlite/P2P), i.e. byte coincidences,
  not instructions.

So the control → code scan path is in the **input layer**, which is not the mapped main module, and
is reached by indirect addressing rather than a locatable `mov #0x89 ; str [base,#0x34]`.

## 5. Consequence for Route B — patch the consumer

This is a useful boundary, not a dead end:

- The **consumer** side is fully mapped and already executed (`F069`/`F070`): the controller
  `0x01aed690` reads `+0x34` and dispatches `DRVMENU`. To bind a **surviving** control, add (or
  repoint) a `cmp +0x34,#<surviving code> → mov r0,#0x16 ; bl 0x01ac7f50` arm in the controller —
  a few instructions, in disassembled, emulatable territory, testable with the `--poke` method.
- The one input still needed is **a surviving control's event code**. That comes from the input
  key-map (control → code table), which is on the producer side. Two ways to get it without the
  producer disassembly: (a) find the key-map table by its structure; (b) read it off the **live
  camera** — press a surviving control and observe, which is the camera-side half of the workstream
  the owner opened, and the one place hardware beats emulation.

## 6. Evidence

- `0x01b24b10`/`0x01b24b50` disassembly: `/tmp` Ghidra dumps (reproducible; `fn-01aed690-drive-controller-v7.txt`
  already in `reverse-engineering/ghidra/reports/` shows the consumer side).
- Caller/graph and whole-function writer scan: reproducible from
  `module-0x0193ffb8-main-app.bin` (sha256 `98b6191f…`) with the method in §3.

## 7. Limitations

- **"Not in the main module" is bounded by the base scan**, which sees inline-built bases only. A
  main-module function that receives `0x018bb99c` as an argument and writes `+0x34` would be missed —
  but such a function is, by definition, part of the indirect input path this finding points to, not
  a counter-example to it. The claim is precisely: no *inline-base* drive-code writer exists.
- **The input layer was not located.** Whether it is in the secondary code region (`F059`, base
  unsolved) or another unmapped module is Unknown. This finding says where it is *not*.
- **The consumer-patch route assumes a surviving control's code is obtainable.** If it is not, the
  producer/input layer becomes necessary after all.

## 8. Next action

Get a **surviving control's event code**, the one missing input for the consumer-side rebind — by
locating the input key-map table statically, or by reading it off the **live camera** (press a
surviving button in a tethered session and correlate). Then patch `0x01aed690` to dispatch slot 22 on
that code and verify the rebind in the emulator before any image is built.
