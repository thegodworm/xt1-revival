# F047 — What fujimod and fffw actually hand us, and the X-T1 brick that already happened

- **Date:** 2026-11-10
- **Milestone:** prior art and the flash decision — no camera contact
- **Status:** public sources read on 2026-11-10. Nothing below was tested on hardware.
- **Headline:** the most valuable thing in the fujimod project is not its mod. It is issue #12 —
  a report of an X-T1 on **our exact version** taking a modified DAT, reporting a successful
  update, and never booting again. The most valuable *tool* is `ffun`, which is **unpublished**.

## 1. What is actually open

| asset | state | what it is worth to us |
|---|---|---|
| `justjake/fujimod` repo | open source (MIT-ish), 2,116 commits | Rust crates for USB/service protocol, an ARM emulator, a browser app, and a firmware catalog |
| the FujiMod *mod* itself | **not** open source ("working on it") | nothing directly |
| FujiMod mod targets | X70 1.10, X-E2S 1.11 | neither is our body |
| **X-T1 5.52 record** | "Static analysis **11 of 12**" | see below — this is the relevant one |
| `tiredboffin/fffw` | open source, **MIT**, 243 commits | `ff80` jig tooling, and the siblings of `ffun` |
| `ffun` (DAT repack) | **unpublished** | would probably answer G1 outright |
| `ffre` (SD-card recovery) | **unpublished, abandoned**, partial on XE2 only | reason not to count on recovery |
| FujiHack wiki | public | header struct; a checksum claim our own probe contradicts |

The X-T1 5.52 facts FujiMod says it has located are, almost word for word, the threads this
project has been pulling by hand: *service-mode entry*, *debug gate*, **FF80 memory access**,
*bulk read source*, **flash reader**, *state-dump regions*, *USB restart request*. That is a
catalog of exactly the addresses `EXP-13`, `D073` and the jig work have been aiming at.

## 2. Issue #12: the datapoint that decides the flash question

**Observed (second-hand report, closed by the maintainer as not-a-bug):**

- X-T1, stock 5.52. A locally built modification, **packaged as version 5.53** in
  `FWUP0005.DAT`.
- *"The camera reported that the update completed successfully."*
- After cycling power: **black screen, no LED activity**. DISP/BACK on power-up: nothing.
- USB service mode (Shutter + Up) on macOS: no `04cb:ff80` device appears.
- A non-programming SD diagnostic was attempted — 512-byte ARM LED program as `ffboot.bin` plus a
  provisional `ffsys.bin` built from DAT ranges `[0x25c,0x45c)` and `[0xa5c,0xc5c)`, bit 0 set at
  offset `0x10` — together with four candidate button combinations. **No visible response.**
- The maintainer closed it, pointing to the FujiHack Discord.

**What it establishes, and what it only suggests:**

1. **Inferred, strongly:** the updater **did not refuse** a DAT whose payload had been modified.
   The checksum field is therefore *not* an effective guard at update time. Whether that reporter
   recomputed the field is **Unknown** — but if they did, then even a *valid* checksum does not
   protect the body from a bad patch. Either way, the field is not the safety net it looks like.
2. **Observed:** version gating accepts a higher version number without complaint.
3. **This is the fatal direction of the risk.** `docs/FIRMWARE-MENUS.md` §6(b) framed the unknown
   as "refusal or brick". The single available datapoint is **brick**, on this model, on this
   version, with a modification of the same kind we would make (an early-loader hook).
4. **Recovery on an X-T1 has not been demonstrated by anyone.** `ffre` — the one tool designed for
   it — is abandoned and was partially tested only on XE2. FujiMod's recovery page lists the X-T1
   firmware download, but the mechanism behind SD boot is that abandoned tool.

## 3. Our own measurement: this payload is not compressed

The version of `ffun`'s story that would have rescued our checksum work — *"the checksum covers the
decompressed image"* — does not apply to this file. Measured today on `FWUP0005.DAT`
(de-obfuscated payload, 42,598,940 bytes):

| window | entropy | zeros |
|---|---|---|
| whole payload | **4.632** bits/byte | — |
| `0x0000000..0x0400000` | 5.765 | 14.9 % |
| `0x0400000..0x0800000` | 6.924 | 5.6 % |
| `0x1000000..0x1400000` | 3.976 | 30.2 % |
| `0x1800000..0x1c00000` | 6.474 | 9.7 % |
| `0x1c00000..0x2000000` | 0.455 | 0.9 % |
| `0x2000000..end` | **0.000** | 0.0 % |

Compressed data sits near 8.0 bits/byte. This sits between 4 and 7, contains 110 runs of 40+
printable characters in the first 8 MiB (longest 428), and has **~12.6 MiB of blank flash** from
`0x1c00000` to the end. So the bytes we sum are the bytes that run: there is no decompression step
between the DAT and the loadable image, and no hidden stream for a checksum to cover.

**Consequence:** the 294-candidate miss is not explained away by "we summed the compressed form".
The field is either a Fujifilm-specific construction our families do not include, or **it is not a
checksum at all** — a build id or version stamp. `ffun` is the only credible way to settle which.

## 4. What to take, in order of value

1. **`ffun`** (unpublished). Its stated function includes "rebuild a valid DAT file … restoring
   compression and checksums". That is G1, already solved by someone else. Ask on the FujiHack
   Discord referenced in issue #12; the surrounding repository is MIT and 243 commits deep.
2. **The X-T1 5.52 catalog record** — flash reader, debug gate, FF80 mailbox, state-dump regions.
   Our `D073`/`EXP-13` work is reconstructing the same map from the outside.
3. **`ff80` read-only paths** — same `04cb:ff80` personality we identified independently. RAM dump
   and calibration **read** only; the tool also writes calibration, and `D072`/`D024` still govern.
4. **The emulator** — running firmware in silico is the *only* defensible way to test a patch
   without a body. X-T1 5.52 is at 11 of 12 on their checklist, i.e. **not** an emulator target
   yet. That makes it a feature request, not an available asset.

## 5. What not to conclude

- "FujiMod lists X-T1 5.52" is **not** support. Their own page separates *static analysis* from
  *emulator* and *camera*; the X-T1 row is the first of those.
- Their recovery page listing the X-T1 download is **not** a demonstrated recovery path for this
  model; the underlying tool is abandoned.
- None of this lifts `D074`. If anything it hardens it: the one X-T1 datapoint in existence is a
  modified DAT being accepted and the body dying, with no recovery.

## Confidence

- **Confirmed:** fujimod's repo contents and licence, `ffun`/`ffre` status, the X-T1 5.52 static
  analysis row, the payload entropy figures above.
- **Observed (second-hand):** everything in issue #12 — one reporter, no independent confirmation.
- **Inferred:** that the updater does not effectively verify the checksum; that the X-T1 5.52
  record's located facts match our open threads.
- **Unknown:** whether the issue #12 reporter recomputed the checksum; whether the SD diagnostic
  failure was the ROM path or the crafted `ffsys.bin`; whether `ffun` covers 5.52.

## Next action

Ask for `ffun` and for the X-T1 5.52 catalog record (FujiHack Discord). Both are read-only
capabilities and neither touches our body. If `ffun` becomes available, the first thing to do is
recompute the stored field on the stock image and see whether it reproduces `0x7b9a6a21` — a
question our own 294 candidates could not answer, and one that decides G1 without any risk.
