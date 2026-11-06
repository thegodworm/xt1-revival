# F012 — The calibration data is captured, and it is provably this camera's

**Date:** 2026-11-06 · **Experiment:** 14 · **Agent:** Lhan (01/06)
**Camera touched:** yes — read-only, over the jig interface. No write of any kind.

---

## Task

Take the irreplaceable artifact identified in [D031](../../DECISIONS.md): the X-T1's
calibration and adjustment data, via `ff80 cfgdata dump` over the service ("jig")
interface confirmed in [F009](F009-jig-mode-confirmed.md).

Two open questions the attempt had to settle, both recorded as risks *before* it ran:

1. **Does the jig transport respond at all?** F009 confirmed only that `04cb:ff80`
   *enumerates*. Nothing had ever spoken to it. Enumeration is not capability.
2. **Does `cfgdata dump` work on an X-T1?** The X-T1 is **absent** from that command's
   tested-model list in `fffw`, unlike the boot-ROM command which names it explicitly.
   A clean refusal was a plausible and informative outcome.

## Hypothesis

Expected: the transport responds, and `cfgdata dump` either works or refuses cleanly.
No expectation either way on which — stated as a genuine coin-flip beforehand rather
than reconstructed afterwards.

## Method

The operator power-cycled into jig mode at ~02:49 on 2026-11-06 — the first enumeration
to occur **after** the udev rule was installed (20:18 the previous evening). Every
earlier access attempt predates the rule, which is why all eight failed with
`LIBUSB_ERROR_ACCESS`.

All camera access through `tools/ff80-guard.sh` (allowlist enforced before the tool
starts; `cfgdata save`, `cfgdata write` and `xe2 firmware` refused per D029).
`fffw` at commit `ccee949` — the same commit the allowlist and the read-only source
review were written against.

Sequence: `info` → `ping` → `cfgdata dump` → **second independent `cfgdata dump`** →
offline analysis of the image.

## Results

### Access

```
crw-rw-r--+ 1 root root 189, 262 nov  6 02:49 /dev/bus/usb/003/007
user:thegodworm:rw-                      ← ACL from the udev rule
```

The `+` and the named ACL entry are the rule taking effect. **Confirmed.**

### The transport responds

```
$ ff80-guard.sh info
01 Vendor Name   : FUJIFILM
02 Manufacturer  : FUJIFILM
04 Product Name  : X-T1
08 FW Version?   : 2.39
10 Device Type   : CAMERA
20 Serial Number : 59333130303415111953B03021E39A
40 Framework     : 1.00

$ ff80-guard.sh ping
ping 5113
nop 00000000
```

Both **Confirmed**. The service protocol is live on this body, on stock firmware.

### `cfgdata dump` works on an X-T1

```
read 4325376 bytes in 17.48 seconds 247.5 kB/s
saved 4325376 bytes [0x0..0x420000]
sha256 0a72d65b384e3883392d7a50372115edac7bce69ec00307a4a959c105cfc3ee1
```

4,325,376 bytes (4.125 MiB), 256 of 256 distinct byte values in the first 64 KiB.
**Confirmed** — and it extends that command's known-working model list, which did not
include the X-T1.

### Verification 1 — the read is deterministic

A **second, independent** dump produced a byte-identical file, same sha256, `cmp`
clean. Two full 4.1 MiB reads agreeing bit-for-bit rules out transport noise, partial
reads and buffer garbage. This is stored data being returned, not a stream being
invented. **Confirmed.**

### Verification 2 — it is *this* camera's data

At offset `0x11b`, stored as an ASCII string inside the image:

```
59333130303415111953B03021E39A
```

Identical to the serial reported by the jig `info` command **and** to the serial read
over PTP `DeviceInfo` in [F004](F004-usb-enumeration-mtp-mode.md), captured a day
earlier through an entirely different protocol stack. Three routes, one number, **no
inference step** — the claim is the observation.

Surrounding header, read directly out of the image:

| Offset | Content | Reading |
|---|---|---|
| `0x106`, `0x15c` | `X-T1` | model, twice |
| `0x11b` | the serial | the anchor above |
| `0x142` | `S0_S_FUJIDSCFBLOG_DSF` | container magic |
| `0x16f` | `FUJIFILM` | |
| `0x1c0` | `0005` | matches `FWUP0005.DAT`, the image in [F008](F008-firmware-image-and-the-dump-circularity.md) |
| `0x1c7`–`0x1ec` | `LX40`, `T700`, `T650`, `lx40_e_40.fs` | internal platform codenames |

### Region map — the shape of real flash

| Range | State |
|---|---|
| `0x0`–`0x80000` | populated |
| `0x80000`–`0x100000` | erased (`0xff`) |
| `0x100000`–`0x140000` | populated |
| `0x140000`–`0x380000` | erased (`0xff`) |
| `0x380000`–`0x420000` | populated |

Erased regions are *exactly* `0xff`, which is what unwritten flash reads as. A noise
source or a misread would not produce clean `0xff` blocks separated by structured ones.

### One check that failed, recorded as a failure

We know this body's shutter count independently — PTP read it at 48815→48825, later
48839 ([F006](F006-write-blockade-and-retracted-verdict.md)). Searching the image for
any little-endian `uint32` in 48800–49300 gave **three** hits: `49153` twice and
`49155` once — i.e. `0xC001`, `0xC001`, `0xC003`. Round hex values, which is what
structure and flags look like, not a counter.

**The shutter count was not located.** That anchor did not land, and it is reported as
not landing rather than quietly dropped because the serial anchor already succeeded.
Per D037, convergence is claimed only from anchors that actually converged.

## Evidence

- `protocol/jig/logs/exp-14-20261106-025113.log` and its `-VERDICT.txt`
- `protocol/jig/logs/20261106-025044-info.log`, `-025051-ping.log`,
  `-025114-cfgdata-dump.log`, `-025217-cfgdata-dump.log` (the verification read)
- `protocol/jig/MANIFEST.sha256` — the hash; the blob is gitignored (`.gitignore:36`)

## Confidence

| Claim | Confidence |
|---|---|
| The udev rule grants access at a post-install enumeration | **Confirmed** |
| The jig service transport responds on this body, stock firmware | **Confirmed** |
| `cfgdata dump` works on an X-T1 | **Confirmed** |
| The dump is a deterministic read of stored data | **Confirmed** |
| The dump is this specific camera's data | **Confirmed** |
| The dump is a working restore point | **Unknown — see below** |
| `08 FW Version? 2.39` means anything | **Unknown** |

## Limitations

**This is an unverified copy, not a restore point.** Per D031 this stays in the wording
permanently. Verifying a restore requires `cfgdata write`, barred by D029 and refused by
the guard. A backup that has never been restored is a hypothesis about the future.

**The 4.125 MiB is not all calibration.** The range `0x0..0x420000` is whatever the
command reads; which bytes are sensor/shutter adjustment versus user settings versus
padding is unmapped. The whole range is preserved, so nothing is lost by not knowing yet.

**`08 FW Version?: 2.39` is not 5.52.** The camera reports `Ver5.52` over PTP and the
official image decodes to 5.52. 2.39 is a different field — the tool's own label carries
a question mark. Not a contradiction, not yet explained, deliberately not theorised.
Open question.

**Nothing here advances objectives #1 or #2.** This is insurance and a confirmed second
interface, not ISO or DRIVE control.

## Next action

1. **Operator: copy the file off this machine.** A second copy now exists at
   `/home/thegodworm/Projects/XT1-Revival/calibration/` (moved there by D040), but two copies on one disk is one disk.
   This is the only artifact in the project nobody can re-download.
2. Decide the `bootrom` / `syslog` question — both need a **one-byte, non-persistent**
   write to the camera's config RAM copy (`set_config_usb_debug(1)`, tag `0xf7`,
   restored on completion). Still refused by the guard pending an explicit answer on
   that specific point; the operator's earlier "all" predates the correction.
3. Map the populated regions against a known-good X-T1 `cfgdata` layout, if one exists
   publicly. Read-only, needs no camera.
4. Resolve the `2.39` field against `fffw`'s source.
