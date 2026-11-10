# F043 — the freeze takes the capture engine with it

**Date:** 2026-11-10, 00:37–00:40 · **Experiment:** `exp-31`, `exp-32` (both partly invalid)
**Camera:** `PC SHOOT FIXED`, `usb:003/008`
**Writes to the camera:** two refused `0x1016` writes (`0x500d`, `expprogram`), nothing accepted

---

## Task

`exp-31` set out to answer whether a host can choose the shutter speed. It fired one frame
successfully, and the body's screen went black immediately afterwards — the owner saw it on
the camera. That is [F038](F038-the-screen-went-dark-and-the-camera-kept-working.md)'s event,
happening for the second time, and this time with a host capture inside the same run and a
log of everything that followed.

The question this finding answers is not the shutter question. It is: **what does the body
still do once the screen goes dark?**

## Method

One capture, then ordinary reads and writes, all with the device number recorded and the
camera lock held (D024):

```
xt1-gphoto2 --capture-image-and-download --filename ...   # fires, 2.2 s
xt1-gphoto2 --set-config shutterspeed=1/500               # refused
xt1-gphoto2 --capture-image-and-download                  # refused
xt1-gphoto2 --set-config expprogram=S                     # refused, 16 minutes later
xt1-gphoto2 --capture-image-and-download                  # refused again, nothing written
```

## Results

### 1. The frame was real, and the body was healthy when it took it

```
gphoto2 exit   : 0
elapsed        : 2.2 s      (self-timer is on: 2 s of that is the timer)
counter        : 48861 -> 48862
file           : cap-a.jpg, 2,687,148 bytes, 4896x3264
EXIF           : ISO 1600, ExposureTime 0.6, ExposureProgram Aperture-priority AE,
                 BrightnessValue -8.83
```

A proper photograph of a dim room, taken by the computer, at an exposure the body chose
itself. Nothing about this frame is in question.

### 2. Then the screen went dark — and the capture engine went with it

In the same session, seconds later, without the cable being touched:

```
set shutterspeed=1/500
  -> The property 'Shutter Speed' / 0x500d was not set (0x2019: PTP Device Busy)  x2
  -> Failed to set new configuration value 1/500

capture
  -> PTP Device Busy
  -> ERROR: Could not capture image.
  -> *** Error (-110: 'I/O in progress') ***
```

Every later attempt, from 00:38 to 00:39, failed the same way and in **0.3 s** — far too
fast to have reached a shutter.

### 3. It is the freeze, not the refused write

`exp-32` opened with a control: **a plain capture, nothing written first**. It failed too.

```
capture D (control: nothing written, expprogram A)
  gphoto2 exit   : 1
  elapsed        : 10.4 s   (0.4 s of work, 10 s of my own back-off)
  counter        : 48862 -> 48862
  NO FILE
```

That is the discriminating run. A capture with **no preceding write** refuses identically,
so the refused `0x500d` write cannot be the cause — the body was already in the state that
refuses captures, because the state began when the screen went dark.

**My hypothesis of ten minutes ago — "a refused property write wedges the capture engine" —
is Disproved.** The ordering is the opposite: the freeze came first, and the refusal is a
symptom.

### 4. What still answers, and what does not

| operation | PTP code | in the frozen state |
|---|---|---|
| read the counter | `0x1015 GetDevicePropValue` | **works** — 48862, repeatedly, unchanged |
| read ISO / program / shutter | `0x1015` | **works** — `2000`, `A`, `0.6s` |
| list files, download, delete | file operations | **works** — `F038` did all four |
| **take a photograph** | `0x100E InitiateCapture` | **refused**, `0x2019` |
| **write any property** | `0x1016 SetDevicePropValue` | **refused**, `0x2019` |

So the body is not dead and it is not disconnected. It answers questions and serves files,
and it refuses to actuate or to be commanded. `F038`'s headline — *"the camera kept working"*
— is true of the **file path only**. That correction is in `F038` as of this commit.

The counter is the small mercy: three refused captures left it at **48862**. A body that
refuses to fire does not invent actuations.

### 5. Two hypotheses from the same half-hour, retracted

Both were mine, both written into a script header before the evidence arrived:

- **"In `A` the shutter is derived, so `0x500d` is refused."** Not established. The write was
  attempted on a body that had already frozen. Whether `A` refuses `0x500d` is **Unknown**
  and must be re-asked on a fresh session, before any capture.
- **"libgphoto2 writing properties during a preview explains the ISO drift."** Disproved
  separately in the `F041` amendment: the traced preview wrote `0xd38c` and `0xd207`, never
  `0x500f`.

### 6. What this means for taking photographs

The usable answer tonight is one line: **one host capture per session.**

The sequence that worked is: enumerate → capture → frame delivered → body frozen. The
sequence that fails is: capture → capture. Nothing in this project has yet seen a second
host-triggered frame after a first one without the cable being cycled.

That is a constraint on the product, not a detail. An accessory that replaces a shutter
button for a *walkaround camera* cannot be limited to one frame per re-enumeration, and
`F040` says a re-enumeration can cost an actuation from the count. Both facts point at the
same next question: whether the freeze can be cleared **without** a re-enumeration.

### 7. Amendment, 00:44 — no software step wakes it, and the preview path has gone too

Four probes, escalating, each one a real capture because anything softer reports "alive" for
a body that cannot take a photograph:

| # | step | result |
|---|---|---|
| 1 | nothing, immediately | exit 1, 0.2 s, `0x2019`, no frame |
| 2 | nothing, after **60 s** | exit 1, 0.2 s, `0x2019`, no frame |
| 3 | after `USBDEVFS_RESET` | exit 1, 0.2 s, `0x2019`, no frame |
| 4 | after `gphoto2 --reset` | exit 1, 0.2 s, `0x2019`, no frame |

The port reset is the one worth trusting, because it demonstrably happened:

```
xt1-usb-reset: 04cb:02bf at /dev/bus/usb/003/008
xt1-usb-reset: USBDEVFS_RESET issued
xt1-usb-reset: back on the bus at /dev/bus/usb/003/008
device after reset: 003/008
```

Same device number, so this is `F040`'s reset arm and not its re-enumeration arm — and
`F040`'s finding holds again: **the counter stayed at 48862** across the reset and across all
four refused probes. A body that will not fire still does not invent actuations.

**The preview path is the new information.** At 23:34 on 9 November `F042` got nine frames out
of this body while its screen was dark. At 00:44 the same request returns
`-1 Unspecified error` — a different failure from the capture's `0x2019`, and a real loss:
the body has less to offer than it had seven hours ago in what looked like the same state.

What still answers: `GetDevicePropValue`. Counter 48862, `expprogram` `A`, and ISO reading
**1600** where it read 2000 eleven minutes earlier — moving with nothing written, exactly as
`F041` §6 describes.

**What this rules out.** The freeze is not held in the PTP session (a session reset failed), not
in the USB port's state (a port reset failed), and not something that expires in a minute
(nor, from `F038`, in nine). The one recovery this project has ever seen came when the cable
was pulled at 23:31 on 9 November. **Inferred from two events: the freeze ends at a
re-enumeration or not at all.**

That is why the one-shot limit is a hardware-shaped constraint rather than a driver bug, and
why the next move belongs to hands rather than to code.

### 8. The unplug test, 00:47–00:49 — the display was the host's, the body was not

The cable came out at **00:47:28** (`usb 3-2: USB disconnect, device number 8`). With the
cable out, the owner pressed DISP/BACK, then MENU/OK, then half-pressed the shutter:

> *"it does nothing unplugged. i see the UI coming back but no answers"*
> — and, asked which of these it was: *"the display is back, but the buttons do nothing at
> all — it just sits there".*

Two facts, and they belong to different failures.

**(i) The dark screen was the host's, and that is now Confirmed.** The display returns when
the cable is pulled, which is exactly what a display handover predicts and what `F038` §5(a)
was built on. Nobody needs to explain why the screen was dark any more: the computer had it.

**(ii) The body is inert with the cable out, and that is not the handover.** No button
answered. So the unresponsiveness survived the one intervention that restored the display,
and §7's inference — *"the freeze ends at a re-enumeration or not at all"* — is now half
wrong: **pulling the cable restored the display and did not restore the camera.**

That gives the freeze a shape it did not have this morning. It is not one event:

| layer | state under the host | state with the cable out |
|---|---|---|
| display | dark (host owns it) | **back** |
| capture engine | refused `0x2019` | untestable — no controls |
| property writes | refused `0x2019` | untestable |
| property reads | answered | untestable |
| controls | nothing to press | **nothing happens** |

The first row is benign and expected in a PC SHOOT mode. The last row is the fault, and it is
the one that matters: **a replacement for the dead dials must survive a body that can stop
listening to its own buttons**, and unplugging does not fix it.

Scope limit: "no answers" is a handful of presses, not a survey. Which controls were tried and
whether the power switch does anything are not recorded — the body's own switch is the one that
has historically ended this (`F023`, `F028`), and it has not been tried here.

### 9. What the frozen state probably is — a capture that never finished

Every observation in §2–§8 fits one mechanism, and `RECOVERY.md` Step 1 names it: **a body that
believes a frame is still in progress holds its power switch and stops answering.** This
project has written that sentence for a week about the stuck-shutter fault (`F023`, `F028`),
and it describes tonight's body exactly:

| observation | reading under this mechanism |
|---|---|
| `InitiateCapture` refused `0x2019 Device Busy` | the body thinks a capture is already running |
| `0x1016` writes refused `0x2019` | the same engine, the same busy state |
| preview refused `-1` | a preview is part of that engine |
| property **reads** never blocked | reading is outside it |
| display returns on unplug, buttons still dead | the handover ended; the in-flight belief did not |
| counter stayed 48862 | the one frame was real and was counted once |

The uncomfortable detail is that **the frame was delivered** — 2,687,148 bytes, valid EXIF — and
libgphoto2 then deleted the object. From the host's side nothing is pending. From the body's
side, the capture state may never have been closed.

**Hypothesis, Inferred and testable:** the host capture left the body's capture state open, and
the body stays busy until power is removed. Four predictions, in the order they can be checked:

1. **A battery pull clears it.** That is `RECOVERY.md` Step 1, and it is the documented
   interrupt for exactly this belief. Cost: the clock and language, because the backup cell is
   failing (`D059`). If the body comes back, this hypothesis gains its first support.
2. **The counter is still 48862 afterwards.** The frame was real; a stuck state is not a
   second actuation. If it moves, this reading is wrong.
3. **A second capture in a fresh session re-freezes the body.** That would make it a property
   of host captures rather than of one unlucky frame, and it is the next experiment after
   recovery — one photograph, deliberately, to see whether the same thing happens again.
4. **Terminating the capture state explicitly prevents it.** `0x1018 TerminateOpenCapture`
   after the download, rather than at session close, or a client that does not lean on
   libgphoto2's capture wrapper at all — `F030`'s client is the natural place. This is the
   *avoid it* test, and it is the one that would turn the accessory from one-shot into usable.

One candidate trigger is worth naming and not chasing: `capturemode` reads **`Self-timer`** and
offers no other choice, so every capture here is a *timed* capture, with a window in which the
body is armed. A host that downloads and deletes inside that window is doing something no
photographer does. Changing it means writing `0xD201`, which is barred except with the owner
present (`D072`) — so it is recorded as a hypothesis, not run.

**Nothing in this section is confirmed until the battery comes out.** It is written down first
so that the result cannot be explained after the fact.

### 10. The handback arm, 01:14 — tried, refused, and the reading is the factory value

`F044` ran §9's candidate 2 end to end. Two results belong here.

**(i) Prediction 3 is Confirmed.** After a frame was delivered, the next capture in the same
session was refused in 0.2 s with `0x2019`. That is the third occurrence (`F038`, `F043` §2,
now `F044`), and one host capture per session is a measured property of this body.

**(ii) The handback could not be delivered.** `SetDevicePropValue 0xD207 <- 1` answered
`0x2019 DeviceBusy` and the read-back stayed `2`. So a body that refuses to capture also
refuses to be handed back, which moves candidate 2 from *after* the capture to *before* it —
if it is a candidate at all.

**(iii) The caveat that stops this being support for the hypothesis.** The stuck body reads
`0xD207 = 2`, with `factory = 2` in the same descriptor. Since `2` is the property's factory
value, reading `2` after a freeze is not evidence that anything was left behind. §9's
"authority never came back" mechanism therefore has **no** supporting observation yet, only
the absence of a disproof.

**(iv) The body may not need the battery.** Between the freeze and 01:18 the cable was cycled
(01:16:40 device 13, 26 s off, 01:17:08 device 14) and `0xD207` then read **`1`** — the value a
healthy body has — where it had read `2` while stuck. If a single capture now fires, the freeze
clears with a replug and `RECOVERY.md` is being too pessimistic in sending the owner for the
battery. **Unconfirmed:** the frozen body answered reads too, so a property reading is not a
capture, and this needs the one shot it would cost to check.

**(v) The write is separated from the capture.** `F045` fired `0x100E` from our own client
with no property written anywhere in the session: capture 1 `refused`, capture 2 `refused`,
`0xD207` `1` → `1`, counter `48861`. Headline: **the raw capture was not accepted**.

That refusal is a **Disproof of the probe this finding has been using.** A healthy body, at
`0xD207 = 1` with a stable counter, refuses `0x100E` with `0x2019` in 2 ms — the same answer
§2 and §7 read from the frozen body as evidence that it was still frozen. The freeze itself is
untouched: `§1`'s failure to deliver a frame through libgphoto2 is the load-bearing observation.
But "`InitiateCapture` refused" cannot separate a frozen body from a healthy one, and the
conclusions in §7 that rest on it alone are now about the host's inability to fire, not the
body's state.

## Evidence

- `protocol/usb-ptp/logs/exp-31-shutter-20261110-003731/06-capture-a.txt` — the good frame
  and its EXIF
- `.../07-write-fast.txt` — `0x500d` refused `0x2019`, twice
- `.../05-capture-b.txt` — `InitiateCapture` refused, 0.3 s
- `protocol/usb-ptp/logs/exp-32-shutter-s-20261110-003922/03-capture-d.txt` — the control:
  refuses with nothing written
- `.../06-set-prog.txt` — `expprogram=S` refused, 16 minutes after the freeze
- Owner, 10 November, looking at the body immediately after the first frame: *"after taking
  the first photo camera went to black screen"*

## Confidence

| claim | label |
|---|---|
| a host capture delivered a real 2.7 MB frame, counter +1 | **Confirmed** |
| the screen went dark immediately after that capture | **Observed** — owner, on-camera; second occurrence after `F038` |
| in that state a capture is refused `0x2019 PTP Device Busy` | **Confirmed** — four attempts, two of them with nothing written |
| in that state property writes are refused `0x2019` | **Confirmed** — `0x500d`, `expprogram` |
| in that state property reads and file operations still work | **Confirmed** — `F038`, and this run's reads |
| a refused write *causes* the busy state | **Disproved** — the control capture refused with no preceding write |
| `A` program refuses `0x500d` | **Unknown** — never asked on an unfrozen body |
| the freeze clears on its own within a minute | **Disproved** — 60 s idle, probe still refused (`exp-33`) |
| `USBDEVFS_RESET` clears the freeze | **Disproved** — reset issued, same device number, still refused |
| a session-level reset clears the freeze | **Disproved** — `--reset` exit 0, probe still refused |
| the preview path survives the freeze | **Disproved at 00:44** — `-1 Unspecified error`, though `F042` got frames at 23:34 on 9 Nov |
| the only known recovery is a re-enumeration | **Disproved** — pulling the cable restored the display and left the body inert (§8) |
| the dark screen is the display handover | **Confirmed** — the display returns when the cable is pulled (`F038` §5(a)) |
| the body answers its own controls with the cable out | **Disproved** — DISP/BACK, MENU/OK, half-press: nothing (§8) |
| the two failures are one event | **Disproved** — the cable separates them; only the display recovers |
| the frozen body believes a capture is still in flight | **Inferred** — fits every observation; predicted consequences in §9 |
| a second capture in a fresh session re-freezes the body | **Confirmed** — three occurrences, the third at 01:14 (`F044`) |
| `D207 <- 1` can be written while the body is stuck | **Disproved** — `0x2019`, read-back unchanged (`F044` §4) |
| a refused `0x100E` means the body is frozen | **Disproved** — a healthy body refuses it identically (`F045`) |
| the stuck body is left holding USB authority | **Not established** — it reads `2`, which is also the factory value |
| a battery pull clears the frozen state | **Unknown** — documented as the interrupt for this belief, not yet tried here |
| the two black-screen events are the same failure | **Inferred** — same trigger, same signature, 26 hours apart |

## Limitations

- **One capture is one sample.** The freeze followed a host capture twice (`F038`, here), but
  the interval between the frame arriving and the screen going dark is not measured — the
  owner looked over and saw it dark.
- The shutter question `exp-31` was built to answer was **not answered**. Both arms were run
  against a frozen body, so the run is INVALID for shutter control and must be repeated from
  a fresh session with the writes made *before* the capture.
- The frozen state has been observed through libgphoto2's error codes only. Whether the body
  is refusing `0x100E` at the PTP layer or failing lower down is not distinguished; the
  purpose-built client (`F030`) could tell, and is not built for capture.
- Nobody has watched the body's own shutter button in the frozen state — it might still fire
  locally, which would make the freeze a *tether* fault rather than a camera fault and would
  change the accessory design.

## Next action

1. **Re-ask the shutter question on an unfrozen body, writes first.** From a fresh
   enumeration: `expprogram=S`, then `shutterspeed=1/500`, read both back, and only then one
   capture. If the writes are accepted the shutter question is open again; if they are
   refused `0x2019` on an unfrozen body, the property is refused regardless of program and
   that is a different finding. This is `exp-31` rewritten with the order reversed.
2. ~~**Try to clear the freeze without a re-enumeration.**~~ **Done at 00:44 — none of them
   work.** Idle, a port reset and a session reset all leave the capture refused (§7). What
   remains is the cable and the owner's hands, which is the next item, not a software
   problem to keep attacking.
3. **Ask the owner to press the body's own shutter button while frozen** — the cheapest
   question with the largest design consequence, and it needs no cable work beyond unplugging
   to prove the handover arm of `F038` at the same time.
