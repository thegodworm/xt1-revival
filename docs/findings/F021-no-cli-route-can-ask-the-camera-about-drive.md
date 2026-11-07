# F021 — Neither proposed route can put the DRIVE question to the camera, and the matrix audit is clean

**Date:** 2026-11-07 22:5x–23:0x · **Experiment:** none (source analysis + log audit) ·
**Agent:** Lhan (01/02/06)
**Camera touched:** property reads only — `--list-config`, `capturemode`, `expprogram`.
No write, no capture, no vendor opcode, no firmware path.

---

## Task

Two queue items, neither of which needs the owner in the room:

1. **Queue item 2** — [F020](F020-drive-refusal-was-host-side.md)'s next action: bypass
   libgphoto2's table validation and ask the *camera* about `0xD201` for the first time,
   via `--set-config-index` or `/main/actions/opcode`.
2. **Queue item 4** — audit the capability matrix for other refusals whose only evidence
   is gphoto2's `Failed to set new configuration value …` line, per
   [D049](../../DECISIONS.md).

## Hypothesis

For (1): that at least one of the two named routes would reach the camera. F020 wrote
them down as *the* next DRIVE test and nothing had checked that either was implemented.

For (2): that the D049 defect would be found in other rows too. The matrix has many
refusals and the printed sentence is the house tool's default output, so contamination
beyond DRIVE seemed more likely than not.

## Method

Source analysis against the **installed** versions, confirmed first rather than assumed:

```
gphoto2         2.5.28
libgphoto2      2.5.31
```

- `gphoto2/actions.c` at tag `v2.5.28` — `set_config_index_action`
- `camlibs/ptp2/config.c` at tag `libgphoto2-2_5_31-release` — `_put_Generic_OPCode`

For the audit, a mechanical discriminator over every log on disk rather than a reading of
the prose: for each file containing `Failed to set new configuration value`, count the
co-occurring `was not set (0x…)` lines. A PTP response code is the camera speaking; the
bare sentence names neither machine (D049).

## Results

### 1. `--set-config-index` is bounded by the same enumeration

`gphoto2/actions.c:2023`, installed version:

```c
cnt = gp_widget_count_choices (child);
...
if (sscanf (value, "%d", &i)) {
    if ((i>= 0) && (i < cnt)) {
        ret = gp_widget_get_choice (child, i, &choice);
        if (ret == GP_OK)
            ret = gp_widget_set_value (child, choice);
        break;
    }
}
gp_context_error (p->context, _("Choice %s not found within list of choices."), value);
```

The index is validated against `gp_widget_count_choices`, then resolved **back into the
same choice string** the by-name path would have used. `capturemode` enumerates exactly
one member, so `cnt == 1`: index 0 is accepted and is the value already set — a no-op —
and every other index fails locally, before the camera is addressed.

So this route is not a bypass. It is the same gate reached by a different argument.

### 2. `/main/actions/opcode` cannot carry a value to the camera

The widget's own hint string is `0x1001,0xparam1,0xparam2` — opcode and parameters, no
data field. The implementation says why, in its own comments:

```c
	/* FIXME: handle in data */

	ret = ptp_transaction (params, &ptp, PTP_DP_GETDATA, 0, &data, &size);

	/* FIXME: handle out data (store locally?) */
```

`PTP_DP_GETDATA` is a data phase **camera → host**, unconditionally, and sending data
*to* the camera is marked unimplemented. `SetDevicePropValue (0x1016)` requires a
data-OUT phase carrying the new value. There is nowhere in this action to put it.

Worse than merely unavailable: issuing `0x1016` through it would send the command and
then wait for the camera to *supply* data it has no reason to send. The camera would
never receive a value, and the result would be a protocol stall or an error that looks
like a camera refusal — a fifth way to manufacture an unattributed failure.

**So queue item 2 is not executable with the tools in hand.** Both named routes are
closed, for two different reasons, and neither was checked when they were written down.

This also completes F020's explanation. The reason no `SetDevicePropValue` for `0xD201`
has ever gone on the wire is not an accident of one code path: *every* CLI route into a
RADIO property is gated on the camera-supplied enumeration, and the one escape hatch is
unimplemented in the required direction.

### 3. The matrix audit is clean — the D049 defect is confined to DRIVE

Every log on disk, discriminated by co-occurring PTP response code:

| PTP codes in file | file | property |
|---|---|---|
| **0** | `exp-19-baseline-…/09-drive-retest.txt` | `capturemode` ×3 |
| **0** | `exp-19-baseline-…/10-drive-debug.txt` | `capturemode` |
| **0** | `NOT-A-RESULT-exp19-smoketest-…/06-drive-out.txt` | `capturemode` |
| **0** | `NOT-A-RESULT-exp19-smoketest-…/06-drive-trace.txt` | `capturemode` |
| 2 | `exp-07-host-control-…/capture.txt` | `iso` |
| 2 | `exp-07-rearm-…/VERDICT-RETRACTED.txt` | `prioritymode`, `iso` |
| 3 | `exp-07-rearm-…/attempt-1.txt` | `prioritymode`, `iso` |
| 3 | `exp-09-autoiso-…/01-slow.txt` | `prioritymode`, `shutterspeed` |

Every unattributed refusal is `capturemode`. Every other refusal — `iso`,
`prioritymode`, `shutterspeed` — co-occurs with a camera-raised `0x2019`, which is the
camera speaking.

**Hypothesis (2) is Disproved, in the project's favour.** The audit was expected to find
more contamination and found none. No matrix verdict other than DRIVE rests on an
unattributed refusal.

### 4. But the audit found a different defect: an unsourced claim

The `expprogram` row reads:

```
| `expprogram` | `0x500E` | yes | read-write | yes (`M`, `A`, `S`; `P` refused) | … | Confirmed |
```

**There is no evidence anywhere for the `P` clause.** No `Failed to set … expprogram`
line in any log; no `expprogram` write attempt in any log; and
[F005](F005-iso-write-confirmed.md), the finding the row cites, records only
*"Exposure program is host-writable (`M`/`A`/`S`) — Confirmed"* with no mention of `P`.

Read today, the enumeration is `M`, `A`, `S`, `Action` — `P` is **not** a member. So had
a `P` attempt been made, it would have been refused host-side by the gate in §1, which is
the D049 defect again. Either way the clause cannot be `Confirmed`: it is unsourced, and
the one mechanism that would have produced it does not attribute to the camera.

This is a different failure from D049. D049 is *evidence that names the wrong machine*;
this is *a claim with no evidence at all*, sitting inside a row whose other clauses are
properly sourced — which is what let it pass. Clause-level claims inherit the row's
confidence label without earning it.

### 5. Incidental: the enumeration is dynamic, again

`expprogram` enumerated **one** member (`M`) on 6 November and **four** (`M`, `A`, `S`,
`Action`) today, with nothing written in between. Third independent observation of
[D043](../../DECISIONS.md)'s dynamic-enumeration behaviour. It is also why §1 matters
more than it looks: the gate's strictness varies with whatever the camera happens to be
offering at that moment.

## Evidence

- `gphoto2/actions.c` `v2.5.28` lines 2001–2070; `camlibs/ptp2/config.c`
  `libgphoto2-2_5_31-release` lines 8409–8450
- Installed versions from `gphoto2 --version`: CLI 2.5.28, library 2.5.31
- `protocol/usb-ptp/logs/` — all 8 files containing the refusal sentence, discriminated above
- `docs/findings/F005-iso-write-confirmed.md:332`
- Today's reads: `capturemode` 1 choice, `expprogram` 4 choices, 125 config entries
  (tethered profile, so the mode gate is open)

## Confidence

| Claim | Label |
|---|---|
| `--set-config-index` cannot exceed the camera-supplied enumeration | **Confirmed** — source, installed version |
| `/main/actions/opcode` has no data-OUT phase, so cannot carry `0x1016`'s value | **Confirmed** — source, installed version |
| Queue item 2 is not executable with gphoto2 alone | **Confirmed** |
| The D049 defect appears only on `capturemode` | **Confirmed** — mechanical sweep of all logs |
| The `expprogram` `P` clause is unsourced | **Confirmed** — absent from logs and from F005 |
| `P` would have been refused host-side had it been attempted | **Inferred** — `P` is not an enumeration member, so §1's gate applies |
| The camera would accept a non-enumerated release mode | **Unknown** — still untested, and now with no cheap route |

## Limitations

The two routes are closed **for this toolchain**, not in principle. A direct PTP client
issuing `0x1016` with a proper data-OUT phase would still put the question to the camera.
That is new code against a live camera rather than a flag on an existing tool, so it is a
different size of task than F020 implied, and it should be gated accordingly.

The §3 sweep covers logs **on disk**. Sessions that were interrupted before writing logs
cannot be audited, and per D038 their absence is not evidence.

## Next action

1. **Re-scope queue item 2.** It is not a flag change. Either write a minimal PTP
   data-OUT client for `0x1016` on `0xD201`, or drop the DRIVE question until there is a
   reason to spend that.
2. **Correct the `expprogram` row** — remove the unsourced `P` clause.
3. Carry the clause-level lesson into the recording rules (D051).
