# F008 — The official firmware image, and why a "safety dump" cannot come first

- **Date:** 2026-11-05
- **Milestone:** 07 (research only; the workstream itself is **not authorized** — see D028)
- **Status:** **RUN** — desk research plus static analysis of a publicly distributed
  vendor file. **The camera was not touched.** No firmware was flashed, no camera memory
  was read or written, nothing was connected.
- **Artifacts:** `reverse-engineering/firmware/official/` (image + de-obfuscated
  payload, hashes in `MANIFEST.sha256`), `tools/fw-unpack.py`
- **Headline:** The official 5.52 image is acquired, verified as the right image,
  de-obfuscated, and already corroborating our PTP observations. **An X-T1 on 5.52 — our
  body, our version — has been bricked by a custom firmware build with no confirmed
  recovery**, so flashing stays barred (D029). The stock firmware contains
  `OSD DEBUG MODE SCREEN SELECT` and a `C:\DEBUG` path, so the debug surface exists
  without custom firmware.
- > ⚠ **§1 of this finding is SUPERSEDED by §7.** §1 concluded that a dump is blocked by
  > a circular dependency — that a ROM dump requires patched firmware first. That is true
  > of FujiHack and **false in general**. A second project, `tiredboffin/fffw`, implements
  > Fujifilm's stock-firmware service ("jig") protocol, which reads RAM and boot ROM with
  > **no firmware modification at all** — and its boot-ROM command names the **X-T1
  > explicitly** as supported. §1 is kept for the audit trail; read §7 for the actual
  > position. The correction also reframes what is worth backing up at all.

## Task

The board asked (2026-11-05 10:58) for three things:

1. a firmware dump "for safety";
2. a second copy to manipulate, to check against our observations;
3. customization to support custom commands and unlock debug / hidden features.

Each turns out to have a different feasibility, so they are answered separately below.

## Hypothesis

Expected that a dump would be a routine read over some vendor interface, and that the
risk lived later, at the flashing step. That is wrong in an important way: on this
platform the dump *is* the risky step, and the risk cannot be insured against first.

## Method

- Desk research against the two active projects named in the directive — FujiHack and
  FujiMod — plus their maintainer's write-ups, looking specifically for X-T1 status, dump
  prerequisites, and any recovery path.
- Downloaded the official X-T1 5.52 update image from Fujifilm's CDN and parsed its
  container against the published format.
- `strings` over the de-obfuscated payload, cross-checked against our own capability
  matrix.

Reproduce with: `tools/fw-unpack.py reverse-engineering/firmware/official/FWUP0005.DAT`

## Results

### 1. A "safety dump" of *this* camera's ROM — blocked, and circular

**Confirmed** (project documentation): FujiHack's ROM/RAM dump capability is delivered by
a *firmware patch*. Its own words: "the debugger firmware patch adds read/write/exec
abilities to the PTP code in firmware", and "currently, the only way to run Fujihack is
with a patched firmware."

So the ordering the request assumes — dump first, then modify safely — is not available.
To read the ROM you must first write the ROM. The backup exists only on the far side of
the risk it was meant to cover.

**Confirmed:** the one route that would break the circle is the SoC boot ROM. FujiHack
notes that most Fujifilm bodies have a button shortcut exposing a low-power USB interface
from boot ROM, and that this "could allow a bricked camera to be recovered." But dumping
the boot ROM itself "would require either extracting it from the silicon, or connecting
to the camera's debug pins (possibly JTAG)", and the maintainer states plainly they are
not equipped for microsoldering. **Unknown:** whether the X-T1's shortcut exists, what it
is, and what the interface accepts. This is the one genuinely cheap thing left to test —
see D030.

### 2. An X-T1 has already been bricked this way, unrecovered

**Confirmed** (FujiMod issue #12, a public bug report): a user built an experimental mod
on top of **X-T1 firmware 5.52** — the exact body and exact version we have — patching
logical flash offset `0x41d5c` to redirect the loader into a custom stub. After flashing,
the camera did not boot: black screen, no LED activity.

Their recovery attempts, all failed:

| Attempt | Result |
|---|---|
| USB service mode (Shutter + Up at power-on) | device never enumerated, multiple cables, charged battery |
| SD-card boot (`ffboot.bin` + `ffsys.bin`, 32 GB SDHC) | "no visible response" |
| Several other button combinations | no response |
| DISP/BACK held at startup | no response |

The issue was closed as out of scope for the tool, with a pointer to a Discord. **No
recovery method was confirmed to work.** No verified recovery files, no working SD-boot
procedure, no boot-ROM dump for this model exists publicly.

Note what this does *not* tell us, because the distinction decides whether the route is
dead or merely untested: those button combinations were tried on an **already-dead**
camera. A null result there cannot distinguish "wrong combination" from "camera too dead
to respond". Testing the same combinations on a **working** body is the control that
experiment lacked, and it is free. (D030.)

### 3. The safe mechanism exists, but not for this model yet

**Confirmed:** FujiMod's own headline instruction is "DO NOT FLASH CUSTOM FIRMWARE TO
YOUR CAMERA WITHOUT DUAL BOOTING FIRST." Dual-boot runs modified firmware **from the SD
card** with the camera's internal firmware untouched — pull the card and it boots stock.
That is exactly the "proven recovery strategy" the directive's Milestone 07 demands
before any flashing.

**Confirmed:** per FujiMod's model table, the **X-T1 has completed static analysis only**
— the emulator and camera-integration stages show minimal progress, and full features are
not yet available for it. The X70 is the fully-developed model.

So the safe path is real but not available for the X-T1 today, and the unsafe path has one
documented attempt which ended in an unrecovered brick. That is the whole risk picture in
two sentences.

**Inferred:** the fact that FujiMod lists X-T1 static analysis as *complete* means prior
art exists for the part we are starting on. Worth contacting rather than duplicating.

### 4. The container format — verified, with one documented field that does not hold

The published layout (from Daniel Cook's HS20 EXR research) reproduces **exactly** on the
X-T1 image. **Observed**, from `tools/fw-unpack.py`:

| Offset | Size | Field | X-T1 5.52 value |
|---|---|---|---|
| `0x000` | 4 | hardware/OS version | `4` |
| `0x004` | 512 | model allowlist | 7 hardware IDs (below) |
| `0x204` | 4 | firmware major | `5` |
| `0x208` | 4 | firmware minor (BCD) | `0x52` → `52` |
| `0x20C` | 4 | checksum | `0x7b9a6a21` |
| `0x210` | 4 | unknown | `1` |
| `0x214` | — | payload, XOR `0xFF` | 40.6 MiB |

- `FWUP0005.DAT`, 42 599 472 bytes
- sha256 `4cf56ba6abb4298a844422c016289228bb0acce0a2ae2c6755c05fffb38e92db`

**Confirmed: this is the correct image for this body.** The version field decodes to
**5.52**, which matches what the camera itself reported over PTP in
[F004](F004-usb-enumeration-mtp-mode.md). Note the minor version must be read as hex
digits, not decimal — `0x52` is `82` in decimal, and a tool printing "5.82" would
mislabel the image.

**Observed:** the 512-byte model field is hex-ASCII and decodes to a seven-entry
allowlist of 8-character hardware IDs: `00031001`, `00031002`, `00031004`, `00031005`,
`00031007`, `00031009`, `00031010`. `…03`, `…06` and `…08` are absent, so this is a
specific allowlist rather than a range. **Inferred:** these are hardware revisions of the
X-T1 that the updater accepts, and the camera gates the update on membership. Not yet
tied to the body's own reported identity.

**Checksum: Unknown.** The published algorithm — "add up all the bytes and make sure it
equals X" — does **not** reproduce `0x7b9a6a21`. Six variants were tried (byte sums over
whole file / payload / payload-XOR / header-excluding-checksum, 32-bit word sums, CRC32
over three ranges); none match. The published research was done on a 2012 HS20 EXR, a
different generation, so a different algorithm is unsurprising.

This matters only for *repacking*, which is gated anyway. It is recorded as unknown
rather than guessed, and `fw-unpack.py` prints the stored value labelled `UNVERIFIED`
instead of a pass/fail it cannot justify.

**Observed:** the payload is bit-inverted (XOR `0xFF`), as documented — de-obfuscating
yields readable symbols immediately (`syslog Ver 2.3`, `FUJIFILM`,
`S0_S_FUJIDSCFBLOG_DSF`). Raw byte histogram is 42.9 % `0x00` and 13.8 % `0xFF`, i.e.
large padded regions; the maintainer's note that roughly half of Fujifilm firmware is
compressed and inflated at boot is consistent with what is here, and **not yet verified
by us**.

### 5. The firmware corroborates our PTP work (the `ISODIAL` claim below is RETRACTED — see F010)

This is what the board asked for in request (2): a copy to check observations against.
It is already paying.

**Observed:** every film simulation we successfully wrote over PTP in
[F005](F005-iso-write-confirmed.md) appears as a string in the firmware — `PROVIA`,
`Velvia`, `ASTIA`, `CLASSIC CHROME`, `PRO Neg. Hi`, `PRO Neg. Std`, `MONOCHROME` (+`R`,
`+Ye`, `+G`), `SEPIA`. Independent corroboration of the recipe surface by a second method.

**Observed:** the dead DRIVE dial's positions are all present as symbols — `BKT`, `ADV`,
`ADVANCED FILTER`, `ADV_MULTI_EXPO`, `ADVBKTADVFILTER`. These are the modes
[F005](F005-iso-write-confirmed.md) found unreachable because `0xD201` enumerates exactly
one legal value. The capability exists in firmware and is withheld at the property layer —
which is consistent with the board's choice to route objective #2 through firmware RE.

> ❌ **FULLY RETRACTED 2026-11-06 — there is only one table, and both symbols are in it.**
> [F011](F011-isomenu-same-table-407-slots.md) bounded it: `ISOMENU` is index **10** and
> `ISODIAL` index **319** of a single 407-slot, 30-byte-stride, `MAX`-terminated array at
> `0x82d984`–`0x830918`. The "two tables" below are one table described twice, and the
> apparent thematic split is just the enum's internal ordering (rec states early, setup
> and Wi-Fi states later). F010 retracted the `ISODIAL` half; F011 retracts this
> `ISOMENU` half, which D033 had flagged unverified. Nothing in §5's lead survives.
>
> Text kept verbatim below so the error is auditable.

**Observed, and the most interesting result here:** `ISODIAL` and `ISOMENU` are
**separate symbols in two different tables**.

- `ISOMENU` sits among capture/event identifiers: `RECSTART`, `RECMODE`, `RECS1START`,
  `RECS1LOCKISO`, `EXPOSURESTART`, `RECEXPOSUREMODE`, `FOCUS`, `FLASHMODE`.
- `ISODIAL` sits among setup/menu items: `WLANSSIDSET`, `ISOAUTOSET`, `DUSTREDUCTIONSET`,
  `MOUNTADAPTER_*`, `SHUTTERCOUNTER`, `FUNCLOCK`.

Two independent reasons to trust that second table is what it looks like: `SHUTTERCOUNTER`
is a value we have read successfully over PTP, and `MOUNTADAPTER_*` matches the board's
manual adapted lens.

**Inferred, not established:** `ISODIAL` appearing as a *named entry in a settings table*
— rather than only as a hardware read — is the first evidence that the dial's contribution
is mediated by something addressable. [F004](F004-usb-enumeration-mtp-mode.md) §D010
raised the possibility that ISO is a continuous derived read of the dial contacts with
nothing for a writer to write to. A named table entry is weak evidence against that. It is
a lead, not a result: we have a symbol, not the code that uses it, and no disassembly has
been done.

> ❌ **RETRACTED 2026-11-05 20:0x — the "settings table" is a UI state enum.** This
> paragraph, and the "settings table" characterisation above it, are **wrong**. I
> identified the table from its *neighbours* without establishing its *extent*. Extracting
> it properly — fixed 30-byte stride, 232 slots, `0x82ee06`–`0x830936`, terminated by the
> sentinel `MAX` — shows it is the camera's **display-state / screen enum**: `RECMENU`,
> `PLAYMENU`, `SETUP`, `FORMAT`, `FORMATOK`, `LCDOFF`, `OSDOFF`, `UPDATEPROCESSING`,
> `DPSPRINTING`, `IRDACONNECT`, and 30 `AUSG_REC_*_EVF_H/V` viewfinder-guidance states.
>
> So `ISODIAL` is the name of **a screen the camera can display**, not of a stored
> setting. It is evidence that the firmware has a UI state for dial operation — which is
> unsurprising and says **nothing** about whether ISO is stored or derived. The lead
> evaporates; D010's worry is neither strengthened nor weakened by it.
>
> The two corroborations I offered for the table being a settings table were themselves
> misread the same way: `SHUTTERCOUNTER` is a *shutter-count display screen* (a known
> hidden X-T1 screen) and `MOUNTADAPTER_*` are the four fields of the X-T1's real
> **MOUNT ADAPTOR SETTING** menu — i.e. menu *screens*, and the fact that we can read a
> shutter count over PTP was never evidence about this table at all.
>
> Full extraction: `reverse-engineering/reports/ui-state-enum.tsv`. Write-up and what the
> enum *is* good for: [F010](F010-ui-state-enum.md).

### 6. The debug surface is in the *stock* firmware

Request (3) was to unlock debug / hidden features. **Observed** — these strings are in the
shipped 5.52 image, with no modification:

```
OSD DEBUG MODE SCREEN SELECT
OSDDEBUGSELECT
OSDDEBUGLANGUAGECHANGE
OSDDEBUGLANGUAGECHANGE_VUP
RawDebug M
C:\DEBUG
C:\DEBUG\DELETE.TXT
C:\DEBUG\FILENAME.TXT
```

**Inferred:** a debug OSD mode and a debug *filesystem path* on internal storage (`C:`)
exist in the firmware the camera is running right now. If either is reachable — by a
button shortcut, a property, or a file — then "unlock debug features" may not require
custom firmware at all.

That would be the same shape of result as `PC SHOOT FIXED` in
[F004](F004-usb-enumeration-mtp-mode.md): a capability that looked like it needed
engineering and actually needed a setting. Worth noting the project's record here — we
have twice now assumed a capability was absent when it was gated.

**Unknown:** whether any of it is reachable without patched firmware. `C:` is internal
storage, not the SD card, and nothing establishes that the path is read at boot or that
the OSD mode has a key combination. This is a lead with a cheap first test (string
cross-reference against the 168 advertised PTP properties, and the service-mode probe in
D030), not a capability.

### 7. CORRECTION — the dump is *not* blocked. There is a stock-firmware service interface, and it names the X-T1

§1 above is wrong, and wrong in the direction that matters. It generalised from FujiHack
to the platform. A third project the directive does not list —
[`tiredboffin/fffw`](https://github.com/tiredboffin/fffw) — implements Fujifilm's
undocumented **"jig" / service-mode protocol**, used by service centres for diagnostics
and adjustment. Its author's notes state it "lets you safely dump full RAM from a live
camera (**no firmware modification required**)".

**Confirmed, from the published source rather than from documentation prose.**
`ff80/ff80_cmd/cmd.py`, `cmd_bootrom()`:

```python
n = jig.get_device_info(4)
if not n in ['X-E2', 'X-A2', 'X-T1', 'X-M1', 'X-T10']:
    print('bootrom: model', n, 'is not supported')
    return
...
r = jig.debug_read_ram(addr + 0x3ff0, size = 0x10)
if len(r) == 0x10 and r[0:4] == b'JASM':
    r = jig.debug_read_ram(addr, size = size)      # addr = 0x80000000, size = 0x4000
    if hashlib.sha1(r).hexdigest() == 'bed698ed1d91b5c29ce7c5d650156e6100c32cce':
        print('Found FF4227 bootrom at', hex(addr))
```

**The X-T1 is named explicitly in the supported list.** The operation is a *read* of
16 KiB at `0x80000000`, gated on a `JASM` magic, compared against a known-good SHA-1 for
the **FF4227** boot ROM. This is the boot ROM that FujiHack described as unreachable
without silicon extraction or JTAG — and it is reachable here over USB on stock firmware.

**How to enter it** (from the project's README): power the camera **off**, connect USB,
then power on **holding Shutter + Up**. The camera then enumerates as `04cb:ff80` instead
of the usual `04cb:02bf`.

Note what this does to the FujiMod brick report in §2: `Shutter + Up` is **the correct
combination**, not a guess. Their camera did not respond to it because it was too dead,
which strengthens rather than weakens the case for testing it on a working body (D030).

> ✅ **Verified on our camera, 2026-11-05 19:59:44.** Experiment 13 confirmed this
> sequence on our X-T1 at firmware 5.52: `04cb:ff80` enumerated on the first attempt,
> with a vendor-specific interface class (`255/33/255`) rather than PTP's still-image
> class. See [F009](F009-jig-mode-confirmed.md). This was a prediction read out of
> someone else's source code and then confirmed on hardware, so the reading of `fffw`
> throughout §7 gains weight — including the claim that the X-T1 is a supported model
> for the boot-ROM command. It does **not** yet establish that the transport responds;
> nothing has spoken to the interface.

#### The command surface, split by what it does to the camera

From `ff80/ff80.py`. The split is the important part — this interface contains both the
safest and the most dangerous operations in the project so far, behind one tool.

| Read-only — safe | Writes persistent state — **not** to be run |
|---|---|
| `info`, `ping` — identity, connectivity | `cfgdata write` / `cfgdata save` — writes calibration NVRAM |
| `bootrom -o` — dump boot ROM (X-T1 supported) | `ram write` — writes live memory |
| `cfgdata read` / `cfgdata dump -o` — read calibration & adjustment data | `rtc write` / `rtc reset` |
| `ram read` / `ram dump -o` — dump RAM | `xe2 firmware -i` — **uploads firmware** |
| `syslog -o` — save native debug log | `xe2 save` — commit config to EEPROM |
| `diagdata <id> -o` — save diagnostic datasets | `xe2 jig on/off`, `xe2 cmdline`, `xe2 key` |

**Inferred:** `syslog` is the native debug-logging subsystem the board asked to unlock in
request (3), and it appears to need **no custom firmware** — only jig mode. The `syslog`
handler toggles `set_config_usb_debug(1)` and restores the prior value on exit, including
on `KeyboardInterrupt`.

**Observed, and relevant to objectives #1/#2:** `xe2 key` is documented as "Send key
events", and FujiHack's key map lists ISO as key ID 44. If key injection works, that is a
third possible route to the dead controls, independent of both PTP and the ESP32. But it
sits under a subcommand group whose own help text reads **"xe2 specifics, do not use!"**,
the X-T1 is a different model on the same SoC, and jig mode is a service state — it is not
established that the camera can shoot while in it. A lead, explicitly not a plan.

#### The reframe: the firmware is not the thing worth backing up

The board asked for a firmware dump "for safety". Working through the above, that is
insuring the wrong asset:

- **The firmware is publicly redistributable.** We already hold `FWUP0005.DAT` 5.52 with
  its hash, and Fujifilm serves it on demand. It cannot be lost.
- **The per-body calibration and adjustment data cannot be re-downloaded.** It is unique
  to this sensor and this shutter, it lives in NVRAM, and no vendor download restores it.
  `cfgdata dump` reads it.

So the genuinely valuable safety artifact is a **calibration/adjustment-data backup**, not
a firmware dump — and it is a read-only operation on stock firmware. That is the one item
here I would want taken *before* anything else happens to this camera, including before
any further PTP write experiments.

**Unknown, and load-bearing:** whether the X-T1 enters jig mode at all (untested), whether
`cfgdata dump` succeeds on it (the tool's tested models are XPro1, XE1, XE2, XA1, XA2, XM1,
X-T4 — the X-T1 is **not** in that list, though it *is* in the bootrom list), and whether
the dump can be restored. **A backup that has never been restored is a hypothesis, not a
backup** — and `cfgdata write`, the only way to test a restore, is in the dangerous column.
That asymmetry must be stated plainly rather than discovered later.

#### Recovery: upgraded from "none known" to "exists in principle, unfinished"

**Confirmed** from the fffw README: `ffre` — "bricked camera recovery (put on hold) — runs
firmware updater from SD card. Partially tested only on XE2. **Can be made to work on other
cameras with EXR, EXR Pro and EXR-II SoC** (XPro1, XE1, XE2, XA1, XA2, XM1 etc)."

The X-T1 uses the **EXR Processor II**, the same SoC generation as the X-E2 — the one body
`ffre` was partially tested on. The repo ships `boot/xe2-start.S` and
`boot/xe2-led0-main.c`, bare-metal SD-boot code for that sibling.

This does **not** change D029. "Partially tested on a different body, put on hold,
unpublished recovery tool" is not the *proven recovery strategy* the directive requires.
But it moves the picture from "no path is known" to "a path exists in principle for this
exact SoC family and is unfinished", which is the difference between a dead end and a
dependency.

#### What this does and does not revise

| §1 claim | Status after §7 |
|---|---|
| FujiHack's ROM dump requires patched firmware | **Stands** — true of FujiHack |
| *Therefore* any dump requires flashing first | **Retracted** — jig mode needs no modification |
| A safety backup cannot precede the risk | **Retracted** — `cfgdata dump` / `bootrom` precede everything |
| No flashing on this body (D029) | **Stands, unchanged** |
| An X-T1 on 5.52 was bricked, unrecovered | **Stands** |

The error was generalising from one project to the platform after reading only the two
projects the directive named. The directive's reference list is not exhaustive, and the
most relevant tool for this request was not on it. Recorded because the project's §8
reporting format asks what went wrong, and because "I checked the sources I was given"
is the kind of thoroughness that looks complete and is not.

## Evidence

- `reverse-engineering/firmware/official/MANIFEST.sha256` — hashes of image and payload
- `tools/fw-unpack.py` — reproducible parser, run output in §4
- FujiHack: <https://github.com/fujihack/fujihack>, <https://fujihack.org/>
- Supported-platform list (RTOS, *not* a Fujihack-runs-on list; X-T1 present under 2014):
  <https://wiki.fujihack.org/supported>
- Dump prerequisites and boot ROM: <https://danielc.dev/blog/2-years-of-fujihack/>
- Container format: <https://danielc.dev/blog/hacking-the-fujifilm-digital-cameras/>
- FujiMod: <https://github.com/justjake/fujimod>, <https://www.fujimod.com/>
- **The bricked X-T1:** <https://github.com/justjake/fujimod/issues/12>
- Vendor image: <https://dl.fujifilm-x.com/support/firmware/x-t1-552-9cy17ibx/FWUP0005.DAT>
- **`fffw` — the jig/service protocol tool (§7):** <https://github.com/tiredboffin/fffw>
  — `ff80/ff80_cmd/cmd.py` `cmd_bootrom()` names the X-T1; `ff80/ff80.py` defines the
  command surface; `ff80/60-fujig.rules` is the udev rule; `ffun/ports/` has `xe2` but no
  `xt1`; `boot/xe2-start.S` is the SD-boot prototype
- Author's notes (RAM dump needs no firmware modification): <https://tiredboffin.github.io/>
- X-T1 uses EXR Processor II, as the X-E2 does:
  <https://www.imaging-resource.com/PRODS/fuji-x-t1/fuji-x-t1TECH.HTM>

## Confidence

| Claim | Confidence |
|---|---|
| Image is the genuine X-T1 5.52 update, matching the body's reported version | **Confirmed** |
| Container offsets as published; payload XOR `0xFF` | **Confirmed** |
| ~~ROM dump requires patched firmware first (the circularity)~~ | **Retracted** — see §7 |
| FujiHack *specifically* needs patched firmware to dump | **Confirmed** (its docs) |
| A jig/service protocol reads RAM + boot ROM with no firmware modification | **Confirmed** (published source) |
| The X-T1 is named in `cmd_bootrom`'s supported-model list | **Confirmed** (source, §7) |
| Jig mode entry is Shutter + Up at power-on; device becomes `04cb:ff80` | **Confirmed** (project README) |
| The X-T1 actually enters jig mode and answers | **Unknown** — untested, D030 |
| `cfgdata dump` works on the X-T1 | **Unknown** — X-T1 not in the tool's tested list |
| A cfgdata backup is restorable | **Unknown** — restore path is a write, untested by design |
| X-T1 is EXR Processor II, same SoC family as the X-E2 | **Confirmed** |
| `ffre` recovery can be made to work on EXR-II bodies | **Inferred** from author's claim; unpublished, on hold |
| `syslog` unlocks native debug logging without custom firmware | **Inferred**, strong — it is a jig command |
| `xe2 key` could inject ISO/DRIVE key events on this body | **Unknown** — wrong model, marked "do not use" |
| An X-T1 on 5.52 was bricked by a custom build, no recovery confirmed | **Confirmed** (public issue) |
| Dual-boot is the safe mechanism, and is not ready for X-T1 | **Confirmed** (vendor-project table) |
| Checksum algorithm | **Unknown** — 6 variants tried, none match |
| Film-sim / DRIVE / debug strings present in stock firmware | **Observed** |
| Model field is an allowlist of X-T1 hardware revisions | **Inferred** |
| `ISODIAL` being a table entry means dial input is addressable | **RETRACTED** — the table is a UI state enum, not settings (F010) |
| The firmware has a complete 232-slot UI display-state enum, `MAX`-terminated | **Confirmed** (F010) |
| Debug OSD / `C:\DEBUG` reachable without custom firmware | **Unknown** |

## Limitations

- This is the vendor's **update** image. It is **not** a dump of this camera's ROM, and
  **not a restore image for a bricked body**. It does not satisfy safety rule 8 in the
  sense the board intended; it satisfies the weaker "we hold the official image and its
  hash".
- No disassembly has been done. Every §5/§6 claim rests on `strings` output, which proves
  a symbol exists, not that it is used or reachable. Ghidra is not installed.
- Compression is assumed from the maintainer's note, not verified; roughly half the
  payload is likely inflated at boot and is not being read correctly yet.
- Nothing here has been cross-referenced against the 168 advertised PTP properties, which
  is the obvious next cheap step.

## Next action

1. **Do not flash anything.** Directive Milestone 07 forbids flashing without a proven
   recovery strategy, and §2/§7 establish there is none for this model yet. (D029)
2. **Probe jig mode on the working camera** — `Shutter + Up` at power-on, then look for
   `04cb:ff80`. Nothing is written; the outcome is an enumeration or a null. This is the
   control the bricked-camera report structurally could not provide. (D030)
3. **If it enumerates: take the calibration backup first** (`ff80 cfgdata dump`), before
   any further experiment of any kind touches this camera. It is the one irreplaceable
   asset here, and it is read-only. Then `bootrom -o`, then `syslog -o`. Read-only
   commands only; the write column of §7 stays untouched. **Needs board approval** — this
   is a vendor service protocol, a new class of access, and it needs a `udev` rule
   (one `sudo`) or root.
4. Cross-reference firmware symbols against the 168 advertised PTP properties; chase
   `ISODIAL` and the debug surface. Needs no camera, no approval.
5. Evaluate `ffun dat2elf` for producing a Ghidra-ready ELF of our image. It needs a
   per-model manifest and `ffun/ports/` has **no `xt1`** entry — but it does have `xe2`,
   the same SoC. Expect to need a manifest built, not to run one command.
6. Install Ghidra before any disassembly claim is made.
7. Do not duplicate work: FujiMod lists X-T1 static analysis as complete, and `fffw` has
   X-T1 boot-ROM support. Ask both before re-deriving either.
