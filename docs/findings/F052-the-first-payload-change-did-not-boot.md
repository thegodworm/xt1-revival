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
the shifted checksum field, which `F048` has never had tested against the body — and left the
installed code untouched. Predictions: no completion message, an error or a return to the menu, and
stock code still running.

**(B) The updater wrote the image.** The stub sits at `0x009f9244` and has not hurt anything because
that function is never called on the paths used so far. Predictions: the completion message appeared,
the camera behaves exactly as before, and a delay loop in an uncalled function is invisible.

**The settings reset, which was going to decide this, is withdrawn.** On both rungs the settings
looked unchanged (owner, 2026-11-11), so no setting change carries information on this body. What is
left is thin — whether a completion message was seen — and `5.54-after` will read `5.52` under either
reading (`F051`), so it documents the state rather than deciding it.

**The decisive test is a payload-visible one:** locate where the reported `5.52` actually lives in the
payload, change only that, and flash it. If the body then reports the new string, the write happened
and the version's source is known; if it still reports `5.52`, either the write did not happen or that
string is not the source. Either answer is worth more than every question in this section.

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

0. **Find a host-observable string** — something the body reports over PTP (`DeviceInfo`, summary)
   that also exists in the payload as plain text. Changing one byte of that is a probe whose result
   arrives on this desk as data, with no screen and no label-guessing involved.
1. **Take `5.54-after`** with the body in `MTP(PTP)` — for the record; it reads `5.52` either way.
2. **Find the reported version in the payload** (`F051` §4) and flash an image that changes only that
   string. This is the one experiment that separates "written" from "rejected" without a screen.
3. Under (A) — no write — the checksum rule needs a control image with a deliberately wrong field
   before any further payload work.

## 8. The 5.55 label probe, 2026-11-11: no visible change

- **Image:** `5.55-label-probe`, sha256 `321de7c0…fd05`, four bytes from stock — version `0x55`,
  the checksum field (`+22`), `_BODY` → `_BODX` at file `0x2907cd`, `FORMAT` → `FORMXT` at `0x82fb7c`.
- **Observed after the update:** the body boots normally and works; the label on the version screen
  still reads `BODY`; the `SET UP` item still reads `FORMAT`; the reported version is still `5.52`.
- **What it does not establish:** whether the updater wrote. Two readings stay live — it did not
  write, or it wrote and both edited strings are *keys* in a resource-name table rather than rendered
  text. The surrounding bytes argue for the second: `_BODY` and `_LENS` sit among `VER`, `ANNOU` and
  a neighbouring `ANGUAGE` / `FORMATOK` / `FORMAT` list, with `0x05` length prefixes and `0x81`
  separators. That shape is an identifier table, and a key rename is invisible on screen.
- **Consequence for method:** a screen-based probe cannot be trusted until the string is *known* to be
  the rendered one. The next probe must read back through a channel this desk controls end to end —
  the host — rather than through a label we guessed at.
- **Still true:** the body is healthy, and the image that did this is still on the card, so the same
  payload question can be asked again with a better observable and no new risk to the hardware.

## 9. The timing, which may be the real answer

- **Observed (owner, 2026-11-11):** an update attempt finishes in "some seconds", and the body
  "just refuses if it sees a bad firmware".
- **Why it matters:** writing 42.6 MB to the body's flash is not a few-seconds operation. A refusal
  at validation is. So the two payload-changing rungs — `5.54-stub` and `5.55-label-probe` — most
  likely **never wrote anything**, which explains the null label result without needing §8's
  key-table explanation at all (both can be true; either is enough).
- **What it does not settle:** rung 1 (`5.53-version-only`) changed no payload byte and no checksum
  byte, so it is the one image that could have passed a payload-integrity check; its duration was
  never measured. F051's reading of it therefore rests on a completion message alone — already
  downgraded to **Inferred** there.
- **Ranked explanations for a fast refusal of a payload-edited image:**
  1. the header checksum field is checked with arithmetic that is not the delta rule we apply;
  2. the payload carries its own per-section checksums or a signature, so *any* byte edit is
     rejected regardless of the header;
  3. the container is rejected for something else entirely (size, a field we did not identify).
- **The experiment that separates (1) from (2):** a **stock-payload** image with a deliberately
  wrong checksum field. Stock payload means every payload-integrity gate is satisfied; a wrong field
  is the only thing wrong with it. Refused → the field is checked, and our arithmetic is the
  problem. Accepted → the field is not checked at all, and the refusal is about payload integrity.
  Built as `reverse-engineering/firmware/controls/5.57-bad-field/`, deliberately outside the artifact
  root because it violates the tool's own invariant and must never pass the staging sweep.

**Measured since:** `5.56-model-probe` was **refused** (owner, 2026-11-11) — the third payload-edited
image turned away, and the first whose edit was a single byte in a string rather than code. No screen
wording was captured, so the gate stays unnamed, and the model string could not be read back: the
host-observable probe is **unrun**, not answered. Every payload-edited image so far has failed at the
same unnamed gate, which is why the next image changes no payload at all.

**And the control was refused too, in seconds.** `5.57-bad-field` has a stock payload — byte-identical
in all 42,598,940 bytes — and differs from stock in exactly two header bytes: `version2` and the
checksum field, the latter off by `+0x1000` on purpose. It was turned away as fast as the payload
edits were.

That settles the question §9 was built to ask: **the header checksum field is checked.** The body
computes something over the file and refuses a field it disagrees with. Since every payload-edited
image preserved `K = field − Σ(plain payload)` exactly, and every one of them was refused, the
quantity the body computes is **not** that one. `F048`'s delta rule is therefore not this body's
arithmetic — the rule is only guaranteed to reproduce fields for images whose payload never moves,
which is precisely the case where it was never tested.

This leaves one known-good sample to work from: stock `FWUP0005.DAT`, field `0x7b9a6a21`. Any candidate
formula must reproduce that value exactly, with no invented constant.
