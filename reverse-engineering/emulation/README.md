# Emulation — a recovery-free sandbox for firmware iteration

**What this is.** A Unicorn unit-emulator that loads the whole decoded X-T1 5.52 image and
executes individual firmware functions with controlled inputs. It exists so firmware changes
(Route B, `docs/FIRMWARE-MENUS.md`) can be *tried and iterated offline* instead of flashed — it
flashes nothing and cannot brick anything, which is the standing `G3`/`D029` problem turned into a
desk problem. First used in `F069` to confirm the RECDISP → drive-controller → DRVMENU chain by
running it.

**What this is not.** Not a full-system SoC emulation. There are no peripheral models; the EXR
Processor II memory map and I/O are unknown (no datasheet). Unmapped reads (RAM globals, MMIO) are
satisfied with a logged zero page, so a path that depends on real hardware state will **diverge** —
and the harness prints every such access, so the divergence is visible, not silent. A clean run
(empty peripheral log) is trustworthy *because* the log is empty.

## Setup

```
python3 -m venv ../../.venv-emu          # lives beside the repo, never committed
../../.venv-emu/bin/pip install unicorn capstone
```

(The venv is at `XT1-Revival/.venv-emu`, a sibling of this repo, with the other large
non-committed artifacts — `D040`.)

## Run

```
../../.venv-emu/bin/python -I reverse-engineering/emulation/xt1emu.py \
    --call 0x01ac7f50 --r0 22          # dispatch a UI slot
    --call 0x01aed690 --r0 0           # run the drive-menu controller
    --call 0x01ad0448                  # a RECDISP handler thunk
```

Each run prints: stop reason, instruction count, distinct call targets (annotated when a call is a
UI-slot dispatch, with the slot read live), which slots were dispatched, and the peripheral/RAM
pages it had to zero-fill.

## Addressing (so a trace is reproducible)

- Image: `../firmware/official/FWUP0005-payload-xor.bin` is the **decoded** payload (the name means
  XOR-removed); it equals `module-0x0193ffb8-main-app.bin` at file offset `0x700000`, asserted at
  load.
- `vaddr = payload_file_offset + 0x0123ffb8` (`F060`, `D041`). The harness maps the image at that
  base, so every address it prints is a real virtual address a Ghidra import at `0x0193ffb8` agrees
  with.

## Invariants

- **A clean return is not a clean result on its own** — check the peripheral log is empty (or that
  the non-empty entries are inert) before trusting a path. `AGENT-GUIDE` §1 applies to executed
  runs exactly as to static ones: say what the run actually established.
- **Processor is ARMv7** (`F068` §7: the core uses `movw/movt`). Capstone is `CS_MODE_ARM`.
- Keep the image and venv **out of git** (they are beside the repo). Commit code and hashes.
