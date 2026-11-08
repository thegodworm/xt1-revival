# F025 — The Python control bridge: Milestone 02's first increment, built with no camera

**Date:** 2026-11-08 · **Milestone:** 02 (Python control bridge) · **Agent:** Lhan (01/06)
**Camera touched:** nothing. No `04cb` device has been present in either personality at any
point on 8 November (F024, re-confirmed this session with a stronger negative — see §6).
Nothing was connected, read or written.

---

## Task

The owner selected **"start the Python control bridge on what already works"** as the
meanwhile item while the body is out of action, and separately asked whether removing the
battery clears the camera the way clearing CMOS resets a motherboard's BIOS.

This finding covers the bridge. The battery question is answered in `docs/RECOVERY.md`
Step 0a and recorded as `D059`, because it belongs in the owner-facing procedure rather
than in a finding nobody will reread.

The directive's Milestone 02 asks for connection management, property enumeration, ISO and
DRIVE read/write where supported, state reporting, error handling and command logging, with
the acceptance criteria *reliable operation across repeated commands*, **no false success
reporting**, and safe reconnection.

## Hypothesis

That the bulk of Milestone 02 could be built and tested with **no camera at all**, because
the parsing, outcome classification, property authority and refusal logic are all functions
of text the camera has already produced — and this project has 24 findings' worth of that
text committed in `protocol/usb-ptp/logs/`.

What could *not* be built without the body: verification that the bridge talks correctly to
a live camera. That stays explicitly unverified.

## Method

`host/python/xt1bridge/`, standard library only — no venv, no pip, no `sudo`, consistent
with how the rest of this project's tooling is staged (D001). Eleven modules, 2413 lines,
plus 86 tests across 6 files (981 lines) in `host/python/tests/`.

The design is driven by the error record rather than by the directive's suggested API. The
directive proposes:

```
set_iso(value)
```

A function with that signature has to return a boolean, and **a boolean is the exact shape
of this project's recurring mistake.** Three retracted verdicts and nine corrected claims
all have one form: a downstream observation read as evidence about an upstream action that
never happened. `set_iso(320) -> True` cannot distinguish *the camera is at 320* from *the
command was sent and nothing objected*.

So every write returns a `WriteResult` carrying one of eight `Outcome` members (`D060`):

| outcome | means | as a bool it would have been |
|---|---|---|
| `CONFIRMED` | camera reads back the requested value | `True` ✓ |
| `MISMATCH` | camera holds a *different* value | **`True`** ✗ |
| `UNVERIFIED` | sent, nothing objected, read-back never arrived | **`True`** ✗ |
| `REFUSED_BY_CAMERA` | the camera answered, with a PTP code | `False` |
| `REFUSED_BY_HOST` | this host declined to ask | **`False`** ✗ |
| `UNATTRIBUTED` | failed; which machine refused is unknown | **`False`** ✗ |
| `INVALID` | the invocation never reached the camera | **`False`** ✗ |
| `BARRED` | a project decision forbids it; nothing attempted | `False` |

Five of the eight collapse into a wrong or uninformative boolean. Two of those five are the
specific errors already made: `MISMATCH` is how the noise-reduction error in F005 got into
a table of matches, and `INVALID` is the 10:57 exp-16 verdict retracted in F016's session.

The six guards in `docs/AGENT-GUIDE.md` §1 map onto the enum one-to-one, so they are
enforced by the return type rather than by each caller remembering them.

**Fixtures are the project's own logs, read in place** from `protocol/usb-ptp/logs/` rather
than copied into a test data directory. A copy would drift, and the value of these files is
that they are the camera's actual words with a provenance trail — a copy is a string
literal with extra steps. `fixture()` raises on a missing file rather than returning `""`,
because a parser test handed nothing silently asserts things about nothing.

## Results

**86 tests, all passing**, run from `host/python/tests/` with `python3 -m unittest discover`.
(`pytest` is not installed on this host and is not required.)

Five commands, no stubs — `grep` for `TODO`/`NotImplementedError`/`FIXME` across the
package returns nothing:

```
python3 -m xt1bridge [--mock] [--log PATH] [--timeout S] {status,props,get,enum,set}
```

Exit codes measured directly, **not through a pipe** (see §6):

| invocation | exit | meaning |
|---|---|---|
| `status` (no camera present) | **4** | nothing established |
| `get iso` (no camera) | **4** | nothing established |
| `set iso 320` (no camera) | **4** | nothing established |
| `--mock status` | **0** | read succeeded |
| `--mock set iso 320` | **0** | `CONFIRMED` — camera reads 320 |
| `--mock set iso 999999` | **3** | host refused: not in the enumeration |
| `--mock set capturemode Single` | **3** | host refused — this is F020, made visible |
| `--mock set bogusprop 1` | **6** | usage: unregistered property |

Two of those rows are worth more than their line:

**`set capturemode` exits 3, not 2.** F020 established that ten DRIVE write attempts were
rejected by libgphoto2 and **never reached the camera**, while the record described them as
the camera refusing. The bridge cannot reproduce that error: host refusal and camera
refusal are different outcomes with different exit codes, and the message names which
machine declined. The defect F020 found is now structurally unavailable.

**`set bogusprop` exits 6 with a refusal, not an attempt.** Writing an unregistered key
produces a gphoto2 error indistinguishable from a camera refusal, so `properties.py` is an
allowlist carrying each property's *authority* — the finding that established it — and an
unregistered key is a usage error rather than something sent to the body.

The mock is seeded with **this body's recorded state** (serial `5933…9A`, shutter count
48859, `PC SHOOT FIXED`, 119 properties, the 17-value ISO enumeration), so `--mock` output
is a replay of the real camera's shape rather than invented plausible values.

## Evidence

```
$ cd host/python/tests && python3 -m unittest discover -p "test_*.py"
Ran 86 tests in 0.319s
OK

$ python3 -m xt1bridge --mock status
transport : mock (no camera)
mode      : PC SHOOT FIXED  (119 properties)
surface   : OPEN
serial    : 59333130303415111953B03021E39A
shutter   : 48859 actuations (the release witness, D042)

  ISO              1600  [17 accepted]
  shutter speed    1/250  [4 accepted]
  exposure mode    M  [4 accepted]
  drive mode       Self-timer  [1 accepted]
  white balance    Automatic  [4 accepted]
  film simulation  PROVIA/Standard  [11 accepted]
  shutter count    48859

$ python3 -m xt1bridge status        # real backend, body absent
camera: NOT ON THE BUS (no 04cb device).
  Nothing was sent. This is presence only — see tools/xt1-bus-history.sh
  for whether the body has enumerated at all recently (D058).
```

Every command that touches the camera prints the D053 hand-back reminder on exit,
**including early-exit paths** — it is in a `finally` block, because the early exits are
the ones that need it most. The reminder is visible in the absent-camera output above.

## Confidence

* **Confirmed:** 86 tests pass; five commands exist with no stubs; the eight exit codes
  behave as documented; host refusal and camera refusal are distinguishable at the exit
  code and in the message; the parsers handle this camera's real recorded output.
* **Unknown, and this is the honest limit:** the bridge has **never spoken to the camera.**
  Everything above is tested against recorded text and a seeded mock. The
  `GPhoto2CliBackend` path beyond "is a `04cb` device on the bus" is unexercised against
  hardware. Milestone 02's *reliable operation across repeated commands* and *safe
  reconnection* criteria cannot be claimed until the body is back.

Stating that plainly rather than letting a green test suite imply more than it covers. A
passing suite here means the classifier is right about text the camera produced in the
past, not that the bridge drives the camera.

## Limitations

1. **Not verified against hardware.** See above. This is the whole of what remains.
2. **DRIVE is not writable through this bridge either** — `capturemode` is registered with
   its authority as host-refused, so the bridge reports `REFUSED_BY_HOST` and names
   libgphoto2 as the refuser. Asking the camera directly still needs the purpose-built
   program F021 scoped; the bridge does not change that, it makes the current state legible.
3. **Mock state is a snapshot**, seeded from 7 November readings. It will drift from the
   body and is labelled `transport : mock (no camera)` on every invocation so no output can
   be mistaken for a live reading.
4. No recipe apply/read-back yet (Milestone 06), no reconnection loop, no ESP32 transport.
   All out of this increment's scope.

## §6 — Two corrections from this session

**My own verification walked into D035, the bug the tests exist to prevent.** First pass at
checking exit codes:

```sh
python3 -m xt1bridge status 2>&1 | head -20; echo "exit=$?"    # prints exit=0
```

That `$?` is `head`'s exit code. The real code is 4. I read `exit=0` off an absent camera
and was a moment from reporting that the no-camera path returns success — in a finding
whose subject is a tool built to stop exactly that. `test_cli.py` exists because the shell
wrapper reported exit 0 for eight consecutive access failures by reading the wrong element
of `PIPESTATUS`; I then measured its replacement through a pipe. Re-measured with
`out=$(...); rc=$?` and the table in §Results is from that.

Worth recording because it says something about the guard's limits: D035 is implemented in
the tool and the tool was correct. The error moved into the *instrument used to check the
tool*. A guard inside the artifact does not protect the measurement of the artifact.

**`docs/RECOVERY.md` Step 3 carried an unsupported claim**, found while answering the
battery question — that three setup settings "revert to factory defaults whenever the
battery comes out". The project's own record contradicts it. Corrected in place, with the
storage-class split that replaces it, and recorded as `D059`.

## Next action

1. **The body, before anything here.** Still zero enumerations on 8 November — re-checked
   this session with the stronger negative: devices of other vendors *did* enumerate in the
   window, so the bus was active while the camera was silent. Power, per Step 0a.
2. **First live session: `python3 -m xt1bridge status`.** One command, read-only, and it
   either exercises the whole real path or names which step failed. It is the cheapest
   possible first use and it needs no window.
3. Then `set iso` against the body, which turns the Milestone 02 criteria from untestable
   into measured.
