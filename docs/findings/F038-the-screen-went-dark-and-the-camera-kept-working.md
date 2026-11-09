# F038 — The screen went dark and the camera kept working

**Date:** 2026-11-09, from 23:21 · **Experiment:** none — owner report plus a host-side
observation that happened to be running · **Camera:** on the bus, `PC SHOOT FIXED`
**Writes to the camera:** none in this finding.

---

## Task

The owner reported, minutes after the capture recorded in `F037`, that the camera's
**screen had gone black and the body had frozen**. That is the state this whole project
exists to explain, so the first question is not what caused it but what it actually is:
a dead camera, a hung firmware, or a dark screen on a working body.

## Method

No experiment was designed for this — it arrived mid-session, so the answer comes from
what the host did next and from the checks that were already running:

- did the body stay enumerated, and did the kernel log record a disconnect;
- did anything on this host hold the device node (`D073`);
- did the camera still answer PTP after the screen was reported dark.

## Results

### 1. The body never left the bus while the screen was dark

```
23:17:45  usb 3-2: New USB device found, idVendor=04cb idProduct=02bf bcdDevice=5.52
23:23:03  usb 3-2: reset high-speed USB device number 3      <- our deliberate reset
23:31:01  usb 3-2: USB disconnect, device number 3           <- nine minutes later
```

Between the screen going dark and 23:31 there is **no disconnect**. The body was on the
cable throughout, at the same device number.

### 2. Nothing on this host was holding it

`gvfsd-gphoto2` was not running, and a scan of every `/proc/*/fd` found no process holding
`/dev/bus/usb/003/003`. So this is not `F035`'s fault: nobody was blocking the camera.

### 3. Every operation after the screen went dark succeeded

| time | operation | result |
|---|---|---|
| 23:22 | `--wait-event-and-download`, 20 s | exit 0, nothing pushed |
| 23:22 | `--list-files` | the frame listed in `/store_10000001` |
| 23:23 | `--get-file 1` | **3 027 981 bytes**, valid JPEG |
| 23:23 | `--get-config shuttercounter` | 48862, both instruments |
| 23:23 | `USBDEVFS_RESET` | reset issued, body returned |
| 23:27 | delete object `0x100b` | **accepted**, folder empty (`F039`) |
| 23:32–23:48 | property reads | all answered |

A hung camera does not do that. The image pipeline, the file system, the property
service and the USB stack were all running while the screen was black.

### 4. What it is therefore not

**It is not fault 2.** The recorded signature of that fault is a *double* release with the
second frame stranded on a black screen and a power switch that will not respond
(`F023`, `F028`, `F032`). Tonight the actuation counter moved by **exactly one**,
48861 → 48862, and it stayed at 48862 through every read while the screen was dark. One
exposure, not two. And nothing was stranded: the one frame was collected and then
deliberately deleted (`F039`).

**It is not a firmware hang**, for the reason in §3.
**It is not a host-side block**, for the reason in §2.

### 5. The two candidates that remain

**(a) The tether mode handed the body's display to the host.** This project's own tooling
has printed the sentence for a week: *"The PC SHOOT modes take control of the body."*
The owner's documentation says the same. A body in `PC SHOOT FIXED` is not in charge of
its own screen, and a photograph taken *from the computer* is exactly the moment that
handover is exercised. The body has been in that mode since 4 November. **Inferred, and it
is the leading candidate** because it predicts precisely what was observed: a dark,
unresponsive screen on a body that answers everything else.

**(b) The body's own black-screen fault, arriving in a new form.** Possible, but it has to
explain the single actuation and the clean storage, where its recorded form has neither.

**And a plain possibility that would not be a fault at all:** the display blanking or the
body sleeping. `AUTO POWER OFF` sits on the failing backup cell (`D059`), and this body has
lost seven sessions to it. It cannot be read over USB — the driver exposes no power or
sleep node — so it is neither in nor out.

## Evidence

- Owner report, 9 November, immediately after the `F037` capture
- `journalctl -k`, 9 November 23:15–23:32 (quoted above)
- `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/` — the operations in §3
- `protocol/usb-ptp/logs/exp-28-delete-object-20261109-232700/` — the delete that succeeded
  during the dark period
- `F042` — the same body delivering live view while its screen was dark

## Confidence

| claim | label |
|---|---|
| the screen went black and the body stopped responding to its own controls | **Confirmed** — owner, on-camera |
| the camera kept answering PTP throughout | **Confirmed** — operations in §3 |
| nothing on this host held the device | **Confirmed** — `D073` checks, `/proc` scan |
| the body stayed on the bus | **Confirmed** — kernel log |
| it was a second release / fault 2 | **Disproved** for tonight — counter moved by one |
| the mode handed the display to the host | **Inferred** — leading candidate |
| the exact time the screen went dark | **Unknown** — the report is "after the photo" |
| what caused the two re-enumerations at 23:31 | **Unknown** |

## Limitations

- **One observation, reported in prose.** The owner said the screen was black; nobody
  photographed it, and the LCD cannot be read over USB.
- **The screen's own state is unobservable from here.** `F042` shows the camera's *view*
  reaches the host. It does not show whether the LCD is being fed a signal and failing.
- **The leading candidate is not tested.** Distinguishing (a) from (b) needs the cable out,
  which is a human action.
- The two re-enumerations nine minutes later are unexplained and may belong to the same
  event or to nothing at all. They are recorded, not interpreted.

## Next action

1. **The free test:** unplug the cable and press a button. Screen returns → (a), the
   handover. Screen stays dark → (b), and tonight's capture is innocent (`RECOVERY`).
2. **Do not press the shutter while unplugged in `FIXED`** — a frame with no destination is
   the mechanism that wedges this body (`F018`, `D053`, `F023` §5).
3. If (a) holds, the standing handback rule (`D053`) is what prevents a repeat: get the body
   out of the PC SHOOT modes when a session ends, which needs a screen that works.
