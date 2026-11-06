# F019 — The PTP property-code table is not locatable by a dense-run scan, and the scan said so itself

**Date:** 2026-11-06 · **Experiment:** 21 (static) · **Agent:** Lhan (01/05/06)
**Camera touched:** **no.** Static analysis of the official firmware image only. The
camera was off the USB bus throughout.

---

## Task

The board selected **DRIVE** as the firmware workstream's next step. The named target was
`0xD201 FUJI_ReleaseMode` — the property that is declared read-write, enumerates exactly
one legal value, and refuses all writes
([F005](F005-iso-write-confirmed.md), [D043](../../DECISIONS.md)). Finding the code that
builds that enumeration would say whether one value is a firmware constant or a reflection
of current state.

To reach `0xD201`'s handler you first need the **table of property codes** — firmware has
to get its 168-code `DeviceInfo` list from somewhere.

## Hypothesis

**Expected a positive result, with better grounds than usual.** Every previous firmware
scan in this project matched a *pattern* and then argued about whether the pattern meant
anything — which is how a 5.6 MiB data region got nominated as "module 2"
([F017](F017-code-map-and-why-the-head-base-is-unsolvable.md), [D038](../../DECISIONS.md)).

This scan had something those did not: an **externally measured ground-truth set.** The
168 codes were read off the physical camera, on a different day, through a different
protocol stack. They cannot be inferred from the image by the tool. So a hit would not be
*"these bytes look like property codes"* but *"these bytes are drawn from a set the camera
itself supplied"*.

That reasoning is sound and the result is still negative. The ground truth was real; the
**instrument** was not discriminating.

## Method

`tools/fw-find-proptable.py` (written for this purpose, limits documented in its header).
It searches for **exact-stride runs** of uint16 values drawn from the 168-code set, so that
a bare uint16 table and a `{code, type, handler}` record table are distinguishable
(stride measured, not assumed — [D033](../../DECISIONS.md), [D037](../../DECISIONS.md)).

Criteria: ≥ 24 in-set codes, consecutive gap ≤ 16 bytes. Strides 2–48.

**The discrimination check is the part that matters.** Each scan is also run against
**five shuffled control sets** of the same size drawn from the same numeric ranges. If the
controls score as well as the camera's real list, the hit is a property of the *ranges*
and not of this camera, and the tool refuses to report a location.

```
$ python3 tools/fw-find-proptable.py <image> \
    --codes reverse-engineering/reports/camera-deviceinfo-propcodes.txt
```

Run twice: against the main module (4.18 MB, base `0x0193ffb8`), and against the entire
40.6 MiB payload.

## Results

### Main module: one qualifying run, and it is not a table. **Negative.**

```
raw in-set uint16 matches anywhere in image : 11306
exact-stride runs meeting the criteria      : 1

--- run 1: payload 0x26363c..0x263bdc (vaddr 0x01ba35f4) stride 40, span 1440 bytes
    slots: 37   DISTINCT codes: 1 / 168 (1% of the camera's list)
    duplicates: 36 -- a real table lists each code about once
    of the camera's 168 codes, 167 do NOT appear in this run
    first codes: 0xd00c, 0xd00c, 0xd00c, 0xd00c, 0xd00c ...
```

Thirty-seven slots holding **the same code thirty-seven times**. A property-code table
lists each code about once; this is some stride-40 record structure in which one uint16
field happens to equal `0xD00C`. **Confirmed not a property-code table.**

**The discrimination check passed on this run and the run is still worthless** — and that
is worth recording, because it is a guard behaving in a way that could mislead:

```
  best run, camera's real code set : 37 distinct codes
  best run, 5 control sets         : 0 distinct codes
  real / control = infx  -> the runs below track the CAMERA's list
```

`real/control = ∞` reads like overwhelming support. It is an artifact of a **single**
repeated code that happens to be in the real set and not in the shuffled ones. The
discrimination check answers *"does this hit depend on the camera's list?"* — it does not
answer *"is this hit a table?"* Only the `DISTINCT codes: 1 / 168` and `duplicates: 36`
lines kill it, and those were printed because the tool was built to report run *composition*
rather than just run *existence*.

**Inferred:** a ratio-style guard needs a companion check on the shape of the hit. A
distinctness floor (say, ≥ 50 % of slots distinct) would have rejected this run outright
rather than relying on a human reading two lines further down.

### Full payload: 11 runs, and the tool refused to report any of them. **Negative.**

```
raw in-set uint16 matches anywhere in image : 43671
exact-stride runs meeting the criteria      : 11

  best run, camera's real code set : 10498 distinct codes
  best run, 5 control sets         : 10498 distinct codes  (13 qualifying runs total)
  VERDICT: NOT DISCRIMINATING. Control sets score as well as the camera's
  own list, so any run below is a property of the numeric ranges, not of
  this camera. Do not quote a table location from this run.
```

**Identical scores — 10498 against 10498 — and the controls produced *more* qualifying runs
than the real set (13 against 11).** Across 40.6 MiB there are regions where any set of
uint16 values drawn from these ranges matches densely at some stride. The 168 codes
contributed nothing.

This is the outcome the project's own history predicted and the reason the control sets
were built in: without them, "11 qualifying runs, one with 10 498 in-set codes" would have
been reported as a located table.

### What this does and does not establish

- **Confirmed:** this method does not locate the property-code table in this image, in
  either region, under these criteria.
- **Not established — and explicitly not claimed:** that the table is absent. **An absence
  in a derived scan is not an absence in the image** ([D038](../../DECISIONS.md)). The list
  could be assembled at runtime from per-property records rather than stored as a run;
  stored as uint32; stored byte-swapped; split across modules; or sit in the head module,
  **whose base is unsolvable by current methods**
  ([F017](F017-code-map-and-why-the-head-base-is-unsolvable.md),
  [D046](../../DECISIONS.md)).
- **No progress on DRIVE.** `0xD201`'s enumeration code remains unlocated.

## Evidence

- `reverse-engineering/reports/proptable-scan-main-module.txt`
- `reverse-engineering/reports/proptable-scan-full-payload.txt`
- `reverse-engineering/reports/camera-deviceinfo-propcodes.txt` — the 168-code ground-truth
  set, from `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-*.deviceinfo-raw.txt`
- `tools/fw-find-proptable.py`

## Limitations

- **One instrument, one encoding.** Only uint16 codes in exact-stride runs were tested.
  uint32 encoding and byte-swapped storage are each a one-line variation and were not run.
- **The criteria are a choice**, not a derivation: ≥ 24 hits, gap ≤ 16, strides 2–48.
  A sparser or larger-stride table would be missed.
- **Five control sets is a small sample.** It was sufficient here only because the
  full-payload result was a tie rather than a close call.
- **The main-module result depends on a solved base; the head module has none**, so the
  most plausible home for early property-table initialisation was not searched at all.

## Next action

1. **Re-run with uint32 and byte-swapped encodings** — cheap, and the obvious gap above.
2. **Add a distinctness floor to the discrimination check** so a single repeated code
   cannot produce `real/control = ∞`. This is a tooling fix with a named failure to test
   it against: the main-module run above must be rejected automatically.
3. **Approach `0xD201` from the other end instead.** Rather than finding the table, search
   for the *enumeration values* the camera reports for `capturemode` as a short literal
   sequence — a different ground truth, also camera-supplied, and not dependent on the
   table existing as a run.
4. Record that DRIVE's firmware route has now cost one session with no advance, so the
   board can weigh it against the host-side route, where
   [F018 §6](F018-connection-modes-and-first-session-writes.md)'s dynamic-enumeration
   observation makes a straightforward re-test of the six refusals attractive.
