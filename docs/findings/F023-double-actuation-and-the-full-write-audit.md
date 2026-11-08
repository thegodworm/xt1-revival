# F023 — Everything this project ever wrote to the camera, and four causes for a double release

**Date:** 2026-11-08 · **Experiment:** none (complete log audit; Experiment 20 built but
not run) · **Agent:** Lhan (01/06)
**Camera touched:** nothing. The camera was off the bus in both personalities for the
whole session (`lsusb` for `04cb`, 01:41, empty).

---

## Task

The owner reported a fault and asked a direct question:

> I still have a problem of the camera shooting twice, with the last shoot pending on
> black screen, turning off doesnt turn off the camera. **did you write something to it?**
> do I need to put it on service mode or hope its on pc so you can put her at original
> state? — 2026-11-07 22:06

Two jobs, in this order:

1. Answer the question from the record rather than from recollection: produce the
   complete, auditable list of everything this project has ever written to the body, and
   state plainly whether any of it can account for the fault.
2. Produce a route to a diagnosis that does not depend on anyone guessing.

## Hypothesis

Going in: that the write audit would be clean, and that the fault would most likely trace
to the camera having been left in a tethered connection mode.

The first held. **The second was too confident** — four mechanisms fit the owner's three
symptoms, they have different remedies, and one of them is hardware. Recorded before the
measurement so the ranking cannot be reconstructed after the fact.

## Method

Grep every committed log directory for every write ever issued, by both channels:

```
grep -rhoE "set-config[= ][a-z]+=[^ '\"]*"  protocol/usb-ptp/logs/ logs/
grep -h  -iE "command:"                     protocol/jig/logs/*.log
```

Plus a direct check of the one jig command that writes: read tag `0xf7` back.

## Results

### 1. The complete write record. **Confirmed, from the logs.**

**PTP channel** — every property write ever issued to this body, all occurrences:

| value written | times | outcome |
|---|---|---|
| `iso=320` | 11 | landed or camera-refused, per session |
| `iso=500` | 1 | landed, **restored to 25600, restore verified by read-back** |
| `prioritymode=USB` | 9 | mostly refused; not a precondition for an ISO write (F007) |
| `shutterspeed=1/125`, `1/15` | 3 | landed; restore verified (F007) |
| `capturemode=` Single/Continuous/Burst/Mirror-up/1/2/3 | 10 | **host-rejected — never left this computer** (F020) |
| `capture=on` | 3 | release trigger, not a setting |

Plus the Nov-5 image-look writes documented in F005 — film simulation, highlight, shadow,
colour, sharpness, NR, DR, WB. **Their command logs did not survive that session's
cancellation**, so unlike the rows above I cannot produce argv for them; F005 is the only
record. They were all superseded by the camera's own factory reset on 6 November, verified
from the camera afterwards (film simulation `PROVIA/Standard`, white balance `Automatic`).

**Nothing in that list touches the release behaviour.** The ten `capturemode` attempts —
the only writes that were *aimed* at the drive mode — were rejected by libgphoto2 against
its own cached enumeration and never reached the camera, which F020 established from raw
protocol traces of two sessions 22 hours apart. The camera has never been asked to change
its drive mode.

**Jig (service) channel** — every command ever sent, with its count:

```
12  info                    read
 3  ping                    read
 3  cfgdata dump            read  (4.1 MiB, the calibration backup)
 3  cfgdata read 0xf7 -s 1  read
 2  bootrom                 writes one byte to config RAM at 0xf7, restores it
 2  syslog                  writes one byte to config RAM at 0xf7, restores it
```

`cfgdata save` and `cfgdata write` — the two commands that could commit anything to
NVRAM — were **never invoked**, and `ff80-guard.sh` was tested refusing them against the
live camera on 6 November.

### 2. The one byte that was written is back to zero. **Confirmed, measured three times.**

`bootrom` and `syslog` each set config-RAM tag `0xf7` to open the debug read path, and
restore it afterwards. That claim was previously sourced to the tool's author. It is now
measured on this body, by reading the tag back directly:

| time | after | `cfg [0xf7]` |
|---|---|---|
| 02:59:38 | nothing | `0x00` |
| 02:59:57 | both `bootrom` runs | `0x00` |
| 03:01:11 | first `syslog` run | `0x00` |

Three reads, before, between and after. The flag is not latched, and it was volatile RAM
in any case.

### 3. So the answer to the question is: yes, and none of it can do this. **Confirmed.**

Writes were made — ISO, shutter speed, image-look parameters, one byte of debug RAM. All
were volatile, all were restored or superseded, none addressed the release or the drive
mode, and no firmware was ever written. **Nothing in the record is a candidate cause.**

That is not the same as "nothing we did contributed", and §5 is the part that does not
flatter this project.

### 4. Four mechanisms fit the symptoms. **All Inferred; none tested.**

The owner's three symptoms — two actuations from one press, the second frame unfinished on
a black screen, the power switch ignored — are each produced by all four of these:

**(a) The repaired shutter button's contact is bouncing or sticking.** The directive's
opening paragraph records that this button *has already been physically repaired*. A
contact that does not cleanly open gives one press → two actuations, leaves the body
believing the button is still held (so the last frame never finalises), and keeps the
camera awake against the power switch. **One cause, all three symptoms, and the only
candidate that explains the power switch without extra assumptions.** It also survives the
owner's own strongest datum: it persists across a battery change.

**(b) The body is in a two-frame DRIVE state.** `ADV_MULTI_EXPO` and `BKT` are both strings
in this camera's 5.52 image (F008). Multiple exposure *is* two frames with the first held
on screen awaiting confirmation. The DRIVE dial is dead, so the owner cannot leave it, and
F020 established we cannot change it from the host either.

**(c) `LONG EXPOSURE NR`.** On a long exposure the camera takes a second dark frame of
matching duration, then blocks on subtraction behind a black screen, ignoring controls
including the power switch. Textbook match. Plausible here because the shutter-speed dial
reports only `A`, so exposure time is whatever the body meters — and ISO was observed at
**25600** on 7 November, in an enumeration that now runs `100 … 51200`, so the ISO in
force between sessions is not under anyone's control.

**(d) The body is stranded in a tethered connection mode.** See §5.

### 5. We left the camera in the mode its own documentation says not to leave it in. **Observed.**

The guide the owner supplied on 6 November says, of the tether-shooting modes:

> once you set your camera to them and connect to the computer, your computer takes
> control of the camera, and the camera will no longer function in the normal way while
> you are tethering. Because of this, you do not want to leave your camera in a tethering
> connection mode once you are finished. Put your camera back to USB card reader mode so
> that it acts and functions normally.

and, of `FIXED` specifically, that **the camera remains in tethered mode even after the
device is disconnected**, and that frames are saved **only to the tethered device, never
to the card.**

F018 recorded the second half of that — as §2, framed entirely as a *future product-shape*
problem for the accessory. It did not draw the immediate conclusion sitting next to it:
that the body had been left in `PC SHOOT FIXED` across every disconnect for four days, and
that in that mode **a frame taken with no host attached has nowhere to go.** A withheld
frame on a black screen is what that looks like from the back of the camera.

This is not a write. It is a setting we asked the owner to make, for good reasons, and then
never asked them to unmake. The fact was in hand and only the design implication was taken
from it.

### 6. The backup cell no longer holds. **Confirmed — second independent occurrence.**

The clock and language have now been lost twice across battery removals: 6 November
(F016, where the owner confirmed the date/time prompt) and 7 November. Two occurrences
make this a property of the camera rather than an event.

Consequence, and it matters more than the inconvenience: **any battery removal on this body
reverts set-up state.** That includes `SHOOT WITHOUT LENS`, whose default `OFF` inhibits the
release outright on a manual lens and cost a full session to diagnose on 6 November (F016).
Any recovery procedure for this camera has to restore those three settings explicitly.

I am **not** attributing the reset to service mode. The owner entered service mode *and*
changed the battery; the battery alone is sufficient and is the established mechanism from
F016. No discriminator was run, so no attribution is claimed.

## Evidence

- `protocol/jig/logs/*.log` — 24 invocations, each with argv, device line and exit code
- `protocol/jig/logs/20261106-0259{38,57}-cfgdata-read.log`, `20261106-030111-cfgdata-read.log`
  — the three `0xf7` read-backs
- `protocol/usb-ptp/logs/NOT-A-RESULT-exp19-smoketest-20261107-213257/` — the most recent
  camera contact, 21:32 on 7 November, **26 minutes after the fault was first reported**;
  ISO 500 written and restored to 25600 with the restore verified; shutter counter 48859
  unchanged, so nothing was photographed
- `docs/findings/F020-drive-refusal-was-host-side.md` — the ten `capturemode` attempts
- `docs/findings/F018-connection-modes-and-first-session-writes.md` §2 — the fact that was
  in hand
- `tools/exp-20-double-actuation.sh` — built this session, not run

## Confidence

| claim | label |
|---|---|
| The complete write list above is complete | **Confirmed** — exhaustive grep of every committed log |
| No write reached the drive mode | **Confirmed** (F020, raw traces) |
| Config-RAM tag `0xf7` is `0x00` | **Confirmed** — read back three times |
| No firmware was written | **Confirmed** — guard refusals tested on the live body |
| Nothing written can cause the fault | **Observed** — nothing written addresses release behaviour |
| Any one of (a)–(d) is the cause | **Inferred**, each; untested |
| (a) is the strongest of the four | **Inferred** — one mechanism covering three symptoms |
| The body was left in a mode its documentation warns against | **Observed** |
| The backup cell no longer holds | **Confirmed** — two occurrences |

## Limitations

- **Nothing was measured this session.** The camera was absent; every statement about the
  fault is a reading of symptoms reported in prose.
- The fault's timeline is only as good as the reports. It was first described at 22:02 on
  7 November; the last camera contact before that was 00:21 the same day. What happened in
  between is unobserved.
- The Nov-5 image-look writes have no surviving command log. F005's account of them is
  uncorroborated by argv.
- (b) cannot currently be tested or corrected from the host at all: F020/F021 closed every
  route to `0xD201` short of new code.
- Whether the owner's two actuations are one press or two is **not established**. Every
  report of the fault is in prose. That is precisely the gap Experiment 20 exists to close.

## Next action

1. **Recover the body first, before diagnosing it.** Battery out to clear the held frame,
   then `PC CONNECTION MODE` → `MTP(PTP)`, which is the mode the camera is documented to
   behave normally in. This is also the mode in which the SD card mounts as storage, so it
   restores playback and delete — the two dead rear buttons from F022 §3.
2. **`SHOOTING MENU RESET`, not `SET-UP RESET`.** The shooting reset clears filter and
   shooting state, which is the plausible remedy for (b). `SET-UP RESET` additionally
   reverts `SHOOT WITHOUT LENS` to `OFF` and stops the release working at all (F016) — the
   exact failure that cost 6 November a session.
3. **Experiment 20** to decide between (a) and (b)/(c) by measurement:
   actuations-per-button-press against actuations-per-host-trigger. `button 2, host 1` is
   hardware at the button and excludes every camera-side cause at once.
4. **Service mode is not the route to any of this, and should not be used for it.** The
   only jig commands that alter stored state are `cfgdata write` / `cfgdata save`, both
   barred under D029 because they commit to calibration NVRAM — the one thing on this
   camera nobody can replace. A settings fault is not a reason to go near them.
