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

- [x] **Experiment 0 answered** — dials report fixed ISO / single-frame DRIVE → `F003`,
      `D005`. Zero-hardware Auto-ISO route **Disproved**
- [x] Correct our own `--list-config` methodology error before it poisoned the matrix
      → `F002 §5`, `D006`
- [x] Research the newly-discovered stuck Av mode → `F002 §6`, `F003 §4`, `D007`
- [x] Establish the correct write sequencing (one session, handover first) → `F002 §4b`,
      `D008`
- [x] Write the ISO-write experiment script → `tools/exp-03-iso-write.sh`
      *(interactive, dry-run default documented, restores the starting value)*

### Needs the camera

- [ ] 🖐 **Experiment 0b** — Fn-button ISO assignment + `Q`-menu ISO tile. The last two
      cheap zero-hardware levers; either one would retire objective #1 outright
- [ ] 🖐 **Experiment 1** — set PC connection mode to `PC SHOOT FIXED`, plug in
- [ ] **Experiment 1** — detect, summary, abilities (agent runs the script)
- [ ] **Experiment 2** — does the camera support `0x902B`? raw `GetDeviceInfo`,
      per-property `GetSet` flags; then fill the matrix
- [ ] 🖐 **Experiment 3** — ISO write, verified on display + EXIF + after reconnect.
      *Script ready. After `D005` this is the experiment objective #1 depends on*
- [ ] 🖐 **Experiment 3b** — shutter-speed write (`0xD219`), for the stuck Av mode.
      New, per `D007`; same structure as Experiment 3
- [ ] 🖐 **Experiment 4** — DRIVE write, verified behaviourally. Demoted to last by `D007`
- [ ] **Experiment 5** — debug-log / packet capture, only if a write is refused
- [ ] Phase 1 verdict + go/no-go recommendation for the ESP32 build

### Open question with the owner

- [ ] 🖐 Exact ISO number the dead dial reports (tells us which contact pattern it is
      decoding) — `F003` *Limitations* 1
- [ ] 🖐 Whether the shutter-speed dial is dead, stuck, or merely at `A` — `F003`
      *Limitations* 2. Currently **Inferred**, which is not good enough to build on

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
