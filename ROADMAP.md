# Roadmap

Milestones as set out in the project directive. Only 00 and 01 are authorized work;
02–07 are accepted direction.

| # | Milestone | State | Gate |
|---|---|---|---|
| 00 | Project initialization | **in progress** — complete except camera facts | — |
| 01 | Camera communication discovery | **in progress** — needs the camera | — |
| 02 | Python control bridge | not started | a confirmed writable channel |
| 03 | ESP32 prototype | not started | same, plus component selection |
| 04 | Camera integration | not started | 02 + 03 |
| 05 | Extended control | not started | 04 |
| 06 | Film recipe management | not started | 05 |
| 07 | Custom firmware research | not started | read-only static analysis may start any time |

## Why 03 is gated and not parallel

The directive says the embedded engineer may develop the OLED and encoder interface
against mock camera data while the communication channel is being investigated, and that
is true — it is genuinely parallelizable work. It is nevertheless deferred, for one
reason: the control surface should be designed around what the camera actually accepts.

If Experiment 3 shows that ISO is writable but only while tethered, the device is a
tethered controller and wants different ergonomics. If ISO turns out unwritable and the
usable route is Auto-ISO range selection from the rear menu, the device may not be needed
for objective #1 at all, and encoder 1's assignment changes completely. Building the UI
first means building it against a guess.

Phase 1 buys that answer for a few hours of work. Then 03 starts knowing what it is for.

## Phase 1 exit criteria

Phase 1 is not done when something has been built. It is done when the decision is
grounded:

- [x] Repo, conventions and confidence-labelling discipline in place
- [x] Host facts recorded
- [ ] Camera facts recorded (firmware version as *reported*, not as assumed)
- [ ] Experiment 0 answered: do the dead dials report a usable position?
- [ ] Capability matrix filled from a real enumeration, reproducible
- [ ] Written verdict: **can ISO and/or DRIVE be set remotely on stock firmware?**
      Confirmed / Disproved / Unknown-with-named-next-step
- [ ] Go/no-go recommendation for the ESP32 build, with reasoning attached

## Architecture note carried forward to 03

ESP32-S3 USB-OTG is full-speed only, and implementing a PTP *host* stack on it is a large
build. If USB proves to be the viable channel, the realistic topology is:

```
ESP32 (UI: OLED + encoders)  →  Wi-Fi/serial  →  Linux host bridge  →  camera (USB PTP)
```

This keeps the directive's §3.3 `CameraBackend` abstraction intact — the ESP32 speaks a
documented command interface and never implements camera protocol logic itself, exactly
as §3.3 requires. It does mean a host is in the loop for the USB path. The Wi-Fi path
(PTP/IP) is the one that could eventually remove it, which is a reason to keep that
workstream alive even though it is not currently approved.

## Long-term

A reusable platform for extending the life of older Fujifilm cameras: programmable
external controls, custom shooting interfaces, community film recipes, remote
configuration, custom firmware, experimental JPEG processing, alternative control
layouts, support for further Fujifilm generations.

The directive's own instruction governs sequencing: build the smallest reliable solution
first, keep the architecture modular enough to support the rest.
