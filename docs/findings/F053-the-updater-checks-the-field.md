# F053 — The updater checks the header checksum field, and the delta rule is not its arithmetic

- **Date:** 2026-11-11
- **Milestone:** rung 1 / rung 2 aftermath — flashing re-examined
- **Status:** answered on the body. The payload-edited images were refused, the field-only control
  was refused, and the **stock-payload, stock-field, version-only** image was **accepted**
  (2026-11-11). The field therefore does not cover the header. What it does cover is still open.
- **Headline:** a **stock payload** with a checksum field off by `+0x1000` is refused in seconds. So
  the field is not decorative — the body computes something and compares. Every payload-edited image
  this project has produced preserved `K = field − Σ(plain payload)` exactly, and every one of them
  was refused too, so the quantity the body computes is **not** `Σ(plain payload) + K`. And because
  an image whose only change was `version2` was accepted with the field untouched, the field is a
  function of the **payload alone**.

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

### The result, 2026-11-11: **accepted**

`5.58-version-only` (`0b38321d…`) was offered as `NEW 5.58`, ran to completion, and the body works.
The version screen afterwards still reads **5.52**, which is the stock payload's own number (`F051`).

**Provenance, stated plainly:** the acceptance, the working body and that screen reading are the
owner's report. No `xt1-version-snapshot.sh` run and no `versions.tsv` ledger row exist for this
rung yet, so unlike rung 1 this result is not instrumented from the host side. Taking one `-after`
snapshot would put it on the same footing; until then it is **Observed by report**, not measured.

This is the first **modified** container this body has ever taken. What it settles:

- **The field does not cover the header.** `0x208` moved `0x52` → `0x58` and the untouched stock
  field was still accepted. The "field covers the header" branch of §2 is **Disproved**.
- **`version2` is not protected data** — the updater uses it as the comparison number and forgets
  it, exactly as `F051` §5 inferred from the flat reported version.
- **Rung 1's reading stands**: a version-only image is a legitimate container, and its completion
  was a real acceptance rather than an artefact.

What it does **not** settle: whether the payload-edited refusals were the field's value under a
payload-only function, or a separate payload-integrity gate (§2's explanation 2, now in its
payload-only form). Both are questions about the payload, not the header.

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
- **Observed, by owner report (added 2026-11-11):** a container whose only change is `version2`,
  carrying the stock checksum field, is accepted; the body survives and works; its screen still
  reads `5.52`. Not yet corroborated by a host-side snapshot — see the provenance note in §3.
- **Disproved (added 2026-11-11):** that the checksum field covers the header.
- **Still Unknown (added 2026-11-11):** the payload function, and whether a payload edit is refused
  for its field's value or by a separate payload-integrity check.
- **Qualified (added 2026-11-12, `F065`):** the four "refused" rows above are observations without
  an attribution. None of them recorded a power state, and the update flow has
  `UPDATEACBATTERYATTENTION`/`UPDATEPOWERATTENTION` states that would look identical from outside
  (fast, no write, healthy body). The refusal is real; that it was *this* container's at fault is
  unproven per-run. See `F065` §3 — read it before citing these rows as gate evidence.
