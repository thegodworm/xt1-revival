# F048 — FujiHack's patcher: the checksum field is a running total, and it never has to be solved

- **Date:** 2026-11-10
- **Milestone:** prior art, container format — no camera contact
- **Status:** the patcher's source and the fujihack/fffw documentation were read on 2026-11-10. One
  extra official image was downloaded for cross-checking. Nothing was flashed or built.
- **Headline:** the patcher **does not recompute** the field. It *shifts* it by the difference in
  byte sums between the old and new bytes at the injection site. A repack therefore needs the
  delta, not the algorithm — which is why our 294-candidate miss was never the real blocker.

## 1. What the patcher actually does

From `fujihack/patcher` (`master`, GPL-3.0), `patcher.js`, inside the injection loop:

```js
var checksum1 = 0;
for (var c = 0; c < size; c++) checksum1 += ~this.result[injections[i].address + c] & 0xff;
var checksum2 = 0;
for (var c = 0; c < size; c++) checksum2 += injections[i].data[c];
if (checksum1 < checksum2)      this.header.checksum -= checksum2 - checksum1;
else if (checksum1 > checksum2) this.header.checksum += checksum1 - checksum2;
...
memcpy(this.result, bytesUint32(this.header.checksum), 4, 4 + this.header.code.length + 12);
```

Three facts follow, and they are the important part of this finding:

1. **`checksum1` is a sum of `~stored` bytes — the *de-flipped* bytes.** `checksum2` is a sum of the
   new plain bytes. So the field tracks `Σ(plain payload bytes)`, not `Σ(stored)`.
2. **The field is adjusted, never computed.** A constant offset would survive this arithmetic
   untouched, so the patcher is *correct whether or not the base value is known*.
3. **The write offset confirms our layout**: `4 + code.length + 12` = `0x20C` for a 512-byte model
   code — exactly the field `F008` §4 calls "checksum".

Also note what the patcher does *not* touch: the version bump (`version2 + 1`) happens with no
checksum adjustment at all, and their CI asserts the checksum "doesn't change unless when expected".
So the header bytes are outside the sum. Payload only.

## 2. Measured on our image, and on a second one

| image | stored field | `Σ(plain payload)` | difference |
|---|---|---|---|
| X-T1 5.52 `FWUP0005.DAT` | `0x7b9a6a21` | `0x84670910` | `0xf7336111` |
| X-A2 1.30 `FWUP0006.DAT` | `0x8fd4b3a3` | `0x702cb670` | `0x1fa7fd33` |

(`Σ(raw payload)` and the LE/BE word sums were computed too; none match either image.)

So the field is **`Σ(plain payload) + K`**, with `K ≠ 0` and image-specific. Two consequences:

- The wiki's "add up all the bytes and make sure it equals X" is **not true as stated**, and not
  only for our camera — it fails for the X-A2, a model the project itself supports. A wiki claim on
  the same page as a struct we can verify against two headers is a claim about the *shape*, not the
  arithmetic.
- The 294-candidate sweep (`F047`) was looking for the wrong object. There is no simple transform of
  the file that lands on `0x7b9a6a21`, because a constant offset is folded into it.

The second image is genuine prior art for the single-sample problem noted in `F047` §6(a):
`FWUP0006.DAT`, 38,405,156 bytes, `sha256 1fcde48563d31bf3…`, type 4, code size 512, header
`0x214`, version 1.30, device type 1. Held in `/tmp`, not committed (vendor file, not ours).

## 3. What the delta rule means for G1

**G1 changes character.** It was "can a modified image carry a valid field?" and the answer is:
yes, by carrying the stock value forward and shifting it by the sum difference of the bytes we
change — a ten-line procedure, not a reverse-engineering result. What remains unknown is only
whether the camera checks it, and issue #12 (`F047` §2) suggests that a modified X-T1 image was
accepted *without* the check standing in the way.

That is not the same as making flashing safe, and the distinction matters:

- **G2 (injection point)** is untouched. The patcher injects at `FIRM_*` addresses taken from
  per-model C headers, and **there is no X-T1 header** (§4). Without one it can parse and
  re-version our DAT but cannot patch code into it.
- **G3 (recovery)** is untouched and confirmed absent: fujihack's own README states that recovery of
  bricked devices through the SoC boot ROM **has not been reverse engineered**.
- **G4 (acceptance)** is untouched, and `F046`'s unstable hardware makes attributing any result
  harder still.

## 4. No X-T1 port exists, and the port template is visible

`fujihack/model/` contains: `hs20exr_104`, `xa1_150`, `xa2_130`, `xf1_101`, `xpro1_382`, `xt10_131`,
`xt20_210`, `xt2_440`, `xt4_150`, `z3_102` (plus the shared `stub.h` and `template.h`).
`data.js` mirrors the ten models. **No X-T1** — so the X-T1
is *parseable* but not *patchable* by the existing tooling.

`data.js` also shows exactly what a port needs, which is the useful part:

```
#define MODEL_NAME "Fujifilm X-A2"
#define MODEL_CODE "00050701000507020005070400050709"
#define FIRM_IMG_PROPS 0x00598aec      // a dead function used as scratch space
#define FIRM_RST_WRITE 0x005b0388      // screen/text primitives
#define MEM_PTP_9805   0x00D60870      // PTP dispatch sites to hijack
```

That is the same three things our own RE work has been chasing: a model-code string, injectable
dead code, and a PTP dispatch site. The X-A2 is EXR Processor II, the same family as the X-T1
(`wiki.fujihack.org/history`), so its header is the closest template in existence.

Also confirmed by the patcher's parser: the model code is stored as interleaved ASCII
(`code[0] == 0x33`, every other byte a digit). Our 512-byte allowlist is the same structure.

## 5. The field we had marked "unknown" is `device_type`

`F008` §4 records `0x210` as "unknown = `1`". The wiki struct names it:

```
unsigned int device_type;   // whether device is a lens or camera
```

The patcher reads it as `header.end` and logs "This appears to be a lens" when it equals 2. Both our
5.52 image and the X-A2 1.30 read **1**. **Inferred, not Confirmed**: the field is `device_type`
with 1 = camera; two samples agree, and the source uses it that way.

## 6. The hardware evidence for the delta rule

fujihack.org lists the models where patched firmware has actually run: **X-A2 @ 1.30** (bin loader,
USB code runner) and **XF1 @ 1.01** (USB code runner). Those images were produced by this patcher —
delta-adjusted field and all — and accepted by real cameras. That is the strongest available support
for "the shift is right", stronger than any amount of summing on our side.

It is also the reason `F047` §2 remains the operative prior for us: the same ecosystem's one X-T1
datapoint is a body that took a modified image and never booted.

## Confidence

- **Confirmed:** the patcher code quoted above, the two header layouts, both stored fields and both
  sums (reproducible from the files), the absence of an X-T1 model header.
- **Observed:** patched firmware has been run on X-A2 and XF1 (project's own model list).
- **Inferred:** `0x210` is `device_type`; the field is `Σ(plain payload) + K`; the delta rule
  transfers to the X-T1 container.
- **Unknown:** whether the X-T1 updater verifies the field at all; `K` for either image; whether the
  X-A2's arithmetic generalises across the EXR Processor II family.
- **Not claimed:** that a delta-adjusted X-T1 image would be accepted, or would boot.

## Next action

Two offline jobs follow, neither touching the camera:

1. **Port the delta rule** into `tools/` as a repack helper that refuses to write unless it can
   reproduce its own shift on the stock image, then diff its output against the patcher's behaviour
   on the same input (version-bump only, which needs no model header).
2. **Draft an X-T1 model header** from what we already have: model-code string, candidate dead
   function, PTP dispatch site. This is G2 in concrete form, and it is the one thing standing
   between "parseable" and "patchable".
