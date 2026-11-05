# F009 — Experiment 13: the X-T1 enters Fujifilm's service ("jig") mode

- **Date:** 2026-11-05
- **Milestone:** 07 (read-only research), unblocks the D030 staged gate
- **Status:** **RUN** — observed on the physical camera. **Nothing was written.** No PTP
  session was opened, no `ff80` command was run, no protocol was spoken. The host ran
  `lsusb` and read the USB descriptor; the descriptor read did not even succeed in
  opening the device.
- **Artifacts:** `protocol/usb-ptp/logs/exp-13-jigmode-20261105-195851/`
  (`run.log`, `series.csv`, `VERDICT.txt`, `jigmode-descriptor.txt`),
  `tools/exp-13-jigmode-probe.sh`, `tools/60-fujifilm-jig.rules`
- **Headline:** **CONFIRMED.** Holding Shutter + Up at power-on makes this body
  enumerate as `04cb:ff80` — a vendor-specific USB personality, not its PTP one. A
  Fujifilm service interface is reachable on **stock firmware**, on **this camera**,
  first attempt. The read-only calibration backup, the boot-ROM dump and native debug
  logging all become reachable; so does the recovery path that D029 is blocked on.

## Task

Experiment 13, the first step of the staged gate in D030: determine whether this X-T1
implements the service-mode entry sequence that `tiredboffin/fffw` documents, **without
running any tool against the camera**. The question was purely "does a different USB
device appear on the bus".

Board approval, 2026-11-05 18:57: *Experiment 13 — now, I'm at the camera*; read-only
`ff80` commands **"None yet — report what jig mode says and stop"**; udev rule to be
installed by the operator; no flashing (D029 accepted).

## Hypothesis

Expected **Unknown, leaning negative on the first attempt**. Two reasons for the hedge:

1. The only public attempt on an X-T1 ([fujimod#12](https://github.com/justjake/fujimod/issues/12))
   used this exact combination and saw nothing — though on an already-bricked body, so
   its null was uninformative either way (F008 §7).
2. `fffw`'s own supported-model list for the boot-ROM command names the X-T1, but the
   list is about what the *command* handles once connected, not a guarantee that the
   *entry sequence* is the same on every body. Button combinations for vendor service
   modes are undocumented and routinely differ per model and per firmware.

The hold duration was the specific worry — nobody has documented how long the buttons
must be held.

## Method

`tools/exp-13-jigmode-probe.sh 1500`, started 19:58:51. One `lsusb` call every 2
seconds, parsed three ways: normal PTP id `04cb:02bf`, service id `04cb:ff80`, and
**any other** `04cb:` product id — the third case exists because the service personality
might not be `ff80` on this body, and looking only for `ff80` would have missed it.

The script breaks out of its loop the moment `ff80` appears, specifically so that a
confirmation does not sit there inviting a follow-on command without a second approval.

Operator (the board) performed the physical sequence: camera off, USB still connected,
power on holding the shutter button and the rear four-way **Up**.

## Results

```
19:58:52  camera on the bus in NORMAL ptp mode (04cb:02bf) — not jig mode
19:59:36  no Fujifilm device on the bus (camera off, or in a non-enumerating state)
19:59:44  >>> JIG MODE DETECTED — 04cb:ff80 is on the bus.
          Bus 003 Device 014: ID 04cb:ff80 Fuji Photo Film Co., Ltd
```

**53 seconds from probe start. First attempt. No retries, no fresh battery needed.**

The series shows the full transition rather than a bare sighting: 22 consecutive samples
with the camera present in normal PTP mode, then 5 samples with nothing on the bus (the
power-off), then `ff80`. So the device that appeared is the same camera coming back under
a different identity, not an unrelated device arriving.

### The pre-sighting matters as much as the sighting

Normal PTP mode was observed **immediately before** the attempt. That removes the failure
mode that would have made a null unreadable and that has dogged this camera all day
(F006/F007): cable, port, battery and enumeration were all demonstrably working within
the same minute. Had the result been negative, it would have been a *meaningful* negative.

### The USB descriptor corroborates it independently

From `jigmode-descriptor.txt` — read from the kernel's cached descriptors, since `lsusb`
reported `Couldn't open device` for want of permissions (the gap `tools/60-fujifilm-jig.rules`
closes):

| | |
|---|---|
| `idVendor` / `idProduct` | `0x04cb` / `0xff80` |
| `bInterfaceClass` | **255 — Vendor Specific Class** |
| `bInterfaceSubClass` / `bInterfaceProtocol` | **33 / 255** |
| `iManufacturer` / `iProduct` / `iSerial` | **0 / 0 / 0** — no string descriptors at all |
| Endpoints | EP1 OUT bulk 512B · EP2 IN bulk 512B · EP3 IN interrupt 8B |
| Speed | 480 Mbit/s (high speed) · self-powered · MaxPower 50 mA |

Three things worth drawing out:

- **It is not PTP wearing a different product id.** PTP over USB (PIMA 15740) requires
  interface class 6 / subclass 1 / protocol 1. This interface is `255/33/255`. The camera
  has switched to a genuinely different, vendor-defined protocol stack — which is the
  whole claim of a service mode, and it is visible in the descriptor without speaking a
  single word to the device.
- **Bulk OUT + bulk IN + interrupt IN is a command/response/event transport.** That is
  the shape a diagnostics protocol needs and the shape `fffw`'s `ff80` transport expects.
- **No string descriptors whatsoever.** A consumer-facing personality identifies itself;
  this one does not even say "FUJIFILM". Consistent with an interface intended for a
  service jig that already knows what it is talking to.

### Limitation on the descriptor comparison

This camera's **normal-mode** descriptor has never been captured, so the PTP-side
`6/1/1` figure above is from the USB still-image class specification, not from a
measurement of this body. Capturing it is free and read-only and should be done next
time the camera is in PTP mode, purely so the contrast is evidence rather than citation.

## Evidence

- `protocol/usb-ptp/logs/exp-13-jigmode-20261105-195851/run.log` — timestamped
- `.../series.csv` — 27 samples, the complete PTP → absent → jig transition
- `.../VERDICT.txt` — machine-written verdict, produced before this prose
- `.../jigmode-descriptor.txt` — full `lsusb -v` output
- `lsusb -d 04cb:ff80` reproduced by hand after the script exited: still present

## Confidence

**Confirmed.** Directly observed on the physical camera, by a read-only method, with the
device still on the bus and re-observable by hand afterwards. Corroborated by a second
independent signal (the vendor-specific descriptor) that cannot be produced by the
camera's normal personality.

This is the strongest-grade result this project has produced, and it is worth saying why
it deserves that grade when three earlier verdicts had to be retracted: there is no
inference step. Earlier failures came from reading a downstream observation as evidence
about an upstream action (D019, D023, D027). Here the observation *is* the claim — a
device either enumerates or it does not, and `lsusb` is not a proxy for it.

## Limitations

1. **Nothing has spoken to the interface.** That the device enumerates does not establish
   that `fffw` can talk to it, that the command set matches, or that `cfgdata dump`
   works on this model — the X-T1 is not in that command's tested-model list. Enumeration
   is necessary, not sufficient.
2. **Permissions are not yet in place.** `lsusb` could not open the device. Any tool will
   need the udev rule or root.
3. **Hold duration is still undocumented.** It worked first time; how much margin there
   was is unknown. Not worth measuring unless a retry ever fails.
4. **How to leave jig mode is untested.** Presumably a power cycle. Unverified, and worth
   confirming before a session where it matters.
5. **Stability unknown.** The body has been dropping off the bus all day in PTP mode.
   Whether the service personality is more or less stable is untested, and it bears on
   whether a multi-megabyte dump can complete in one pass.

## Next action

Stop here, as instructed. Report the enumeration and request the step-2 approval
separately — per D030 the probe approval deliberately does not cover running `ff80`.

When step 2 is granted, in this order:

1. Operator installs `tools/60-fujifilm-jig.rules` (one `sudo install` + `udevadm
   control --reload-rules`); re-enter jig mode so the rule applies at enumeration.
2. `ff80 info` / `ping` — cheapest possible proof the transport works at all.
3. `ff80 cfgdata dump` — the calibration backup, first substantive read (D031), still
   describable only as *an unverified copy*, never as a restore point.
4. `ff80 bootrom -o` and `ff80 syslog -o` — read-only extras.

Barred throughout (D029): `cfgdata write`, `cfgdata save`, `ram write`, `rtc write`,
`xe2 firmware`.
