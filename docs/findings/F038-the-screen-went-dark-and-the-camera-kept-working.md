# F038 — The screen went dark and the camera kept working

**Date:** 2026-11-09, from 23:21 · **Experiment:** none — owner report plus a host-side
observation that happened to be running · **Camera:** on the bus, `PC SHOOT FIXED`
**Writes to the camera:** none in this finding.
**Amended 2026-11-10 00:37 — the body was not working, only its file path was.** A second
occurrence, this time with a host capture in the same run and a log of what followed: the
capture engine and every property write refuse `0x2019 PTP Device Busy` while reads and file
operations keep answering. See §6. The title stands because the *observations* stand; the
conclusion that the camera "kept working" needed its noun.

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

### 3. Every *file* operation after the screen went dark succeeded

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

**None of those operations was a capture**, and §6 now shows that a capture is exactly what
this state refuses. "Kept working" is true of the file path and false of the imaging path.

### 4. What it is therefore not

**It is not fault 2.** The recorded signature of that fault is a *double* release with the
second frame stranded on a black screen and a power switch that will not respond
(`F023`, `F028`, `F032`). Tonight the actuation counter moved by **exactly one**,
48861 → 48862, and it stayed at 48862 through every read while the screen was dark. One
exposure, not two. And nothing was stranded: the one frame was collected and then
deliberately deleted (`F039`).

**It is not a firmware hang** in the sense of a body that has stopped answering: the
property service and the file system reply throughout (§3). **Revised 10 November:** it is
not a *healthy* body either. The capture engine refuses to actuate while the screen is dark
(`F043`), so this is a partial hang, and the earlier wording overstated the health.
**It is not a host-side block**, for the reason in §2.

### 5. The two candidates that remain

**(a) The tether mode handed the body's display to the host.** This project's own tooling
has printed the sentence for a week: *"The PC SHOOT modes take control of the body."*
The owner's documentation says the same. A body in `PC SHOOT FIXED` is not in charge of
its own screen, and a photograph taken *from the computer* is exactly the moment that
handover is exercised. The body has been in that mode since 4 November. **Confirmed,
10 November:** with the cable out the display returns (`F043` §8). It predicted exactly what
was observed, and the observation now includes letting go of the cable.

**One correction to the wording above, though.** "A dark, unresponsive screen on a body that
answers everything else" was half right. The screen was unresponsive *because* it was the
host's. The body was separately unresponsive: with the cable out, its buttons did nothing
(`F043` §8). So (a) explains the screen and does not explain the body.

**(b) The body's own black-screen fault, arriving in a new form.** Possible, but it has to
explain the single actuation and the clean storage, where its recorded form has neither.

**And a plain possibility that would not be a fault at all:** the display blanking or the
body sleeping. `AUTO POWER OFF` sits on the failing backup cell (`D059`), and this body has
lost seven sessions to it. It cannot be read over USB — the driver exposes no power or
sleep node — so it is neither in nor out.

### 6. Amendment, 10 November — the imaging path goes down with the screen

A second occurrence, 26 hours later, this time with a host capture inside the same run.

```
00:37:39  capture     -> exit 0, 2,687,148 bytes, 4896x3264, EXIF 0.6 s, ISO 1600
          screen goes dark                                    (owner, on-camera)
          set shutterspeed=1/500 -> 0x2019 PTP Device Busy, x2
          capture               -> 0x2019, 0.3 s
00:38:0x  capture               -> 0x2019, 0.3 s
00:39:2x  capture (nothing written) -> 0x2019, 0.3 s
00:40     get-config shuttercounter -> 48862, answers normally
```

The control that decides the reading is the third capture: **nothing was written before it**,
and it is refused identically. So the refusals belong to the frozen state, not to the refused
write that preceded the first one (`F043` §3).

Two corrections follow, and the second is the one that matters for this finding's conclusion.

**(i) "Kept working" needs a noun.** What kept working was the file path — reading
properties, listing, downloading, deleting. What stopped was the imaging path: no
`InitiateCapture`, and no `0x1016` write of any kind. A body that will not take a photograph
is not a working camera with a dark screen; it is a camera that has to be re-enumerated
before it will take the next one.

**(ii) §5's leading candidate no longer explains everything.** The tether handover
predicts a dark screen on a body that works — that was its whole appeal. It does not predict
a refused `InitiateCapture`, and no reading of "the host owns the display" produces a capture
engine that answers *busy*. So either:

- the handover state also disables the capture engine (**Inferred**, untested, and it would
  make the mode far more consequential than documented), or
- this is (b) after all, the body's own fault in a form that keeps the USB services alive,
  or
- the two black-screen events are not the same failure, and the shared appearance is
  coincidence.

Nothing here chooses between them. What it does do is remove "the screen is dark but the
camera is fine" from the list of things this project is allowed to say.

- Owner report, 9 November, immediately after the `F037` capture
- `journalctl -k`, 9 November 23:15–23:32 (quoted above)
- `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/` — the operations in §3
- `protocol/usb-ptp/logs/exp-28-delete-object-20261109-232700/` — the delete that succeeded
  during the dark period
- `F042` — the same body delivering live view while its screen was dark
- `F043` — the second occurrence, 10 November 00:37, with the capture engine refused and the
  file path still serving

## Confidence

| claim | label |
|---|---|
| the screen went black and the body stopped responding to its own controls | **Confirmed** — owner, on-camera |
| the camera kept answering **property reads and file operations** throughout | **Confirmed** — operations in §3 |
| the camera could still **capture** while frozen | **Disproved** — `InitiateCapture` refused `0x2019`, twice with nothing written (`F043`) |
| property writes are accepted while frozen | **Disproved** — `0x500d`, `expprogram` both refused `0x2019` |
| nothing on this host held the device | **Confirmed** — `D073` checks, `/proc` scan |
| the body stayed on the bus | **Confirmed** — kernel log |
| it was a second release / fault 2 | **Disproved** for tonight — counter moved by one |
| the mode handed the display to the host | **Confirmed** — the display returns when the cable is pulled (`F043` §8) |
| the body answered its own controls behind the dark screen | **Disproved** — with the cable out, every button pressed did nothing |
| the exact time the screen went dark | **Unknown** — the report is "after the photo" |
| what caused the two re-enumerations at 23:31 | **Unknown** |

## Limitations

- **One observation, reported in prose.** The owner said the screen was black; nobody
  photographed it, and the LCD cannot be read over USB.
- **The screen's own state is unobservable from here.** `F042` shows the camera's *view*
  reaches the host. It does not show whether the LCD is being fed a signal and failing.
- ~~**The leading candidate is not tested.**~~ **Tested 10 November** — (a) holds for the
  display, and the body's inertness is a separate failure (`F043` §8).
- The two re-enumerations nine minutes later are unexplained and may belong to the same
  event or to nothing at all. They are recorded, not interpreted.

## Next action

1. ~~**The free test:** unplug the cable and press a button.~~ **Done 10 November 00:47–00:49:
   the screen returns, (a) confirmed — and the body's buttons still do nothing.** So the
   handover is real and is not the whole fault: what remains is a body that stops answering
   its own controls and does not recover when the cable is pulled (`F043` §8).
2. **Do not press the shutter while unplugged in `FIXED`** — a frame with no destination is
   the mechanism that wedges this body (`F018`, `D053`, `F023` §5).
3. If (a) holds, the standing handback rule (`D053`) is what prevents a repeat: get the body
   out of the PC SHOOT modes when a session ends, which needs a screen that works.
4. **Now also ask what still works, every time the screen goes dark** (`F043`). The habit
   this finding establishes: the file path answering says nothing about the imaging path.
5. **Find out whether the freeze clears without a re-enumeration** — idle, `USBDEVFS_RESET`
   (`F040` says it preserves the counter), or handback. That decides whether "one capture per
   session" is a software limit or a cable one.
