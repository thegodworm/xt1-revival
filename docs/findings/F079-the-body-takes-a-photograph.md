# F079 — The body takes a photograph: one actuation, one RAW+JPEG pair, EXIF intact

- **Date:** 2026-11-15 23:45 (local)
- **Milestone:** 02 (body health) / verifies `F078`'s refusal left the camera whole
- **Status:** Confirmed. The body fires, records and delivers a frame.
- **Headline:** After the refused 5.59 update, the body actuated **exactly once**, wrote a
  **RAW+JPEG pair** (4896×3264, 16.0 MP) and delivered both over USB, with the JPEG's own
  `Software` tag reading **`Digital Camera X-T1 Ver5.52`** — a third, independent source for the
  version, from inside the image rather than from the USB descriptor or the PTP DeviceInfo.

## 1. The measurement (Observed)

| | |
|---|---|
| profile | `PC SHOOT FIXED` — **168** properties, `0x100E` advertised |
| shutter counter | **48896 → 48897**, delta **1** |
| objects written | `DSCF0001.raf` + `DSCF0002.jpg` — **RAW+JPEG both**, on store `10000001` |
| JPEG | 4,896 × 3,264, 16.0 MP, 3,593,483 B, last two bytes `ff d9` (complete) |
| RAF | magic `FUJIFILMCCD-RAW`, 33,352,192 B, same 4896 × 3264 |
| `Software` (JPEG EXIF) | **`Digital Camera X-T1 Ver5.52`** |
| `ISO` / exposure | 4000 / 3.1 s, `FNumber` **undef** (no lens fitted) |
| `DateTimeOriginal` | `2014:01:06 22:33:16` |
| thumbnail | 4,108 B, extracted and inspected: **not black** — a wall corner, a vertical edge and a bright strip at the right. Recorded as an observation, not a measurement |

Log: `protocol/usb-ptp/logs/frame-health-20261115-234519/` (`01-probe`, `02-counter-before`,
`03-capture`, `04-counter-after`). The frame is delivered but not committed: `*.jpg` is already
ignored, and `*.raf` now is too — a 32 MB blob is evidence, not source.

## 2. What this establishes (Confirmed)

- **The capture chain is intact end to end:** shutter → sensor → image pipeline → card store →
  USB download. The counter moves by exactly one, so it was one actuation, not a double.
- **The version is now confirmed from three independent places**, all `5.52`: USB `bcdDevice`,
  PTP `DeviceInfo`, and the bitmap's own EXIF `Software`. `F051`'s open question — whether the
  version we write into `0x208` is the version the body reports — now has a third witness for the
  *baseline*, which is what a patched container will be compared against.
- **The body is set to RAW+JPEG**, which is the owner's stated requirement ("always at max
  quality + raw"). Any repoint must leave this setting untouched; this is the pre-change baseline
  that would prove it.

## 3. What it does not establish

- **The drive dial.** This frame says nothing about it; the dial is the object of the project and
  is still dead.
- **The clock.** `2014:01:06` is the body's RTC having lost its setting — an observation, not a
  fault, and it means EXIF timestamps cannot be used to date future runs. Recorded so that a later
  reader does not mistake it for a capture-time anomaly.
- **Lens metering.** No lens was fitted (`FNumber undef`), so aperture/exposure metering is not
  exercised.

## 4. The first attempt, and why it failed (Recorded negative)

Before the mode change the body was in `MTP(PTP)`: **4** properties, `0x100E InitiateCapture` not
advertised, `shuttercounter` returning `-1`, capture returning `-6 Unsupported operation`. That is
the `F004` mode gate, not a body fault; logged with a verdict in
`protocol/usb-ptp/logs/frame-health-20261115-234323/` rather than left as a bare failure.

A bare `0x100E` sent later through `xt1-ptp.py capture`, bypassing libgphoto2 entirely, was
refused **`0x2002 GeneralError` in 1 ms** (`protocol/usb-ptp/logs/card-frame-20261115-234716/`).
So the missing operation is **enforced** by the body, not merely absent from its advertised list —
which closes the last host-side route to a card-writing capture in `MTP(PTP)`.

## 5. Next action

1. Return `PC CONNECTION MODE` to `MTP(PTP)` (`D053`), so the body writes to the card again.
2. Stage and run `controls/5.59-field-fixed` (`75e70028…`) with the **power state recorded** — the
   rung that decides whether `K` is the gate or a signature sits behind it (`F078` §5).
