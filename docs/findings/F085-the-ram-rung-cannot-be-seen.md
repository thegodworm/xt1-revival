# F085 — The RAM rung cannot be seen

**Date:** 2026-11-16 00:16 CET · **Status:** closed — the write was performed and the hand-back was
refused (`F087`, 00:50)
**Related:** `F084` (the site), `F083` (rung 1), `F082` (no flash), `D077` (the ladder)

## Question

Rung 2 of `D077` is: write `40 48 00 eb` over `97 54 00 eb` at `0x01adb588`, open the menu, and see
whether the **ADV** entry now dispatches the drive menu. Can that be done?

## Answer

No, for two independent reasons. The second does not go away when the body is put into the right mode.

1. **The body is not in service mode.** At 00:16:29 it enumerates as `04cb:02bf` — the normal PTP
   personality. The guarded write requires `04cb:ff80` and would have refused. Nothing was sent.
2. **Service mode has no menu to open.** It runs no camera application — the screen is blank and the
   controls are inert — so there is nowhere for the patched entry to appear. And there is no way back
   to the application that does not involve a power cycle, which reloads RAM from flash and erases the
   patch before it could be seen.

## Evidence

### 1. The bus says normal mode

```
$ lsusb | grep 04cb
Bus 003 Device 088: ID 04cb:02bf Fuji Photo Film Co., Ltd USB PTP Camera
```

`02bf` is the personality the body uses when it is running normally (`RECOVERY.md`, the table at
line 177). The guard's device check looks for `ff80`; the rung-2 command would have stopped there
before opening the tool.

### 2. Service mode is not a user interface

The project already says this, twice, in its own words:

- `docs/RECOVERY.md:22-26` — *"Service mode runs no camera application at all — that is why the screen
  is blank in it and why the shutter cannot fire."*
- `tools/exp-13-jigmode-probe.sh:67` — the operator text the probe prints: *"The screen may stay blank
  — that is expected in service mode, not a fault."*

So in service mode there is no menu, no live view and no shutter. That is the mode the `ram write`
command needs, and it is the one mode where the thing being patched cannot be exercised.

### 3. The tool advertises a hand-back it does not implement

The obvious rescue would be to switch the running firmware's personality back to the camera
application *without* cutting power, so the RAM patch survives long enough to be looked at. The
command surface appears to offer exactly that:

- `ff80/ff80.py:108` — `actions.add_parser('jig', help='Enable/disable jig mode')`, with
  `op ∈ {status, on, off}`.

But the dispatch never reaches a handler:

```python
# ff80/ff80_cmd/cmd_exp.py:15-22  (installed tool, HEAD ccee949)
if argv.action == None:
    print('Command not specified')
elif argv.action == 'cmd01':
    return _exp_cmd01(jig, argv)
elif argv.action == 'cmd02':
    return _exp_cmd02(jig, argv)
else:
    print(argv.command, 'action', argv.action, 'not implemented')
```

`xe2 jig off` prints `xe2 action jig not implemented` and sends nothing. The advertised toggle is a
parser stub — the same class of empty promise as `firmware_upload()` in `F082`.

*Later the same night:* `D078` adds a handler locally (`tools/patches/fffw-xe2-jig-off.patch`);
upstream `ccee949` still has none. **The handler has since been run against the body** (`F087`,
00:50:02): the event was sent and the firmware refused it — `{'_mem': '0x200001', 'err1': '0x1',
'err2': '0x3'}` — so "advertised but unimplemented" has become "implemented and rejected".

The other commands that could resume or execute code are barred by `D029` and `D077` (`xe2 hack`,
`xe2 cmdline`, `xe2 key`, `echo`), and none of them is a personality switch anyway.

### 4. The only exit is a power cycle

`RECOVERY.md` Step 0a states the mechanism plainly: *"Service mode does not honour the power switch —
it runs no camera application to handle it."* The documented exit is **battery out, cable out, power
on holding nothing** — a cold boot, which is also what reloads the firmware image into RAM.

## Why the module being mapped does not help

`F084` read `97 54 00 eb` at `0x01adb588` **while the body was in service mode**. That is real: the
image is decompressed and mapped into RAM whether or not the camera application is running. But
mapped is not running. The personality is chosen at power-on; the service loop owns USB and does not
start the UI. The four bytes would land in idle code and be cleared by the only available way out.

## What this costs the ladder

`D077`'s middle rung collapses to a **write-path test**: it can show that `fffw` can write RAM on
this body and that the session survives the write. It cannot show that the patch dispatches slot 22.
The emulator's claim therefore remains **untested on hardware**, and the only observation that would
test it is a **persistent** write — which `D077` keeps as a separate approval, and which `F082` says
this project cannot currently perform, because the public tool's upload is a stub.

## What would rescue it

Only a hand-back that preserves RAM: a command that stops the service loop and starts the camera
application without a reset. The tool names one and does not implement it (§3). Implementing it means
writing the personality switch inside the running firmware — `D077` rung 3 territory (code execution
from RAM), which the ladder deliberately reserves.

## Correction this finding makes

`F084` §6 and `TASKS.md` both said *"write those four bytes and open the menu"*. That was wrong: I
carried the observation step over from the emulator without asking which personality runs the UI. The
check that caught it was `RECOVERY.md`'s own sentence, written on 8 November — the project knew this
before the plan was made.

## What was not done

No write in this session. *(Superseded at 00:50: the rung-2 write was performed and the event sent on
the owner's instruction — `F087`. The body is now in service mode, which only a cold boot leaves.)*

## Confidence

| Claim | Status |
|---|---|
| Body was in normal mode at 00:16:29 | **Confirmed** — `lsusb`, above |
| Service mode shows no UI and runs no camera application | **Confirmed by mechanism** in this project (`F028` §2, `RECOVERY.md:22`); not re-measured tonight, because doing so would mean re-entering service mode for no new information |
| `xe2 jig off` is unimplemented | **Confirmed** — source at HEAD `ccee949`, §3 |
| A power cycle reloads the firmware image | **Inferred** — standard cold-boot behaviour; also the premise the rung was built on |
| The patch cannot be observed through the RAM route | **Confirmed** given the four above |
