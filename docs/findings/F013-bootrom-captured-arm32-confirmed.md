# F013 — The boot ROM is captured, matches a third party's known-good hash, and settles the processor architecture

**Date:** 2026-11-06 · **Experiment:** 15 · **Agent:** Lhan (01/05/06)
**Camera touched:** yes — one non-persistent byte to config **RAM**, restored on
completion. Authorised by the operator at 02:57 (`debugflag: both`) *after* that
exposure was corrected on the card. No NVRAM write, no flash write.

---

## Task

Two things, in one jig-mode session:

1. Capture the **FF4227 boot ROM** — the 16 KiB first-stage loader that
   [F008 §7](F008-firmware-image-and-the-dump-circularity.md) predicted was reachable
   over the service interface, on a body FujiHack described as needing JTAG or silicon
   extraction to reach.
2. Enable Fujifilm's **native debug logging** (`ff80 syslog`) and see whether anything
   comes out.

And behind both, the question that actually blocks the firmware workstream: **what
processor is this?** Every lead in [F011](F011-isomenu-same-table-407-slots.md)
terminates in "needs a disassembler", and a disassembler needs an architecture. Until
now that was **Unknown** — "EXR Processor II" is a marketing name, and the string tables
that produced F010/F011 are architecture-agnostic data.

## Hypothesis

- **Boot ROM:** likely to work. `'X-T1'` is named *explicitly* in `cmd_bootrom`'s
  supported-model list — unlike `cfgdata dump`, where the X-T1 was absent and F012
  flagged a clean refusal as genuinely plausible. Stated beforehand as the more
  confident of the two.
- **syslog:** no expectation. The subsystem's existence in stock 5.52 is established
  from strings (`OSD DEBUG MODE SCREEN SELECT`, `C:\DEBUG`), but nothing said it emits
  anything with no debug build and no fault in progress.
- **Architecture:** ARM was the working guess from the era and class of SoC. A guess,
  explicitly not evidence, and recorded as such before the dump existed.

## Method

Operator in jig mode (`04cb:ff80`), access granted by the udev rule per F012.
All camera access through `tools/ff80-guard.sh`; `fffw` at `ccee949`.

`cmd_bootrom`'s actual logic, read from source before running it rather than inferred
from its console output — which matters, because the output is misleading if you assume
the magic is a header:

```python
addr = 0x80000000
xf7 = jig.set_config_usb_debug(1)                       # the one-byte RAM write
r = jig.debug_read_ram(addr + 0x3ff0, size = 0x10)      # LAST 16 bytes of the region
if len(r) == 0x10 and r[0:4] == b'JASM':
    r = jig.debug_read_ram(addr, size = 0x4000)         # then the full 16 KiB
    if hashlib.sha1(r).hexdigest() == 'bed698ed1d91b5c29ce7c5d650156e6100c32cce':
        print('Found FF4227 bootrom at', hex(addr))     # prints ONLY on hash match
jig.set_config_usb_debug(xf7)                           # flag restored
```

So `JASM` is a **trailer at `0x3ff0`**, not a header — the dump's first bytes are
`0800 00ea`, which is why "the magic is missing" was a false alarm worth checking
rather than reporting. And the `Found FF4227` line is reachable *only* on a full-image
SHA-1 match, which makes it a far stronger statement than a magic check.

Per [D039](../../DECISIONS.md): a bulk read is accepted only on **determinism** plus an
**identity anchor from another source**. Both were taken — a second independent
`bootrom` read, and the independent hash comparison below.

Disassembly: Ghidra 12.2 headless, `/opt/ghidra` (see
[`../../reverse-engineering/ghidra/README.md`](../../reverse-engineering/ghidra/README.md)),
imported as `ARM:LE:32:v5t`, raw binary, load base `0x80000000`. Artifacts regenerated
by `reverse-engineering/ghidra/scripts/DumpDisasm.java`.

## Results

### 1. The boot ROM came out, and it is the FF4227

```
$ ff80-guard.sh bootrom -o protocol/jig/bootrom/bootrom-20261106-025946.bin
Found FF4227 bootrom at 0x80000000
Saved 16384 bytes
```

| Check | Result |
|---|---|
| Size | 16384 bytes, exactly `0x4000` |
| **SHA-1 vs `fffw`'s recorded FF4227 value** | `bed698ed1d91b5c29ce7c5d650156e6100c32cce` — **exact match**, verified independently with `sha1sum`, not taken from the tool's message |
| Determinism (D039) | second read **byte-identical**, `cmp` clean, same sha256 |
| `JASM` trailer at `0x3ff0` | `4a41 534d 5f41 5f31` → **`JASM_A_1`** |

**This is the strongest-verified artifact in the project, and it is verified
differently from everything before it.** F012's calibration dump was anchored to *this
camera* by its serial. This one is anchored to a **stranger's independently recorded
hash of the same part**. A misaddressed read, a truncated read or a transport fault
cannot produce a 16 KiB image whose SHA-1 collides with a value published by someone
else before we started. There is no inference step: the hashes match or they do not.

The trade-off is the mirror image of F012's. Because the hash matches a third party's,
this image is **not** specific to your body — it is the same ROM in every FF4227
camera. It is therefore *not* a safety artifact (nothing here is at risk of being lost,
and nothing here is yours), whereas the calibration data is and remains the one
irreplaceable file (D031).

### 2. Architecture: ARM32 little-endian. **Confirmed.**

Ghidra, with no hints beyond the processor selection:

```
instructions : 765
functions    :  23      (found by the analyser on its own, unprompted)
```

765 coherent instructions and 23 functions out of 16 KiB is not what a wrong
architecture produces — a mis-set processor yields scattered garbage and near-zero
recovered functions. Supporting detail, all internally consistent:

- Standard prologues: `stmdb sp!,{r4,...,r12,lr}` at `80000304`
- `bl` targets that resolve **inside the image** and land on function entries
  Ghidra identified separately (`80000368 bl 0x80000b50`, called five times in a row
  with incrementing arguments — a register-init loop)
- A hardware spin-wait at `80000354`: `ldr r0,[r6,#0x80]` / `tst r0,#0x10000` /
  `beq 0x80000354` — poll a status bit until a block comes ready

The decisive part is the reset path. The vector table needed
`ForceDisasm.java` because a raw binary has no declared entry point, so the analyser
had not claimed it:

```
80000000  080000ea  b 0x80000028        ← reset vector
80000004  00f020e3  msr ,#0x0           ← 0xe320f000, the ARMv5 canonical NOP
   ...    (0x08..0x1c identical)
80000024  feffffea  b 0x80000024        ← branch-to-self: unhandled vector
80000028  d3f021e3  msr cpsr_c,#0xd3    ← reset handler, first instruction
8000002c  ecd19fe5  ldr sp,[0x80000220] ← then set up the stack
```

`msr cpsr_c,#0xd3` is the most diagnostic single instruction in ARM boot code:
`0xd3` = mode `0x13` (**Supervisor**) with `I` and `F` both set (**IRQ and FIQ
masked**). Enter SVC with interrupts off, then load `sp`. That sequence is ARM and
nothing else, and it is exactly where a `b` at the reset vector should land.

**This unblocks the firmware workstream's binding constraint.** The main-application
carve can now be loaded with a processor setting that is measured rather than guessed.

### 3. syslog: nothing came out

```
$ ff80-guard.sh syslog -o …/syslog-20261106-030026.bin     → exit 120, 0-byte file
$ ff80-guard.sh syslog                                      → "syslog: got 0 bytes"
```

Two attempts, one to a file and one to the console. The command **ran** — it is not
refused, not unsupported, and the flag write plainly worked since `bootrom` succeeded
in the same session through the same mechanism. It simply returned no data.

**Recorded as a null result, explicitly not as "syslog is unsupported on the X-T1".**
Distinguishing those is the whole of D023/D027: an empty buffer is equally consistent
with *no log subsystem on this body*, *a log that is empty when nothing has faulted*,
and *a log that needs a trigger or a different page we have not identified*. Nothing
here chooses between them. The 0-byte file is kept rather than deleted so the null is
auditable.

### 4. Addendum, same session: the main application is ARM32 too. **Confirmed.**

§2 deliberately scoped its result to the boot ROM and recorded the main application as
**Inferred**, with the warning that it must be checked rather than assumed. It has now
been checked, and the inference held.

`carve-0x00700000-0x00840000.bin` (1.25 MiB, from `tools/fw-carve.py`) imported as
`ARM:LE:32:v5t`:

```
instructions : 24216
functions    :  1702      (analyser-found, no symbols, no entry point, no hints)
```

The count alone would not be enough — a wrong architecture can still manufacture
functions over data. What settles it is that the recovered code is recognisably
**compiler output**, in four independent idioms:

```
00700050  011041e2  sub r1,r1,#0x1
00700054  04b02de5  str r11,[sp,#-0x4]!     ← APCS frame-pointer prologue
00700058  00b08de2  add r11,sp,#0x0
0070005c  070051e3  cmp r1,#0x7             ← switch bounds check
00700060  01f19f97  ldrls pc,[pc,r1,lsl #0x2]  ← jump table, indexed load into PC
00700064  0d0000ea  b 0x007000a0            ← default case
   ...
007000ac  1eff2fe1  bx lr                   ← ARMv5T interworking return
```

1. **A compiled `switch`.** `cmp` against a bound, then a *conditional* `ldrls pc` into
   a jump table, then a branch to the default case. That three-instruction sequence is
   the standard ARM compiled-switch idiom and it is far too specific to appear by
   chance in misaligned data.
2. **Frame pointers.** `str r11,[sp,#-0x4]!` / `add r11,sp,#0x0`, and at `007002d0` the
   multi-register form `stmdb sp!,{r4,r5,r6,r7,r11,lr}` / `add r11,sp,#0x14` — with the
   `#0x14` offset *correctly matching* the five registers pushed below `r11`.
3. **`bx lr`**, the ARMv5T return — which also means the `v5t` variant choice is right,
   not merely close.
4. **A struct copy** at `007002f4` onward: loads from `[r5,#0x10/0x14/0x18/0x20]`,
   stores to `[r4,#0x0/0x4/0x8/0x20]`. Field-by-field, consistent strides, a
   `cmp`-free straight line. Textbook compiled C.

Conditional suffixes (`ldrls`) on 4-byte instructions also rule out Thumb for this
region.

**So the main application and the boot ROM share an ARM32 little-endian core**, and the
thing that made this worth testing separately — that an imaging SoC of this generation
can carry DSP or coprocessor cores with different ISAs — turns out not to apply to this
region. Other regions of the 42.6 MiB payload are still untested and may differ.

One number needs stating honestly rather than buried: 24216 instructions × 4 bytes is
**~7.4% of the carve's bytes**. That is *not* a sign of a bad load. In a raw binary with
no symbols, no entry point and no relocations, the analyser only disassembles outward
from entry points it can discover for itself; the rest stays undefined whether it is
data or merely unreached code. 7.4% is a **floor on what is there, not a measure of how
well it worked** — the same caveat as §2's "23 functions is a first pass".

### 5. One thing still unexplained

F012's open question stands: jig `info` reports `08 FW Version?: 2.39`, while the
camera reports `Ver5.52` over PTP and the official image decodes to 5.52. Different
field, the tool's own label carries a question mark. **No theory**, and the boot ROM
does nothing to settle it — plausibly a boot-loader or jig-protocol version, which
would be unsurprising and is still only a guess. Left open.

## Evidence

| | |
|---|---|
| `protocol/jig/logs/20261106-025946-bootrom.log` | the capture, with full argv and device line |
| `protocol/jig/logs/20261106-025957-bootrom.log` | the determinism re-read |
| `protocol/jig/logs/20261106-030026-syslog.log`, `…-030122-syslog.log` | both null attempts |
| `protocol/jig/MANIFEST.sha256` | hashes; the blobs are gitignored (D031) |
| `reverse-engineering/ghidra/reports/bootrom-disasm.txt` | census, functions, reset path |
| `reverse-engineering/ghidra/reports/carve-0x00700000-arm32.txt` | §4: the main-app carve census and the compiler idioms |
| `reverse-engineering/ghidra/scripts/DumpDisasm.java` | regenerates the above |
| `reverse-engineering/ghidra/scripts/ForceDisasm.java` | the vector-table assertion, kept separate on purpose |

## Confidence

| Claim | Label |
|---|---|
| 16 KiB at `0x80000000` is the FF4227 boot ROM, and this is a faithful read of it | **Confirmed** — third-party SHA-1 match + determinism + `JASM_A_1` |
| The boot ROM is ARM32 little-endian; reset enters SVC with interrupts masked | **Confirmed** — reset path disassembles correctly and coherently |
| The **main application** is also ARM32 little-endian (`v5t`) | **Confirmed** — §4. Upgraded from Inferred *within this finding*: it was recorded as Inferred in §2 with "must be checked, not assumed", then checked in the same session. 1702 analyser-found functions plus four independent compiler idioms — jump-table switch, APCS frame pointers with a matching offset, `bx lr`, field-by-field struct copy. Scope: **this carve** (`0x00700000–0x00840000`). Other regions of the 42.6 MiB payload are untested and may use a different core. |
| `syslog` returns no data on this body in this state | **Observed** — twice |
| `syslog` is unsupported on the X-T1 | **Unknown** — see §3 |
| The one-byte debug flag is non-persistent | **Inferred** from source (`write_config_data` → RAM, restored on exit) and consistent with observation; not independently verified, and `cfgdata save` stays barred |

## Limitations

- **23 functions is a first pass on a raw binary**, with no entry point, no symbols and
  no vector table declared until we asserted one. It is a floor, not a count.
- **No function here is named.** Nothing in this finding claims to know what any of
  them *does*. Per D033/D037 that needs the callers, and in this image most calls into
  hardware go through register addresses whose peripheral map is unknown.
- `0x80000000` is the address `fffw` reads from and the address the ROM is coherent at —
  which is good evidence it is the real load address, though both reads come from the
  same source. Unlike a carve base, it was not chosen by us.
- The architecture result **does not advance objectives #1 or #2 by itself.** It removes
  the blocker in front of the leads that might.

## Next action

1. ~~Load the main-application carve and verify the architecture transfers.~~
   **Done in this session — see §4. Confirmed.**
2. **The F011 leads are now reachable:** `ISOMENU`, `DRVMENU`, `RECS1LOCKISO` — find the
   code that references those table slots, in a carve that now disassembles properly.
   This is the first firmware-side work capable of saying anything about the dead ISO
   and DRIVE dials, and it was blocked on exactly the constraint this finding removed.

   **One obstacle to expect, and it is structural, not incidental:** the carve's base is
   a *traceability convention*, not the real virtual base (`tools/fw-carve.py` header).
   Absolute pointers inside the image therefore do not resolve, so the usual route —
   find the string, follow references to it — will show unmapped targets. Establishing
   the real load address is still an open TASKS item and is likely the next genuine
   blocker. Worth saying now rather than rediscovering it as a surprise.
3. **Carve the regions the string tables live in** and check whether they are also
   ARM32. §4's result is scoped to `0x00700000–0x00840000`; nothing licenses extending
   it across 42.6 MiB.
3. Leave `syslog` alone until there is a reason to expect output; chasing an empty
   buffer with no hypothesis is how the retracted verdicts happened.
4. Still owed to the operator from F005: reset the camera's image settings
   (Classic Chrome / highlight −2 / shadow +2 / NR +2 / DR 400 / WB daylight, since
   moved to PRO Neg.Hi by something unidentified). Needs a normal-mode PTP session.
