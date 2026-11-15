# Experiment 3 — ISO write, 2026-11-15T14:24:23-05:00

Target ISO: 1600

## Observations
- **ISO reported before the write:** 1600
- **iso flagged READONLY by the camera:** yes
- **ISO on camera display, before:** 1600
- **single-session write returned:** success
- **ISO on camera display, after:** yes
- **ISO re-read in a fresh session:** 1600
- **EXIF ISO of the frame taken after the write:** see 05-exif-iso.txt
- **ISO after unplug/replug:** 1600
- **ISO on camera display, after reconnect:** 1600

## Verdict

Pick ONE, per docs/EXPERIMENTS.md Experiment 3:

- [ ] **Confirmed** — write succeeded, display changed, EXIF matched, survived reconnect
- [ ] **Confirmed, with constraint** — all of the above but reverts on disconnect;
      objective #1 is solved *while tethered*, which makes the deliverable
      'camera plus attached controller' rather than 'repaired camera'
- [ ] **Disproved for this interface** — write reported success, display/EXIF unchanged
- [ ] **Disproved** — write refused. Record the PTP response code, then:
      Experiment 5 (packet capture) and raw PTP to 0xD02A (FUJI_ExposureIndex),
      which gphoto2 does not expose. Not a dead end.
- [ ] **Invocation failed** — the prioritymode handover did not take, so the
      write was never made under host authority. NOT a verdict on the camera (D008).

Then write it up in docs/findings/F004-iso-write.md and update
protocol/usb-ptp/capability-matrix.md.
