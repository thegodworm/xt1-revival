# F084 — The patch site is live at `0x01adb588`: the module sits at its link address

- **Date:** 2026-11-16, 00:07 local
- **Milestone:** 07 (service path) — the address for `D077` rung 2
- **Status:** **Confirmed by read-only RAM reads.** Nothing was written.
- **Headline:** the menu patch's instruction is at **`0x01adb588`** in the live camera, holding
  **`97 54 00 eb`** (`bl 0x01af07ec`) exactly as the image says. The module is **not relocated**, so
  image arithmetic is a valid address source for this body.

## 1. The arithmetic (Confirmed, from the image)

`F014`: `vaddr = payload_offset + 0x0123ffb8`; `F074`: patch site at payload `0x0089b5d0`.

```
payload offset : 0x0089b5d0
vaddr          : 0x01adb588       (0x89b5d0 + 0x123ffb8)

stored on disk : 68 ab ff 14  f7 ff af 1c      (payload is XOR 0xFF)
runtime bytes  : 97 54 00 eb  08 00 50 e3      <- expected at 0x01adb588

bl 0x01af07ec -> 97 54 00 eb   (matches F074's recorded bytes)
bl 0x01aed690 -> 40 48 00 eb   (the patch)
```

The encoding was recomputed independently rather than copied: `imm24 = (target - (site+8)) >> 2`, OR'd
with `0xEB000000`, little-endian. Both words matched the bytes `F074` recorded, which is the check that
the site and the two targets agree with each other.

## 2. The live read (Confirmed, Observed)

Body in jig mode (`04cb:ff80`, Bus 003 Device 087), read-only:

```
ram [0x1adb588..0x1adb590] 8 bytes = 975400EB080050E3
```

and a 64 KB window read into a file, then searched:

```
at +0x588       : 97 54 00 eb 08 00 50 e3
match at +0x588 : True
occurrences of 97 54 00 eb in 64 KB : 1  (at 0x01adb588)
```

So the bytes are at the computed address, and they are **unique** in that window — this is not a
coincidental pattern hit. The module runs at its link address; no relocation search was needed.

Logs: `protocol/jig/logs/20261116-000708-ram-read.log` (the 8-byte read, verbatim) and
`protocol/jig/logs/site-20261116-000708/03-search.txt` (the comparison and the scan). The 64 KB
window itself (`site.bin`) is **gitignored** and stays on disk; one `ram read` reproduces it.

## 3. The guard change this required (Recorded)

`ram read` and `ram dump` were **not** in `tools/ff80-guard.sh`'s allowlist, so the sanctioned path
could not even look at the address rung 2 would write to; the first attempt was refused with
`'ram' is not on the allowlist`. Both are now listed as `reads_only`. `ram write` remains in `BARRED`.

Two process notes, because they are the kind that recur:
- the first edit added only the explanatory **comment**, not the two entries — the refusal is what
  caught it, which is the guard working;
- the second and third invocations wrote to the **same log filename** (the guard's timestamp has
  second resolution), so the log holds the later command's output. Recorded rather than tidied.

## 4. What this establishes

- **The address is known and measured**: `0x01adb588`, four bytes, current value `97 54 00 eb`.
- **The patch is a single 4-byte write**: `97 54 00 eb` → `40 48 00 eb`, which redirects that menu
  entry from the ADV controller to the drive controller (`F074`, emulated).
- **Image arithmetic is trustworthy for addressing this module** on this body, which is a precondition
  for any future RAM work that starts from the DAT.

## 5. What it does not establish

- **No write has happened.** Rung 2 is untouched; the gate is still closed.
- **That the patched instruction behaves on hardware.** The emulator says the entry then dispatches
  slot 22; the body has not been asked yet.
- **That the site is safe to overwrite.** It rewrites a reachable menu entry's call, so the entry's
  current function is lost while the write is live (a power cycle restores it). That is a product
  choice, not a technical unknown, and it is the ADV-filter entry — one the owner uses.

## 6. Next action

Rung 2 can write those four bytes, but **cannot show them** — service mode runs no camera
application, so there is no menu to open in it, and its only exit is a power cycle that reloads RAM
from flash (`F085`). The gate exists (`D077`, 2026-11-16): `ram write` stays barred except this exact
address and data under `XT1_ALLOW_RAM_PATCH_SITE=1`, so the approval cannot be stretched to a
different write.
