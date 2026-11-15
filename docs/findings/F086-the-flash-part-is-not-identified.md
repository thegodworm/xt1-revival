# F086 — The flash part cannot be identified from the data we hold

**Date:** 2026-11-16 · **Status:** open — four photos received and read (see below); still
 blocked on a photograph of the mainboard's **component side**
**Related:** `F082` (no public flash route), `F008` §2 (the vendor image is not a dump), `D077`
(persistent write is a separate decision)

## Question

Which flash part does this X-T1 carry, and does the answer make a hardware dump feasible?

## Answer

**Not identifiable from the artifacts.** The part is not named in the firmware image, not in the FCC
filing, not in any public teardown found, and not in the boot ROM. The only authoritative source is
the marking on the chip itself, so the next step is a photograph of the mainboard, not more searching.

This is a null result with a decision attached: the **package** decides the dump route, and the package
is visible in a photo. No tool should be bought before that photo exists.

## What was checked

### 1. This repository

`**/*.{jpg,jpeg,png,pdf,webp}` → **0 files**. There are no board photos, no teardown notes and no
mechanical drawings in the project. Nothing here can identify a component.

### 2. The FCC filing

The owner's manual states *"Contains FCC ID: W2Z-02000002"*. The FCC record for that ID is a
**Wireless LAN Module** (grantee Fuji Film, 2412–2462 MHz, modular approval). Its internal photos are
photos of the **Wi-Fi module**, not of the camera's storage. The camera is a "contains" host and has no
separate internal-photo exhibit.

### 3. Public teardowns

- iFixit's X-T1 pages are flex-cable Q&A and top-assembly notes; the motherboard guide that surfaces
  in search is for the **X100T**, a different camera.
- No X-T1 board photo with legible chip markings was found.

This is a statement about what the search returned, not a claim that no such photo exists anywhere.

### 4. The firmware image

`FWUP0005-payload-xor.bin` (42 598 940 B), the decoded payload, was scanned for NAND/eMMC identifiers
(`TC58…`, `K9…`, `MT29…`, `S34ML…`, `MX30…`, `W25Q…`, `SDIN…`, `THGB…`, `KLM…`) and for
`nand|emmc|ecc|bad block`:

- **No part identifiers.** The only hits containing "flash" are UI strings — `FLASH MODE`,
  `1ST CURTAIN FLASH`, `FLASH COMPENSATION`, `BLINKFLASHCONNECT…`.
- The image is code plus UI resources; it carries **no bill of materials**. A storage driver addresses
  a controller by register, not by chip name, so the absence is expected rather than surprising.

### 5. The boot ROM

`protocol/jig/bootrom/bootrom-20261106-025946.bin`: 16 KB mapped at `0x80000000`, **780 instructions,
23 functions**. It is a first-stage loader; it contains no storage identifiers and no chip tables.

### 6. The first megabyte of the image

`carve-0x00000000-0x00100000.bin` is a bootloader region (`FUJIFILM`, `FUJIFILM-X-T1-`,
`S0_S_FUJIDSCFBLOG_DSF`). No part strings.

## Why this is not a dead end

The two dump routes do not both need the part number:

| route | needs the part marking? | what it actually needs |
|---|---|---|
| **software read** — call the image's own storage driver from a stub through the service personality | **no** | function addresses and calling convention, from RE we can do |
| **hardware read** — clip/socket/chip-off | **yes** | package, pinout and voltage, read off the chip or the board |

So identification gates the *hardware* route only. The software route is a rung-3 experiment
(`D077`) and remains available regardless.

## What the photograph must show

1. Bottom plate and back cover off — mainboard **top and bottom**.
2. A macro shot of **every large IC**, close enough that the top marking is legible (usually two
   lines: part number and date code).
3. The chip nearest the SoC, with its **package** visible:
   - **TSOP-48** — pins on two long sides;
   - **BGA** — no pins, grid underneath;
   - **PoP** — a chip stacked on top of the SoC.
4. The **SoC marking** (platform identification).
5. Whether the board sits under an RF shield can.

## Feasibility by package

| package | dump route | tools | risk |
|---|---|---|---|
| **TSOP-48 NAND** | desolder → TSOP48 adapter, or an (unreliable) on-board clip | hot air, NAND programmer, adapter | moderate — a working board and 48 pins |
| **BGA NAND** | chip-off + reball, or ISP through vias | BGA rework, socket | high |
| **eMMC (BGA-153)** | ISP via CLK/CMD/DAT0, or chip-off | eMMC reader / JTAG | medium |
| **SPI NOR** | SOIC clip | CH341A-class programmer (~€10) | low — but unlikely to hold a 42 MB image |
| **PoP (NAND stacked on SoC)** | PoP chip-off, or JTAG | rework station | high |

Additional gates that decide feasibility as much as the package does:

- **Voltage** — 1.8 V vs 3.3 V; the wrong adapter damages the part.
- **Bus contention** — if the SoC boots from the chip, it usually has to be held in reset while reading.
- **Conformal coating / shield cans** — access, not identity.
- **Encryption at rest** — if the store is encrypted, a raw dump is a valid *restore* image but not
  readable code. The service mode reads the image **after** it is mapped, so that read proves nothing
  either way about the bytes on the chip.

## What would make a hardware dump infeasible

- A PoP stack, or a BGA part under a shield with no accessible test points: chip-off only, i.e. board
  damage risk on a working body.
- A part with no available adapter and a boot-critical role: the dump becomes a rework job rather than
  a clip job.

## The photographs that were received (2026-11-16 00:41)

Four frames were taken by the owner and read at 00:45 as 2–3× upscaled crops (Lanczos + unsharp
mask). Nothing below is inferred through blur.

| frame | shows | storage IC? |
|---|---|---|
| top plate, detached | the dial/button flex board: `Fn` switch, two encoders, the Wi-Fi antenna coil, FPC tails | no — controls only |
| body, top assembly off | the main PCB's **top strip** from the component side: SD-card cage, FPC connectors, passives, one small inductor/regulator, flex tails | no |
| body, three-quarter | the same board wider, over the metal battery chassis | no |
| accessories | two NP-W126 packs | — |

**Still not identified, and the reason is framing rather than resolution.** The main PCB is seen along
its upper edge. The large devices — SoC, DRAM, storage — sit further down that board, under the metal
chassis/heat spreader, outside every frame. Nothing in frame is larger than a SOT/SON package; there
is no BGA and no TSOP; no shield can is visible; no top marking is legible even at 3×.

What the frames do establish, usefully:

- The **SD slot is on the main PCB**, not on a separate board.
- The board is a **single green PCB** continuing down under the metal chassis toward the sensor — so
  the storage device is on that hidden run, or on the board's underside.
- The top-plate board carries no storage: switches, encoders and the antenna only.
- The body was off USB at 00:45 (`lsusb`: no `04cb` device).

### What to shoot next

1. **The main PCB's component side, full frame** — either the hidden lower half with the bracket
   lifted, or the board's underside.
2. A **straight-on macro of every IC** whose body is larger than ~5 mm, filling the frame. Laser-etched
   markings are low-contrast: light them at a **grazing angle** (torch from the side), no flash, and
   keep the board square to the lens.
3. The **SoC marking** and the largest square IC nearest the SD slot.
4. Whether a **shield can** covers any of it. Do not pry one open yet.

## What this changes

- Those four photos locate the part's neighbourhood but not the part; the package question is still open.
- The next step is **physical and free**: one photo session. No programmer, adapter or hot-air station
  should be bought until the package is known.
- The software read stub is independent of this finding and remains the cheaper route to a backup.

## What was not done

I opened no camera, applied no probe and bought no tool. The owner opened the top cover and supplied
the four frames below; at 00:45 the body was not enumerated on USB.

## Confidence

| Claim | Status |
|---|---|
| The part is not named in the firmware image | **Confirmed** — scan, §4 |
| `W2Z-02000002` is the Wi-Fi module, not storage | **Confirmed** — FCC record, §2 |
| No public X-T1 board teardown with markings was found | **Confirmed as a search result**, not as a fact about the world |
| The marking is the only authoritative identification | **Inferred** — it is the manufacturer's own label |
| Package decides the hardware-dump route | **Confirmed by method** — adapters and voltages are package-specific |
