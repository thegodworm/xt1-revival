# `xt1bridge` — the host control bridge

Milestone 02. Reads and writes the X-T1's settings over USB PTP, through `gphoto2`, with
the outcome taxonomy this project's error record earned.

Standard library only. No venv, no pip, no `sudo` (D001).

## Use

```sh
cd host/python

python3 -m xt1bridge --mock status        # no camera needed; seeded with this body's state
python3 -m xt1bridge status               # the real camera
python3 -m xt1bridge get iso
python3 -m xt1bridge enum iso             # the camera's own accepted values, live
python3 -m xt1bridge set iso 320          # writes, then verifies by read-back
python3 -m xt1bridge props                # what is registered, and on whose authority
```

Film recipes — Milestone 06. Schema and traps: [`../../recipes/README.md`](../../recipes/README.md).

```sh
python3 -m xt1bridge recipe list                  # the library
python3 -m xt1bridge recipe fields                # the schema, in application order
python3 -m xt1bridge recipe validate FILE         # file only; no camera needed
python3 -m xt1bridge recipe capture -o mine.json  # camera -> file. The only settings
                                                  # backup this body has (F018)
python3 -m xt1bridge recipe apply "Factory default"
```

`list`, `show`, `validate` and `fields` never touch the camera; `apply` and `capture` do.

`apply` is **all-or-nothing by default** (D062). A half-applied recipe leaves the camera in
a state matching no recipe, and on this body that cannot be noticed by reviewing a frame —
the playback button is one of the dead controls (F022). `--allow-partial` overrides it,
reports `PARTIAL`, and names every parameter that did not land.

`--mock` is seeded from this body's recorded readings (serial, shutter count 48859,
`PC SHOOT FIXED`, 119 properties, the 17-value ISO enumeration, and the eight recipe
parameters with their real bounds and enumerations). Every mock invocation prints
`transport : mock (no camera)` so its output cannot be mistaken for a live reading.

## Tests

```sh
./run-tests.sh      # 136 tests, standard library
```

## The one thing to understand before using it

**There is no API here that returns a boolean for a write** (D060). `set_iso(320) -> True`
cannot distinguish *the camera is at 320* from *the command was sent and nothing objected*,
and that distinction is every retraction in this project's history. Writes return a
`WriteResult` with one of eight outcomes; `CONFIRMED` is the only one meaning the setting
took effect.

Exit codes, because the shell experiment scripts branch on them:

| code | meaning |
|---|---|
| `0` | `CONFIRMED` — and nothing else reaches 0. There is no code for "probably fine". |
| `2` | the **camera** refused; it answered, with a PTP response code |
| `3` | **this host** refused, or declined to ask the camera |
| `4` | nothing established: never reached the camera, or no read-back arrived |
| `5` | barred by a project decision; no attempt made |
| `6` | usage error — **including a bad command line** (D065) |

The last row used to be a hazard. `argparse` exits **2** on a parse error, and 2 means
*the camera refused*, so a typo in a script's invocation claimed a camera answer from a
process that never opened a session. The parser now exits 6.

The 2/3 split is not cosmetic. F020 found ten DRIVE write attempts recorded as "the camera
refused" which libgphoto2 had rejected locally, never sending them. Here those are
different codes with different messages, naming which machine declined.

⚠️ **Read these codes without a pipe.** `cmd | head; echo $?` gives you `head`'s exit code,
not the bridge's — that is D035, and it caught me again while verifying this package
(F025 §6). Use `out=$(cmd); rc=$?`.

## Status

The package is **not yet verified against the camera.** Everything is tested against the
project's own recorded logs and a seeded mock; the live `gphoto2` path beyond bus presence
is unexercised, because the body has not enumerated since 7 November (F024). That applies
to the recipe layer too — no recipe has been applied to the body and no frame has been
photographed through one (F027).

First live use should be `status`, then `recipe capture`. Both read-only, one command
each, and either exercises the real path or names the step that failed. `recipe capture`
additionally produces the settings backup this camera has no other way to make.
