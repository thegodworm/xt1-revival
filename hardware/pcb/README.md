# X-T1 mainboard documentation

**Status:** protocol written 2026-11-15 · **no frames yet** — the owner is shooting the set with an
Olympus OM-D E-M10 II and a macro lens.

This directory is the landing place for the board documentation that `F086` is blocked on. One photo
session answers the flash-part question, gives the project a restore-point prerequisite, and produces
the board reference the X-T1 community does not currently have.

The originals stay **off-repo** (size, and the body serial is in frame). The committed set is the
2 400 px derivatives plus this index, the parts table and `MANIFEST.sha256`.

## Why this set exists

`F086` ends on one sentence: *the only authoritative source is the marking on the chip itself*. The
package — TSOP-48, BGA, eMMC, PoP — decides whether the dump is a €10–60 clip job, a rework job, or
infeasible. No tool should be bought before the frame exists.

The same frames serve repair: designators, connector part numbers, package types, shield layout and
the damaged dial layer. That is the part of the set the community will use; the flash marking is the
part this project needs.

## Package field guide — what B10 and B11 must settle

The earlier four photos stop at the board's top strip (`F086`). The SoC, DRAM and storage sit further
down, under the metal chassis/heat spreader, so B10 and B11 exist to reach them. The marking names
the part; the package names the adapter. Read both, with the calipers in one frame of each.

| what the frame shows | package | body / pitch | usually | how it is read |
|---|---|---|---|---|
| 8 legs, 4 each side | SOIC-8 / SOP-8 | 5×6 mm, 1.27 mm (200 mil) | SPI NOR: `W25Q…`, `MX25L…`, `S25FL…`, `N25Q…` | SOIC-8 clip + SPI programmer |
| 16 legs, 8 each side | SOP-16 | 1.27 mm | wider SPI NOR | clip/probe, or desolder |
| 48 legs, 24 each side | TSOP-48 type I | 12×20 mm, 0.5 mm | parallel NOR or NAND | desolder → TSOP48 ZIF → parallel programmer |
| no legs, ball grid underneath | BGA | 153-ball eMMC 11.5×13 mm; 100/152-ball NAND | eMMC or raw NAND | BGA socket, or ISP on `CLK`/`CMD`/`DAT0` |
| a smaller package bonded on the SoC | PoP / SiP | — | DRAM stacked on the SoC; storage may be in the same package | chip-off/rework, or JTAG |

Per IC, transcribe **verbatim**:

- line 1 — vendor and part number (`W25Q64FV`, `MX25L6406E`, `THGBM…`, `MT29F…`, `KLM…`);
- line 2 — date/lot code (four digits, often `YYWW`);
- the logo, the pin-1 dot, and the designator printed on the board beside it (`U…`, `IC…`).

Then open the datasheet's **Package Outline** page: body size, pitch and pin count must match the
frame and the caliper. A part number without a package still cannot choose an adapter.

Board clues worth a frame even when the part is under a can:

- a row of 8 round pads, or a 2×4 header, near the storage → SPI test points, a probe may work;
- four pads marked `CLK`, `CMD`, `DAT0`, `GND` → eMMC ISP;
- a labelled `J…`/`TP…` header → UART or JTAG. UART is the TTL cable; it is not a flash route.

## Adapters and programmers — what "TTL" buys

A **USB-TTL** adapter (FT232RL, CP2102, CH340, 3.3 V) is a two-wire console: TX, RX, GND. It reads a
debug UART and nothing else. Flash is not a UART device; it is SPI, parallel, or eMMC, and each has
its own adapter.

| package | standard adapter | usual programmer | ballpark | risk |
|---|---|---|---|---|
| SOIC-8 / SOP-8 | SOIC-8 test clip (Pomona 5250 for 200 mil, or the generic black clip); a spring-loaded probe is better | CH341A (3.3 V), Raspberry Pi + `flashrom`, Bus Pirate, FlashCatUSB, Dediprog SF100 | €10–50 | low on the bench; in-circuit needs the SoC off the bus |
| SOP-16 | SOP-16 clip/probe, or desolder | as above | €15–50 | medium |
| TSOP-48 | TSOP48→DIP48 ZIF adapter, 0.5 mm | XGecu T48/T56, RT809H, Elnec/Dataman | €80–250, plus hot air | 48 pins to lift and re-seat |
| BGA-153 eMMC | BGA-153 socket, or four ISP wires | RT809H, EasyJTAG Plus, XGecu T56 + eMMC BGA-153 adapter | €100–300 | reball if chip-off; ISP needs the right pads |
| BGA NAND | BGA-152/132 socket | NAND-capable programmer with bad-block support | €150+ | high |
| PoP / SiP | none | rework station | — | not a home job |

Two traps:

- **Voltage.** Many camera SPI parts are **1.8 V**, not 3.3 V. The black CH341A clones are known to
drive 5 V on the SPI lines; check the board and use a 1.8 V adapter or a programmer with a
selectable rail.
- **Bus contention.** In-circuit the SoC still holds the flash pins. Read with the SoC held in reset
(or `/CS` lifted), never with the board powered; a clip that reads all `FF` is contention, not an
empty chip.

None of this is needed before the frame exists (`F086`), and the camera's own service mode (`F087`)
stays the cheaper route to a backup. These adapters matter only if the service route cannot produce
a full image.

## Before the body is opened

- **Battery out, cable out.** The body is currently in service mode (`04cb:ff80`, `F087`) and ignores
  the power switch. Exit is battery out, cable out, power on holding nothing.
- ESD strap, bare bench. No probing on a powered board; no USB while the board is open.
- **Do not pry a shield can.** `F086` says photograph it. A soldered can lifts pads when pried, and
  the can is not the answer — the marking underneath is, and it can wait for a second session.
- **B10/B11 need the heat spreader off.** It is what kept the SoC, DRAM and storage out of the
  earlier frames. If it is screwed, keep its screws with the step; if it is soldered or bonded, stop
  and photograph the seam — no prying.
- Do not touch the sensor, the shutter blades, or the flex-tail contacts. Do not desolder the sensor
  flex to reach the board's underside; photograph what is reachable and record what is not.
- Keep each step's screws with that step and photograph the step number beside them.
- The calibration part (serial EEPROM, if present) is per-body and irreplaceable (`D031`): photograph
  it, do not touch it.

## Camera settings — E-M10 II

| setting | value | why |
|---|---|---|
| exposure mode | **M** | fixed exposure across the set |
| ISO | **200** (base) | least noise, no auto drift |
| aperture | **f/5.6**, f/8 only for a flat chip top | MFT diffraction sets in around f/8; the chip top is flat, the pins are lit, not focused |
| shutter | 1/100 s under continuous light | tripod + 2 s anti-shock; electronic first curtain on |
| file | **RAW + LF JPEG** | RAW recovers shiny solder-mask highlights; JPEG is the quick review |
| focus | MF + 5×/14× magnify + peaking | AF hunts across a board and picks the wrong edge |
| white balance | fixed ~5000 K, or custom off a grey card | component colours must be comparable between frames |
| flash | **off** | on-camera flash gives specular blowout on solder mask |
| stabilisation | off on the tripod | — |

**Lighting.** Two diffused sources at roughly ±45°, plus one **raking** light for laser-etched
markings — they are low-contrast and only read when the light skims the surface. A phone torch
through white paper is enough for the raking light. Flag reflections with a black card; a circular
polariser only if reflections still dominate.

**Alignment.** Put a small mirror flat on the board and centre the lens in its reflection — the
sensor is then parallel. A copy stand or an inverted tripod column beats hand-holding; the E-M10 II's
Wi-Fi release avoids touching the camera.

**Working distance.** A 60 mm macro gives ~19 cm at 1:1 and is easy to light; a 30 mm macro gives
~9.5 cm, so light from both sides with small diffusers and watch for the lens shadow.

**Focus bracketing.** If the body has it enabled, 5–10 frames at a small step covers a view that is
not flat. For a chip top, one f/5.6 frame is enough.

**Scale.** A steel rule in every full-board frame. For each IC, one frame with the rule edge and one
tight frame without it.

## Shot list

IDs are stable: the index, the parts table and any future finding reference them. Do the bold rows
first — if the session is cut short, those are the two frames the project needs.

| ID | frame | must show | for |
|---|---|---|---|
| B00 | body, top plate on | front, top, mount, serial label (redact later) | reassembly |
| B01 | bottom plate off | battery well, tripod socket, serial label | record |
| B02 | back cover off | rear button flex (incl. dead `+album/delete`), LCD connector, hinge | `F022` |
| B03 | top plate off | dial/encoder flex board, `Fn` switch, antenna coil | `F022` |
| B03a | **the damaged dial layer** | contact membrane / conductive traces, both sides, before any cleaning | the original fault |
| B04 | main PCB in situ | top strip, SD cage, FPC connectors, flex routes | `F086` |
| B05 | shield cans in place | count, positions, soldered vs clipped, any label | `F086` |
| B06 | main PCB, component side | whole board, straight down, scale in frame | map |
| B07 | main PCB, solder side | whole board, same | map |
| B08 | board revision | silkscreen revision and any date/part labels, macro | record |
| B09 | every FPC connector | latch position before unplugging, cable route, label | reassembly |
| **B10** | **flash candidate(s)** | every large IC under the heat spreader: marking legible, package edges visible, designator in a second frame | **`F086`** |
| **B11** | **SoC** | marking, package, whether a die/DRAM is stacked on it (PoP), decoupling | **`F086`** |
| B12 | DRAM, if separate | marking and package | map |
| B13 | PMIC / regulators / inductors | markings; useful for rail mapping | optional |
| B14 | test pads and vias | any labelled cluster (`TP…`, `UART`, `JTAG`), with scale | debug port |
| B15 | serial EEPROM / calibration part | marking only, untouched | `D031` |
| B16 | lens mount contacts | contacts and sensor package, no cleaning | record |
| B17 | screws and brackets | laid out per step, numbered | reassembly |
| B18 | reassembled, powered off | the body went back together | record |

For every IC: one **tight** frame where the marking fills the frame (this is the one that answers
`F086`) and one **context** frame with the designator, neighbours and package outline (this is the
one the community uses).

## Legibility check before reassembly

Review every tight frame at **100 % on a laptop**, not on the camera LCD. If the second line — the
date code — is not readable, reshoot while the board is open. A blurred marking is a wasted teardown:
the body opens once, and `F086` stays blocked.

## Naming and storage

```
hardware/pcb/
  README.md          this file — protocol, index, parts table
  MANIFEST.sha256    sha256 of the full-res originals (originals are NOT in git)
  originals/         full-res ORF/JPEG — git-ignored, archived off-machine
  media/             committed derivatives: long edge 2400 px, q85, sRGB
```

Name a frame `xt1-b<NN>-<subject>-<seq>.jpg`, e.g. `xt1-b10-flash-marking-01.jpg`. Do not rename once
the index references it; a reshoot gets `-r2`.

Derivatives (Pillow is in `.venv-emu`; ImageMagick is not installed on this host):

```python
from pathlib import Path
from PIL import Image
src, dst = Path('hardware/pcb/originals'), Path('hardware/pcb/media')
dst.mkdir(exist_ok=True)
for p in sorted(src.glob('*.[oO][rR][fF]')) + sorted(src.glob('*.[jJ][pP][gG]')):
    im = Image.open(p).convert('RGB')
    im.thumbnail((2400, 2400), Image.LANCZOS)
    im.save(dst / (p.stem.lower() + '.jpg'), quality=85, optimize=True)
```

Hashes of the originals:

```bash
( cd hardware/pcb/originals && sha256sum * ) > hardware/pcb/MANIFEST.sha256
```

Keep EXIF `DateTimeOriginal` in the originals. A Pillow derivative drops EXIF, which is fine — the
original is the record. Strip GPS and the photographer's camera serial before any public copy.

## Index

Filled as frames land. `status`: `missing` · `shot` · `read` (marking transcribed) · `reshoot`.

| ID | file | shows | part / designator | status |
|---|---|---|---|---|
| B10 | | flash candidate | | missing |
| B11 | | SoC | | missing |

## Parts table

One row per IC larger than ~4 mm. **Marking verbatim**, including the date-code line. Package and pin
count from the package edges; pin 1 marked. Confidence uses the project's labels.

| designator | marking (verbatim) | package | pins | function (inferred) | confidence |
|---|---|---|---|---|---|
| | | | | | |

## Publication — for the community

- The repo is **private** today. Publishing the set is a separate decision, not automatic.
- There is no `LICENSE` file in the repo yet. Choose one before a public release; CC BY-SA 4.0 is the
  usual fit for a documentation set. The owner's call, not the agent's.
- Redact before publishing: the **body serial** (bottom plate), any MAC/UID label, and the
  photographer's EXIF serial/GPS. Keep an unredacted private copy; the project already treats serials
  as sensitive (`docs/OUTREACH-ask-fujihack.md` §50).
- Publish full-res where the world can fetch it (archive.org item or a release), keep
  `MANIFEST.sha256` in git so the set is verifiable, and carry the 2 400 px derivatives here.
- What makes the set more useful than photos: designators, verbatim markings, package and pin count,
  measured dimensions (calipers), connector part numbers, board revision, and which rail each
  regulator feeds if traced.

## What this set cannot answer

- **Whether the boot chain verifies the image.** Needs a dump and disassembly, not a photo. It is the
  gate that decides whether a persistent patch can ever boot.
- **The flash-offset ↔ virtual-address map.** Needs a dump.
- **Whether the part is readable in-circuit.** Needs the package, a datasheet and a bus-contention
  check; the photo only starts that.

This set removes exactly one gate — the part and package — and it is the one that has to fall first.
