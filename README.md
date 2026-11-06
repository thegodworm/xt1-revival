# XT1 Revival

Open-source hardware and software for restoring usability to a Fujifilm X-T1 whose
upper-left control assembly (ISO dial, DRIVE dial) has a damaged conductive layer.

**Status:** Phase 1 — camera communication discovery. Nothing built yet; we are
establishing whether the dead controls can be replaced electronically at all.

**Firmware policy:** stock firmware only. No flashing. See [`docs/SAFETY.md`](docs/SAFETY.md).

## The one question Phase 1 answers

> Can ISO and DRIVE mode be set remotely on an X-T1 running stock firmware, in a way
> the camera actually honours — given that both are absolute-position mechanical dials
> on the damaged plate?

Everything downstream (ESP32 controller, film recipes, custom firmware) is gated on
that answer.

## Current state of the answer

| Question | Status | Evidence |
|---|---|---|
| Does libgphoto2 know the X-T1? | **Confirmed** | [F002](docs/findings/F002-libgphoto2-xt1-support.md) |
| Does its driver claim config + capture support? | **Confirmed** | [F002](docs/findings/F002-libgphoto2-xt1-support.md) |
| Is there a documented host-takes-control mechanism? | **Confirmed in source** | [F002](docs/findings/F002-libgphoto2-xt1-support.md) — `prioritymode = USB` |
| Does *this* camera advertise those properties? | **Unknown** | needs Experiment 1 |
| Can ISO be written and does it stick? | **Unknown** | needs Experiment 3 |
| Can DRIVE be written and does it stick? | **Unknown** | needs Experiment 4 |
| Do the dead dials report a usable position? | **Unknown** | needs Experiment 0 |

## Layout

This repo is one directory inside the project root. The large per-body binaries sit
*beside* it rather than inside it, so that no `.gitignore` rule is the only thing
keeping them out of a commit (D040).

```
~/Projects/XT1-Revival/
├── xt1-revival/      ← this repo
├── calibration/      cfgdata-*.bin — this camera's adjustment data. Irreplaceable:
│                     nobody, Fujifilm included, can re-issue it (D031, F012)
├── ghidra-projects/  XT1.gpr + XT1.rep — open with `ghidra`
├── tools ->          symlink to ~/.local/xt1-tools: the rootless gphoto2 prefix,
│                     the fffw clone, its venv (D035 — do not move without a sweep)
└── IDEA.md           where this started
```

Ghidra itself is at `/opt/ghidra`, with `ghidra` and `ghidra-headless` on PATH — see
[`reverse-engineering/ghidra/README.md`](reverse-engineering/ghidra/README.md).

Inside the repo:

```
docs/findings/     numbered findings, each in the section-8 reporting format
docs/             conventions, safety rules, experiment protocols
protocol/usb-ptp/ capability matrix, PTP property notes
protocol/wifi/    Fujifilm Camera Remote protocol notes
protocol/captures/ packet captures (gitignored if large)
host/python/      the control bridge (Milestone 02, not started)
esp32/            controller firmware (Milestone 03, not started)
reverse-engineering/ static firmware analysis (read-only workstream)
tools/            reproducible experiment scripts
```

## Running the experiments

```bash
source tools/xt1-env.sh     # puts a rootless gphoto2 on PATH
xt1-gphoto2 --auto-detect
```

`tools/xt1-env.sh` exists because `gphoto2` could not be installed system-wide
(no passwordless sudo on this host). See [F001](docs/findings/F001-host-environment.md).

## Conventions

Every technical claim carries one of five labels. This is not decoration — the
project's failure mode is believing a setting is controllable because it appeared in
a property listing.

- **Confirmed** — directly verified, reproducible, evidence attached.
- **Observed** — seen once or in one configuration; not yet reproduced.
- **Inferred** — follows from other evidence but not directly tested.
- **Unknown** — open question, named next step.
- **Disproved** — tested and false. Just as valuable as Confirmed; record it.

New findings go in `docs/findings/` as `F0NN-slug.md` using
[`docs/FINDINGS_TEMPLATE.md`](docs/FINDINGS_TEMPLATE.md).
