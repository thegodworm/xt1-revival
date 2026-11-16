# XT-1 Shoot Desk

A small browser control desk for the X-T1 in **`PC SHOOT FIXED`**, in its own folder and
with no dependencies outside the project bridge. Big shutter, live view, ISO, shutter
speed and exposure mode, a burst mode, and a log that shows the camera's own answer to
every write.

It exists because the body's dials are dead and because waiting for a camera to come
back from service is boring. It is **not** a backup tool and it touches nothing behind
the tether protocol.

```
apps/xt1-shoot-desk/
  shoot_desk.py     local HTTP server, state, demo/real device, selftest
  camera.py         device layer: DemoCamera + PtpCamera (raw PTP)
  web/index.html    the whole UI: vanilla HTML/CSS/JS
  README.md         this file
```

## Run it

```sh
# no camera needed — values are simulated and labelled DEMO
python3 apps/xt1-shoot-desk/shoot_desk.py --demo

# the real body (libusb1 is required; the script re-execs into .venv-emu if it can)
python3 apps/xt1-shoot-desk/shoot_desk.py
```

Then open <http://127.0.0.1:8765/>. `--port`, `--host`, `--no-browser` and `--connect`
are the flags. The UI is plain HTML: Linux, macOS and Windows all show the same thing,
and there is no tkinter or GTK dependency. Ctrl+C stops the server and closes the PTP
session.

**Only one program can hold the camera.** Close this desk before running
`tools/xt1-ptp.py`, the live-view window, or any `gphoto2` command.

## What it can write, and on what evidence

| control | PTP code | status |
|---|---|---|
| ISO | `0x500F` | **CONFIRMED** in EXIF (F005); session-scoped, reverts when the PTP session ends |
| Shutter speed | `0x500D` | **CONFIRMED** at 1/500 in EXIF (F005); hidden from DeviceInfo but answers descriptors. `0xD219` is the code that does not work |
| Exposure mode | `0x500E` | **CONFIRMED** — M, A and S all landed (F005) |
| Authority | `0xD207` | taken at connect (USB, `2`) and handed back (`1`) on a clean close — what libgphoto2 does at session open |
| Capture trigger | `0xD208` | libgphoto2's Fuji still sequence: `0x0200` focus, `0x100E(0,0)`, poll `0xD209`, `0x0304` shoot, `0x100E(0,0)`. Not advertised; **not yet fired from this desk** |

Every write goes through `xt1bridge.ptp_usb` and therefore through its allowlist; these
five codes are there deliberately, with F005 or the vendored `library.c` cited. Each write
is read back, and a mismatch is reported as a failure — `CONFIRMED` in this project means
the value came back, not that the command did not error.

The camera's response code is shown verbatim. A host-side refusal (not allowlisted) and
a camera refusal (`0x2013`, `0x2019`, …) never share a message; that distinction is the
one F020 exists to protect.

## Live view, honestly

libgphoto2's Fuji branch gets preview through a synthetic object at handle
`0x80000001`: `GetObjectInfo`, optionally `InitiateOpenCapture(0x101C)`, `GetObject`,
then `DeleteObject` (`protocol/usb-ptp/reference/library.c`, `camera_capture_preview`,
`PTP_VENDOR_FUJI`). `camera.py` follows that sequence and pairs the open capture with
`TerminateOpenCapture(0x1018)` when live view is switched off.

The gphoto2 path was measured at about **1 frame per second** on this machine
(`tools/xt1-liveview-window.py`); the desk polls at about the same rate.

**Measured 2026-11-16** (`protocol/usb-ptp/logs/exp-39-desk-preview-authority-20261116-014456`).
The first live run failed because the desk skipped the handover: at `0xD207 = 1` the body
kept its own shutter, and `InitiateOpenCapture` answered `0x2019 DeviceBusy`. After
writing `0xD207 = 2`, `GetObjectInfo(0x80000001)` answered InvalidObjectHandle,
`InitiateOpenCapture` succeeded, `GetObject` returned a 34,242-byte JPEG, and
`TerminateOpenCapture` succeeded. The desk now takes authority at connect and hands it
back on close. The live test fetched **three consecutive frames** (final frame 33,192
bytes, `ff d8`) and left the body at `0xD207 = 1`.

One correction from that run: the preview object is kept between frames. libgphoto2
deletes it after every frame; deleting it here made the second frame fetch a dead
handle. The desk deletes it when live view stops instead.

## Demo mode

`--demo`, or the **Demo** button, opens a camera that is not there:

- ISO, shutter and mode values are seeded from the body's recorded enumerations;
- the feed is a generated SVG and says **DEMO FEED — NO CAMERA** in the frame;
- every message starts with `demo:` and the chip is amber.

It writes nothing and needs no USB. It exists so the UI, the server and the state
machine can be tested while the body is in pieces.

## Safety and scope

- **No firmware, no calibration, no jig protocol.** The app never puts the camera in
  service mode and does not send `0xD201` (drive mode).
- **No format, no reset, no self-test.** Those opcodes are barred in the bridge.
- **Authority is taken and returned.** `0xD207 = 2` at connect is what libgphoto2 does;
  the desk hands `1` back on close. If the capture path wedges the body the hand-back is
  refused, and the camera stays at `2` — which is also its factory value (F044).
- **The shutter path is implemented but has not been fired from this desk.** It mirrors
  libgphoto2's two-stage sequence; the first press costs one actuation and may trigger
  the known one-shot freeze (F043). Test it deliberately, not casually.
- **Frames are not downloaded.** In `PC SHOOT FIXED` the camera writes photographs only
  to the host; this desk fires `InitiateCapture` and leaves the object where it is.
  Repeated shots may fill the camera's buffer, so use the burst mode deliberately.
- **Known freeze.** A host capture can leave this body answering property reads while
  refusing further captures (`F043`). The desk will show `0x2019 PTP Device Busy`; a
  battery pull clears it. This is the camera's known behaviour, not a desk failure.
- **MTP warning.** If the body is in `MTP(PTP)` the UI says so and refuses to pretend
  the tether controls are available. The mode is set on the camera, not here.
- The body serial is read but never displayed or logged.

## Cross-platform notes

The front end is a browser, so it runs anywhere. The transport is the part with caveats:

- **Linux** — libusb1 is in the project venv; udev rules from libgphoto2 already grant
  access to `04cb:02bf`.
- **macOS** — `brew install libusb` and `pip install libusb1`; no driver replacement is
  normally needed.
- **Windows** — install libusb1 and bind the camera to WinUSB with Zadig (libusb's
  standard Windows requirement). This path is untested by the project.

If `usb1` is missing and a project venv exists, the script re-execs into it once,
the same pattern as `tools/xt1-ptp.py`.

## Verify without a camera

```sh
python3 apps/xt1-shoot-desk/shoot_desk.py --selftest
```

It starts the server on an ephemeral port, connects the demo camera, writes ISO and
shutter, runs a three-frame burst, turns live view on, fetches a frame over HTTP and
disconnects — no browser and no camera. It prints `SELFTEST PASS` and exits 0, or names
the checks that failed and exits 1.

The shared bridge tests also cover the allowlist change:

```sh
host/python/run-tests.sh
```
