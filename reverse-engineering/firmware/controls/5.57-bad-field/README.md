# 5.57-bad-field — a control image, not a candidate

Stock 5.52 payload, untouched. Two header bytes changed: `version2` to `0x57`, and the checksum
field to a value that is **deliberately wrong** (stock + `0x1000`).

It exists to answer one question (`F052` §9): does the body check the header checksum field at all?

- **Refused in seconds** → the field is checked, and the delta rule this project applies is not the
  arithmetic the body uses. Payload arithmetic becomes the problem to solve.
- **Accepted / update offered and written** → the field is not checked. Then any refusal of
  `5.54-stub` or `5.55-label-probe` is about payload integrity (per-section checksums or a
  signature), which is a different investigation.

This file intentionally violates the invariant `field = Σ(plain payload) + K`, so it lives outside
`artifacts/` and is never picked up by `tools/fw-repack.py --check`.
