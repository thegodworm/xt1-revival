# 5.59-stock-field — the payload edit with the checksum field left alone

Stock 5.52 payload. **Two bytes differ from stock:** `version2` `0x52` → `0x59` at `0x208`, and one
payload byte at `0x00e9796`. The checksum field at `0x20C` is **stock, unmoved** — `0x7b9a6a21`.

It exists to ask one question that no rung has ever asked.

## The question

Every image built so far crosses the same two variables the same way, and the crossing that matters has
never been made:

| rung | payload | field | outcome |
|---|---|---|---|
| `5.53-version-only` | stock | stock | **accepted** |
| `5.54-stub`, `5.55-label-probe`, `5.56-model-probe` | edited | shifted by the delta rule | **refused** (seconds) |
| `5.57-bad-field` | **stock** | wrong on purpose | refused |
| `5.58-version-only` | stock | stock | **accepted** |
| **`5.59-stock-field`** | **edited** | **stock** | **not run** |

Every payload edit so far also moved the field. So "refused" cannot distinguish *the field was
wrong* from *the payload was wrong*. This image separates them by holding the one variable that was
never held still.

(`5.53-stub` carries the same probe at 5.53 and was never offered — rung 1 took its place. It does not
change the table.)

## The three outcomes

| result | what it means |
|---|---|
| **refused in seconds** | The field must track the payload — it is a payload-derived value (or there is a separate integrity gate). Payload patching is not possible until that arithmetic is known, and the delta rule is definitively not it. |
| **accepted, and a frame's `EXIF Model` reads `X-T8`** | The field is a **build stamp, not a payload checksum**. Payload patching works today, with the stock field, and the 294-candidate checksum hunt becomes irrelevant. |
| **accepted, `EXIF Model` still reads `X-T1`** | The write happened and the template is not what the body echoes. Payload patching still works; the observable was wrong, not the result. |

The second and third differ only in what we learn about the string, not about the gate. **Acceptance
is the result**; `X-T8` is the confirmation.

## The byte, and why this one

`F067` searched for a payload byte whose change would be readable from this desk rather than off the
screen — the property `F052` §8 asked for after the `_BODY` → `_BODX` rename proved invisible. ASCII
`5.52` does not occur in the payload at all, but a fixed-width MakerNote template does:

```
payload 0x00e978a:  FUJIFILM-X-T1-            (decoded; padded with spaces)
after the edit   :  FUJIFILM-X-T8-
```

One character, same field width, nothing structural. A JPEG the body writes should carry it in
`EXIF Model`.

**Built with** (the stored byte, not the decoded one — the payload is XOR-0xFF on the card):

```bash
python3 tools/fw-repack.py --set-version 5.59 --write payload+0xe9796=c7 --keep-field \
  reverse-engineering/firmware/official/FWUP0005.DAT \
  -o reverse-engineering/firmware/controls/5.59-stock-field/FWUP0005.DAT
```

`--keep-field` is the escape hatch added for exactly this: it leaves the field untouched, then checks
the *other* invariants — nothing moved but what was asked for, and `K` fell by the payload delta
(`0xf7336111` → `0xf733610a`). `5.57-bad-field` is the same kind of control and lives here for the
same reason: **this file violates `K` by construction, so it must never pass `--check` and must never
sit in `artifacts/`.**

## Risk, stated plainly

This is **R4** (`docs/EXPERIMENTS.md`): a real payload write, one way, no recovery (`G3`). If the
updater accepts it, the body runs a payload with one byte changed in a fixed-width MakerNote template.
That is expected to be harmless and is not guaranteed to be.

Two consequences worth knowing before the card goes in:

- If the template is the body's own model string, the **host** may see a different model over PTP.
  `xt1-gphoto2` pins the port, and `--port usb:` bypasses auto-detect (`F002`), so the tooling
  survives. The **updater** checks the model in the *container header*, not the payload (`F049`), so
  the route back by reflash is unaffected.
- If it is refused, nothing is written — that is the same outcome as every rung since `5.54`, and it
  costs one card staging plus one attempt.

## Before it is flashed

`docs/FLASH-LOGBOOK.md`, all ◆ fields: literal screen wording, whether `NEW` appeared, the stopwatch
number from `OK` to the first screen change, and the power state. A run without them repeats the
mistake this project has now recorded twice (`F065`, `F066`).

Not staged, not flashed, not on any card.
