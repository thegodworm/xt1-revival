# Film recipes

A recipe is a named set of **image-look** settings, stored as JSON, applied to the
camera over USB and verified against it afterwards. Milestone 06.

A recipe never sets ISO, shutter speed, exposure mode or drive mode. Those are
exposure, not look — folding them in would mean applying a recipe silently changes
what a photograph is exposed for.

```
python3 -m xt1bridge recipe list
python3 -m xt1bridge recipe fields
python3 -m xt1bridge recipe validate recipes/factory-default.json   # no camera needed
python3 -m xt1bridge --mock recipe apply "Factory default"
python3 -m xt1bridge recipe capture -o recipes/mine.json            # camera -> file
```

`validate`, `list`, `show` and `fields` never touch the camera. `apply` and `capture`
do.

## Why `capture` matters on this body

This camera has **no USB backup/restore connection mode**. That arrived on later
Fujifilm processors; this body's connection menu has three entries where an X-T3 has
five ([F018](../docs/findings/F018-connection-modes-and-first-session-writes.md)).

And it has twice wiped its own image settings via a factory reset it performed itself
([F016](../docs/findings/F016-release-restored-shoot-without-lens.md)).

So `recipe capture` is the only settings backup that exists for this camera. Taking one
before a session costs one read.

## The schema

The on-disk form is the directive's §6 schema verbatim, so other tools reading these
files get what they expect.

| field | writes | PTP | form |
|---|---|---|---|
| `film_simulation` | Film Simulation | `0xD001` | the camera's own string, e.g. `Classic Chrome` |
| `white_balance` | WhiteBalance | `0x5005` | the camera's own string, e.g. `Automatic` |
| `dynamic_range` | DRangeMode | `0xD007` | `"100"`, `"200"`, `"400"`, or `"65535"` for DR AUTO |
| `highlight` | HighLightTone | `0xD320` | displayed value, −2…+2 |
| `shadow` | ShadowTone | `0xD321` | displayed value, −2…+2 |
| `color` | ColorMode | `0xD008` | displayed value, −2…+2 |
| `sharpness` | Sharpness | `0x5015` | displayed value, −2…+2 |
| `noise_reduction_wire` | NoiseReduction | `0xD01C` | `0`, `4096`, `8192`, `12288`, `16384` |

Plus metadata: `name`, `camera`, `notes`, `source`, `author`, `version`.

The four tone parameters are `RANGE` properties on this body — `Bottom: -20  Top: 20
Step: 10`, five positions — so the displayed value is multiplied by 10 on the wire.
`dynamic_range` and `noise_reduction_wire` are `MENU` properties and take the camera's
enumerated value as-is.

An **unknown field is an error**, not ignored. A silently dropped `sharpnes` applies a
recipe missing a parameter and then reports success.

## The two fields that are refused, and why

`recipes/examples/directive-example.json` is the directive's own illustrative recipe,
kept verbatim. It is in `examples/` rather than in the library because **it cannot be
applied to this camera as written**, and both reasons are worth knowing:

```
$ python3 -m xt1bridge recipe validate recipes/examples/directive-example.json
Example Recipe: 6 setting(s)
  ERROR  noise_reduction: this parameter has no established mapping from a displayed
         value to the camera's wire value, so -2 cannot be converted.
```

**`noise_reduction: -2` is refused rather than converted.** Its neighbours take ±20 in
steps of 10; this property enumerates five members in steps of **4096**. Converting it
by the neighbours' rule has been tried, on the real camera: writing `0` produced
`+2 (strong)` in EXIF where the rule predicts `0 (normal)`
([F005](../docs/findings/F005-iso-write-confirmed.md)). The failure mode is not an
error — it is a photograph with strong noise reduction from a recipe asking for low,
which directive §3.3 forbids outright. Use `noise_reduction_wire`.

**`white_balance: "Auto"` is not a value this camera has.** It enumerates `Automatic`.
That one is caught at apply time, against the camera's live enumeration rather than
against a list in this repo — because these enumerations are *dynamic* and change
between sessions (`D043`).

## All-or-nothing by default

`apply` refuses to start if any parameter cannot be applied. A half-applied recipe
leaves the camera in a state matching **no recipe** — not the one requested, and no
longer the one it held before — and on this body that cannot be noticed by reviewing a
frame, because the playback and delete buttons are among the dead controls
([F022](../docs/findings/F022-wider-damage-map-and-the-disconnect-state.md)).

`--allow-partial` overrides it and reports `PARTIAL`, naming every parameter that did
not land.

## Application order

Film simulation first, then white balance, then the tone block. The tone parameters
modify a simulation, and what the camera accepts depends on which one is active — so
applying the simulation first means the rest are validated against the state the recipe
asks for rather than the state it started in.
