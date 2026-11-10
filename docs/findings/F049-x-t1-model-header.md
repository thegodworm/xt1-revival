# F049 — An X-T1 model header, and the two places where FujiHack's convention breaks

- **Date:** 2026-11-10 · **Milestone:** firmware, offline. **Camera touched: no.**
- **Artifact:** `reverse-engineering/patches/xt1_552.h` — a header the upstream patcher can load for
  this model. It defines an identity and an injection site. It deliberately does **not** define the
  hacks, the screen primitives, or a PTP site, and each omission is argued below.
- **Headline:** the model code and an injection site are settled and check out against the patcher's
  own guards; the PTP site is **not obtainable statically**, because FujiHack's `MEM_PTP_*` values are
  run-time RAM addresses its debugger finds on the camera, not file offsets.

## 1. Model code — exact, and exactness is the whole requirement

`loadDatabase()` matches a header by string equality against `parseCode()`, which reads every other
byte of the 512-byte allowlist and trims trailing `0`/NUL. Reproducing that algorithm on our stock
image yields **55 characters**, ending mid-entry:

```
0003100100031002000310040003100500031007000310090003101
```

The truncation is not a transcription error: it is what `parseCode()` returns, and a "tidied" 56- or
64-character string would fail to match. **Confirmed** by construction — the string in the header is
produced by the same trimming rule the patcher applies.

## 2. Injection site — `0x009f9244`

Method, in payload-offset space so the load delta cancels (see §3): take every `push {..,lr}`
prologue, build the set of targets of every `BL`/`BLX`, add every absolute pointer that resolves into
the module, and keep only functions whose **entry and body** are in neither set.

| measure | value |
|---|---|
| `push {..,lr}` prologues, whole payload | 10 876 |
| words in the image that point exactly at one | **4 267** (F014's anchor measured 4 518; detector conventions differ slightly) |
| prologues inside the main module | 10 037 |
| branch targets inside the module | 9 527 |
| absolute pointers resolving into the module | 9 960 — of which **2 834 land exactly on a prologue** |
| candidates: entry unreferenced, ≥160 bytes | 228 |
| …of those, body also unreferenced | 200 |
| …of those, clean boundary before entry | **194** |

2 834 of 9 960 is 28 % against an expected ~1 % by chance (10 037 prologues in 1.05 M words), which
is the check that the pointer population is real and the base is right — the same idea F014 used.

The chosen site: `0x009f9244`, vaddr `0x01c391fc`, **2 588 bytes** to its first return, preceded by a
`pop {..,pc}` so it is a whole function. It passes the patcher's own `checkFuncSignature` (it requires
`~stored[+2] == 0x2d`; ours flips to `0x2d`). `FIRM_IMG_PROPS_MAX` is 2 560, deliberately below the
measured size so an oversized stub is refused rather than overwriting the next function.

**A bug I hit on the way, recorded because it changed the answer.** My first pointer pass compared
module-relative offsets against payload-relative word values. That is off by `0x700000`, so it matched
nothing and reported 234 pointers and "no pointer references" — the flattering-looking second number
was an artefact. Corrected, the pointer set is 9 960 and the previous top candidate (`0x00a18c14`)
turned out **to be pointer-referenced**, i.e. not dead. The F014 cross-check (4 267 vs 4 518) is what
confirmed the corrected indexing; I would not have trusted the number without it.

## 3. The load delta — the patcher's `FIRM_` value is not a code address

`compile()` writes at `header.size + FIRM_X`, and separately assembles with `base = FIRM_X`. That
equates a payload offset with a run-time address. On this image they differ by `0x0123FFB8` (F014).

This is not an X-T1 quirk: running the same base solver on the X-A2 1.30 image gives
**`0x00b5ffb8`** (both anchors agree, 11.4× chance). So *both* models the patcher does support have a
non-zero delta, and yet their patched images are reported to run. Either those SoCs also alias the
payload at address 0, or their stubs' absolute calls are not reached in the cases that were tested.
**Unknown**, and it matters only for absolute references.

Practical rule, and the one the header states: keep injected code position independent — local
`b`/`bl`, `adr`, constant literal loads. PC-relative references are unaffected by the delta, because
PC and target share it. `NSTUB` calls are not safe.

## 4. What the header will and will not do

Loaded through the real patcher with this header added to its model list: it prints
`Fujifilm X-T1`, reports "No hacks were tested on this model. Be careful.", and a version bump
run from that load reproduces `0ba90a70…` byte for byte — the same file `tools/fw-repack.py`
produces. So the identity string matches by the patcher's own rule, not by my reading of it.

Every hack that needs a macro this header omits fails the same way, and it fails **without writing
anything**:

```
$ node cli.js FWUP0005.DAT "direct ptp"      # same for "photo props quick", "hack loader"
... 1.4 MB of Emscripten runtime dumped to stderr ...
ReferenceError: FIRM_RST_WRITE is not defined
    at eval (eval at def (/tmp/fujihack-patcher/cli.js:38:1), <anonymous>:1:1)
$ echo $?
7
$ ls FWUP0005.DAT_        # does not exist
```

The mechanism is `def: function(name) { return eval(this.cpp.subs(name)); }` (`patcher.js:562`): an
undefined macro throws while its name is being evaluated, so `def()` never returns some wrong address
for `checkFuncSignature` to bless — the guard is never reached because the lookup dies first. It is
not a graceful refusal: node prints the entire keystone module before the error. But **no output file
is written**, which is the property that matters. Exit 7 and no `FWUP0005.DAT_` is the expected
result for these hacks; a `.DAT_` appearing is a bug in this header, not a success.

What it is for: it gives a real, verified place to put **our** code, which is what the menu work
needs.

## 5. The PTP dispatch site — not obtainable this way

The ask was for a PTP dispatch site. The honest answer is that FujiHack's two PTP values are not
addresses in the image at all:

- `MEM_PTP_9805 = 0x00D60870` in the X-A2 header. Read the X-A2 *file* there and you get
  `80fb5b42 00c73642 00155c42 007b3742 002d5c42 802e3842` — floats (`0x425bfb80` ≈ 55.0), **not** a
  `push {..,lr}` prologue. Their debugger's `checkFuncSignature` would reject it as a function.
- The same 24 bytes appear in our image at `0xe4f8c4`, also in a data region — so this is generic
  table data, not a handler template.
- The X-A2 header defines **no** `FIRM_PTP_9805`, so the patcher's `direct ptp` path is not enabled
  for the only two models it patches. `MEM_PTP_*` is a hint for the **on-camera brute-force search**
  (`debug.S`), i.e. a run-time RAM address.

Static alternatives tried, all empty:

| search | result |
|---|---|
| `movw rX, #0x9805` (`0xE3090805` pattern) | 0 |
| `sub`/`cmp` against `#0x9800` or `#0x9000` | 0 |
| literal `0x9805` word in the module | 1, unaligned, in data |
| u16 `0x9805` anywhere in the module | 2 — one in a float table; the other sits inside the instruction word `0xebff9805`, i.e. a `bl` displacement (target module `0x61754`), not an opcode comparison |
| runs of ≥6 PTP-ish u16 opcodes | 145, all `0x1010` filler or descending-byte runs; none contains `0x9805` |
| pointer tables of handler addresses | none (corrected indexing) |

So the header leaves the PTP macros undefined, which makes the patcher *refuse* rather than inject
blind, and the next real move is the one FujiHack itself makes: run something on the camera that
searches RAM, not read the file and hope.

## Confidence

- Model code: **Confirmed** (reproduced by the patcher's own algorithm).
- Injection site passes the signature guard and is unreferenced by branch or pointer: **Observed**.
- It is genuinely never executed: **Unknown** — computed dispatch is invisible to static search.
- Load delta `0x0123FFB8` (X-T1) and `0x00b5ffb8` (X-A2): **Confirmed** by the solver, two anchors each.
- "FujiHack's `MEM_PTP_*` are run-time addresses": **Inferred** from the X-A2 file contents plus the
  absence of `FIRM_PTP_9805` in that header; the alternative (their numbers are simply stale) is not
  excluded.
- PTP site for the X-T1: **Unknown**, and this document does not guess one.

## Next action

1. A stub that does something observable and harmless, injected at `0x009f9244` through this header —
   position independent, no printing, no external calls — is now constructible. It is the thing the
   staged 5.53 flash should precede, not replace.
2. For the PTP site: a first stub that scans RAM for the handler is strictly cheaper than more static
   search, and it is the approach the upstream project converged on.
