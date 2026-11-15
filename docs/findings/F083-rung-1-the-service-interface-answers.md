# F083 — Rung 1 of `D077`: the service interface answers on this host

- **Date:** 2026-11-16, 00:05 local
- **Milestone:** 07 (service path) — first rung of `D077`
- **Status:** **Run, read-only.** `info` and `ping` succeeded; nothing was written.
- **Headline:** the freshly installed tooling works on this host and the body answers the service
  protocol as **`X-T1`**, service firmware **2.39**, with a serial that matches the PTP identity read
  earlier. The read-only rung of the ladder is complete; the next rung is a RAM write.

## 1. Entry (Observed)

Power off, cable in, power on holding **`Shutter + Up`** → the body enumerated as
**`04cb:ff80`**, `Bus 003 Device 087`. No retries, no battery change.

## 2. `info` (Observed, verbatim except the serial)

```
01 Vendor Name: FUJIFILM
02 Manufacturer: FUJIFILM
04 Product Name: X-T1
08 FW Version?: 2.39
10 Device Type: CAMERA
20 Serial Number: [redacted — matches the serial read over PTP, so it is the same body]
40 Framework: 1.00
```

Exit 0. Both the guard's mode (`reads_only`) and the tool's own command agree that this wrote
nothing.

## 3. `ping` (Observed)

```
ping 4905
nop 00000000
```

Exit 0. The interface answers with a counter and a no-op, which is the protocol's own liveness check.

## 4. What this establishes (Confirmed)

- **The tooling runs on this host**, against the body, from the clone at
  `~/.local/xt1-tools/fffw` — the host-specific part of `D077` rung 1 that could have failed on
  permissions or a stale path, and did not.
- **The body's service identity is `X-T1`**, and its serial matches the one the PTP stack reports, so
  the personality is the same camera and not a phantom device.
- **Read-only contact is safe and repeatable**, which is the precondition for rung 2.

## 5. What it does not establish

- **Nothing about writes.** `ram write` and `xe2 hack` remain untested and barred in the guard.
- **`FW Version?: 2.39` is not the camera firmware.** It is the value this interface reports in its
  own field; `bcdDevice` and the JPEG `Software` tag both still say **5.52**. The two are recorded side
  by side, with no interpretation of what 2.39 names.
- `bootrom` and `cfgdata dump` were **not** run. They are allowed and read-only; they were simply not
  needed for this rung, and each costs a command that could confuse the record of what was done.

## 6. A guard defect found and fixed (Recorded)

The guard's audit line printed `fffw: unknown` on both invocations. Cause: the clone belongs to the
real user while the guard runs as root, so `git -C` refuses with *dubious ownership* and the
fallback fired. The provenance field is the point of that line, so the guard now passes
`-c safe.directory="$FFFW"`. Verified separately: the clone's HEAD is **`ccee949`**.

## 7. Next rung

`D077` rung 2 — a **RAM write**, one instruction, erased by the next power cycle. It needs two things
that do not exist yet:

1. **the address**: the patched menu entry's live location, derived from the module base (`F014`) and
   the patch site (`F074`/`F077`);
2. **the guard's write gate**: `ram write` is barred, and opening it is a separate change with its own
   approval, per `D077`'s one-rung-at-a-time rule.
