# F056 — The record grammar is disproved, LZSS is not confirmed, and the boundaries are still not derived

- **Date:** 2026-11-11
- **Milestone:** rung 2 aftermath — settling what the coded blob is
- **Status:** **negative result, and a retraction of `F054`'s central claim.** Offline only; no
  camera contact. Tool: `tools/fw-encode-test.py` (`--self-test` passes).
- **Headline:** the `[code][attr][len][literal]` grammar does not parse the very record it was
  derived from — **0 of 135 bytes** from that record's own start — and it does no better on the real
  bytes than on a two-byte shift of them (`6.5` vs `10.2` bytes mean clean run). A permissive
  scanning parser had produced the "length byte agrees" evidence by choosing its own alignment, so
  that evidence was conditioned on the answer. The encoding of the blob is **Unknown**, and no
  boundary can be derived from a format that does not parse.

## 1. The test, designed so that it can fail

`tools/fw-encode-test.py` runs a **full-stream** parse: from a start offset, every byte must be
either a NUL (record separator) or a complete unit `[code ≥ 0x80][attr][len][len printable bytes]`
whose run ends exactly where the next code begins. The first byte that fits neither ends the run.
The mean clean-run length is then compared against the same bytes under four transforms.

This is asymmetric on purpose. Text-based structure dies under a one-byte shift. A permissive
parser scores the same on noise as on data — so "real beats its own transforms" is the only outcome
that would support the grammar, and anything else disproves it.

## 2. Results — the grammar loses to its own shifted copies

Window `0x5f0000..0x600000`, 64 sample starts:

| variant | mean clean run (bytes) | best |
|---|---|---|
| **real** | **0.2** | 10 |
| shift by 1 | 0.7 | 20 |
| shift by 2 | 0.4 | 26 |
| shift by 3 | 0.1 | 5 |
| shuffled | 0.0 | 0 |
| random | 0.0 | 0 |

Restricted to the one 135-byte record that produced the grammar:

| variant | mean | best |
|---|---|---|
| real | 6.5 | 52 |
| shift by 1 | 1.0 | 8 |
| **shift by 2** | **10.2** | **82** |
| shuffled / random | 0.0 | 0 |

**From the record's own start: 0 of 135 bytes.** The grammar cannot reproduce the thing it was
built from. The best clean run found anywhere in `0x5fc000..0x600000`, over every start offset, is
**193 bytes** at `0x5fe879`; across the payload only **246 of 10,400** 4 KiB blocks parse more than
half (2.4%), which is the rate a permissive unit achieves on arbitrary bytes.

## 3. Why `F054` was wrong, in a way this project has been wrong before

`F054` reported that "the length byte checks out on every example". That was true, and it was
worthless: the parser that produced it *skips* bytes until a unit fits, so it selects the alignment
at which the length byte agrees. The agreement was an artefact of the search, not a property of the
data — the same error class as `D019`/`D023`/`D027`, where a downstream observation was read as
evidence about an upstream action.

The text itself is real: `A:\FWUP`, `\FAUPxxxx`, `FPUPDATE.`, `FwVupInfo` are in the file. What is
retracted is the **claim about how they are stored**. `tools/fw-strings.py` is therefore a
**scraper**, not a decoder, and its docstring now says so.

## 4. LZSS: not confirmed either

Classic LZSS (flags byte, 8 tokens, 1 = literal, 0 = 12-bit offset + length) over the same 64 KiB:

| ei/ej | output bytes | ASCII | contains `FWUP` |
|---|---|---|---|
| 12/4 | 515,559 | 54.9 % | no |
| 11/4 | 515,559 | 54.9 % | no |
| 12/5 | 894,983 | 41.6 % | no |
| 11/5 | 894,983 | 41.6 % | no |

Two honest caveats. The decoder **ignores `ei`** (the mask is computed and never applied), so the
11/x rows are identical to the 12/x rows *by implementation*, not by evidence. And the ring buffer
is pre-filled with spaces, which inflates the ASCII figure on long copies. No known string is
recovered at any parameter pair, so **LZSS is not supported** — but this sweep is too weak to
disprove it.

## 5. The ASCII asymmetry is arithmetic, not a second encoding — corrected same day

Same window, both forms:

| form | printable ASCII | bytes ≥ 0x80 | mean clean run |
|---|---|---|---|
| XOR-0xFF decoded (`plain`) | 17.6 % | 51.3 % | 0.20 |
| **file bytes as stored** | **38.0 %** | 48.7 % | 0.11 |

The first version of this section read that gap as "the payload is not uniformly XOR-0xFF". That was
**wrong**, and the reason is exact rather than statistical:

> complementing `0x20`–`0x7E` gives `0x81`–`0xDF`.

So for **any** byte stream, `ASCII(stored) = fraction of decoded bytes in 0x81–0xDF`, identically.
A plain region that is rich in high bytes — which is precisely what a stream of `≥0x80` codes looks
like — **must** look ASCII-rich in file form. Measured over all **10,400** 4 KiB blocks, the two
counts agree exactly (worst deviation 0 bytes); on this window, decoded `0x81–0xDF` is 38.0 % and the
file form is 38.0 % ASCII.

The asymmetry therefore carries **no information** about a key or a second encoding: it is the
complement identity, and it is what a coded plain stream looks like. Confirming evidence in the
other direction: the container header is plain in the file (`version2` = `0x52` at `0x208`, field
`0x7b9a6a21` at `0x20c`), the code at `0x700000` disassembles only after the XOR, and `A:\FWUP`
exists only in the decoded form.

**Verdict: the payload is stored XOR-0xFF throughout.** The region's plain content is high-byte-rich
data — which is consistent with, but does not prove, a coded instruction stream.

## 6. Boundaries

Not derived, and not derivable from this grammar. The only edges available are statistical
(`0x580000`–`0x680000` runs 16–32 % ASCII block to block), and `F055` already showed the coded
stream runs straight through `0x5f0000`. **Unknown**, with the reason stated rather than a number
guessed.

## 7. Confidence

| Claim | Label |
|---|---|
| The `[code][attr][len][literal]` grammar does not parse its own source record | **Observed** — 0 of 135 bytes |
| That grammar is the blob's encoding | **Disproved** — worse than its own 2-byte shift (§2) |
| `F054`'s length-byte evidence was conditioned on the parser's own alignment | **Confirmed** — the mechanism is visible in the parser |
| The text fragments are really in the file | **Confirmed** — they are, and are not a parsing artefact |
| LZSS with the parameters tried is the encoding | **Not supported** — no known string recovered; sweep too weak to disprove (§4) |
| The payload is stored XOR-0xFF throughout | **Confirmed** — the complement identity holds exactly on all 10,400 blocks; header plain in file, code coherent only decoded (§5) |
| The stored/decoded ASCII gap implies a second key or encoding | **Disproved** — it is the complement identity (§5), corrected same day |
| The blob's boundaries | **Unknown** |
| A bit-aligned fixed-width code can be found by entropy across alignments | **Disproved** — §9a, blindness asserted in the tool's self-test |
| A deflate/zlib stream carries this region | **Not supported** — 0 of 16,384 offsets in the sampled window (§9b) |

## 8. What any future encoding claim must pass

1. `tools/fw-encode-test.py --differential` must show **real ≫ its own shifts** (not 0.2 vs 0.7).
2. It must parse a **known string from that string's own start** — the test that `F054` never ran.
3. A decode must survive both storage forms. §5's asymmetry is explained and is **not** a clue: it
   is the complement identity, so an encoding claim that leans on it is leaning on nothing.

Nothing here touches the flashing position: `F053` stands, the body works, and the payload checksum
remains the open question — which is reachable from the update path without this region at all.

## 9. Bit-level stream: flat profile, no inflate stream, and a metric that is blind

Two bit-level hypotheses were run over `0x5f0000..0x600000` (and the first 16 KiB of it for
inflate). Both were gated by the same rule as everything else: **a decode must produce a known
string from that string's own start.**

**(a) Fixed-width symbols.** Entropy of `w`-bit symbols at every bit alignment:

| width | H at bit offsets 0…w-1 | read |
|---|---|---|
| 2 | 1.88, 1.89 | flat |
| 4 | 3.71, 3.72, 3.73, 3.76 | flat |
| 6 | 5.60, 5.62, 5.60, 5.62, 5.60, 5.61 | flat |
| 8 | 6.88, 6.90, 6.98, 6.97, 6.96, 6.98, 6.98, 6.99 | spread 0.10, byte alignment lowest |

The only non-flat row is `w=8`, and a byte-aligned dip says nothing beyond "the bytes are not
uniform" — text does exactly the same. **No evidence for a bit-aligned code.**

**The more useful result is that the metric cannot answer this question.** Three attempts to build
its positive control failed for one reason each time:

1. a periodic symbol source is invariant under rotation, so both alignments score identically;
2. an i.i.d. symbol source is shift-invariant by construction;
3. even a byte-aligned text code is invisible, because when every byte has its high bit clear the
   one-bit shift is a **bijection** of the values and the entropy cannot move
   (measured: 2.0 vs 1.9999864).

So `H(real) < H(bit-shifted)` is **disproved as a discriminator**, not merely unproductive here.
The tool's self-test now asserts the blindness on purpose, so the next reader inherits the limitation
instead of rediscovering it.

**(b) Deflate.** Inflate tried at every one of **16,384** offsets in `0x5f0000..0x5f4000`, both raw
(`wbits=-15`) and zlib-framed (`wbits=15`): **0 streams** decoded to ≥512 bytes, and **0** contained
any known string. A zlib/deflate encoding of this region is **not supported** for the sampled window.

| claim | label |
|---|---|
| The region is a bit-aligned fixed-width code | **Unknown** — the instrument is blind to it (§9a) |
| Entropy versus bit alignment can detect such a code | **Disproved** — three failed controls, in the self-test |
| The region is a deflate/zlib stream (sampled window) | **Not supported** — 0 of 16,384 offsets |
| Known strings are present in the region | **Confirmed** — unchanged by any of this |
