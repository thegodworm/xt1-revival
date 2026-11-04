# Tasks

Phase 1 = Milestones 00 + 01. Approved workstreams: repo scaffold, Experiment 0,
USB/PTP investigation. Wi-Fi and firmware RE are in the roadmap, not started.

Legend: `[x]` done · `[~]` in progress · `[ ]` not started · `[🖐]` needs the user's hands

## Milestone 00 — initialization

- [x] Create repo with the directive's directory structure
- [x] Commit `PROJECT_DIRECTIVE.md` verbatim
- [x] `README.md`, `ROADMAP.md`, `TASKS.md`, `DECISIONS.md`
- [x] Findings template enforcing the section-8 format and confidence labels
      → `docs/FINDINGS_TEMPLATE.md`
- [x] Safety rules → `docs/SAFETY.md`
- [x] Record host and OS facts → `F001`
- [x] Working gphoto2 on this host (rootless workaround) → `F001`, `tools/xt1-env.sh`
- [ ] 🖐 Record camera firmware version — needs the camera (Experiment 1 captures it)
- [ ] 🖐 Record camera serial — same

## Milestone 01 — camera communication discovery

### Done without the camera

- [x] Establish X-T1 support level in libgphoto2 → `F002`
- [x] Identify the exact config keys for ISO, DRIVE and host handover → `F002`
- [x] Find the dial-authority override mechanism (`prioritymode`) → `F002`, `D003`
- [x] Write experiment protocols → `docs/EXPERIMENTS.md`
- [x] Write the discovery script → `tools/exp-01-02-discover.sh`
- [x] Open the capability matrix → `protocol/usb-ptp/capability-matrix.md`

### Needs the camera

- [ ] 🖐 **Experiment 0** — what position do the dead dials report? → `F003`
      *Highest value per minute spent. Can retire objective #1.*
- [ ] 🖐 **Experiment 1** — set PC connection mode to USB tether, plug in
- [ ] **Experiment 1** — detect, summary, abilities (agent runs the script)
- [ ] **Experiment 2** — full property enumeration; fill the matrix
- [ ] 🖐 **Experiment 3** — ISO write, verified on display + EXIF + after reconnect
- [ ] 🖐 **Experiment 4** — DRIVE write, verified behaviourally
- [ ] **Experiment 5** — debug-log / packet capture, only if a write is refused
- [ ] Phase 1 verdict + go/no-go recommendation for the ESP32 build

## Blocked on a decision, not on work

- [ ] Hire a dedicated USB/PTP specialist agent — separate approval; not requested yet
- [ ] Wi-Fi / Camera Remote protocol workstream — in roadmap, not approved
- [ ] Firmware RE workstream (read-only, static) — in roadmap, not approved

## Deferred by design

- Milestone 02 Python bridge — waits on a confirmed writable channel
- Milestone 03 ESP32 prototype — waits on the same, per the directive's own rule
- Milestones 04–07 — see `ROADMAP.md`

## Convenience item for the user

- [ ] 🖐 `sudo apt install gphoto2 libgphoto2-dev tshark` — replaces the `D001`
      workaround and unblocks `usbmon` capture. Not blocking Experiments 0–4.
