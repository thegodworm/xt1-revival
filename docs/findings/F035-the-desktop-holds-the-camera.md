# F035 — The firmware was never touched, and the desktop has been holding the camera's session the whole time

**Date:** 9 November 2026, 10:41–10:50 CET
**Camera:** on the bus in normal mode (`04cb:02bf`), Bus 003 Device 003, from 10:39:32
**Writes to the camera:** none. No PTP session opened by this project in this run, no
property written, no release triggered, no file read, no card operation, firmware untouched.
**Host state changed:** the desktop's `gvfsd-gphoto2` mount worker was killed, releasing
the camera's USB interface. Nothing was written to the camera to do this.

---

## Task

The owner asked directly, after new symptoms appeared: *"did you touch the firmware, in
pc shoot fixed when I shoot now it also layer each user widget on top of each other, and
when powering off it doesnt. battery removal since this morning is the only thing
shuting down the camera"*.

Three questions, and they need different kinds of answer:

1. **Was the camera's firmware modified by this project?** An audit question.
2. **Why will the camera not power off?** A diagnosis question.
3. **Why is the display drawing over itself?** Also a diagnosis question.

## Hypothesis

On (1), expected **no** — `D029` bars every write-side service command and the guard was
tested refusing them against the live camera. But the owner asked a direct question about
their own property, so the answer needed re-deriving from evidence rather than citing
`F023`. Repeating a prior conclusion is not the same as checking it.

On (2) and (3), no hypothesis worth the name going in. The standing candidate was that
`PC SHOOT FIXED` keeps the body in tethered mode even when the cable is out.

## Method

Read-only, on the host, with one exception noted below.

- `journalctl -k --boot=all`, every boot available (24 Oct onwards), for the firmware
  version the camera announces in its own USB device descriptor.
- A fresh audit of every command this project has ever issued, extracted from the
  surviving logs rather than from the prior finding's prose.
- `ps`, `/proc/<pid>/fd`, `/run/user/1000/gvfs/`, `udevadm info` for what holds the
  camera's USB interface.
- The one non-read-only act: `pkill -x gvfsd-gphoto2`, to release the interface. This
  terminates a desktop mount helper on the host. It sends nothing to the camera.

## Results

### 1. The firmware was not touched — 53 independent confirmations

The Linux kernel records the firmware revision from the camera's own USB device
descriptor at every enumeration, in `bcdDevice`. It does this without any session being
opened, without libgphoto2, and without anything this project runs.

Every normal-mode enumeration on record, 24 October to 9 November:

```
53 × idVendor=04cb, idProduct=02bf, bcdDevice= 5.52
 4 × idVendor=04cb, idProduct=ff80, bcdDevice= 1.00     <- service personality
```

**Fifty-three enumerations, one value, no exceptions** — including 10:39:32 today, six
minutes before this was read. The four `1.00` readings are the service personality's own
descriptor version, a different interface declaring itself, not a camera firmware version.

This is the strongest class of evidence available here, for the same reason `F012`'s
serial match and `F013`'s boot-ROM hash were: **there is no inference step.** A number is
read and compared against itself over time.

### 2. Every command ever sent, re-derived from the logs

Service mode (`protocol/jig/logs/*.log`, `command:` line of every guard invocation):

```
12  info
 3  ping
 3  cfgdata read 0xf7 -s 1
 3  cfgdata dump -o <path>
 2  bootrom -o <path>
 1  syslog -o <path>
 1  syslog
```

Every property write ever issued over PTP:

```
 6  --set-config iso=320
 5  --set-config prioritymode=USB
 2  --set-config iso=640
```

Zero `--upload`, `--delete`, `--delete-all-files`, `--mkdir`, `--rmdir`. Zero
`xe2 firmware`. Zero `cfgdata save`. Zero `cfgdata write`. The only matches for those
strings anywhere in the repo are the guard's own `BARRED (D029)` declarations, libgphoto2
reference source, and documentation text.

**Limit, stated rather than discovered later:** this audit covers the logs that survive.
`F023` already recorded that one session's command logs — the 5 November look-settings
run — did not survive that run being cancelled. That session wrote film simulation,
highlight, shadow, colour, sharpness, NR, DR and WB. None of those is a firmware
operation, and all eight were wiped by the camera's own factory reset on the 6th, which
was confirmed from the camera afterwards.

### 3. The host-side contributor nobody had looked at

Measured at 10:41, four minutes after the camera enumerated, with no agent running and no
experiment in flight:

```
/usr/libexec/gvfsd-gphoto2 --spawner ...        pid 5269
    /proc/5269/fd/13 -> /dev/bus/usb/003/003    <- holding the camera's interface

/run/user/1000/gvfs/gphoto2:host=04cb_USB_PTP_Camera_59333130303415111953B03021E39A
    <- the camera, mounted
```

`udevadm` shows why:

```
GPHOTO2_DRIVER=PTP
ID_GPHOTO2=1          set by /usr/lib/udev/rules.d/60-libgphoto2-6t64.rules
```

Pop!_OS runs `gvfs-gphoto2-volume-monitor`, which mounts anything carrying that marker.
Mounting spawns `gvfsd-gphoto2`, which **opens a PTP session and holds USB interface 0
for as long as the camera stays plugged in.**

This is not new behaviour — it is `D012`, recorded on 4 November as the cause of
`Could not claim the USB device`. What is new is the realisation of what it means in a
tethered mode:

> **In the `PC SHOOT` modes the camera hands authority to whichever host owns the
> session. On this machine the desktop takes that authority within about a second of the
> cable going in, never releases it, and is not a tethering client.**

So the camera has been under the control of something that will never drive it. Every
time the owner has plugged the camera in while it was in `PC SHOOT FIXED` — which it has
been since the 4th, apart from the `MTP(PTP)` interval found in `F030` — the desktop has
been the tethering host.

**Released.** `pkill -x gvfsd-gphoto2`, then watched for 30 seconds at 5-second
intervals: it did not respawn, the mount is gone, and nothing holds the interface. The
camera is on the bus and unclaimed as this is written.

`pkill -x` rather than `pkill -f` deliberately: `pkill -f` has killed this project's own
shell twice (Experiment 2, and again while building the camera lock).

### 4. What this does *not* explain, said plainly

**The power switch.** The owner reports battery removal has been the only shutdown since
this morning. The camera was **off the bus from 00:36:14 to 10:39:32** — 10 hours in
which no host held it, and the symptom was present. So a held host session is **not
sufficient** to explain it on its own.

What survives is the narrower claim, and it is the owner's own source that supplies it:
`PC SHOOT FIXED` keeps the body in tethered mode *even when the device is disconnected*
(`F018`, quoting the guide the owner supplied). A body that believes it is tethered, with
no host to release it, accounts for an ignored power switch whether or not the cable is
in. That makes the mode the suspect and the desktop's grab an aggravator, not the cause.
**Inferred.** The premise is from a guide covering the X-T2/3/4, not this body, and it
has been labelled Inferred since `F018`.

**The display drawing over itself.** No mechanism. I am not going to supply one. The
honest position is that it is a symptom with a cheap discriminator attached: does it
happen in `MTP(PTP)` as well as in `PC SHOOT FIXED`? Mode-dependent points at tethered
state; mode-independent points deeper.

### 5. One thing that was self-inflicted, for the record

The disconnect pattern in the kernel log:

```
00:22:43  00:26:12  00:27:33  00:29:49  00:31:44  00:31:54  00:32:32
00:34:56  00:35:13  00:35:21  00:36:04  00:36:14
```

Twelve disconnects in fourteen minutes. That window is the Experiment 7 re-arm loop,
which repeatedly opened and closed sessions and ran a `USBDEVFS_RESET`. `F034`'s open
question 3 — *why does the body keep leaving the bus with `AUTO POWER OFF` off* — is at
least partly answered by this: **a good part of that churn was the instrument, not the
camera.** Today's enumeration has held from 10:39:32 with no disconnect at all, across
the kill of the desktop's hold.

Not a full answer: the 00:06:53 and 20:47 drops have no session churn behind them. But
the question is smaller than it looked.

## Evidence

- `journalctl -k --boot=all` — 53 `bcdDevice= 5.52` enumerations, 24 Oct – 9 Nov
- `/proc/5269/fd/13 -> /dev/bus/usb/003/003`, captured before the kill
- `/run/user/1000/gvfs/gphoto2:host=04cb_USB_PTP_Camera_5933...`
- `udevadm info -q property` → `ID_GPHOTO2=1`, `GPHOTO2_DRIVER=PTP`
- `grep -h '^command:' protocol/jig/logs/*.log` — the service-command census above
- `tools/80-fujifilm-no-automount.rules` — `udevadm verify`: Success 1, Fail 0

## Confidence

| claim | label |
|---|---|
| firmware is unmodified; the camera has announced 5.52 at all 53 enumerations | **Confirmed** |
| no firmware-write command has ever been issued (surviving logs) | **Confirmed** |
| the desktop auto-mounts the X-T1 and holds its USB interface and PTP session | **Confirmed** — measured, with no experiment running |
| in a `PC SHOOT` mode that hold makes the desktop the tethering host | **Inferred** — the mechanism is documented behaviour, not measured on this body |
| a held host session is *not* sufficient to explain the power switch | **Observed** — the symptom persisted across 10 hours off the bus |
| `PC SHOOT FIXED` keeping the body tethered while unplugged explains it | **Inferred** — premise is an X-T2/3/4 guide, flagged since F018 |
| the display drawing over itself | **Unknown** — no mechanism offered |
| part of the 00:22–00:36 bus churn was our own re-arm loop | **Observed** |

## Limitations

- The audit sees surviving logs only; one 5 November session's logs are known lost.
- `bcdDevice` would not reveal a firmware modification that deliberately preserved the
  version field. Nothing in the record suggests one, and no write command was ever sent,
  so this is a completeness note rather than a live doubt.
- The `no-automount` rule is syntax-verified but **not installed** — that needs the
  owner's `sudo`, and so its effect is unverified.
- Whether releasing the desktop's hold changes the power-switch behaviour is untested.
  It needs the owner to try the switch; it cannot be measured from here.

## Next action

1. **Owner: try the power switch now.** Nothing holds the camera for the first time in a
   tethered-mode session. Either answer is informative and it costs one flick.
2. **Owner: hand the mode back — `PC CONNECTION MODE` → `MTP(PTP)`.** This is the
   standing remedy for a body stuck believing it is tethered, and in that mode the card
   mounts on the computer, which restores photo review and delete (the two dead rear
   buttons).
3. **Owner: install `tools/80-fujifilm-no-automount.rules`** so the desktop stops taking
   authority the instant the cable goes in. One `sudo` line, in the file's header.
4. Ask whether the display glitch occurs in `MTP(PTP)` too. That is the discriminator and
   it needs no equipment.
