# Ghidra — install, project location, and why neither lives in this repo

## Install

| | |
|---|---|
| Version | Ghidra **12.2** PUBLIC, build `20261016` |
| Install path | `/opt/ghidra_12.2_PUBLIC`, reached as **`/opt/ghidra`** |
| On PATH | `ghidra` (GUI), `ghidra-headless` (analyzeHeadless) |
| User settings | `~/.config/ghidra/ghidra_12.2_PUBLIC` — licence acceptance, theme, Java home |
| Installed by | `tools/install-ghidra-opt.sh` (one `sudo`; `--check` previews it without root) |

Source archive, so the install is reproducible without keeping 543 MiB of zip:

```
https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip
sha256  2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67
```

Both verified: the URL returns HTTP 200, and the hash is the measured hash of the
downloaded file — the same value for the copy in `~/Téléchargements` and the copy this
project downloaded independently, which is how the duplicate was identified as safe to
remove.

## Java

Ghidra 12.2 declares `application.java.min=25` with **no** maximum
(`Ghidra/application.properties`). This host runs:

```
java version "26.0.1" 2026-04-21   (/usr/lib/jvm/jdk-26.0.1-oracle-x64)
```

26 ≥ 25 and unbounded above, so it is in range — **and it was checked rather than
reasoned about**: `analyzeHeadless` was launched on this host and printed its usage
banner. No JDK install is needed. (Confidence: Confirmed.)

## Project location

```
~/Projects/XT1-Revival/ghidra-projects/XT1.gpr
~/Projects/XT1-Revival/ghidra-projects/XT1.rep/
```

**Outside this repo, deliberately.** A Ghidra project is a 18 MiB-and-growing binary
database holding a copy of the analysed image, so it falls under SAFETY rule 8's
spirit the same way the firmware blobs do: keep the hashes and the procedure in git,
keep the blobs out. `.gitignore` already excludes `reverse-engineering/ghidra/*.gpr`
and `*.rep/`; the project is kept one level up from the repo so that exclusion can
never be the only thing standing between a 40 MiB image and a commit.

Currently imported:

| Program | Base | Base is | Processor |
|---|---|---|---|
| `module-0x0193ffb8-main-app.bin` (3.99 MiB) | `0x0193ffb8` | a **real address** | `ARM:LE:32:v5t` |
| `bootrom-20261106-025946.bin` (16 KiB) | `0x80000000` | a **real address** | `ARM:LE:32:v5t` |
| `carve-0x00700000-0x00840000.bin` (1.25 MiB) | `0x00700000` | a **convention** — superseded | `ARM:LE:32:v5t` |

**Updated 2026-11-06 by [F014](../../docs/findings/F014-main-module-load-base-solved.md)
and D041.** The main application's real virtual base is now Confirmed:

```
vaddr = payload_offset + 0x0123ffb8
```

So address-absolute reasoning is legitimate in the main-app program and absolute pointers
resolve. The old 1.25 MiB carve is kept only so F013's census stays auditable — **quote
addresses from the main-app program, not from it.**

**Processor: analyse the main module at `ARM:LE:32:v7`, not `v5t`
([F068](../../docs/findings/F068-the-screens-are-dispatched-by-index.md) §7).** The core
executes `movw`/`movt` immediate pairs (ARMv6T2+), which a v5t disassembly misreads as data —
so a v5t import silently breaks every function that loads a pointer that way. `v5t` decoded the
common subset, which is why F013/F014 still succeeded; `v7` additionally recovers those. F013's
ARM32-LE result and F014's base solve are unaffected (v5t ⊂ v7).

```
ghidra-headless ~/Projects/XT1-Revival/ghidra-projects XT1 \
  -import .../module-0x0193ffb8-main-app.bin \
  -processor ARM:LE:32:v7 \
  -loader BinaryLoader -loader-baseAddr 0193ffb8
```

The boot ROM is a separate image at its own real address: `0x80000000` is where the jig
interface read it from and where `fffw`'s `bootrom` command looks for it. It is where
ARM32 was first established — see
[F013](../../docs/findings/F013-bootrom-captured-arm32-confirmed.md) — and F014 then
confirmed the same core across the main module's full 4 MiB, so that is no longer an
inference carried between images.

**For any OTHER region of the payload the old convention still holds:** load at base =
payload offset, accept that pointers will not resolve, and solve the region's base with
`tools/fw-find-base.py` before quoting a virtual address out of it. Payload offsets
remain this repo's lingua franca because they stay correct either way (D041).

## Scripting: use `.java`, not `.py`

Ghidra 12.2 ships **PyGhidra but not Jython**, and PyGhidra needs its `pyghidra`/`jpype`
Python libraries pip-installed before a `.py` script will run at all. On a stock
`/opt` install, `-postScript foo.py` fails with:

```
SCRIPT ERROR: Ghidra was not started with PyGhidra. Python is not available
```

Checked, not assumed — the first version of `DumpDisasm` was written in Python and
rejected exactly this way. A `.java` GhidraScript is compiled by Ghidra on the fly with
zero extra dependencies, so that is what this project uses.

```
scripts/DumpDisasm.java    read-only: census, functions, a disassembly window
scripts/ForceDisasm.java   asserts "there is code here" — CHANGES the Ghidra DB
```

**The split is deliberate.** `DumpDisasm` reports what the analyser decided on its own;
`ForceDisasm` records an analyst's claim. Mixing them would make it impossible to tell
afterwards which addresses Ghidra found unprompted and which ones we insisted on — and
that distinction is exactly what D033/D037 exist to protect. Neither touches the camera;
the only thing written is our own analysis database.

Reports land in `reports/` as plain text so every address quoted in a finding has a
regenerable artifact behind it:

```
ghidra-headless ~/Projects/XT1-Revival/ghidra-projects XT1 \
  -process bootrom-20261106-025946.bin -noanalysis \
  -scriptPath ~/Projects/XT1-Revival/xt1-revival/reverse-engineering/ghidra/scripts \
  -postScript DumpDisasm.java /absolute/out.txt 0x80000000 60
```

Two traps worth knowing:

- `analyzeHeadless` **exits 0 even when the script errors**, and piping it into `tail`
  hides the real status the same way D035's `PIPESTATUS` bug did. Capture `$?` from the
  unpiped command and grep the log for `ERROR` separately.
- The output path must be **absolute**. The script's working directory is not yours
  (D034, again).
