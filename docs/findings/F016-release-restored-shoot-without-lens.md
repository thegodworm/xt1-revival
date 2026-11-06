# F016 — The release inhibit was `SHOOT WITHOUT LENS = OFF`. Confirmed, and cleared.

**Date:** 2026-11-06 · **Experiments:** 15 / 16 / 7 · **Agent:** Lhan (01/02/06)
**Camera touched:** yes — PTP reads, attempted ISO property writes, one body-triggered
capture. Nothing flashed, no jig-mode command used.

---

## Task

[F015](F015-release-inhibited-on-all-paths.md) established that the X-T1 refused to
release on **every** path — five attempts, `shuttercounter` unmoved at 48849, while
reads, ISO writes and live preview all worked. It named one leading candidate
(`SHOOT WITHOUT LENS = OFF`, restored by the camera's factory reset, with a fully manual
adapted lens mounted) and one live alternative (a wedged tethering sub-state left by a
tether killed mid-window), and gave the discriminator: a cold boot clears the wedge but
not a menu setting.

Settle which, and establish whether Experiment 7 is runnable.

## Hypothesis

F015's prediction, recorded before the test: `SHOOT WITHOUT LENS` would be found `OFF`,
and setting it `ON` would restore the release. Stated as **Inferred**, explicitly not
Confirmed, because the firmware search that would have corroborated it returned nothing
and that absence was shown to carry zero information (F015 §"The leading hypothesis").

## Method

1. Operator checked the menu and reported its prior state.
2. Operator set it `ON`, set `MOUNT ADAPTOR SETTING` → focal length, power-cycled, left
   the camera in `PC SHOOT FIXED`.
3. Operator pressed the **camera's own** shutter button with a tethered session open.
4. The delivered frame's EXIF was read independently, after the fact, from the file on
   disk — not taken from the capture tool's own report.

## Results

### The hypothesis was right, and the prior state is Confirmed from the operator

`SHOOT WITHOUT LENS` was **`OFF`**. The operator set it `ON`. The release then worked on
the first press.

That is the discriminator F015 asked for, and it answers in favour of the menu
hypothesis over the wedged-session one: a power-cycle alone had already happened earlier
in the day without clearing the inhibit, whereas changing this one setting cleared it
immediately.

### The frame is real, and it carries two things beyond the release

```
Model             : X-T1
Software          : Digital Camera X-T1 Ver5.52
ISO               : 1600
ExposureTime      : 1/250
FocalLength       : 50.0 mm
LensModel         : <empty>
DateTimeOriginal  : 2026:11:06 22:59:27
size              : 620135 bytes
```

`protocol/usb-ptp/logs/exp-07-bodypress-20261106-110248/body-press.jpg`

- **620 KB of real image data from a body-triggered release, delivered to the host.**
  So the release fires *and* the frame reaches the tether. F015's inhibit is cleared.
- **`FocalLength: 50.0 mm`** — the `MOUNT ADAPTOR SETTING` change also took effect.
  Before today this field was absent. EXIF now records a focal length for the manual
  lens, which makes frames from this body self-describing.
- **`LensModel` empty** — expected and correct for a lens with no electronic contacts,
  per the operator's own explanation on 5 November. Consistent, not a fault.

### But this frame is a control, not Experiment 7

The ISO in it is **1600 — the camera's own value, not a host-written one.** In the same
session, every property write was refused:

```
$ xt1-gphoto2 --set-config iso=320 --get-config iso --capture-image-and-download
The property 'ISO Speed' / 0x500f was not set (0x2019: PTP Device Busy)
The property 'ISO Speed' / 0x500f was not set (0x2019: PTP Device Busy)
Failed to set new configuration value 320 for configuration entry iso.
Label: ISO Speed
Current: 1600            <- the camera's value, unchanged
...
PTP Device Busy
ERROR: Could not capture image.
```

`protocol/usb-ptp/logs/exp-07-host-control-20261106-110129/capture.txt`

Experiment 7 asks whether a **body-triggered** frame honours a **host-written** ISO. No
host-written ISO was in effect, so this frame cannot answer it. It is a control that
proves the release and the delivery path, and that is all it is claimed to be.

**Experiment 7 therefore remains unresolved.** Two of its three obstacles are now gone —
the release works, and delivery works. The third, the write blockade, is the only one
left.

### The write blockade is the remaining obstacle, and it is intermittent

| time | ISO property write |
|---|---|
| earlier 2026-11-06 | **worked** — wrote 320, read back 320, three times (F015) |
| 11:01 | **refused** — `0x2019 PTP Device Busy`, twice in one invocation |

Reads answered instantly and correctly throughout, including the full 21-entry ISO
enumeration, which only appears in a tethering profile. So the link, the session, the
mode gate and the property layer were all alive while writes specifically were refused.
This is the same intermittent blockade recorded in
[F007](F007-write-blockade-and-retraction.md) on 5 November, where it **lifted by itself
at the moment the camera re-enumerated on the bus** (device 010 → 011).

`tools/xt1-usb-reset.py` was written to test that remedy host-side via `USBDEVFS_RESET`
— a bus-level re-enumeration, the same electrical event as a cable re-seat, sending no
PTP command. **It has not been run.** The camera left the bus before it could be, and it
is untested.

### A side observation that affects evidence, not the camera

`DateTimeOriginal` reads **22:59** for a frame captured at **11:02** host time. The
camera's clock is wrong by ~12 hours — consistent with the date/time prompt the operator
confirmed seeing on power-on (the drained-backup-cell signature), answered with the
wrong AM/PM. Harmless to the camera; it means **EXIF timestamps from this body are not
usable for correlating frames with host logs** until the clock is reset. Recorded so a
future session does not try to align them.

## Evidence

| artifact | what it shows |
|---|---|
| `logs/exp-07-bodypress-20261106-110248/body-press.jpg` | 620 KB body-triggered frame, EXIF above |
| `logs/exp-07-host-control-20261106-110129/capture.txt` | writes refused `0x2019`, reads fine |
| `logs/exp-16-release-unblock-20261106-104902/RETRACTED.txt` | the invalid verdict and why |
| operator answers, 09:57 | `SHOOT WITHOUT LENS` was `OFF`; date/time prompt seen |

## Confidence

- **Confirmed:** `SHOOT WITHOUT LENS` was `OFF`; the body release now fires and delivers
  a frame to the host; the mount-adaptor focal length now reaches EXIF. All three are
  observations with no inference step — a 620 KB file with the camera's own model and
  firmware string in it either exists or does not.
- **Observed:** setting it `ON` is what cleared the inhibit. One trial, one variable
  changed by a human, no repeat with it set back to `OFF` — and I am not proposing one,
  since re-inhibiting a working camera to prove a point is a poor trade.
- **Confirmed:** the write blockade was in effect at 11:01, from the camera's own
  `0x2019` responses.
- **Unknown:** what causes the write blockade, and whether a host-side USB reset clears
  it. The F007 correlation is a single coincidence in time, which is a lead, not a
  mechanism.
- **Unresolved:** Experiment 7 itself.

## Consequences

**The factory reset is fully accounted for, and it was not us.** The operator confirmed
the camera prompted for date and time on power-on — the drained-backup-cell signature,
benign on a body this age, especially after the battery has been out. That was the
discriminator offered against the alternative that our service-mode work caused it. The
alternative is not merely unsupported now; the cause is positively identified. The
`cfgdata` re-dump comparison against `sha256 0a72d65b…c3ee1` is no longer needed to
settle attribution — it remains available as a cheap integrity check if ever wanted.

**F015's cost is worth naming.** Its central conclusion — the inhibit was real, on every
path, and the body button was not the variable — stands and was correct. It is why the
operator was not sent back to press a button five more times against a camera that could
not fire.

## Limitations

- One trial of the menu change, by a human, unrepeated.
- `capturemode` = `Self-timer` with `capturedelay` = `0.000s` is still unexplained
  (F015), and D043 keeps DRIVE at Unknown.
- Nothing here advances objective #1 beyond where F005 left it. ISO remains writable in
  principle and verified in EXIF on 5 November; what is unproven is whether that written
  value survives to a **body-triggered** frame.

## Next action

Experiment 7, which is now one obstacle from runnable. In order, cheapest first:

1. **Host-side, nobody present:** camera on the bus in `PC SHOOT FIXED` → attempt an ISO
   write. If it lands, go straight to step 3.
2. **If writes are refused:** run `tools/xt1-usb-reset.py` and re-test. This is the first
   real test of the F007 re-enumeration remedy, and it needs no operator at the cable.
   A reset that does not help is informative — it moves the blockade off the
   wedged-session hypothesis.
3. **Operator, one press:** with a host-written ISO verified in the *same* session,
   press the body shutter. The frame's EXIF ISO answers Experiment 7 and with it the
   product's shape — walkaround camera versus tethered rig.

Per D045, step 3's verdict is gated on the write having landed *and* on the invocation
having reached the camera. Per D042, the shutter counter is the witness to an actuation,
not anyone's report of a press.
