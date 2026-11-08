# F020 — Six DRIVE "camera refusals" never reached the camera: libgphoto2 refused them

**Date:** 2026-11-06 23:17–23:20, written up 2026-11-07 · **Experiment:** 19 (partial) ·
**Agent:** Lhan (01/02/06)
**Camera touched:** yes — property reads, one ISO write (restored), four `capturemode`
write attempts. No capture, no vendor opcode, no firmware path.

> **Provenance note.** The session that produced this evidence was interrupted before it
> reported. The logs were found uncommitted on disk on 7 November and audited against the
> debug traces before anything here was written. Nothing was re-run against the camera.

---

## Task

Two questions were in flight, and only one of them got answered.

1. **The intended question (Experiment 19):** does a property write land in
   `PC SHOOT AUTO`, the tethered mode that still saves frames to the card
   ([F018](F018-connection-modes-and-first-session-writes.md))?
2. **The question that actually got answered:** when a `capturemode` write "fails",
   **who refused it** — the camera, or libgphoto2?

## Hypothesis

On DRIVE, the standing account since [F005](F005-iso-write-confirmed.md) was that the
camera declares exactly one legal release mode and *itself* rejects every other value. The
refusal was described as "well-formed" and attributed to the body. [D043](../../DECISIONS.md)
had already downgraded the conclusion from Disproved to Unknown, but the *mechanism* was
still assumed to be camera-side.

## Method

`tools/exp-19-mode-write.sh`, with `--debug --debug-logfile` on the two decisive
invocations so the PTP opcode traffic is visible rather than inferred from the summary
line. Pre-state recorded, ISO written, read back, restored; four `capturemode` values
attempted; full `GetDevicePropDesc` enumeration captured for both properties.

## Results

### 1. The ISO write landed. The blockade was not in force.

```
03-prestate.txt       ISO Speed  Current: 2000
04-write-attempt1.txt ISO Speed  Current: 500      <- requested 500
```

2000 → 500, read back from the camera. **Observed** (one session). Of note: the
enumeration in this session runs to `51200`, wider than the range recorded in F005.

### 2. No DRIVE write was ever sent.

> ### ⚠️ METHOD CORRECTED 2026-11-08 — the conclusion stands, the instrument did not
>
> This section originally rested on:
>
> ```
> $ grep -c 'SetDevicePropValue' 10-drive-debug.txt
> 0
> ```
>
> **libgphoto2 never prints that string.** It prints `Set device property value` — 11
> times in this very file. That count was guaranteed to be zero whatever the camera did,
> so it measured nothing. See [F030](F030-direct-ptp-client.md) and `D067`.
>
> **Re-measured properly.** Extracting the property code from the parameter field of
> every `0x1016` request container:
>
> | trace | property codes in `SetDevicePropValue` requests |
> |---|---|
> | `10-drive-debug.txt` (this one) | `0xd207` ×2, `0xd38c` ×1 — **no `0xd201`** |
> | `11-iso-debug.txt` (same session) | **`0x500f` ×1**, `0xd207` ×2, `0xd38c` ×1 |
>
> The ISO trace is the **positive control this finding lacked**: the same extraction
> finds a real property write in a trace from the same session, so zero `0xd201` writes
> is a measured absence rather than a pattern that cannot match. Together with the
> `config.c:874` veto quoted below, the conclusion is **unchanged and better supported
> than when it was written**.

The debug trace of the four `capturemode` attempts, across 88 031 bytes of PTP logging —
what it *did* send, and where it stopped:

```
_get_config  (2): Getting property 'Still Capture Mode' / 0xd201
ptp_usb_sendreq (2): Sending PTP_OC 0x1014 (Get device property description) (0xd201)
_set_config  (2): Setting property 'Still Capture Mode' / 0xd201
_put_Genericu16Table [config.c:874](0): failed to find value Single in list
gp_context_error (0): Property 'capturemode' not found.
```

libgphoto2 asked the camera to describe the property, got back an enumeration containing
one value, could not find the requested value **in its own copy of that list**, and
aborted. `0x1016 SetDevicePropValue` was never issued. **Confirmed** — the absence of an
opcode in a complete opcode trace is a direct observation, not an inference.

The line a non-debug run prints is:

```
Failed to set new configuration value Single for configuration entry capturemode.
```

That sentence names neither machine. Every DRIVE refusal on record — the six in F005 and
the four here — is that sentence.

### 3. What this does and does not change

- **The camera has never declined a DRIVE write.** It has never been asked. The six
  refusals in F005 are re-attributed: host-side library validation, not camera policy.
- It does **not** follow that the camera would accept one. The enumeration genuinely
  contains one value, and a body that offers one value may well reject the rest. That is
  now an untested question rather than a tested one.
- It does **not** reopen `ISO`, which is written through a different libgphoto2 path and
  has landed many times with EXIF proof.
- The `0x2019 PTP Device Busy` refusals recorded in F006/F015/F018 are **unaffected** —
  `0x2019` is a response code the camera itself raised, which is exactly the
  distinction [D045](../../DECISIONS.md) was built to preserve.

### 4. Experiment 19's own question is inadmissible from this run

The script now requires the connection-mode label as a mandatory argument. The 23:17 run
predates that and **nobody recorded which mode the camera was in**, so its good write
evidence cannot answer a question whose only variable is the mode ([D009](../../DECISIONS.md),
[D050](../../DECISIONS.md)). The storage listing is suggestive — two read-only stores,
`Still` and `Live`, both empty — but suggestive is not the standard.

### 5. Reproduced on a second traced session, 2026-11-07

The script's own smoke test ran against the live body by accident on 7 November 21:32 —
the camera was expected to be off the bus and was not. It is labelled
`NOT-A-RESULT-exp19-smoketest-20261107-213257/` and is **not citable as an experiment**,
because its mode label was a test string rather than an operator reading — the exact defect
[D050](../../DECISIONS.md) exists to prevent, committed by that guard's own smoke test.

Two mode-independent observations from it stand, because neither depends on the mode:

- **The host-side rejection reproduces.** Six `0x1016` requests in the trace, carrying
  `0xd38c` and `0xd207` — **none carrying `0xd201`**, and the same
  `_put_Genericu16Table … failed to find value Single in list`. Two independently traced
  sessions, 22 hours apart, same mechanism.
- **An ISO write landed again:** 25600 → 500, read back 500, restored to 25600 with the
  restore verified by read-back. Shutter counter 48859, unchanged — nothing was
  photographed and the camera was left as found.

## Evidence

`protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/` — `03-prestate.txt`,
`04-write-attempt1.txt`, `08-capturemode-enum.txt`, `09-drive-retest.txt`,
`10-drive-debug.txt` (88 KB trace), `11-iso-debug.txt`, `07-storage.txt`.
`tools/exp-19-mode-write.sh`.

## Confidence

| Claim | Label |
|---|---|
| No `SetDevicePropValue` was sent for `0xD201` | **Confirmed** — two independently traced sessions, 22 h apart; re-measured 8 Nov with a positive control after the original grep was found non-discriminating (see §2 notice, `D067`) |
| The six F005 DRIVE refusals were the same host-side mechanism | **Inferred** — same library, same code path, same printed sentence; those runs were not traced |
| The camera would accept a non-enumerated release mode | **Unknown** — untested |
| An ISO write landed in this session (2000 → 500) | **Observed** |
| Experiment 19's mode question | **not answered** |

## Limitations

The F005 re-attribution is Inferred, not Confirmed: those sessions have no debug trace, so
the mechanism is matched by code path rather than observed. Re-running one traced attempt
would settle it.

## Next action

1. **Bypass the library's table validation.** `--set-config-index`, or
   `/main/actions/opcode` to issue `0x1016` on `0xD201` directly, and read the camera's
   own response code. That is the first DRIVE test that would put the question to the
   *camera*. Should be gated like any write.
2. Re-run Experiment 19 with the mode label recorded, in both tethered modes.
3. Audit the remaining "refused" claims in the capability matrix for the same defect —
   any row whose only evidence is that printed sentence is unattributed.
