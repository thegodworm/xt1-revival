# F008 — The official firmware image, and why a "safety dump" cannot come first

- **Date:** 2026-11-05
- **Milestone:** 07 (research only; the workstream itself is **not authorized** — see D028)
- **Status:** **RUN** — desk research plus static analysis of a publicly distributed
  vendor file. **The camera was not touched.** No firmware was flashed, no camera memory
  was read or written, nothing was connected.
- **Artifacts:** `reverse-engineering/firmware/official/` (image + de-obfuscated
  payload, hashes in `MANIFEST.sha256`), `tools/fw-unpack.py`
- **Headline:** The request was "dump the firmware for safety, plus a copy to
  manipulate." The first half is **blocked by a circular dependency**: on Fujifilm bodies
  a ROM dump requires running patched firmware, so the backup you want as insurance
  against flashing can only be obtained *by* flashing. The second half is **done** — the
  official 5.52 image is acquired, verified as the right image, de-obfuscated, and
  already corroborating our PTP observations. Separately: **an X-T1 has been bricked
  doing exactly this, with no confirmed recovery**, and the stock firmware contains
  `OSD DEBUG MODE SCREEN SELECT`, which means the debug surface exists *without*
  custom firmware.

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

### 5. The firmware corroborates our PTP work — and `ISODIAL` is a named setting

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

## Confidence

| Claim | Confidence |
|---|---|
| Image is the genuine X-T1 5.52 update, matching the body's reported version | **Confirmed** |
| Container offsets as published; payload XOR `0xFF` | **Confirmed** |
| ROM dump requires patched firmware first (the circularity) | **Confirmed** (project docs) |
| An X-T1 on 5.52 was bricked by a custom build, no recovery confirmed | **Confirmed** (public issue) |
| Dual-boot is the safe mechanism, and is not ready for X-T1 | **Confirmed** (vendor-project table) |
| Checksum algorithm | **Unknown** — 6 variants tried, none match |
| Film-sim / DRIVE / debug strings present in stock firmware | **Observed** |
| Model field is an allowlist of X-T1 hardware revisions | **Inferred** |
| `ISODIAL` being a table entry means dial input is addressable | **Inferred**, weak — a lead |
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
   recovery strategy, and §2 establishes there is no proven recovery strategy for this
   model. (D029)
2. **Probe service mode on the working camera** — zero risk, and it is the control the
   bricked-camera report lacked. (D030)
3. Cross-reference firmware symbols against the capability matrix; chase `ISODIAL` and the
   debug surface. Needs no camera.
4. Contact FujiMod re: existing X-T1 static analysis rather than duplicating it.
5. Install Ghidra before any real disassembly claim is made.
