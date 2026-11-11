# F053 — The updater checks the header checksum field, and the delta rule is not its arithmetic

- **Date:** 2026-11-11
- **Milestone:** rung 1 / rung 2 aftermath — flashing re-examined
- **Status:** the image that isolated the field was refused. Nothing is being flashed until the
  arithmetic question below is answered by one further controlled image.
- **Headline:** a **stock payload** with a checksum field off by `+0x1000` is refused in seconds. So
  the field is not decorative — the body computes something and compares. Every payload-edited image
  this project has produced preserved `K = field − Σ(plain payload)` exactly, and every one of them
  was refused too, so the quantity the body computes is **not** `Σ(plain payload) + K`.

## 1. The experiment that settled it

| image | payload | version | checksum field | result |
|---|---|---|---|---|
| `5.53-version-only` | stock, untouched | 5.53 | stock, untouched | offered as `NEW 5.53`; completion reported, duration never measured |
| `5.54-stub` | 24 B stub at `0x009f9244` | 5.54 | shifted −125 | **refused** (seconds) |
| `5.55-label-probe` | 2 string bytes | 5.55 | shifted +22 | **refused** (seconds) |
| `5.56-model-probe` | 1 string byte | 5.56 | shifted +1 | **refused** (seconds) |
| **`5.57-bad-field`** | **stock, byte-identical** | 5.57 | **stock + 0x1000, deliberately wrong** | **refused** (seconds) |

The last row is the one that matters. Its payload is stock in all 42,598,940 bytes, so every
payload-integrity gate available to the body is satisfied, and the only thing wrong with it is four
header bytes it does not like. It was turned away as fast as the payload edits were.

**Therefore the checksum field is checked.** `F048`'s delta rule — preserve `K`, shift by the payload
sum difference — is *not* the arithmetic this body applies. Rung 1 is the only image that ever left
the field untouched, which is exactly the case where the rule is never exercised.

## 2. What is still ambiguous

Two explanations fit every refusal so far:

1. **The field is a function of the payload that is not `Σplain + K`** (a CRC, a folded sum, a sum
   over a subrange, …). Then our shifted fields are simply wrong numbers; the payload edits are
   innocent and would pass with the right field.
2. **The body checks the field *and* payload integrity separately** (per-section checksums or a
   signature inside the 42 MB). Then no header arithmetic can rescue a payload edit, and the field
   being wrong in the control is a second, independent gate.

A search over the usual suspects — byte sums (plain and stored, plain and folded), 16/32-bit word
sums in both endiannesses, XOR folds, CRC-32, Adler-32, over payload-only, header-only and whole-file
regions — produced **no exact match** for the stock field `0x7b9a6a21`. The plain-payload byte sum
differs from it by `0xf7336111`, which is the constant `F048` already knew about; that is a
restatement, not a solution.

## 3. The one-image discriminator

`artifacts/5.58-version-only`: **stock payload, stock checksum field, `version2 = 0x58`.**

- **Accepted** → the field does not cover the header, so a version-only change is legitimate and our
  rung-1 reading stands. It follows that the payload-edit refusals are about the *field value* being
  wrong under a function that is not a plain sum… or about payload integrity (still open).
- **Refused** → the field covers the header too: the version byte is part of what it protects. Then
  the correct field for any edit is `stock + Δ(header) + Δ(payload)`, which we have never once
  computed, because we assumed the header was outside the sum.

Both outcomes are informative and the image is stock code either way, so it cannot damage the body.

It also re-tests rung 1, whose "completion" was reported before the owner observed that updates only
take seconds — a claim `F051` has already had to downgrade once.

## 4. Confidence

- **Confirmed:** the refusal of a stock-payload image whose only defect is the field; the refusals of
  three payload-edited images with fields shifted by the delta rule; the absence of a simple formula
  matching the stock field across the regions and transforms tested.
- **Observed:** durations of "some seconds" for refusals (owner), versus no measured duration for any
  accepted update.
- **Unknown:** the body's actual checksum function; whether the payload carries its own integrity
  data; whether any image has ever been written by this body.
- **Not claimed:** that `F048` is wrong about the *patched models it was derived from* — only that it
  does not describe this body's check, as demonstrated by `5.57-bad-field`.
