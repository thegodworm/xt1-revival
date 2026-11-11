# F052 — The first payload change: not a brick, and not yet explained

- **Date:** 2026-11-11
- **Milestone:** rung 2 (the probe) — first image with a modified **payload**
- **Status (amended 11:30):** the body **powers on and the camera works** — the owner turned it on
  and shot with it after the update. The earlier "new firmware is broken" report did not hold.
  Nothing further has been flashed.
- **Headline (amended):** this is **not** a brick, and it is **not** explained. Either the updater
  rejected `5.54-stub` and stock code is still running, or it wrote the image and the 24-byte stub
  is harmless where it sits. Both fit "the camera works"; the clock/language reset and a fresh
  snapshot separate them.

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
| the site | stock content is `push {r11,lr}` — a real function prologue, which is why it was chosen as "dead code" scratch space |

So the failure cannot be blamed on a corrupt card, a truncated copy or a mis-built image: what was
handed to the body is exactly the artifact whose hash is above.

## 2. What happened

1. The card was staged and verified, the body was powered on holding `DISP/BACK`.
2. **Unknown:** what the update screen said, whether it reached its completion message, and whether
   the write ran at all — this is the central gap and nothing may be inferred into it.
3. **Observed:** the owner first reported the new firmware as broken and powered the body off.
4. **Observed (later, same evening):** the body powers on and works normally — it can shoot.

The report in (3) did not survive (4). What remains is a question about the *update*, not about the
body.

## 3. Two readings, and how to separate them

**(A) The updater rejected the image.** It read the container, disliked something — most plausibly
the shifted checksum field, which is the only thing here that `F048` has never had tested against
the body — and left the installed code untouched. Predictions: **no** clock/language reset, **no**
completion message, and the version screen still offers `NEW 5.54` from the card.

**(B) The updater wrote the image.** The stub is sitting at `0x009f9244` and has not hurt anything
because that function is never called on the paths used so far. Predictions: the clock/language
**did** reset (this body's post-update signature, seen on rung 1), a completion message appeared, and
the camera works exactly as before because a delay loop in an uncalled function is invisible.

The discriminating question is therefore the **settings reset**, and it costs nothing to answer. A
snapshot is worth taking either way, but note it will read `5.52` under both readings (`F051`), so it
cannot decide this on its own.

## 4. What is still true

- Container building works: rung 1 completed and the body accepted an image we produced (`F051`).
- The body is **not** lost. `G3` (no boot-ROM recovery) remains true but is no longer urgent.
- If (B) holds, the "dead function" premise for `0x009f9244` is **not falsified** — a stub there is
  survivable — and the next question becomes whether anything *reaches* it.
- If (A) holds, `F048`'s arithmetic is the suspect, and a deliberately wrong-checksum control image
  becomes the next experiment: if the body rejects that too, the field is checked and our shift must
  be wrong; if it accepts a wrong field, the field is not checked at all and something else rejected
  5.54.

## 5. What was nearly done, and should not be done now

Before the body was known to work, the plan was service mode (`04cb:ff80`) and the `5.55`
stock-payload rollback. Neither is needed while the body runs: the rollback stays available as the
route back to stock behaviour if a later rung misbehaves, and service mode remains the last resort.

## 6. Confidence

- **Confirmed:** what the image contained (byte-level, §1), that the card copy matched its manifest,
  that the body was working and reporting 5.52 before this rung, and that it works after it.
- **Observed:** the owner's two reports, including the retraction of the first.
- **Unknown:** whether the write ran, what the screen said, whether the clock/language reset, whether
  the updater completed, whether `0x009f9244` is ever called.
- **Not claimed:** that the stub is running, or that the checksum rule was accepted by the body.

## 7. Next action

1. **Answer the reset question:** did the clock and language reset when this update finished, as they
   did on rung 1? That alone picks (A) or (B).
2. **Take `5.54-after`** with the body in `MTP(PTP)` — recorded for the pair regardless of which
   reading holds.
3. Only then decide: under (B) the ladder continues from a body that is running a modified payload;
   under (A) the checksum rule needs a control image before any further payload work.
