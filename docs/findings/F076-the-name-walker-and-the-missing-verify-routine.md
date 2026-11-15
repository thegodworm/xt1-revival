# F076 — The name-table walker is located; the DAT does not hand over the verify routine

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — the checksum question (`A`), ahead of the payload rung (`C`)
- **Author:** agent
- **Status:** static, desk-only. Nothing flashed; the camera was not touched. **Bounded negative.**
- **Headline:** The 30-byte record table's walker is at **`0x01974dc4`** — `(index-1)*15 << 1` =
  stride 30, copying `0x1f` bytes from base `0x1a6d93c` (UI names) or `0x1a7094` (second family).
  That confirms how the twelve `UPDATE*` names are read, but **every anchor for the updater's
  checksum routine came back empty**: the only `0x20C` literal in 42.6 MB is a field inside a data
  record, nothing builds the payload length as a constant, and no code pointer reaches the update
  records. So `A` did **not** recover the function, and payload patching cannot be unblocked from
  this file alone on the evidence gathered.

## 1. Task

The agreed plan was `A` then `C`: first try to recover the verify/checksum routine from the image so
payload patching could open **without** spending the body, then fall back to the one payload rung
(`5.59-stock-field`) that discriminates the two explanations `F053` left open.

## 2. Hypothesis

That the updater's verify code lives in the main module, reads the container at offsets `0x208`/
`0x20C`, and can be found by any of four anchors: an immediate/portable `0x20C`, a
`movw/movt` of the payload length, a reference to the update-record table, or a CRC/sum loop over a
large buffer. **Did not hold**: three of the four anchors returned nothing usable and the fourth is
dominated by generic struct offsets.

## 3. Method and results, anchor by anchor

### 3.1 The `0x20C` literal — present once, and it is not a pool slot (Disproved as an anchor)

`0x20C` occurs **once** in the whole payload, at vaddr `0x01aba954`. Its neighbourhood is a record
table, not code:

```
0x87a97c: 0a 02 00 00  07 40 03 00  01 00 01 00  00 00 00 00
0x87a99c: 0c 02 00 00  08 40 03 00  03 00 01 00 ...
```

`0x20c` here is the second dword of a `{0x20a, 0x34007, ...}`-shaped record, i.e. a value, not the
header offset. **`ldr rd,[pc,#imm]` sites targeting that slot: 0.** So it is data that happens to
equal `0x20C`, and an imm-based scan cannot distinguish it from a real one.

### 3.2 Nothing builds the payload length (Confirmed, negative)

Searched for `movw/movt` pairs and 4-byte literals equal to the plain payload length `0x28a011c`
and the file length `0x28a0210`: **0 hits of each kind, anywhere in the payload.** Whatever verifies
the payload does not carry its size as a compile-time constant; it must take it from the container
header, the file system, or a runtime mapping.

### 3.3 The name-table walker, and what it rules out (Confirmed)

The only code that addresses the 30-byte record table base is one `movw/movt` pair at
`0x01974e38`, inside the function at `0x01974dc4`. Its arithmetic is the table's stride:

```
01974e28  lsl  r0, r0, #0x14
01974e2c  lsr  r0, r0, #0x14      ; index from the low 12 bits of r0
01974e30  sub  r1, r0, #1
01974e34  rsb  r1, r1, r1, lsl #4 ; (index-1) * 15
01974e38  movw r3, #0xd93c
01974e3c  movt r3, #0x1a6         ; base 0x1a6d93c
01974e44  add  r1, r3, r1, lsl #1 ; *2  -> *(index-1)*30
01974e48  mov  r2, #0x1f
01974e4c  bl   0x00905324         ; copy 0x1f bytes into a stack buffer
```

So `F054`/`F058`'s 30-byte records are read by a **name lookup**, and that is all this function does:
given an id it copies a name. It is not a flow controller and it never touches the container.

### 3.4 References to the update records (Confirmed, negative for code)

The twelve `UPDATE*` records (`0x1a6ffe8..0x1a70240`) are referenced by **four** absolute words —
`0x01541f6c`, `0x018a58a8`, `0x01d39fa0`, `0x02982fe0` — and **all four are data**, not code
(they disassemble to nothing). No `movw/movt` builds any address in that range.

### 3.5 The update flow is not a UI-state slot (Confirmed)

The records occupy enum slots **341–352** (`F065` §1), and the slot dispatcher `0x01ac7f50` is only
ever passed **indices 0–94** as literals (`F068` §4; reproduced this session: 712 literal sites,
`max = 94`). So the update flow is **not** dispatched through the screens `F068` mapped; it is a
different subsystem, and its entry point does not come from that register of handlers.

### 3.6 Immediate offsets (noted, not usable yet)

`ldr/ldrb/ldrh/str` with immediates `0x208`, `0x20c`, `0x210`, `0x214` return 30–53 in-module hits
each. They look like ordinary struct fields; none is distinguishable as "the container" without a
data-flow check (e.g. the same function also accumulating over a large buffer). That filter is the
next step and it is materially more expensive than the four anchors above.

## 4. Conclusion, stated as the evidence supports it

**The verify routine is not locatable in this file with these anchors.** Two explanations remain
live and neither is proven:

1. It runs from **boot ROM or a separate updater image** that the DAT does not contain. `F073`/`F074`
   already established that absolute calls into `0x008–0x009` are ROM/OS helpers absent from the
   payload, so a ROM-resident verifier is consistent with everything measured.
2. It is in the main module but reaches the container through a **mapped-buffer base** whose offsets
   coincide with ordinary struct fields, making a static offset scan blind (§3.6).

What this changes about the plan: **`A` cannot be relied on to unblock payload patching.** `C` is now
the primary route, not the fallback. And `C` is more valuable than it looked, because `F065` §3 shows
all four refusals in `F053` are unattributed — a clean `5.59` run can *overturn* the "delta rule is
not this body's arithmetic" conclusion rather than merely working around it.

## 5. A tool defect found on the way (fixed)

`tools/xt1-stage-card.sh` read the header fields with `xxd`, which **is not installed on this host**.
The substitution ran, returned empty, and the 5.57 control check compared `""` against `217a9a7b`:
it would have **passed any image**. Replaced with `od` (present), and re-verified:

- control still fires: `5.57-bad-field` → `version 0x57, field 217a9a7b = stock +0x1000` `[ok]`;
- `--simulate` with `5.59-stock-field` copies and reads back
  `a7b3448587848d029d927fc5f37d71f15abd35914f760ed35db187aa7c54cabd`, identical to source.

That is a live defect in the path that stages **every** flash, found because `C` was being prepared
rather than assumed.

## 6. Evidence

- Record-table walker `0x01974dc4`, stride arithmetic and the `0x1f`-byte copy (§3.3, disassembly above).
- Zero-hit results in §3.1/§3.2/§3.4 are counts from whole-payload scans, reproducible with the
  anchors as stated; `tools/fw-xref.py` and `tools/fw-strref.py` implement the same slot/site chain
  for the `0x20C` literal.
- Staging verification: `tools/xt1-stage-card.sh --simulate` log in §5.

## 7. Limitations

- **A negative is bounded by its anchors.** §3 says "not found by these four"; it does not say the
  routine is absent, and §4.2 is a real alternative.
- The `[pc,#imm]` site search covers ARM `ldr` only; a Thumb region or a register-computed pool base
  would be invisible.
- No hardware was used, so nothing here bears on whether `C` will be accepted.

## 8. Next action

1. **Run `C`** — `controls/5.59-stock-field` (`a7b344858784…`) is staged-verified; the logbook block
   is pre-filled in `docs/FLASH-LOGBOOK.md`. Best ceiling: payload patching opens with the stock
   field. Floor: one refusal, and `F053`'s field-check reading stands with a proper record this time.
2. Only if `C` is refused: apply the §3.6 filter — find a function that both loads `[rX,#0x20c]` and
   runs an accumulation loop over a large buffer. That is the last static route to the arithmetic
   before the ROM/updater hypothesis becomes the working assumption.
