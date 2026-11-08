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

`--mock` is seeded from this body's recorded readings (serial, shutter count 48859,
`PC SHOOT FIXED`, 119 properties, the 17-value ISO enumeration). Every mock invocation
prints `transport : mock (no camera)` so its output cannot be mistaken for a live reading.

## Tests

```sh
./run-tests.sh      # 86 tests, standard library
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
| `6` | usage error |

The 2/3 split is not cosmetic. F020 found ten DRIVE write attempts recorded as "the camera
refused" which libgphoto2 had rejected locally, never sending them. Here those are
different codes with different messages, naming which machine declined.

⚠️ **Read these codes without a pipe.** `cmd | head; echo $?` gives you `head`'s exit code,
not the bridge's — that is D035, and it caught me again while verifying this package
(F025 §6). Use `out=$(cmd); rc=$?`.

## Status

The package is **not yet verified against the camera.** Everything is tested against the
project's own recorded logs and a seeded mock; the live `gphoto2` path beyond bus presence
is unexercised, because the body has not enumerated since 7 November (F024). First live
use should be `status` — read-only, one command, and it either exercises the real path or
names the step that failed.
