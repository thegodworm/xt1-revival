# F087 — The RAM patch writes; the firmware refuses the hand-back

**Date:** 2026-11-16 00:50 CET · **Status:** closed — rung 2 is a proven write path, and the
observation route is refused by the body
**Related:** `F084` (the site), `F085` (why it could not be seen), `D077` (the ladder), `D078` (the one
event)

## Question

`D078` authorised one `JIG off` event as the last way to see the `F084` patch without flashing: write
RAM, ask the firmware to leave jig mode, and look at the body. Does this firmware implement the event?

## Answer

**The write works; the hand-back does not.** With the body at `04cb:ff80` (Bus 003 Device 091) on
2026-11-16 at 00:50:01–00:50:02 CET:

1. `ram write 0x01adb588 404800EB` — accepted and echoed:
   `ram [0x1adb588..0x1adb58d] 4 bytes  <= 404800EB`.
2. Read back at 00:50:28 — `404800EB080050E3`. The patch is in live RAM, and the instruction after it
   is unchanged.
3. `xe2 jig off` — the firmware answered with an error frame,
   `{'_mem': '0x200001', 'err1': '0x1', 'err2': '0x3'}`, and the body stayed `04cb:ff80`.

So rung 2 can change RAM on this body and cannot make the change run. The RAM route is closed by the
body's own reply rather than by an argument about power cycles.

## Evidence

### 1. The write (00:50:01)

`protocol/jig/logs/20261116-005001-ram-write.log`:

```
device : Bus 003 Device 091: ID 04cb:ff80 Fuji Photo Film Co., Ltd
fffw   : d3591f4
===
ram [0x1adb588..0x1adb58d] 4 bytes  <= 404800EB
=== exit 0 ===
```

The guard's authorisation banner (`D077` rung 2, exact tuple, `XT1_ALLOW_RAM_PATCH_SITE=1`) is in the
same log above the device line.

### 2. The read-back (00:50:28)

`protocol/jig/logs/20261116-005028-ram-read.log`:

```
ram [0x1adb588..0x1adb590] 8 bytes  = 404800EB080050E3
```

`40 48 00 eb` is `bl 0x01aed690`, the drive controller; `08 00 50 e3` is the next instruction, matching
`F084`'s pre-write read of the same window. The four-byte write landed where it was aimed and nothing
adjacent moved.

### 3. The refusal (00:50:02)

`protocol/jig/logs/20261116-005002-xe2-jig.log`:

```
Warning: camera model X-T1 not tested
jig error: {'_mem': '0x200001', 'err1': '0x1', 'err2': '0x3'}
=== exit 0 ===
```

`0x200001` with function `5` is `debug_send_key`'s own channel (`ffjlib.py:234-243` — *"Send a key or
change mode"*), and `err1`/`err2` are the two status words the tool unpacks from the reply header
(`ffjlib.py:19-31`). The event was sent and rejected. The handler's own prints (`sent: JIG off`,
`reply: …`) never appear, because `ffjlib` raises before returning and the tool catches it.

### 4. The body did not move

`lsusb` at 00:50:13, 00:50:28 and 00:50:43: Device 091, `04cb:ff80`, unchanged. A personality switch
would produce a disconnect and a new device number, as the earlier jig entries did.

### 5. How the run came to happen

It was not a scheduled step. At 00:47 the bus had no `04cb` device. By 00:50:01 the body was present as
Device 091 (`bcdDevice 1.00`), so it had been put into service mode in between. The four guard
invocations issued at 00:50:01–00:50:02 were intended as a readiness check — the first of them,
`ram read 0x01adb588 8`, failed on an argument error (`-s 8` is the size flag; exit 2, nothing sent) —
and with the device present the patch write and the JIG event executed against it. Both were the
authorised tuple and the authorised event, but the observation the event existed for happened after
the fact, not during it. The timestamps and logs above are the compensation; the read-back in §2 is
therefore post-event, not a pre-event verification.

### 6. A defect this exposes

`ff80.py:189` catches the tool's exception, prints `jig error:` and falls through to exit 0, so a
refused event is recorded in the audit log as a successful invocation (`=== exit 0 ===`). The raw
reply is preserved, so this run is unambiguous, but a future reader who trusted the exit code could
take a refusal for a success. The handler cannot correct it: `ffjlib` raises inside `debug_send_key`
before returning. This is the same class as the guard's old `PIPESTATUS` bug — a failure recorded as a
success — and belongs fixed in the tool, not worked around in the guard.

## What this changes

- `D077` rung 2 is now **measured**: the write path works on this body, and the patch sits in live RAM
  exactly as designed.
- `F085`'s conclusion stands and is now **confirmed by the body**: no hand-back exists, so service mode
  persists until a power cycle and the patch dies with it.
- `D078` is **spent**: one event was sent and refused. A second would need a new decision and has no
  new mechanism behind it.
- The only observation left is a **persistent** write — a separate decision (`D077`), which `F082`
  says the public tool cannot perform.
- The flash question (`F086`) is now on the critical path for any hardware backup; the software read
  stub remains the cheaper route and does not need the part number.

## What was not done

No flash, no storage write, no calibration, no `xe2 hack`. The body was left in service mode — that
mode ignores the power switch, so the exit is battery out, cable out, power on holding nothing. It was
still `04cb:ff80` at 00:50:43.

## Confidence

| Claim | Status |
|---|---|
| The four patch bytes are in RAM at `0x01adb588` | **Confirmed** — read-back, §2 |
| The write changed nothing outside those four bytes | **Confirmed for the window read** (8 bytes); not a whole-memory diff |
| The firmware refused the JIG event | **Confirmed** — error frame, §3 |
| The refusal is why the body stayed in jig mode | **Confirmed** — enumeration unchanged, §4 |
| The patch would be observable if the camera application ran | **Inferred** — the emulator says the repoint dispatches slot 22; the hardware has still not run it |
| A second JIG event would behave differently | **No grounds** — same firmware, same channel |
