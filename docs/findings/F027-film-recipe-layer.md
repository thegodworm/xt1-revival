# F027 — The film-recipe layer: Milestone 06, and the two fields of the directive's own schema that cannot be applied

**Date:** 2026-11-08 · **Milestone:** 06 (film recipe management) · **Agent:** Lhan (01/06)
**Camera touched:** nothing. No `04cb` device has enumerated since 22:03 on 7 November
(`tools/xt1-bus-history.sh`, 40 enumerations across the retained journal, none today).
Nothing was connected, read or written.

---

## Task

The owner selected **"extend the bridge — the film-recipe layer"** as the meanwhile item
while the camera is being recovered, on the grounds that it is already proven writable and
needs no camera to build.

Milestone 06 asks for a recipe database, recipe selection, parameter validation, apply to
camera, read back applied settings, JSON import/export, and user-created recipes.

The dependency was satisfied early and by accident: all eight look parameters were verified
to take effect in the EXIF of real frames on 2026-11-05 (`F005`), on stock firmware, which
is why this milestone is being built years ahead of where the roadmap placed it.

## Hypothesis

That a recipe layer is a thin loop over `set_property` — read the JSON, write each field,
report.

**That was wrong**, and the three ways it is wrong are the content of this finding. Two of
them were found by reading the camera's own recorded enumerations rather than by reasoning
about the schema; the third was found by running the thing.

## Method

`host/python/xt1bridge/recipe.py`, standard library only, plus `recipe` subcommands on the
existing CLI and a library in `recipes/`. 48 new tests; **136 passing** in total.

The on-disk form is the directive's §6 schema **verbatim**, because it is what the owner
wrote and what any other tool reading these files will expect. The schema is not the
interesting part; the refusals are.

## Results

### 1. Two fields of the directive's own example recipe cannot be applied to this camera

Kept verbatim at `recipes/examples/directive-example.json` — in `examples/` rather than in
the library precisely because it does not apply:

```
$ python3 -m xt1bridge recipe validate recipes/examples/directive-example.json
Example Recipe: 7 setting(s)
  ERROR  noise_reduction: this parameter has no established mapping from a displayed
         value to the camera's wire value, so -2 cannot be converted.
```

**`noise_reduction: -2` is refused rather than approximated.** Its four neighbours are
`RANGE` properties taking ±20 in steps of 10. `NoiseReduction` is a `MENU` enumerating five
members in steps of **4096** — `0, 4096, 8192, 12288, 16384`
(`protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:670`). Converting it
by the neighbours' rule has already been tried on the real camera: writing `0` produced
`+2 (strong)` in EXIF where the rule predicts `0 (normal)` (`F005`).

The reason this gets a decision rather than a comment is the **shape of the failure**. It
does not raise. A recipe asking for low noise reduction is accepted, reports no error, and
photographs with strong noise reduction — which is directive §3.3's prohibition verbatim:
*"must never display a setting as successfully changed until the camera confirms it."*
`noise_reduction_wire` is the named alternative, taking one of the camera's own enumerated
values. (`D063`)

**`white_balance: "Auto"` is not a value this camera has.** It enumerates `Automatic`. This
one is caught at apply time against the live enumeration, not against any list in this
repo, because these enumerations are dynamic (`D043`):

```
white_balance = 'Auto': the camera does not offer 'Auto' in this session.
  It offers 4 values: Automatic, Daylight, Shade, Tungsten
```

Worth separating the two: the first is a limit of our knowledge, the second a limit of the
directive's example. Neither is a defect in the schema as a *format*.

### 2. Four of the eight parameters had nothing to validate against, because the parser discarded it

`HighLightTone`, `ShadowTone`, `ColorMode` and `Sharpness` are **`RANGE` widgets**. They
carry no choice list at all:

```
Label: HighLightTone
Type: RANGE
Current: 0
Bottom: -20
Top: 20
Step: 10
```

`parse.py` matched `Label`, `Readonly`, `Type`, `Current` and `Choice` — and silently
dropped `Bottom`, `Top` and `Step`. So `PropertyValue` had no bounds, and every host-side
validation in the package was of the form *"is this value in the choice list"*, which for
these four is vacuously true for any value whatsoever. **Half the recipe surface would have
reached the camera unexamined**, and `highlight: 5` (wire 50, off both the range and the
step grid) would have been sent.

Fixed: bounds are parsed, and validation moved onto `PropertyValue.accepts()` — which is
**tri-state** and that is the point. `None` means *this property gave us nothing to check
against*, and it is neither a yes nor a no:

| `accepts()` | means | planner does |
|---|---|---|
| `True` | the camera listed this value in this session | send it |
| `False` | the camera listed values and this is not among them | block it, naming what it does offer |
| `None` | no choices and no bounds — nothing to check | **send it and let the camera answer** |

Collapsing `None` to `False` invents a refusal this host has no grounds for and attributes
it to the camera (`D049`). Collapsing it to `True` claims the camera approved a value it
was never asked about. (`D066`)

### 3. A partly applied recipe is its own outcome, and the worst one to round off

Five parameters landing and three not leaves the camera in a state matching **no recipe** —
not the one requested, and no longer the one it held before. A photograph taken then is
attributable to nothing.

On this body that is worse than it sounds, for a reason from `F022`: **the playback and
delete buttons are among the dead controls**, so a wrong look cannot be noticed by
reviewing a frame. The owner would find out when the files came off the card.

So `apply` is **all-or-nothing by default** — it refuses before sending anything if any
parameter is inapplicable — and `--allow-partial` has to be asked for, reports `PARTIAL`,
and names every parameter that did not land, counting *never sent* and *written but not
confirmed* together, because to the photograph they are the same thing. (`D062`)

```
$ python3 -m xt1bridge --mock recipe apply bad.json
wb-auto: NOT_ATTEMPTED — 2 of 2 parameters cannot be applied, so none were sent.
  Applying the rest would leave the camera in a state matching no recipe.
```

Four aggregate outcomes, and as with single writes exactly one of them means the camera
holds what was asked for: `ALL_CONFIRMED`, `PARTIAL`, `NONE_LANDED`, `NOT_ATTEMPTED`.

### 4. `recipe capture` is the only settings backup this camera has

The inverse of apply, and it exists for a reason specific to this body rather than as
symmetry. The X-T1 has **no USB backup/restore connection mode** — three entries in its
connection menu where an X-T3 has five (`F018`) — and it has twice wiped its own image
settings in a factory reset it performed on itself (`F016`).

So the only settings backup available for this camera is one taken over the tether. It
writes UI-scaled parameters back as *displayed* values so the file is readable and matches
the directive's schema, and **records a missing parameter in the file's own `notes`** rather
than only printing it: a recipe silently short of a parameter applies cleanly and produces a
different photograph.

### 5. Film simulation is applied first, and that ordering is a consequence not a preference

The tone parameters modify a film simulation, and what the camera accepts depends on which
one is active — `ColorMode` has no meaning in monochrome. Since enumerations are read live
per parameter, applying the simulation first means the rest are validated against the state
the recipe asks for rather than the state it started in. Direct consequence of `D043`.

## Evidence

```
$ cd host/python/tests && python3 -m unittest discover -p "test_*.py"
Ran 136 tests in 0.126s
OK

$ python3 -m xt1bridge --mock recipe apply "Factory default"
Factory default: ALL_CONFIRMED (8/8 confirmed)

per parameter:
  filmsimulation: CONFIRMED at PROVIA/Standard
  whitebalance: CONFIRMED at Automatic
  /main/other/d007: CONFIRMED at 100
  /main/other/d320: CONFIRMED at 0
  /main/other/d321: CONFIRMED at 0
  /main/other/d008: CONFIRMED at 0
  /main/other/5015: CONFIRMED at 0
  /main/other/d01c: CONFIRMED at 8192
```

Exit codes measured with `out=$(...); rc=$?`, **not through a pipe** — the §6 mistake of
`F025` was measuring this CLI's exit code through `head`:

| invocation | exit |
|---|---|
| `recipe list` / `fields` / `validate` (valid file) | 0 |
| `recipe validate` (directive example) | 3 — this host refused |
| `--mock recipe apply "Factory default"` | 0 — `ALL_CONFIRMED` |
| `--mock recipe apply` (one parameter inapplicable) | 3 — nothing sent |
| `recipe capture` (no camera) | 4 — nothing established |
| `recipe show nope` | 6 — usage |

The shipped library is two files, both measured rather than chosen, both carrying a
`source` field naming the log their values came from — asserted by a test, so a recipe
cannot be added without saying where its numbers are from.

## Confidence

* **Confirmed:** 136 tests pass; the recipe path runs end to end against the mock; the
  refusals above fire; `capture → apply` round-trips and restores the look; the four
  aggregate outcomes behave as documented; `RANGE` bounds are parsed from this camera's own
  recorded output.
* **Confirmed from the camera's own logs, not from documentation:** the five
  `NoiseReduction` members, the four `DRangeMode` members including `65535` for DR AUTO, the
  `-20..20 step 10` bounds on all four tone parameters, the eleven film-simulation strings,
  the twelve white-balance strings.
* **Unknown:** the recipe layer has **never spoken to the camera.** Same honest limit as
  `F025` — everything here is exercised against a mock seeded from recorded readings. No
  recipe has been applied to the body, and no frame has been photographed through one.
* **Inferred, flagged in the docs and not relied on:** that `ColorMode` is meaningless in a
  monochrome simulation (ordinary Fujifilm behaviour, not measured on this body — which is
  why `recipes/mono-red-filter.json` omits `color` rather than setting it to a number).

## Limitations

1. **Not verified against hardware**, which is the whole of what remains.
2. **A recipe cannot set noise reduction from a displayed value.** The mapping has two
   anchors and a direction resting on a single frame; two of the five members have never
   been written. Resolving it costs five writes and five EXIF reads in one live session.
3. **No DR/ISO interaction is modelled.** Fujifilm bodies gate DR400 on a minimum ISO. This
   has not been measured on this body and nothing in the recipe layer claims it; a recipe
   asking DR400 at a low ISO will be refused *by the camera*, and the outcome will say so.
4. **`apply` does not snapshot before writing.** A failed partial apply is reported, not
   rolled back. `recipe capture` before `recipe apply` is the manual form; automating it
   would double the round trips on a body that re-enumerates every few minutes.
5. The recipe surface is the **look** only — no ISO, shutter speed, exposure mode or drive
   mode, asserted by a test.

## §6 — One defect found in the first increment while measuring this one

**The CLI's parse-error exit code collided with "the camera refused".** `argparse` exits
**2** on a bad command line, and `cli.py` documents 2 as *the camera refused — it answered,
with a PTP response code*. Verified present at `99a718a`, before this session's changes:

```
$ python3 -m xt1bridge bogus      ; echo $?    # 2
$ python3 -m xt1bridge set iso    ; echo $?    # 2
```

The shell experiment scripts branch on these codes. A typo in an invocation — a missing
argument, a renamed subcommand — would have been read as **a statement about the camera
from a process that never opened a session.** That is the `D045` error class exactly, and
`D045` exists because exit 127 from a missing wrapper was read as a camera answer and
produced a retracted verdict on 6 November.

Fixed by overriding `ArgumentParser.error()` to exit 6 (usage), with a test asserting the
code is not in the camera's range. (`D065`)

Worth noting how it was found: not by review, but by **measuring the exit code of every new
command one at a time** and noticing that an invocation I had typed wrongly returned the
same number as a camera refusal. The first increment's §6 was a mistake in measuring the
instrument; this one was a mistake *in* the instrument, found by the measurement.

**And a second, smaller correction.** The mock's film-simulation enumeration carried
`+Ye Filter`, `+R Filter`, `+G Filter`. The camera prints `Black & White+Ye Filter` — one
choice string, no space around the `+`
(`.../02-listall.txt:143`). The short forms came from a prose summary of the enumeration in
`protocol/usb-ptp/capability-matrix.md`, which has the same truncation. Consequence: a
recipe naming the camera's real value would have been refused host-side as *"not in the
enumeration the camera offered"* — **a refusal invented by the mock, for a value the camera
accepts.** Corrected in both places; `recipes/mono-red-filter.json` now exercises the full
name, and a test checks every mock choice against the log verbatim. (`D064`)

## Next action

1. **The body, still ahead of everything here.** The owner reports it alive on a charged
   battery and still firing twice onto a black screen — see the `F023` addendum. Experiment
   21 needs only the cable and is the only remedy that needs no menu.
2. **First live recipe use: `recipe capture`.** Read-only, one invocation, and it both
   exercises the whole real path and produces the settings backup this camera cannot
   otherwise have. Cheapest possible first use; no window to hit.
3. **Then `recipe apply` of the file that capture just produced** — a recipe that is by
   construction the state the camera is already in, so a mismatch is a bridge defect rather
   than a camera refusal. The safest possible first write through this layer.
4. **Resolve the noise-reduction mapping** — five writes, five EXIF reads, one session. It
   is the last thing standing between this layer and the directive's schema being
   applicable as written.
