# F082 — The public tool cannot flash: its only upload function is disabled in source

- **Date:** 2026-11-15, late · **Milestone:** 07 (the service path) · **Camera contact:** none
- **Status:** Confirmed by reading the tool that would be used. **No persistent write path exists in
  the public tooling.**
- **Headline:** `fffw`'s `firmware_upload()` — the function behind `ff80 xe2 firmware`, the only
  firmware-upload code in the project — is a **stub**: it prints a warning and returns. What remains
  executable is the **RAM** path, which can prove the menu patch on the real body but cannot survive a
  power cycle.

## 1. What was installed (Confirmed)

`~/.local/xt1-tools/fffw`, shallow clone of `tiredboffin/fffw`, `HEAD ccee949`, MIT. The guard's
default path named the old host's user; this clone lives under the current real user's home (`D035`'s
reasoning, applied to the host that exists).

`ff80 -h`, executed with no camera attached:

| command | actions | what it is |
|---|---|---|
| `info`, `ping`, `dummy`, `echo` | — | read-only connectivity and identity |
| `bootrom` | — | dump boot ROM; model list **includes `X-T1`** (`X-E2`, `X-A2`, `X-T1`, `X-M1`, `X-T10`) |
| `cfgdata` | read / dump / write / save / load | config RAM and EEPROM |
| `ram` | read / write / dump | live memory |
| `rtc` | read / write / reset | clock |
| `xe2` | … `firmware`, `hack load`, `hack exec` | *"xe2 specifics, do not use!"* — the parser's own words |

## 2. The decisive read (Confirmed)

`ffjlib.py`:

```python
#TODO: still a sketch
def firmware_upload(self, data):
    print("Easy way to brick the camera -- do not use!!!")
    return
```

Below the `return` sits an unfinished implementation, and its own comments say so: *validate the data
format and checksums*, *check on camera firmware update status*, *process error codes*, *timeout*, and
*"seems to need some dummy (0?) usb command to complete the update. TBC"*. So `xe2 firmware` is not a
function that was disabled for safety around a working path — it is **unimplemented**, with the
protocol sketched but never completed.

Consequence, stated plainly: **there is no way, with public tooling, to write a persistent firmware
image to this body through the service interface.** A flash would mean implementing that protocol from
the sketch, on the one camera we have, with the recording in `F047` as the only comparable datapoint.

## 3. What *is* executable (Confirmed, from the tool and the author's notes)

- **`ram write`** — write live memory. Reversible by power cycle.
- **`xe2 hack load` / `hack exec`** — load up to 64 K of code and call it.
- The author's notes state that on **EXR processors* cameras the executable memory is writable** ("it's
  trivial to inject your own code"), and that the MMU protection which prevents this arrives with
  *X Processor Pro* and later. The X-T1 is an **EXR II** part (`F009`/`F014` lineage), i.e. on the
  writable side of that line.

That combination makes a **hardware proof of the menu repoint** possible without any flash: write the
patched instruction into the live module (`F014` gives the module's virtual base), then open the menu
and see whether the drive screen appears.

## 4. What that buys, and what it does not

| | |
|---|---|
| **Buys** | proof that the repoint works on real silicon, at the cost of one RAM write that a power cycle erases |
| **Does not buy** | a camera whose drive dial works after being switched off. The patch would have to be re-injected every session, from a PC, in jig mode |

So the owner's stated win — *"I can use again the camera"* — is **not delivered by B as the tooling
stands**. It would be delivered by a persistent write, which is exactly the piece that does not exist.

## 5. The three honest options this leaves

1. **RAM proof only** — run the patch from RAM, record that it works, accept that the camera is
   unchanged after a power cycle. Cheap, reversible, and it settles whether the repoint is correct.
2. **Implement the upload** — finish `firmware_upload()` against its TODOs. This is a new engineering
   project whose first successful run is also its first irreversible one, on the only body.
3. **A** — stop, with the analysis as the record.

The ladder in `D077` still has a valid first rung under option 1; it just no longer promises the
outcome the decision was made for. That discrepancy is the owner's to weigh, not something to smooth
over in a plan.

## 6. Limitations

- The writable-executable-memory claim is the **author's prose**, not measured on this body. It is the
  kind of claim that rung 2 would test cheaply.
- `cmd_xe2` warns *"camera model … not tested"* for anything outside its short list; the X-T1 is not on
  that list, so `xe2 hack` behaviour here is unproven even if the mechanism is sound.
- `bootrom` listing the X-T1 is evidence that the *read* protocol is model-aware for this body, not
  that every command is.

## 7. Next action

1. Put this to the owner: option 1 is executable tonight; option 2 is a research project with the
   same body at stake; option 3 is a clean close.
2. If option 1: boot into jig mode (`Shutter + Up`), run read-only `info`/`ping`, then the RAM write
   with the address computed from `F014` — one instruction, logged, reversible by power-off.
