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
- [x] Record camera firmware version — **5.52 confirmed from the camera** → `F004`
- [x] Record camera serial → `F004`

**Milestone 00 is complete.**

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

### Done with the camera

- [x] 🖐 **Experiment 0b** — Fn-button ISO + `Q`-menu ISO tile: **both Disproved** →
      `F003`, `D010`. Shutter-speed dial confirmed dead
- [x] **Experiment 1** — detected, identified, firmware + serial captured → `F004`
- [x] **Experiment 2 (`MTP(PTP)`)** — 4 properties, no capture. Decided nothing about
      ISO, and correctly produced **no verdict** → `F004`, `D009`
- [x] **Experiment 2 (`PC SHOOT FIXED`)** — 168 properties, image capture present,
      `0x902B` still absent → `F005`, `D013`
- [x] 🖐 **Experiment 3 — ISO write. CONFIRMED.** Written over USB PTP and honoured by
      the camera's metering: frames exposed at ISO 400 and ISO 200, both in EXIF →
      `F005`, `D015`. **Objective #1 has a working route**
- [x] **Experiment 3b** — shutter speed writable via `0x500D` and honoured in EXIF
      (1/80, 1/500). Exposure program writable `M`/`A`, so the stuck-Av state does not
      constrain the tethered path → `F005`
- [x] 🖐 **Experiment 4** — DRIVE write: **Disproved.** `0xD201` is flagged read-write but
      enumerates exactly one legal value and refuses all six attempts → `F005`, `D014`
- [x] Unplanned, same session: remote shutter release, Auto-ISO over PTP (which `D005`
      had disproved *via the menu*), and all 8 film-recipe parameters → `F005`
- [x] **Experiment 5** — retired for ISO; no refusal left to diagnose
- [x] Phase 1 verdict + go/no-go for the ESP32 build → **go**, `D018`
- [x] Audit `F005`'s prose against its own logs; fixed two false-success claims → `D019`

### Needs the camera — next session

- [ ] 🖐 **Experiment 7 — does the camera's own shutter button honour a host-written
      ISO?** *The most important experiment left.* One shutter press. Decides whether
      this becomes a normally usable camera or a tethered studio rig → `F005`
      *Limitations* 1–3
- [ ] Enumerate `GetDevicePropDesc` on `0xD01C` to learn the noise-reduction scale
      before any recipe code is written — `D019`
- [ ] Verify / redo the unverified post-experiment restore (`F005 §11`); the camera's
      image settings are probably still in the experiment's state
- [ ] Explain the unprompted ISO `6400` → `1600` transition — `F005 §9`, still **Unknown**
- [ ] Probe `0x900C`, `0x900D`, `0x901D` — three unidentified vendor opcodes

### Open question with the owner

- [x] 🖐 Exact ISO number the dead dial reports — **6400**
- [x] 🖐 Whether the shutter-speed dial is dead — **dead**, display stays at `A`.
      Was `Inferred`, now **Observed**

## Blocked on a decision, not on work

- [ ] Hire a dedicated USB/PTP specialist agent — separate approval; not requested yet
- [ ] Wi-Fi / Camera Remote protocol workstream — in roadmap, not approved
- [ ] Firmware RE workstream (read-only, static) — in roadmap, not approved

## Unblocked by Experiment 3, awaiting the board's go-ahead

The gate on these was "a confirmed writable channel". That gate is now passed.

- Milestone 02 Python bridge — **unblocked.** The property surface it wraps is known
  rather than hypothesised
- Milestone 03 ESP32 prototype — **unblocked** in principle; hardware selection and any
  purchase is a separate board approval (`D018`)
- Milestone 06 film recipes — **unblocked earlier than planned**: all 8 parameters are
  host-writable. Gated only on the `0xD01C` scale question above
- Milestones 04, 05, 07 — see `ROADMAP.md`

## Convenience item for the user

- [ ] 🖐 `sudo apt install gphoto2 libgphoto2-dev tshark` — replaces the `D001`
      workaround and unblocks `usbmon` capture. Not blocking Experiments 0–4.
