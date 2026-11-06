# XT1 Revival — technical research record

**For:** a technical reader who wants the whole picture and the reasoning behind it,
without reading nineteen findings end to end. This is a synthesis, not a replacement:
every claim here points at the finding that owns it, and **the finding is authoritative**
if the two ever disagree.

**For agents:** read [`AGENT-GUIDE.md`](AGENT-GUIDE.md) first. It carries the operating
rules; this document carries the state of knowledge.

**As of 6 November 2026** — findings F001–F019, decisions D001–D048.

---

## Contents

1. [Scope, and how claims are graded](#1-scope-and-how-claims-are-graded)
2. [The hardware fault, as measured](#2-the-hardware-fault-as-measured)
3. [Channel A — USB / PTP](#3-channel-a--usb--ptp)
4. [Channel B — the service (jig) protocol](#4-channel-b--the-service-jig-protocol)
5. [Firmware static analysis](#5-firmware-static-analysis)
6. [The error record](#6-the-error-record)
7. [Open questions, ranked](#7-open-questions-ranked)
8. [Evidence index](#8-evidence-index)

---

## 1. Scope, and how claims are graded

The project's governing risk is named in the directive: *do not claim a setting is
controllable merely because it appears in a configuration listing.* That is not a
hypothetical. On Fuji bodies libgphoto2 **fabricates** a property list — it appends 60
vendor property codes to every Fuji camera's declared capabilities, 44 of them commented
`/* seen on xt3 */`, a body two generations newer. This camera rejects **all 60**
(`0x200A PTP Device Prop Not Supported`). A matrix built from a config listing would have
claimed X-T1 support for features Fujifilm shipped in 2018. (F004, D006 — Confirmed.)

So every claim carries one of five labels, and the bar for each is explicit:

| Label | Bar |
|---|---|
| **Confirmed** | directly verified, reproduced or cross-anchored, evidence on disk |
| **Observed** | seen once, in one configuration, not reproduced |
| **Inferred** | follows from other evidence; not directly tested |
| **Unknown** | open, with a named next step |
| **Disproved** | tested and false |

Two bars are deliberately higher than convention:

- **A write is only "honoured" when the value appears in the EXIF of a frame the camera
  took afterwards** (D015, D019). Not when the command returns success; not when a
  read-back merely answers. The read-back *value* must match the request, and a mismatch
  is a third outcome distinct from success and failure.
- **A bulk read is only accepted on determinism plus an identity anchor obtained through a
  different protocol** (D039). 4 MB of high-entropy bytes is what a correct read and a
  misaddressed read have in common.

§6 is the log of what happened when these bars were not yet high enough. It is the part of
this document most worth reading.

---

## 2. The hardware fault, as measured

Per the owner, the entire upper-left plate is non-reporting: ISO dial and the
drive/mode dial (`BKT`, `CH`, `CL`, `S`, panorama, `Adv`). Independently, the
**shutter-speed dial on the upper *right* plate** displays `A` at every position (F003,
Observed) — so the damage is not confined to the left side as first described, or the two
plates share a flex.

What the firmware receives from the dead dials was established by five observations, and
the result closed off the cheapest possible fix:

| Probe | Result | Meaning |
|---|---|---|
| ISO dial position as displayed | a **fixed number** | firmware is decoding a valid, non-`A` dial code |
| `ISO AUTO SETTING` menu | **greyed out** | corroborates: that menu only opens at dial position `A` |
| ISO on an `Fn` button | assignable, **no effect** | the assignment is accepted and the handler declines |
| ISO tile in the `Q` menu | renders live value, **not editable** | — |
| DRIVE dial | stuck at **single frame** | the benign position; stills shooting unaffected |

**The zero-hardware fix is Disproved** (D005). If the ISO dial had reported `A`, Auto-ISO
would have been live and its range editable from the undamaged rear buttons — objective #1
solved with no hardware at all. It does not. Three independent camera-side paths to ISO are
blocked, and the *manner* of blockage (an `Fn` handler that accepts then declines) argues
the firmware's UI layer treats the dial as authoritative.

That says nothing about the PTP property layer, which is a different code path. §3 is the
story of that distinction turning out to be the whole project.

One route D005 did **not** close, and it is still on the table (D011, Inferred, not
started): the dial is an absolute-position encoder, so **bridging the contacts for the `A`
detent** would make the firmware read `A` and bring Auto-ISO live with a solder joint.
Needs the contact pattern determined first; safety rules 4 and 5 apply in full; and it
pins ISO to Auto permanently unless a switch is fitted.

---

## 3. Channel A — USB / PTP

### 3.1 The mode gate

The camera has three PC-connection modes — `MTP(PTP)`, `PC SHOOT AUTO`, `PC SHOOT FIXED`
(F003, verbatim from the camera's menu). This is **not** the five-mode menu of the X-T2
and later; see §3.6.

The mode is the single largest discontinuity in the project:

| Mode | Properties the camera declares | Image capture |
|---|---|---|
| `MTP(PTP)` — the **default** | **4** | no |
| `PC SHOOT FIXED` | **168** | **yes** |

In `MTP(PTP)` the camera presents as a card reader: four properties, twenty-four
operations, none of them capture, and *none* of `0x500F` ISO, `0xD201` DRIVE or `0xD207`
PriorityMode. **Read at face value, that configuration says remote control is impossible.**
It is not a result; it is the wrong mode. One full session was spent producing that
non-answer (F004), and the trap is structural rather than careless — the storage profile
and a genuine refusal are indistinguishable from the host side.

`PC SHOOT FIXED` is the only mode this project uses (D013). Every capability row is scoped
to a recorded mode, and no writability verdict is accepted from a session whose mode was
not controlled (D009).

### 3.2 What is writable — the Milestone 01 answer

**Confirmed: ISO can be set over USB PTP on stock firmware, and the camera exposes frames
at the written value.** Objective #1 has a working route. (F005; full matrix in
[`../protocol/usb-ptp/capability-matrix.md`](../protocol/usb-ptp/capability-matrix.md).)

```
$ gphoto2 --set-config prioritymode=USB --set-config iso=400 --capture-image-and-download
Camera Model Name : X-T1
Software          : Digital Camera X-T1 Ver5.52
ISO               : 400        <- the written value, read from the delivered frame
```

Reproduced at ISO 200. The sensor gain the camera applied was the host's, not the dead
dial's — **the tethering code path does not read the dial.** That was the single hinge the
whole external-controller approach hung on.

| Property | PTP code | Verdict |
|---|---|---|
| `iso` | `0x500F` `ExposureIndex` | **Confirmed**, EXIF-verified ×2, **session-scoped** |
| `shutterspeed` | `0x500D` `ExposureTime` | **Confirmed**, EXIF-verified — hidden from the declared list, works anyway |
| `expprogram` | `0x500E` | **Confirmed** — `M`, `A`, `S` accepted; `P` refused |
| `prioritymode` | `0xD207` `FUJI_PriorityMode` | **Confirmed** — and already `USB` on entry |
| film sim, highlight, shadow, colour, sharpness, NR, DR, WB | various | **Confirmed**, EXIF-verified |
| `capturemode` (DRIVE) | `0xD201` `FUJI_ReleaseMode` | **Unknown** — 6 writes refused, see §3.4 |
| remote release, live preview | `0x100E` / preview | **Confirmed** |

Three consequences worth stating separately:

1. **The stuck-aperture-priority fault is not a constraint on the tethered path.** Shutter
   speed and exposure mode are both writable, so full manual exposure exists over USB.
2. **Auto-ISO is reachable over PTP** (`0xFFFFFFFF`), and the body genuinely meters it —
   it chose ISO 800 at 1/60 unprompted. D005 disproved Auto-ISO *through the camera's
   menu*; it did not disprove the feature.
3. **Milestone 06's entire dependency is already satisfied by stock firmware.** The film
   recipe surface is writable now, years earlier in the plan than expected.

`prioritymode` deserves a note because it inverts an early assumption. It was nominated as
*the* mechanism for taking authority from the dials (D003), from libgphoto2's own source
comment `d207 -> 2 (USB control)`. In practice an ISO write **landed while the
`prioritymode` handover itself failed** (F007). It is not a precondition. That simplifies
the accessory.

### 3.3 The limit that shapes the product

**A host-written ISO does not survive the session closing.** Re-read in a fresh session and
the camera reports its own value again — verified repeatedly, most recently 6 November
(320 written and read back, then 2000 in the next session).

This is a design constraint, not a defect: the deliverable is **"camera plus attached
controller"**, not "repaired camera". The controller must hold a session open, or re-assert
on every reconnect. It also means **the ISO write and the exposure must share one session**
— which is exactly why the §7.1 test is harder than it sounds.

### 3.4 DRIVE, and a withdrawn explanation

`0xD201` is declared read-write with an enumeration containing **exactly one** legal value.
Six writes refused, value unchanged, refusals well-formed.

F005 recorded this as Disproved, reasoning that the camera was declaring one release mode
legal and holding to it. **That reasoning has been withdrawn** (D043), on evidence rather
than doubt: `expprogram` enumerated **three** accepted values on 5 November and **one** on
6 November. The enumerations are **dynamic — they mirror the camera's current state**, so
"one legal value" is a symptom of that mirroring and not proof a setting is unreachable.

A second corroboration arrived on 6 November: the ISO enumeration itself changed size,
17 entries on 5 November (200…6400 + Auto) against **21** today (adding 100 and
12800/25600/51200, the extended range). Same property, same mode, different list.

So **objective #2 is Unknown, not Disproved.** The refusals were real; the story attached
to them was wrong. Per D007 it stays last in priority — the dial is stuck in the benign
position — but a Disproved label resting on withdrawn reasoning is worse than an Unknown
one, because it stops anyone looking again.

A separate ceiling stands regardless (D004): `capturemode` covers five release modes, while
the physical dial also carries BKT, ADV, multiple exposure, panorama and movie. Even a
perfectly working write is a **partial** replacement for that dial.

### 3.5 The write blockade — the main practical obstacle

Property writes are **intermittently refused with `0x2019 PTP Device Busy`**, while reads
continue to answer instantly and correctly. Same cable, same mode, same session shape that
worked minutes earlier. (F006, F007, D022.)

What is established:

- It is **not** mode, cable, battery or the dials. Reads, the 119-entry config profile, the
  21-entry ISO enumeration and live preview all work while writes are refused.
- It **clears on re-enumeration.** On 5 November the blockade lifted by itself at the exact
  moment the camera re-enumerated (device `010` → `011`).
- A **tethered session that dies badly appears to cause it** (Inferred). Our tooling
  crashed mid-tether at 11:24 on 5 November; the refusals began there.
- It **recurs**, and that is the part that matters. A one-off wedge is a lab nuisance; a
  recurrent state where a dropped USB session leaves the camera refusing writes until it
  restarts is a direct threat to the walkaround product. Session robustness is therefore a
  **Milestone 04 acceptance requirement**, not a polish item.

New on 6 November, and the sharpest observation yet — **Observed, one session, needs
reproducing**: the write that landed was the **first session after enumeration** (15:54:18,
read back `320`). Every subsequent session that day was refused, including four attempts
within the next 70 seconds:

```
15:54:18  session 1   write ISO 320   -> read-back 320       LANDED
15:55:03  session 2   write ISO 320   -> 0x2019 Device Busy  refused
15:55:11  session 3   ...             -> refused
15:56:12  session 4   ...             -> refused, read-back 1600
```

If "the first tethered session after enumeration can write, later ones cannot" survives
testing, then the remedy is mechanical (reset the bus, then write) and — importantly — **a
probe session must never be spent before the session that matters.** That is probably what
consumed the 6 November attempt at §7.1. `tools/xt1-usb-reset.py` exists to test the
host-side half of this (`USBDEVFS_RESET`; no PTP command, cannot reach firmware or
calibration) and is **written but never yet run against a blockade**.

### 3.6 Connection modes: what the X-T2+ guide does and does not transfer

A widely-circulated guide documents **five** connection modes. That guide covers the X-T2,
X-T3 and X-T4. **This body has three** (F003, read off the camera's own menu). The
mapping, with the differences that matter:

| X-T2/3/4 mode | On this X-T1 | Consequence |
|---|---|---|
| USB card reader | ≈ `MTP(PTP)` | the default; the four-property trap of §3.1 |
| USB tether shooting auto | `PC SHOOT AUTO` | **never tested for property writes** — see below |
| USB tether shooting fixed | `PC SHOOT FIXED` | everything in §3.2 was measured here |
| Wireless tether shooting fixed | **absent** | the Wi-Fi channel, if any, is not this |
| USB RAW convert / backup restore | **absent** | no official settings backup on this body |

Two consequences, both load-bearing:

**There is no official settings backup for the X-T1.** The RAW-convert/backup-restore mode
is a later-generation feature; corroborated independently in libgphoto2's device table,
where that comment is attached to the **X-E3** (`0x02d6`, 2017) and the X-T1 carries a
single product ID (`0x02bf`) with no second personality. So the settings the 5–6 November
factory reset wiped had no restore path, and still do not. The `cfgdata` dump of §4 is a
*lower-level* artifact and **not** a settings backup — it is calibration data.

**`PC SHOOT FIXED` does not write frames to the SD card.** Frames go only to the host. For
a walkaround camera that is the wrong behaviour — the pictures need to be on the card.
`PC SHOOT AUTO` does save to the card, and **no property write has ever been attempted in
that mode.** That makes a new, cheap, high-value experiment: *does an ISO write land in
`PC SHOOT AUTO`?* If it does, the product's target mode changes. If it does not, the
walkaround shape needs rethinking even if §7.1 comes back positive. (Recorded as F018.)

Also from that guide, and we should have found it ourselves: **`AUTO POWER OFF` → `OFF`**.
The camera dropping off the bus has interfered with roughly half the experiments on record.

### 3.7 Host-side notes

- `gphoto2` is staged into a **user-local prefix**, `~/.local/xt1-tools`, because this host
  has no passwordless sudo (D001, F001). `libgphoto2` 2.5.31 was already present. Its
  iolibs include `ptpip`, so the Wi-Fi channel is reachable with the same tooling.
- libgphoto2 explicitly supports this body with capture flags:
  `{"Fuji:Fujifilm X-T1", 0x04cb, 0x02bf, PTP_CAP|PTP_CAP_PREVIEW}`. The sibling X-T10 one
  line below has flags `0`. This is one of the *better*-supported Fuji bodies of its
  generation (F002).
- **gvfs claims the camera on sight.** GNOME's `gvfsd-gphoto2` holds USB interface 0 and
  every command fails with `Could not claim the USB device` until it is released (D012).
- **The port must be pinned.** gphoto2 enumerates any mass-storage device with a `DCIM`
  folder as a camera and sorts it ahead of the X-T1 — a mounted Ventoy install stick on
  this machine silently received an entire session's commands, answering *"This camera does
  not provide any configuration options"*, which is indistinguishable from the `MTP(PTP)`
  profile. `xt1-gphoto2` now pins the port from `lsusb` and refuses to run with no `04cb`
  device present (D047).

---

## 4. Channel B — the service (jig) protocol

### 4.1 It exists on this body

Powering on with **shutter + up** held, USB connected, makes the camera enumerate as
**`04cb:ff80`** instead of `04cb:02bf`. Confirmed on the first attempt, 53 seconds into the
probe (F009).

This is a different protocol stack, not a relabelled one:

| | |
|---|---|
| `bInterfaceClass` | **255 — Vendor Specific** (PTP over USB requires `6/1/1`) |
| subclass / protocol | **33 / 255** |
| `iManufacturer` / `iProduct` / `iSerial` | **0 / 0 / 0** — no strings at all |
| Endpoints | bulk OUT 512 B · bulk IN 512 B · **interrupt IN** 8 B |

Command/response plus an event channel — the shape a diagnostics protocol needs. The whole
reading came from a prediction made an hour earlier out of a third party's Python source,
and then landed on the hardware.

It is also **the more stable of the two interfaces**: 165 consecutive `lsusb` samples over
12½ minutes with zero dropouts, against a body that was re-enumerating every couple of
minutes in PTP mode the same morning.

Access needed one `sudo`, for a udev rule scoped to `04cb:ff80` only — it cannot touch the
normal `02bf` personality (`tools/60-fujifilm-jig.rules`, `TAG+="uaccess"`). Note that
`fffw` ships its own rule using `GROUP="usbdev"`, a group that does not exist on this host,
so installing theirs would silently do nothing and look like a broken tool.

### 4.2 The calibration dump — the project's one irreplaceable artifact

```
$ ff80-guard.sh cfgdata dump
saved 4325376 bytes [0x0..0x420000]
```

The X-T1 is **not** in that command's tested-model list, so a clean refusal was a plausible
outcome. It is not what happened (F012).

4.1 MB of high-entropy bytes is exactly what a correct read and a misaddressed read have in
common, so per D039 two checks were required:

- **Deterministic** — a second independent read was byte-identical, same sha256, `cmp`
  clean. Excludes transport noise, short reads, buffer residue.
- **Identity-anchored across protocols** — at offset `0x11b`, as a string:
  `59333130303415111953B03021E39A`, byte-identical to the serial the camera reported over
  **PTP** a day earlier through an entirely different stack. No inference step: the
  observation is the claim.

Structural corroboration: an `S0_S_FUJIDSCFBLOG_DSF` magic, `X-T1`, `FUJIFILM`, `0005`
matching `FWUP0005.DAT`, internal codenames `LX40`/`T700`/`T650`, and populated blocks at
`0x0–0x80000`, `0x100000–0x140000`, `0x380000–0x420000` with **exactly `0xff`** between
them — unwritten flash. Noise does not produce clean erase blocks.

**One check failed and is reported as failed:** the known shutter count (~48839, read over
PTP) is not present as a second anchor. Reporting only the anchor that landed is how a
convergence claim gets manufactured.

Two standing caveats, permanently worded this way:

- It is **an unverified copy, not a restore point.** Verifying a restore requires
  `cfgdata write`, which is barred and which the guard refuses.
- Calibration data is **unique to this body** and cannot be re-issued by anyone, Fujifilm
  included (D031). It is the only artifact in the project with that property.

### 4.3 The boot ROM, and what it is not

```
Found FF4227 bootrom at 0x80000000 — saved 16384 bytes
sha1 bed698ed…32cce
```

**An exact match for the FF4227 value recorded in `fffw` by a third party before this
project started**, verified with `sha1sum` rather than trusting the tool's own message;
second read byte-identical (F013). A misaddressed read, a short read or a transport fault
cannot produce 16 KiB that collides with a published hash.

The flip side cuts against the obvious reading: *because* it matches a stranger's hash,
this ROM is **not yours** — it is identical in every FF4227 camera, and therefore
explicitly **not** a safety artifact.

Note for anyone verifying it: `JASM` is a **trailer at `0x3ff0`**, not a header. The image's
first bytes being `0800 00ea` is the ARM reset vector, not a missing magic.

### 4.4 What the guard bars, and why

One binary holds both the read-only diagnostics and `xe2 firmware`, which uploads firmware.
`tools/ff80-guard.sh` is the only way this project invokes `ff80`, and its allowlist is
checked **before the tool starts**:

```
$ ff80-guard.sh xe2 firmware -i x.dat
REFUSED — UPLOADS FIRMWARE. The one action that bricked an X-T1 on 5.52 (D029)
$ ff80-guard.sh cfgdata save
REFUSED — commits config RAM to EEPROM — irreversible (D029)
```

All four refusals were tested against the live camera, not merely documented. The point is
not that the operator would mistype `xe2 firmware` — it is that this camera and a bricked
X-T1 are separated by one word in one binary.

**A correction that was made before it could do harm:** the approval card offered to the
owner described every option as read-only. That was **wrong for two of five.** `bootrom`
and `syslog` each call `set_config_usb_debug(1)` first — **one byte written to the camera's
config RAM copy** (tag `0xf7`), restored on completion, because the debug read path is
gated on it. There is no version of those commands without the flag write. Both stayed
refused until the owner was re-asked against the corrected description.

`syslog` subsequently **ran and returned nothing**, twice. Recorded as a **null result,
explicitly not as "syslog is unsupported on the X-T1"** — the flag write demonstrably
worked, since `bootrom` succeeded by the same mechanism in the same session. An empty
buffer is equally consistent with no subsystem, an empty log, and a log needing an
untriggered event. Nothing here chooses between those. The 0-byte file is kept so the null
is auditable, and it will stay alone until there is a hypothesis that predicts output.

### 4.5 Why the firmware-dump request split three ways

The owner asked for a firmware dump for safety, plus a copy to modify. That decomposes
into three different feasibilities (D028):

| Request | Status |
|---|---|
| A safety dump of the firmware | **unnecessary** — Fujifilm serves `FWUP0005.DAT` on demand, hash recorded, it cannot be lost |
| A safety dump of **calibration** data | **done** (§4.2) — this is the thing that actually needed backing up |
| A copy to modify and flash | **barred** (D029) |

An early conclusion that a safety dump was *impossible in principle* — because on Fujifilm
bodies a ROM dump is delivered *by* a firmware patch, making the backup circular — was
**committed and then found wrong.** It is true of FujiHack. It was generalised to the
platform after reading only the two projects the directive names. The relevant tool,
[`tiredboffin/fffw`](https://github.com/tiredboffin/fffw), was not on that list and names
`'X-T1'` explicitly in its boot-ROM model check. **The directive's reference list is not
exhaustive**, and that is the transferable lesson.

### 4.6 No flashing on this body

[FujiMod issue #12](https://github.com/justjake/fujimod/issues/12): a user built a mod on
**X-T1 firmware 5.52** — same body, same version — patching flash offset `0x41d5c`. After
flashing: black screen, no LED. Service mode, SD-card boot, every button combination
tried. **No recovery ever confirmed.** Issue closed, camera still dead.

FujiMod's own headline requires dual-boot first — running mods from the SD card with
internal firmware untouched, which is exactly the recovery strategy Milestone 07 demands.
Per their model table the **X-T1 is static-analysis only**; dual-boot is not available for
it. Hence **D029: no flashing on this body.** Recovery improves from "no path known" to
*unfinished dependency* — `fffw`'s recovery tool is claimed adaptable to **EXR-II** SoCs,
the X-T1's generation — but it is unpublished and on hold, so it unlocks nothing yet.

One unexplained reading, logged rather than smoothed over: jig `info` reports
`08 FW Version?: 2.39`, while PTP and the official image both say 5.52. Different field,
the tool's own label carries a question mark, no theory.

---

## 5. Firmware static analysis

Read-only throughout. The official `FWUP0005.DAT` (40.6 MiB) was acquired and **verified as
the right image** — its version field decodes to 5.52, matching what the camera reports
over PTP. Container parses cleanly; payload is XOR `0xFF` (F008, `tools/fw-unpack.py`).

### 5.1 Independent corroboration of the PTP results

The firmware contains, as strings, every film simulation this project wrote over PTP —
`PROVIA`, `Velvia`, `ASTIA`, `CLASSIC CHROME`, `PRO Neg. Hi/Std`, the `MONOCHROME`
variants, `SEPIA` — and all of the dead DRIVE dial's modes, including `BKT`, `ADV`,
`ADVANCED FILTER`, `ADV_MULTI_EXPO`. The DRIVE capability exists in firmware and is
withheld at the property layer, which is consistent with routing objective #2 through
firmware RE.

Debug surfaces are present in **stock** 5.52, no modification: `OSD DEBUG MODE SCREEN
SELECT`, `OSDDEBUGSELECT`, `C:\DEBUG`, `C:\DEBUG\DELETE.TXT`. With jig mode confirmed there
is now a documented interface from which to reach that surface.

### 5.2 Where the code is — 9 % of the image

`tools/fw-code-map.py` measures ARM function-entry/exit idiom density per 64 KiB:

| Region (payload offsets) | Size | Idioms/MiB | Reading |
|---|---|---|---|
| `0x40000`–`0xb0000` | 0.25 MiB | 2168 / 5520 / 5520 | **head code, 3 islands** |
| `0x160000`–`0x700000` | 5.62 MiB | 136 | data |
| `0x700000`–`0xb00000` | 4.00 MiB | 2064–5951 | **main module** |
| `0xb00000`–end | 29.6 MiB | **~0** | data |

**3.69 MiB of code in a 40.6 MiB payload — 73 % of a Fujifilm firmware image is resources,
not code.** Worth knowing before budgeting time against it. There are **two** code regions,
not several (F017).

The container has **no section directory** — `fw-unpack.py` documents every header field
and there is no module table. "The other modules" was an assumption, not an inventory; a
second module had never been located.

### 5.3 Architecture: ARM32, Confirmed

"EXR Processor II" is a marketing name, and the string tables are architecture-agnostic
data, so the ISA was genuinely **Unknown** and blocking everything. The boot ROM settles
it — 765 instructions, 23 functions found unprompted, and a reset path that cannot be
anything else:

```
80000000  b 0x80000028        ; reset vector
80000028  msr cpsr_c,#0xd3    ; SVC mode, IRQ+FIQ masked
8000002c  ldr sp,[0x80000220] ; then set up the stack
```

A boot ROM only shares a core with the application if there is one core, and imaging SoCs
of this generation routinely carry coprocessors with different ISAs — so the main
application was recorded **Inferred** and then tested in the same session. It held, and not
on instruction count (a wrong architecture manufactures functions over data) but on the
output being recognisably **compiler-generated**: an APCS frame-pointer prologue whose
`#0x14` offset matches the five registers pushed below `r11`, a bounds-checked `switch` with
`ldrls pc,[pc,r1,lsl #2]`, `bx lr` interworking returns, field-by-field struct copies
(F013).

### 5.4 The load base: `0x0193ffb8`, Confirmed

The carve's base had been a **traceability convention, not the firmware's real virtual
base**, so absolute pointers resolved to nothing and "find the string, follow its
references" was dead on arrival.

The expectation was that a raw binary with no headers, symbols or relocations forces the
base to be *estimated*. That was wrong, for a structural reason: an ARM compiler puts both
halves of the equation side by side. A jump table's `b <default>` is **PC-relative and
base-independent**; its unused entries are **absolute and base-dependent**; and compilers
routinely aim unused slots at that same default label. So `base = entry − default` is
**subtraction between two measured quantities**, not a fit (F014).

```
vaddr = payload_offset + 0x0123ffb8      (payload 0x00700000 loads at 0x0193ffb8)
```

Per D039, one anchor type is not a result:

| Anchor | Kind | Result |
|---|---|---|
| 560 jump tables | **code** | `0x0193ffb8` — **1937 votes vs 127** (15.3×) |
| 4518 function pointers landing on prologues | **data** | `0x0193ffb8` — **15.4× chance**, collapsing to **0.0×** at ±4 bytes |

Plus an unsought third corroboration: the carve's leading padding ends at `0x48`, and
`0x0193ffb8 + 0x48 = 0x01940000` exactly.

**Two tests that failed to discriminate are reported as such**, labelled in the tool's own
output so nobody later reads them as support: "do all table entries land 4-aligned and
in-image?" passes for *every* candidate offset by a multiple of 4 (560/560 tables, four
different bases), and the string-pointer anchor's 390 vs 204 vs 199 is this image's noise
floor.

Re-imported at the real base, Ghidra does two things it previously got **wrong** — it
resolves the indexed jump and stops misparsing the table as instructions — and the five
targets it found are exactly the five computed by hand from the vote beforehand:

| | Old carve, convention base | Full module, real base |
|---|---|---|
| Size | 1.25 MiB | 3.99 MiB |
| Instructions | 24 216 | **192 043** |
| Functions | 1 702 | **10 455** |
| Coverage | 7.4 % | **18.4 %** |

### 5.5 Why the head module's base cannot be solved

Both anchors **require a population of absolute pointers to exist**, and the head module
does not have one. Aligned words by top byte, instruction encodings excluded:

| Region | Dominant bucket |
|---|---|
| main `0x700k`–`0x7b0k` | **`0x01……`: 6029** ← its own address space |
| main `0x860k`–`0xa30k` | **`0x01……`: 4041** |
| head islands A / B / C | **no spike at all** |

The solver refused in its own words — `peak / next-highest = 1.0x`, `two independent
anchors agree: NO`, `This is NOT a result.` The failure mode is the dangerous kind: with no
pointers present the data anchor **does not fail loudly**. It returned `0x8662ab2c` and
`0xe3452e9c`, which look exactly like real answers and are `MOVT`/`MSR` instruction
encodings differenced against code offsets. Only the 1.0× ratio distinguishes them (D046).

This is **not** a claim that the head is position-independent code — PC-relative load
density is *comparable*, not elevated. Mechanism unknown. The head needs a **new technique**
(an ARM exception vector table is the obvious candidate — eight words at a known layout, no
pointers needed), not another run of an existing tool.

### 5.6 What the string tables are, and are not

A single **407-slot, `MAX`-terminated enum** with a fixed 30-byte stride, resolved after two
wrong measurements (F010 → F011). `ISODIAL` is index 319, between `WLANROUTERCHOICE` and
`WLANPASSSET`; `ISOMENU` is index 10. They are **one table described twice**, and it is the
camera's **display-state enum** — it names *screens*, not stored settings.

Membership in it means very little, and the counter-example is decisive: the table contains
`IRDASELECT`, `IRDACONNECT`, `IRDASENDRECV`, `IRDAOK`, `IRDAERR` — **infrared transfer**, on
a body with no infrared port. Also thirteen PictBridge states, four card-to-card copy states
on a single-slot body, `3D2RECSEQUENCE`, `PETSEARCH`, `SELFTIMERLOVEMODE`. It is a **shared
namespace across Fujifilm's line**, not an inventory of this camera (D038).

Which is why the two names that would be easiest to oversell are logged as leads with no
weight attached: `ISOMENU` and `DRVMENU` exist, on a body where both are dial-only. So does
`RECS1LOCKISO`, which reads as "on shutter half-press, lock ISO".

**And with the base solved, all five leads were checked and none survived**: `ISOMENU`,
`DRVMENU`, `RECS1LOCKISO`, `ISODIAL`, `ISOAUTOSET` — **zero references each**, searching
absolute pointers *and* PC-relative `ADR` (an absolute-only search would have turned a
PC-relative reference into a false negative). Four raw `ADR` matches turned up, all four
inside the name table itself — data bytes matching an instruction encoding by chance; the
tool flags those rather than counting them.

**Observed, not Disproved**, and the limit is written into the tool's header: only *this*
module's base is solved, so a pointer from an unbased module would hold a different numeric
value and the search cannot match it.

### 5.7 Two hypotheses formed and killed in one session

Worth recording because both looked strong (F017):

- **"Head islands B and C are duplicate copies."** Statistics near-identical — 5520
  idioms/MiB both, bucket counts 196/196, 127/127, 53/53. Byte comparison: **57.2 % differ,
  from offset 0. Disproved.** They are *related kinds* of code (40.2 % opcode correlation
  vs a 2.6 % unrelated baseline), not copies. A "byte-identical 9240-byte shared tail" was
  nearly reported as common content; it is 9240 **zero** bytes. Padding.
- **"The three MARGINAL regions are pointer tables into the main module."** 612/674/730
  words with top byte `0x01` in regions with almost no code. Then the arithmetic: the main
  module occupies 4 MiB of the 16 MiB `0x01` space, so **~25 % of any uniform `0x01` words
  land inside it by luck.** Observed: **18 %, 19 %, 22 % — at or below chance.** Not
  supported.

### 5.8 Honest status of this workstream

Structurally it has gone well: architecture Confirmed, base Confirmed, code located,
tooling reusable. **It has produced zero progress on objectives #1 and #2.** Every
dial-related lead terminates either in "needs a disassembler" (now resolved) or in "zero
references" (now measured).

The DRIVE route was attempted directly and **came back negative** (F019): reaching
`0xD201`'s handler needs the property-code table, and a dense-run scan against the 168
codes read off the camera does not locate it — in the main module the single qualifying hit
is one code repeated 37 times, and across the full payload **shuffled control sets scored
identically (10498 vs 10498) and produced *more* qualifying runs than the real set**, so
the tool refused to report a location at all. Per D038 that is not evidence the table is
absent; the list may be assembled at runtime, stored as uint32 or byte-swapped, or live in
the head module whose base is unsolvable (§5.5).

Two leads remain, and one is now better than the firmware route: the `capturemode`
enumeration can be approached **from the values rather than the table** — searching for the
literal sequence the camera reports, a different camera-supplied ground truth that does not
depend on the table existing as a run. And the uncharacterised 29.6 MiB, where
film-simulation lookup data plausibly lives, is entirely unexamined.

---

## 6. The error record

This project has produced **three retracted verdicts and seven corrected claims** in four
days. They are listed because the pattern is more useful than any individual finding, and
because a reader who does not know about them will over-trust the rest.

**Every one of the three retracted verdicts failed the same way: a downstream observation
was read as evidence about an upstream action that never happened.**

| # | The verdict | What was actually true | Guard it produced |
|---|---|---|---|
| 1 | Experiment 7: **"NOT HONOURED"** | the ISO 320 write had been refused; the camera was never asked the question. 10 frames at its own 1600 is what writing nothing produces | **D023** — a verdict is gated on the write under test having landed; `INVALID` ≠ `NEGATIVE` |
| 2 | **"ISO HELD → Auto-ISO DISPROVED"** | the ISO read sat in the *same* command as the shutter write, the whole test took **one second**, and the tool reads properties when it opens the session — possibly *before* the write. Then the camera contradicted it outright: 6400 → 1600 → 1250 with every write refused | **D027** — a perturbation test must prove its observation postdates the perturbation. The test was *removed*, not fixed; it was unfixable in that shape |
| 3 | exp-16: **"STILL INHIBITED"** | exit **127**. `xt1-gphoto2` was a bash *function* and `timeout` execs its argument directly, so it never reached the camera. The script logged the exit code on one line and branched **without consulting it** | **D044** (real executable on PATH) + **D045** (a verdict needs positive proof the invocation reached the camera) |

Verdict 1 would have reversed the ESP32 go-recommendation on no evidence. Verdict 3 would
have pushed the project toward hypotheses about the camera that nothing had tested.

The corrected claims, in brief:

| The claim | The correction |
|---|---|
| "A firmware safety dump is impossible in principle" | true of FujiHack, generalised to the platform without checking. `fffw` does it read-only and names the X-T1 (§4.5) |
| `ISODIAL` sits in a **settings** table — evidence ISO is stored | it names a **screen**. The table was labelled from six neighbours without establishing where it ends (§5.6) |
| That table has **232 slots** | **407.** The walk stopped 175 slots short on a stray `0x20` byte its predicate rejected |
| "No, that ISO change wasn't me" | it **was**, partly: a 6400 → 320 write had landed and been read back 40 minutes earlier |
| DRIVE over `0xD201` is **Disproved** | **Unknown.** The refusals were real; the explanation was withdrawn when enumerations proved dynamic (§3.4) |
| "Expect a 2 or 10 second self-timer delay" | the camera reported `Capture Delay: 0,000s`. A conclusion already recorded in the project's own matrix was re-derived, backwards |
| `bootrom` and `syslog` are read-only | both write one byte to config RAM first (§4.4) — corrected *before* the owner acted on it |

The 232-slot correction is the one worth dwelling on, because **nothing announced it**.
Every number in that finding was internally consistent with its own wrong starting point:
232 = 407 − 175 ✓; `ISODIAL` at 144 = 319 − 175 ✓; the 3 unexplained `0x09` bytes were
exactly the 3 of 21 falling inside the truncated range ✓. A self-consistent set of numbers,
all correct relative to a boundary no measurement had established. It was caught only
because a new tool was regression-tested against the already-measured table before being
pointed at a new one — and the tool's first two attempts said 131 and 391. Hence **D037**:
report *what stopped the walk* at each end; an extent without a sentinel at both ends is
Observed, never Confirmed.

(The `0x09` puzzle does have an answer, Inferred: `0x09` is TAB, the byte sits *inside* the
name field before the NUL, so the stored string is literally `"ISOAUTOSET\t"` — stray
whitespace from whatever generated the names. That position is precisely what broke both
early walks.)

Three further failures were **tooling**, not reasoning, and the reasoning guards could not
have caught them:

- **The `ff80` guard logged success for every failure.** `rc=${PIPESTATUS[1]}` — index 1 is
  `tee`, which always succeeds. The artifact whose entire job is to record what was done to
  the camera said every invocation succeeded, unconditionally (D036). No finding was
  affected, because exp-14 decided access by grepping the probe's *text*.
- **The `fffw` clone evaporated between runs.** `$HOME` is a per-run temp directory;
  anything that must outlive a run goes under the real user's home (D035).
- **One behaviour had two implementations.** The port-pinning fix landed on the executable
  and silently missed an independent copy of the same wrapper carried as a bash function in
  `xt1-env.sh`, which shadows the executable for anything that sources it. The function is
  now a thin delegate (D047).

And two self-inflicted hazards, both recorded so they are not repeated: `pkill -f` matched
the issuing shell's own command line and killed it (twice, in different sessions — both
paths now match on exact process name); and **editing a running bash script** shifts every
byte offset after the edit, so a loop already executing will later run garbage.

---

## 7. Open questions, ranked

### 7.1 Does the camera's own shutter button honour a host-written ISO?

**The highest-value unresolved question in the project.** It decides whether the deliverable
is a camera you take out or a rig you tether, and the ESP32 go-recommendation (D018) rests
on it.

**Four runs, no valid answer** — not a negative, no answer:

| Run | What blocked it |
|---|---|
| 1 — 5 Nov 10:23 | the camera re-enumerated mid-window; the press landed in a gap and the frame went to the card instead of the host. Delivery gap, no session open |
| 2 — 5 Nov 10:28 | 10 frames delivered, but the write had been refused; verdict printed anyway and **retracted** (§6 #1) |
| 3 — 6 Nov am | **release inhibited on every path** — host capture refused too, so the button was never the variable. Cause: `SHOOT WITHOUT LENS = OFF`, restored by the factory reset. **Fixed and verified** (F015, F016) |
| 4 — 6 Nov pm | release works, delivery works (**2 frames from physical presses, 48851 → 48854**), but all writes refused. Frames at the camera's own 1600 (F018) |

Two of the three distinct obstacles are now gone. The remaining one is §3.5's blockade, and §3.5's new
first-session hypothesis suggests a concrete protocol: **re-enumerate, then spend the first
session on the write that matters** — no probe first. `tools/xt1-usb-reset.py` is written
and has never been run against a live blockade.

Requires: camera, cable, `PC SHOOT FIXED`, and the owner in the room. ~10 minutes.

### 7.2 Does a property write land in `PC SHOOT AUTO`?

New, from §3.6, and cheap. `PC SHOOT FIXED` **does not write frames to the SD card**, which
is the wrong behaviour for a walkaround camera. `PC SHOOT AUTO` does, and **no write has
ever been attempted in it.** This can change the product's target mode, and it needs no
shutter press and no new tooling — one session, one ISO write, one read-back.

### 7.3 Is the write blockade's first-session pattern real?

Observed once (§3.5). If true the remedy is mechanical and §7.1 stops being blocked.
Testable with `xt1-usb-reset.py` plus a deliberate sequence of sessions. No owner presence
required beyond a connected camera.

### 7.4 Is DRIVE reachable at all?

Unknown since D043. Firmware-side the `0xD201` enumeration code is now in addressable
territory. Host-side, the dynamic-enumeration finding means the six refusals should be
re-tested in a state where more release modes are plausibly legal.

### 7.5 Does the camera mirror a host-written ISO on its own display?

Never captured, repeatedly asked. It decides whether the ESP32's OLED is the only honest
feedback surface or a redundant one — a Milestone 03 design input. Five seconds of looking,
inside a session where a write has landed.

### 7.6 The head module's base

Needs a new technique, not another tool run (§5.5). Candidate: the ARM exception vector
table.

### 7.7 The uncharacterised 29.6 MiB

Where film-simulation lookup data plausibly lives — Milestone 06's firmware-side route.
Entirely unexamined.

---

## 8. Evidence index

Each finding is self-contained and follows the directive's §8 reporting format: Task,
Hypothesis, Method, Results, Evidence, Confidence, Limitations, Next action.

| | | |
|---|---|---|
| [F001](findings/F001-host-environment.md) | Host environment | no sudo; gphoto2 staged user-local |
| [F002](findings/F002-libgphoto2-xt1-support.md) | libgphoto2 X-T1 support | capture-flagged; `prioritymode` found in source |
| [F003](findings/F003-dial-positions.md) | What the dead dials report | a fixed ISO number; **zero-hardware fix Disproved** |
| [F004](findings/F004-usb-enumeration-mtp-mode.md) | First contact, `MTP(PTP)` | firmware 5.52 Confirmed; the 4-property trap; D006 Confirmed |
| [F005](findings/F005-iso-write-confirmed.md) | **ISO write Confirmed** | EXIF-verified ×2; recipe surface writable; DRIVE refused |
| [F006](findings/F006-write-blockade-and-retracted-verdict.md) | The write blockade | retracted verdict #1 |
| [F007](findings/F007-the-320-write-did-land.md) | The 320 write did land | handover not a precondition; retracted verdict #2 |
| [F008](findings/F008-firmware-image-and-the-dump-circularity.md) | Firmware image + the dump question | official 5.52 verified; circularity claim corrected |
| [F009](findings/F009-jig-mode-confirmed.md) | **Jig mode Confirmed** | `04cb:ff80`, vendor-specific `255/33/255` |
| [F010](findings/F010-ui-state-enum.md) | The UI state enum | 232 slots — **superseded by F011** |
| [F011](findings/F011-isomenu-same-table-407-slots.md) | One table, 407 slots | `ISODIAL`/`ISOMENU` are screens; D037, D038 |
| [F012](findings/F012-calibration-data-captured.md) | **Calibration data captured** | 4.1 MB, deterministic, serial-anchored across protocols |
| [F013](findings/F013-bootrom-captured-arm32-confirmed.md) | Boot ROM + **ARM32 Confirmed** | sha1 matches a published third-party hash |
| [F014](findings/F014-main-module-load-base-solved.md) | **Load base `0x0193ffb8`** | two independent anchors; all five leads unreferenced |
| [F015](findings/F015-release-inhibited-on-all-paths.md) | Release inhibited on every path | Experiment 7 INVALID; D042; DRIVE → Unknown |
| [F016](findings/F016-release-restored-shoot-without-lens.md) | **Release restored** | `SHOOT WITHOUT LENS`; factory reset attributed to the backup cell |
| [F017](findings/F017-code-map-and-why-the-head-base-is-unsolvable.md) | Code map; head base unsolvable | 73 % of the image is resources; D046 |
| [F018](findings/F018-connection-modes-and-first-session-writes.md) | Connection modes; first-session writes | X-T1 has 3 of 5 modes; §7.2 opened; Exp 7 run 4 INVALID |
| [F019](findings/F019-property-code-table-not-located.md) | Property-code table not located | negative, with the scan refusing to report; no DRIVE progress |

**Decisions** are in [`../DECISIONS.md`](../DECISIONS.md), D001–D048, newest first.
**Experiment protocols** are in [`EXPERIMENTS.md`](EXPERIMENTS.md).
**Raw logs** are under `protocol/usb-ptp/logs/`, `protocol/jig/` and `logs/`, one directory
per run, kept including the ones that produced retracted verdicts — those are kept
deliberately, next to their retraction, so the correction is auditable.
