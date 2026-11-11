# F052 — The first payload change did not boot: `5.54-stub`

- **Date:** 2026-11-11
- **Milestone:** rung 2 (the probe) — first image with a modified **payload**
- **Status:** the update was taken from the card and the body is not running the firmware we gave
  it. Nothing further has been flashed. The body's exact state is **not yet characterised**.
- **Headline:** rung 1 proved this body accepts a container we build (`F051`). This rung changed 24
  bytes of payload and the body stopped booting. Whatever the cause, the "dead function" premise for
  `0x009f9244` did not hold — or something other than the injected instructions is wrong.

## 1. What went in, exactly

| | |
|---|---|
| image | `reverse-engineering/firmware/artifacts/5.54-stub/FWUP0005.DAT` |
| sha256 | `c6a685bd…641c08` (verified against the manifest, and re-read off the card) |
| header | `v2 = 0x54` → the updater reads it as 5.54; checksum `0x7b9a6a21 → 0x7b9a69a4` |
| payload change | **24 bytes only**, at payload-relative `0x009f9244` (file `0x009f9458`) |
| nothing else | 0 byte differences elsewhere in 42.6 MB |
| the stub | `push {r4,lr}` · `movw r4,#0` · `movt r4,#0x4200` · `subs r4,#1` · `bne .-3` · `pop {r4,pc}` — sha256 `edbc1134…`, matching `stub.bin` under the payload's XOR-0xFF storage |
| checksum rule | field shifted by −125, equal to the payload byte-sum delta, so `F048`'s rule was applied as designed |

The site's stock content was `push {r11,lr}` — a prologue, i.e. a real function, which is why it was
chosen as "dead code" scratch space. That assumption is now the prime suspect.

## 2. What happened

- **Observed:** the owner reports the new firmware is broken and the body had to be powered off.
- **Unknown:** whether the updater offered `NEW 5.54`, whether it reached its completion message,
  whether the version screen ever came back, and whether the body powers on at all now. These are
  the first things to establish, in that order, and none of them may be inferred.
- **Not done:** no second flash, no card swap, no attempt to "retry" the same image. A body that is
  mid-failure must not be given another write until its state is known.

## 3. Candidate causes, ranked by how well they fit

1. **The site is not dead.** A function prologue at `0x009f9244` may be reached during init or by a
   path we did not map. Six instructions of delay there would not corrupt memory, but if the
   *caller* expects that function's behaviour, the boot can stall or fault. This fits "takes the
   image, does not run" best.
2. **The write itself is fine but the image is not equivalent.** The payload is stored XOR-0xFF and
   the field is a plain-byte sum; if any transform applies to code only at load time (decompression,
   relocation), a 24-byte edit could be legal in the file and wrong in RAM.
3. **The checksum shift is wrong and the updater does not verify it.** `F048` assumed the body
   checks the field; if it does not, a wrong shift would be written silently. This would not by
   itself break a boot, so it ranks below (1) and (2) as an explanation for a dead body.
4. **Coincidence / hardware.** This body has a documented history of freezes and self-entering modes
   (`F038`, `F043`, `F046`). A hang that began at the same moment as a payload change is more likely
   caused by it, but it cannot be assumed.

## 4. What is still true

- Container building works: rung 1 completed and the body accepted and ran an image we produced
  (`F051`). That result is unaffected by this failure.
- The ladder's next step was `5.55-stock-payload` (rollback). It is only usable if the body still
  runs its updater — i.e. if it boots far enough to read a card, which right now is unknown.
- **There is no recovery route.** `G3` stands: boot-ROM recovery has not been reverse engineered, and
  `ffre` is unfinished. The owner accepted this risk (`D075`).

## 5. The one lever that might still exist

Service mode enumerates as **`04cb:ff80`** (blank screen, reached by holding Shutter + Up at
power-on) and is the only known entry point that does not depend on the installed firmware running.
Whether the body can still reach it is the first genuinely useful question:

- if `04cb:ff80` appears, the ROM path is alive and a service-mode write is the only conceivable
  recovery — but the protocol is not implemented here, so it is a research route, not a fix;
- if nothing appears at all, the body is unreachable and the project's camera is gone.

## 6. Confidence

- **Confirmed:** what the image contained (byte-level, above), that the card copy matched its
  manifest, that the body was working and reporting 5.52 minutes before this rung.
- **Observed:** the owner's report that the new firmware is broken and the body was powered off.
- **Unknown:** the failure mode, whether the body powers on, whether it enumerates, whether the
  updater completed, whether the site was truly dead code.
- **Not claimed:** that the body is unrecoverable, or that the stub is what broke it. Both remain
  open until the state in §2 is established.
