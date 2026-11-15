# F078 — The 5.59 run: the checksum field is not the whole story

- **Date:** 2026-11-15
- **Milestone:** 07 (firmware) — the update gate
- **Author:** agent
- **Status:** fork **resolved to B** — the field rung was refused (`F081`), so payload edits are not deliverable.
- **Headline:** The body **parsed the container, displayed `5.52 → 5.59`, read for ≈10 s and refused**
  with "new firmware is broken". The container's implied `K` was off by exactly the 7 the changed byte
  induces. That looked like a payload-integrity gate — **and it is not the whole gate**: four archived
  artifacts edited the payload with `K` **preserved** and were also refused.

## 1. The run (Observed, operator transcription)

| | |
|---|---|
| screen 1 | "format upgrade, ensure the battery is fully charged" |
| screen 2 | "body version 5.52" / `ok?` |
| screen 3 | **"version 5.52 to 5.59"** / `ok or cancel` → `ok` |
| screen 4 | "loading", ≈**10 s** |
| screen 5 | **"new firmware is broken"** |
| `UPDATEEND` | **no** |
| power state | not recorded (the operator did not state the bars) |

Two things are solid regardless of the missing power field: the body **read and displayed the
container's version** (so `0x208` is parsed and trusted enough to show), and it spent ≈10 s before
refusing — long enough to stream the whole 42.6 MB, which is the payload stage, not the header stage.

## 2. The arithmetic is confirmed (Confirmed)

`fw-repack` documents the invariant `K ≡ field − Σ(payload XOR 0xFF)` and the value `0xf7336111` for
the stock X-T1 container. Recomputed here from the image:

```
stock  field = 0x7b9a6a21   Σ(plain, payload from 0x214) = 0x84670910   K = 0xf7336111   exact
5.59   field = 0x7b9a6a21   Σ(plain) = 0x84670917 (Δ +7)              K = 0xf733610a   off by 7
```

So the 5.59 control violated `K` by precisely the amount its one changed byte implies. That is a
clean, self-consistent explanation for **this** refusal — and only for this one.

## 3. The archive says the field is not sufficient (Confirmed, the key result)

Every container on disk, with its implied `K`:

| artifact | diffs vs stock | `K` | body's answer |
|---|---|---|---|
| stock | 0 | `0xf7336111` | — |
| `5.53-version-only` | 1 (`0x208`) | preserved | **accepted** |
| `5.58-version-only` | 1 (`0x208`) | preserved | **accepted** |
| `5.55-stock-payload` | 1 (`0x208`) | preserved | never run — the staged rollback artifact |
| `5.53-stub` | 25 | **preserved** | **refused** |
| `5.54-stub` | 25 | **preserved** | **refused** |
| `5.55-label-probe` | 4 | **preserved** | **refused** |
| `5.56-model-probe` | 3 | **preserved** | **refused** |
| `5.57-bad-field` | 2 (`0x208`, `0x20d`) | off by `0x1000` | refused |
| `5.59-stock-field` | 2 (`0x208`, `0xe99aa`) | off by 7 | refused ("broken", §1) |

**Every acceptance changed only the version word. Every refusal changed payload bytes — including
four that got the field arithmetic right.** The correlation is not with `K`; it is with *the payload
having changed at all*.

## 4. The fork this creates

Two explanations survive, and they differ in what the project can still do:

- **A. The field is the gate, and the four `K`-preserving refusals were refused for some other,
  unrecorded reason** (the injected stub's code, a model mismatch, a battery warning). Then
  `5.59-field-fixed` passes and payload patching is open.
- **B. Something beyond `K` covers the payload** — a signature or a second digest the project has
  never found. Then a correct field is necessary and worthless, and **the payload repoint is not
  achievable by editing this container**, no matter how the menu work goes.

The archived refusals were recorded without screens (`F065` §3), so they cannot separate A from B.
Only a run can.

## 5. The decisive control, built and verified offline (Confirmed as an artifact)

`reverse-engineering/firmware/controls/5.59-field-fixed/FWUP0005.DAT`

| | |
|---|---|
| sha256 | `75e700286501dbc4a8ebd74573999f7bccd8e23d475b14cb5abe33639769420c` |
| version2 | `0x59` |
| field | `0x7b9a6a28` (stock `+7`) |
| `K` | **`0xf7336111`, preserved** |
| diffs vs stock | **3** — `0x208`, `0x20c`, `0xe99aa` |
| diffs vs `5.59-stock-field` | exactly the field, `0x20c` |

It differs from the refused rung by **one variable**: the field. Passes the ≈10 s read → explanation
A, and the project can edit payloads. Says "broken" again → explanation B, and the honest report is
that this body's payload cannot be patched by editing the container.

**Resolved 2026-11-15: B.** The rung was refused with `K` verified preserved, so the field is not
the gate and the payload must be byte-identical to stock for acceptance. The container route to the
repoint is closed; see `F081`.

## 6. Limitations

- Power state was not recorded, so §1 is short of *attributable* by the project's own rule; the ≈10 s
  timing and the displayed `5.52 → 5.59` are what carry the weight.
- That nothing was written is now **measured**, not inferred: `version-5.59-after-20261115-234135`
  reads bcdDevice **5.52**, DeviceInfo **5.52**, sources **agree**, exit 0. The before/after pair is
  complete. That establishes the body boots and its PTP stack answers. The shutter was exercised
  separately (`F079`: one actuation, RAW+JPEG, EXIF `Software` = `Ver5.52`); the drive dial remains
  the open fault, untouched by all of it.
- `K` is *preserved*, never *derived*: the arithmetic tells us how to move the field when the payload
  changes, and says nothing about what `0xf7336111` means.

## 7. Next action

1. ~~Confirm the body still boots and still reports `5.52`.~~ **Done 2026-11-15 23:41**, exit 0 —
   see §6. (The read needs normal PTP, `04cb:02bf`; **not** jig. Any of the three connection modes
   answers it.)
2. Stage `5.59-field-fixed` and run it, recording every ◆ field — the screen wording verbatim, the
   `NEW` value, the stopwatch, and **the power state**, which is what §1 lacks.
3. ~~Whichever way it goes, write the answer into `F053`/`F048`.~~ **Done — it closed it** (`F081`).
