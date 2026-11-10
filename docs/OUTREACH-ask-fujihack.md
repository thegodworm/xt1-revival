# Outreach — the two read-only asks to the FujiHack / fujimod community

**Date:** 2026-11-10 · **Status:** drafted, not sent. Posting is the owner's call — it is a public
act under the owner's name, and no tool here can take it back.
**Where:** the FujiHack Discord that `fujimod` issue #12 points at, and/or a fresh issue on
`justjake/fujimod`.
**Why now:** `F047` found that `ffun` (DAT repack with checksum recalculation) is unpublished and
that the X-T1 5.52 catalog record already contains the map we are rebuilding by hand.

---

## The message, ready to paste

> **X-T1 5.52 (`FWUP0005.DAT`) — two read-only asks from someone working the outside of the camera**
>
> I am documenting an X-T1 whose ISO, drive and shutter-speed controls are dead, and working
> strictly from outside the body: USB PTP, plus static analysis of the public 5.52 image. I am not
> flashing anything and I am not asking for a mod.
>
> **1. `ffun` / the DAT checksum, for X-T1 5.52.** `FWUP0005.DAT` carries `0x7b9a6a21` at `0x20C`.
> I tried 294 candidates across seven spans — byte, `u16` and `u32` sums in both byte orders,
> ones-complement forms, zlib CRC-32 (ISO-HDLC, JAMCRC, BZIP2, MPEG-2), POSIX `cksum`, adler32,
> `crc_hqx`, and the first and last four bytes of MD5 / SHA-1 / SHA-256 / SHA-512 / BLAKE2b in both
> byte orders — including the payload with the field zeroed and the XOR-`0xFF`-deobfuscated form.
> No match. The payload is not compressed (4.63 bits/byte, 12.6 MiB of blank flash at the tail), so
> "the checksum covers the decompressed image" does not explain it.
> **Does `ffun` verify or recompute this field for 5.52, and what is it — checksum, build id, version
> stamp?** If the honest answer is "the updater never verifies it", that is equally useful to me.
>
> **2. The X-T1 5.52 catalog record.** fujimod.com lists service-mode entry, the debug gate, FF80
> memory access, the bulk-read source, the flash reader, state-dump regions and the USB restart
> request as located for this firmware. I am reconstructing the same map independently from
> `04cb:ff80` and PTP, and I would rather cross-check than duplicate the work. Addresses and their
> evidence would be plenty — I do not need a tool.
>
> **3. Cheaper still:** has anyone *demonstrated* SD-card boot recovery on an X-T1? The only report I
> can find (fujimod #12) had a black screen, no `04cb:ff80`, and no response to a crafted SD
> diagnostic.
>
> Happy to share my header notes and the probe's output, which is self-tested against published CRC
> check values so it does not report a miss it cannot vouch for.

## Attach, if they want detail

- SHA-256 of the stock image: `4cf56ba6abb4298a844422c016289228bb0acce0a2ae2c6755c05fffb38e92db`
  (public file, safe to post).
- Header hexdump `0x200..0x220`: version `5` / `0x52`, checksum, the `1` at `0x210`, payload start
  at `0x214`.
- The probe's summary block only — counts and the no-match line.

## Do **not** include

- **The body's serial number.** It is in every gphoto2 log we have, so do not paste our logs; quote
  lines instead. `5933…` identifies the owner's specific camera.
- USB bus/device paths from our sessions, the shutter counter, or calibration-bank content.
- Anything from `protocol/usb-ptp/logs/` in bulk. Those files are ours; the ask does not need them.

## What we are not asking for

Not a mod, not a build, not a flash procedure, not "is it safe to flash". The question is narrower:
what the field at `0x20C` is, and what has actually been demonstrated on this model. Anything that
reads like a request to be talked into flashing would get the wrong answer from the right people —
the `fujimod` README itself says *do not flash custom firmware without dual booting first*, and
`F047` §2 is why that sentence is not boilerplate.

## What each possible answer changes

| answer | effect on the plan |
|---|---|
| "it is a checksum, here is the algorithm" | Verify it locally on the stock image — reproduces `0x7b9a6a21` or not. That settles **G1** with no risk. Flash stays barred on G3/G4 regardless. |
| "it is not verified / it is a build id" | **G1 is downgraded** from gate to format detail. `D074` is unchanged: recovery and determinism still decide the flash question. |
| "`ffun` does not cover 5.52" | We are back to the 294-candidate miss, but now know it is not a family we merely forgot. Next step would be the X-T1 update path in disassembly. |
| "no X-T1 SD recovery has ever worked" | **G3 stays absent.** The `F047` §2 prior stands, and the cluster-isolation work (`F046`) becomes the only route to a deterministic body. |
| "here is the catalog record" | Cross-check our `EXP-13` / `D073` / flash-reader findings; the `0xff80` mailbox address is the immediate comparison. |

## Confidence

- **Confirmed:** every number in the message — the stored field, the span list, the candidate count,
  the entropy and blank-tail figures, and the sha256. All measured locally, all reproducible from
  `tools/fw-checksum-probe.py --deep` and `tools/fw-unpack.py`.
- **Observed (public sources):** the `ffun` / `ffre` status, the X-T1 5.52 checklist row, issue #12.
- **Inferred:** that `ffun` would settle the field; that the catalog record overlaps our map.
- **Unknown:** whether `ffun` covers EXR Processor II bodies at all.
