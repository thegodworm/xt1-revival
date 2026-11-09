# F042 — The camera's view reaches the computer

**Date:** 2026-11-09, 23:34–23:47 · **Experiment:** 29 · **Camera:** `PC SHOOT FIXED`
**Writes to the camera:** none. Preview capture triggers no release and sets no property.

---

## Task

The owner's question, and it was a good one: *if the camera's screen is dark because the
computer has taken the view, can we check that by pulling the view to the computer?*

That reframes `F038` from "what is wrong with the body" to "which end of the cable is
holding the picture", and it is answerable without touching the camera.

## Method

`--capture-preview`, which the driver advertises (`Capture choices: Image, Preview`;
`F002` records `PTP_CAP | PTP_CAP_PREVIEW` for this body, and `F015` exercised it once on
6 November). First a shell loop, then a window, then a selftest that measures the rate.

```
tools/xt1-liveview.sh -n 4 -i 2
python3 tools/xt1-liveview-window.py --selftest 3
python3 tools/xt1-liveview-window.py            # GTK window
```

## Results

### 1. Frames arrive, and they are the room

```
frame 01   27585 bytes  640x480
frame 02   27110 bytes  640x480
frame 03   26688 bytes  640x480
frame 04   25866 bytes  640x480
```

One frame was opened and inspected: a dim interior — a pale wall, laundry hanging on a door,
a door frame and its hinge, the edge of a shelf on the right. A photograph of the scene the
camera was pointed at, at night, in a dark room.

**The sensor, the image pipeline and the USB path were all working while the camera's screen
was dark.** That is the answer to the owner's question, and it is a positive result rather
than an absence.

### 2. It costs the camera nothing

The actuation counter held at **48861** across every run — before and after, three preview
sessions, twelve frames. Preview capture is not a release (`D042`), so this can be used while
anything else is counting actuations.

### 3. The rate is about 1 fps, and sometimes four

| measurement | mean per frame |
|---|---|
| first selftests, 23:34–23:36 | 0.93–0.98 s (~1.0 fps) |
| later selftests, 23:45–23:47 | 0.22–0.23 s (~4.3–4.5 fps) |

Each call opens its own PTP session, which dominates the cost. The achievable rate
**changed by a factor of four within the session** and the cause was not established, so the
window reports its live rate rather than a claimed figure. At either rate it is enough to
frame a shot and read exposure; it is not a viewfinder, and anything moving will smear.

### 4. Two tools, both keeping the repository clean

- `tools/xt1-liveview.sh` — batch capture, for evidence and for scripting.
- `tools/xt1-liveview-window.py` — a GTK window, updating while you shoot, with the frame
  count, live fps, resolution and the camera's ISO and actuation count in the bar; Esc
  closes. A browser front end (`--serve`) serves the same frames at `127.0.0.1:8765`.

Verified during the build, which is where the defects were: `PIL` on this host has no
`ImageTk` (tkinter front end replaced with GTK), `--selftest 0` fell through and opened a
window, SIGTERM left the browser server running, and gphoto2 was writing its preview scratch
file into the repository root — a real 640x480 JPEG named `tmpfileOTWfD6` — because it writes
to the current directory rather than beside `--filename`. All four fixed and re-tested.

## What this establishes, and what it does not

**Established:** the camera's view is obtainable on this computer while its own screen is
dark, at 640x480, without actuating the shutter, without writing any property, and without
disturbing the counter.

**Not established:** that the camera *mirrors its screen* to the host by design. What we do
is **pull** a preview; the body is under no obligation to be sending one. It is also not
established that the LCD is receiving a valid signal and failing to display it — that would
need the panel itself, and this project cannot read it over USB.

The practical consequence is the one that matters: **the view is available where the screen
is not**, which is a workaround for a dead LCD and a diagnostic for a dark one.

## Evidence

`protocol/usb-ptp/logs/liveview-20261109-233449/` (4 frames, `02-summary.txt`),
`protocol/usb-ptp/logs/liveview-20261109-233604/` (3 frames), `protocol/usb-ptp/logs/
liveview-20261109-234148/` (2 frames, after the scratch-file fix).

## Confidence

| claim | label |
|---|---|
| preview frames reach this computer | **Confirmed** — three runs, nine frames |
| they show the actual scene | **Confirmed** — one frame inspected |
| preview capture does not actuate | **Confirmed** — counter held at 48861 |
| preview does not write camera state | **Confirmed** for the shutter and the counter; **Unknown** for other properties (`F041` §4b) |
| the sensor and image path work while the screen is dark | **Confirmed** |
| the camera mirrors its LCD to the host by design | **not claimed** — we pull a preview |
| the LCD itself is receiving and failing to display | **Unknown** — not reachable |

## Limitations

- **One body, one mode.** `PC SHOOT FIXED`, 9 November. Preview in `MTP(PTP)` is untested.
- The rate varied fourfold and the cause is unknown; timing claims from this instrument are
  soft.
- Nine frames total, from three runs, in one session.
- Whether preview works when the body is *not* enumerated is meaningless — no cable, no
  preview.

## Next action

1. **Use it.** `tools/xt1-liveview-window.py` while shooting, which is the point.
2. **Test preview in `MTP(PTP)`** — free, and it would tell us whether the view survives the
   mode change the handback rule (`D053`) wants.
3. **Close the window before any other experiment.** It holds the camera's lock about once a
   second while open.
