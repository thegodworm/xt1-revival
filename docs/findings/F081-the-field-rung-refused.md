# F081 — The field rung refused: the payload must be byte-identical

- **Date:** 2026-11-15, late (operator report)
- **Milestone:** 07 (firmware) — the update gate
- **Status:** Refused. **The container-edit route to the repoint is closed.**
- **Headline:** `5.59-field-fixed` — a container whose `K` was verified at the stock value
  `0xf7336111` and which differed from the previously refused rung by **exactly one byte**, the
  checksum field — was refused with the same **"new firmware is broken"**. The field is not the gate.

## 1. What was run (Observed, and what was not)

The operator reports the refusal screen: **"new firmware is broken"**. Nothing else in the ◆ set was
recorded this time — no power state, no stopwatch, no `NEW` value, no cable-out confirmation, and no
`UPDATEEND` check.

So this run is **short of fully attributable** by the project's own rule (`F065` §3), exactly as the
previous one was. What it does carry is not the timing but the **identity of the container**: the
field was verified preserved before staging and read back off the medium
(`75e70028…`, 42,599,472 B), and the message is the same word as the rung it differs from by one
byte. A mis-staged image would have been caught by the read-back; a different image cannot produce
this pairing by accident.

The body was off the USB bus at 23:55, so the first attempt is recorded as **`no 04cb`, exit 76**
(`version-5.59-field-fixed-after-20261115-235524`) — a recorded non-reading, not an assumption.
**Re-run at 23:56 with the body on a root port:** bcdDevice **5.52**, DeviceInfo **5.52**, the sources
**agree**, exit 0 (`version-5.59-field-fixed-after-20261115-235652`). Nothing the body reports
changed.

## 2. The measurement that matters

| container | payload vs stock | field | `K` | answer |
|---|---|---|---|---|
| `5.53-version-only`, `5.58-version-only` | identical | stock | stock | **accepted** |
| `5.57-bad-field` | identical | `+0x1000` | off | refused |
| `5.59-stock-field` | **1 byte** | stock | off by 7 | refused |
| **`5.59-field-fixed`** | **1 byte** | `+7` | **stock, exact** | **refused** |
| `5.53-stub`, `5.54-stub`, `5.55-label-probe`, `5.56-model-probe` | several | adjusted | stock | refused |

Read down the middle two columns: **every accepted container had a stock payload; every container
with a changed payload was refused — including five separate attempts to satisfy the checksum
arithmetic.** The correlation is with the payload bytes, not with `K`.

## 3. The model this leaves

Two explanations fit the table, and they differ only in detail:

- a **second integrity value** over the payload (a signature or digest) that `K` is not part of;
- a field check **and** a payload check, where `K`'s arithmetic is only the first.

Either way the operational statement is the same and is not a hypothesis:

> **The updater accepts a container only if its payload is byte-identical to stock. The version word
> at `0x208` is free; the payload and the `0x20C` field are not.**

That is consistent with every run on record, including all four unattributed refusals — it does not
require them to have been attributed, because it explains them without reference to their screens.

## 4. What this closes

- **The payload patch is not deliverable through the updater.** The repoint needs changed code bytes
  (a rewritten dispatch pointer, `F074`/`F077`). No arrangement of the checksum field makes that
  acceptable to this body.
- **`F048`'s `K` hunt is beside the point.** It explained one refusal (off by 7) and fails to explain
  five (preserved, refused). The arithmetic remains true; it is simply not the gate.
- **`F076`'s bounded negative reads differently now.** The verifier was not found in the image; if
  what refuses payload edits is a signature checked by ROM or a routine outside the mapped search
  space, that is exactly what a desk search of the image would fail to find.

## 5. What remains, and its price

Only one route can write changed code to this body: the **service (`jig`) personality**, `04cb:ff80`
(`F009`), which does not go through the updater's acceptance at all. It is **not** a variant of this
route — it is a different risk class:

- `F047` records a brick produced by exactly this class of tooling, on an X-T1 of this version;
- the project has RAM and boot-ROM **reads** through the jig (`F009`, `F013`) but **no verified
  write**, and `D074` still bars `xe2 firmware`;
- a failed jig write leaves no updater path back, because the updater is the thing being bypassed;
- **the bricked body in `F047` never appeared on `ff80` again** — service mode is an alternative write
  route, not a recovery route.

The owner has already accepted the risk of an unrecovered body (`D075`), so none of this is a policy
refusal. It is a **sequencing** statement: that acceptance was given for a proven, rung-by-rung
container sequence, and what remains is an unproven write through an interface this project has only
ever read. The choice is written out for the owner in
[`OWNER-DECISION-service-write.md`](OWNER-DECISION-service-write.md) rather than assumed here.

## 6. Limitations

- §2's conclusion is about **this body's updater** on **this container format**. It says nothing about
  other models, and nothing about whether the payload check is a signature or a digest.
- This run's ◆ set is incomplete (§1). The conclusion does not depend on the missing fields, but the
  *record* is weaker than the `5.59-stock-field` one.
- The after-snapshot was **taken at 23:56**: 5.52 from both sources, agreeing, exit 0. That is a
  version reading, not a full health check — **the shutter has not been re-exercised since this
  refusal**, though it was after the previous one (`F079`/`F080`).

## 7. Next action

1. ~~Plug the body in and take `5.59-field-fixed-after`; confirm 5.52.~~ **Done 23:56** — 5.52 from
   both sources, agreeing, exit 0.
2. ~~Mark the container route closed and put the jig decision to the owner in writing.~~ **Done** —
   `TASKS` records the closure and [`OWNER-DECISION-service-write.md`](OWNER-DECISION-service-write.md)
   sets out the choice with its prerequisites and failure modes. No tool touches the service
   personality until the owner records an option (`A` by default).
3. If the owner records **A**, the honest close is that the drive dial cannot be restored without
   spending the body on an unproven write — and a working camera is worth more than a working dial.
