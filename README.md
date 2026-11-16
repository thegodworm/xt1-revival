# XT1 Revival

Open-source hardware and software for restoring usability to a Fujifilm X-T1 whose
upper-left control assembly (ISO dial, DRIVE dial) has a damaged conductive layer.

**Firmware policy:** stock firmware only. No flashing on this body — see
[`docs/SAFETY.md`](docs/SAFETY.md) and [D029](DECISIONS.md).

---

## Start here — pick your document

This repo has three entry points for three different readers. They are **derived** from the
findings; where a synthesis and a finding disagree, the finding wins ([D048](DECISIONS.md)).

| You are | Read | It gives you |
|---|---|---|
| **the owner, with a misbehaving camera right now** | **[`docs/RECOVERY.md`](docs/RECOVERY.md)** | how to put the camera back to normal, in order. **Start at Step 0a — power.** Mostly rear buttons; two steps use the USB cable; never service mode. |
| **anyone — the owner, a newcomer, a non-engineer** | **[`docs/OVERVIEW.md`](docs/OVERVIEW.md)** | what is broken, what works today, what is still unknown. Plain language, no jargon. |
| **a technical reader** | **[`docs/RESEARCH.md`](docs/RESEARCH.md)** | the whole investigation with its reasoning and measurements, synthesised |
| **an agent working on this** | **[`docs/AGENT-GUIDE.md`](docs/AGENT-GUIDE.md)** | the rules, the traps, the tooling invariants, the session checklist. Read it **before** touching anything. |
| **anyone driving the camera from this computer** | **[`host/python/README.md`](host/python/README.md)** | the control bridge: commands, the eight write outcomes, the exit codes the experiment scripts branch on |

| **anyone wanting a film look, or a settings backup** | **[`recipes/README.md`](recipes/README.md)** | the recipe schema, the two fields of the directive's own example that cannot be applied, and why `recipe capture` is this body's only settings backup |

Primary sources, authoritative over all five: [`docs/findings/`](docs/findings/)
(F001–F084), [`DECISIONS.md`](DECISIONS.md) (D001–D077),
[`docs/EXPERIMENTS.md`](docs/EXPERIMENTS.md),
[`protocol/usb-ptp/capability-matrix.md`](protocol/usb-ptp/capability-matrix.md).

## The question Phase 1 had to answer

> Can ISO and DRIVE mode be set remotely on an X-T1 running stock firmware, in a way the
> camera actually honours — given that both are absolute-position mechanical dials on the
> damaged plate?

**Answered for ISO: yes.** Everything downstream is gated on the remaining row.

| Question | Status | Evidence |
|---|---|---|
| **Has the camera's firmware been modified by this project?** | **No — Confirmed, by 53 independent readings.** The kernel records the firmware revision from the camera's own USB descriptor at every enumeration: **53 normal-mode enumerations from 24 Oct to 9 Nov, every one `bcdDevice= 5.52`**, no exceptions. No firmware-write command was ever issued; a census of every service command and every property write is in the finding. `cfgdata save`, `cfgdata write` and `xe2 firmware` are barred and were tested refusing against the live body | [F035](docs/findings/F035-the-desktop-holds-the-camera.md), [F023](docs/findings/F023-double-actuation-and-the-full-write-audit.md), [D029](DECISIONS.md) |
| **Who is the tethering host when the cable goes in?** | **The desktop, not us — Confirmed and unmeasured until now.** `gvfsd-gphoto2` was found holding `/dev/bus/usb/003/003` with an open session four minutes after enumeration, nothing of ours running. In a `PC SHOOT` mode the camera hands authority to whoever owns the session, so it has been under the control of a service that never drives it. Released; permanent fix is a one-line udev rule, **not yet installed** | [F035](docs/findings/F035-the-desktop-holds-the-camera.md), [D073](DECISIONS.md), [D012](DECISIONS.md) |
| Does the camera expose a controllable property set at all? | **Confirmed** — 168 properties, but only in `PC SHOOT FIXED` | [F004](docs/findings/F004-usb-enumeration-mtp-mode.md), [F005](docs/findings/F005-iso-write-confirmed.md) |
| **Can ISO be written and honoured?** | **Confirmed** — EXIF-verified on two frames | [F005](docs/findings/F005-iso-write-confirmed.md) |
| Does a host-written ISO survive the session ending? | **No** — by design, the controller must stay attached | [F005](docs/findings/F005-iso-write-confirmed.md) |
| Shutter speed, exposure mode, the whole film-recipe surface? | **Confirmed writable** — the stuck-Av fault does not apply when tethered | [F005](docs/findings/F005-iso-write-confirmed.md) |
| Can a film recipe be stored, applied and verified? | **Built and tested without the camera; unverified against it.** Two of the directive's §6 example fields cannot be applied to this body — one refused by design, one not a value this camera has | [F027](docs/findings/F027-film-recipe-layer.md), [D062](DECISIONS.md), [D063](DECISIONS.md) |
| Can DRIVE be written? | **Unknown — the camera still has not been asked, but the thing that can ask it now exists.** All 10 "refusals" were libgphoto2 aborting before `0x1016` was sent; no gphoto2 route can ask. A purpose-built PTP client is **built, 175 tests, transport confirmed live** — and unrun, because `0xD201` is absent from the `MTP(PTP)` profile the body is currently in | [F020](docs/findings/F020-drive-refusal-was-host-side.md), [F021](docs/findings/F021-no-cli-route-can-ask-the-camera-about-drive.md), [F030](docs/findings/F030-direct-ptp-client.md), [D049](DECISIONS.md), [D051](DECISIONS.md) |
| Which connection mode is the body in? | **`PC SHOOT FIXED` — now CONFIRMED from the camera**, 168 properties against `MTP(PTP)`'s 4, measured 9 Nov 00:02. The owner's 8 Nov menu change is verified rather than taken on report. All three queued measurements are unblocked and need only the cable | [F032](docs/findings/F032-no-actuations-across-the-whole-fault.md), [F031](docs/findings/F031-the-owner-cleared-the-fault.md), [F029](docs/findings/F029-the-body-is-in-mtp-mode-and-the-card-is-empty.md) |
| Why does the body fire twice? | **Unknown — and the camera recorded no exposures at all.** Its own actuation count reads **48859 on 6 Nov 23:18 and 48859 now** — monotonic, reset-proof, bracketing every reported occurrence: **zero actuations in 49 hours.** Either the "two shoots" were never exposures (pointing at a **startup/initialisation fault**, new on the list) or stranded captures go uncounted. Not separated; the separating test is named. Stuck release stays Disproved; **interval-timer shooting is now argued strongly against** — it predicts real exposures and there were none. **UPDATE 9 Nov 00:27 — the control PASSED and then broke its own premise.** One host capture took the count **48859 → 48860** and delivered a real 568 KB frame, so the counter is **not frozen**. But five minutes later it read **48859** again, across a bus reset — so **monotonicity is withdrawn**, and a static count no longer proves no frames were taken. The headline now rests on `F033`'s mechanical gate (a shut release cannot expose), not on the counter | [F034](docs/findings/F034-the-counter-lost-an-increment.md), [F033](docs/findings/F033-release-gated-not-blockaded.md), [F032](docs/findings/F032-no-actuations-across-the-whole-fault.md), [F031](docs/findings/F031-the-owner-cleared-the-fault.md), [D071](DECISIONS.md), [D070](DECISIONS.md) |
| Do the dead dials report a usable position? | **Disproved** — no zero-hardware fix | [F003](docs/findings/F003-dial-positions.md), [D005](DECISIONS.md) |
| **Does the camera's own shutter button honour a host-written ISO?** | **Unknown — 5 runs, no valid answer.** Decides walkaround camera vs tethered rig. **Run 5 (9 Nov 00:24) is the first where the ISO write actually landed** (`640`, read back in-session) — so the question was genuinely put to the camera for the first time. It then left the bus ~3 min into a 15-min window, before any press. The write is no longer the obstacle; **bus stability is** | [F034](docs/findings/F034-the-counter-lost-an-increment.md), [F015](docs/findings/F015-release-inhibited-on-all-paths.md), [F018](docs/findings/F018-connection-modes-and-first-session-writes.md) |
| Is there a service interface, and is the calibration data safe? | **Confirmed** / **captured** | [F009](docs/findings/F009-jig-mode-confirmed.md), [F012](docs/findings/F012-calibration-data-captured.md) |
| Firmware: architecture and load base? | **Confirmed** — ARM32, base `0x0193ffb8` | [F013](docs/findings/F013-bootrom-captured-arm32-confirmed.md), [F014](docs/findings/F014-main-module-load-base-solved.md) |
| How many controls are dead? | **Five, in three locations** — +album/delete (rear-left), 7 Nov. Weakens [D011](DECISIONS.md)'s solder-bridge route | [F022](docs/findings/F022-wider-damage-map-and-the-disconnect-state.md) |
| Can playback/delete be replaced? | **Advertised in both modes**, download exercised, and deletion **proved on tether storage 9 Nov** (`0x100B` traced and accepted, one nominated frame). Card deletion still untested. Card is reachable as a volume in `MTP(PTP)` today | [F022](docs/findings/F022-wider-damage-map-and-the-disconnect-state.md) §1, [F039](docs/findings/F039-deleteobject-works-and-the-trace-proves-it.md) |
| What state does the camera land in after a disconnect? | **Toy Camera, and at whatever ISO automatic picks** — owner-observed. **The "random ISO" is explained**: the body is on automatic ISO in program `A`, so the meter chooses per scene (`F041` §6). No fault there. Accessory failure mode is *silently wrong pictures*; now a design requirement | [F022](docs/findings/F022-wider-damage-map-and-the-disconnect-state.md), [D052](DECISIONS.md) |
| Is release/shooting mode stored state, or a bare dial read? | **Observed: stored.** Three distinct values on a body whose DRIVE dial is dead — retires [D010](DECISIONS.md)'s "nothing to write to" worry | [F022](docs/findings/F022-wider-damage-map-and-the-disconnect-state.md) §3 |

**Milestones 00 and 01 are closed.** The ESP32 build is recommended
([D018](DECISIONS.md)) with the product shape still open on the bolded row above.

## Layout

The large per-body binaries sit *beside* this repo rather than inside it, so that no
`.gitignore` rule is the only thing keeping them out of a commit ([D040](DECISIONS.md)).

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

Ghidra is at `/opt/ghidra`, with `ghidra` and `ghidra-headless` on PATH — see
[`reverse-engineering/ghidra/README.md`](reverse-engineering/ghidra/README.md).

Inside the repo:

```
docs/              OVERVIEW · RECOVERY · RESEARCH · AGENT-GUIDE · EXPERIMENTS · SAFETY
docs/findings/     F001-F084, each in the directive's section-8 reporting format
protocol/usb-ptp/  capability matrix, PTP property notes, libgphoto2 reference source
protocol/jig/      service-protocol logs and the calibration dump's hash
protocol/wifi/     Fujifilm Camera Remote notes (not started)
host/python/       the control bridge (Milestone 02, first increment built — F025)
apps/xt1-shoot-desk/  browser shoot desk for PC SHOOT FIXED — fun; not a backup tool
esp32/             controller firmware (Milestone 03, not started)
reverse-engineering/  static firmware analysis — read-only workstream
hardware/pcb/      board documentation: shot list, photo index, parts table (F086)
tools/             reproducible experiment scripts and analysis tools
logs/              raw per-run evidence, including runs that produced retracted verdicts
```

## Running the experiments

```bash
source tools/xt1-env.sh     # puts a rootless gphoto2 on PATH
xt1-gphoto2 --auto-detect   # NEVER bare `gphoto2` — see D047
```

`xt1-env.sh` exists because `gphoto2` could not be installed system-wide (no passwordless
sudo on this host — [F001](docs/findings/F001-host-environment.md),
[D001](DECISIONS.md)). `xt1-gphoto2` pins the USB port and refuses to run with no Fujifilm
device present; bare `gphoto2` will send your session to any USB stick with a `DCIM`
folder and answer convincingly ([D047](DECISIONS.md)).

## Conventions

Every technical claim carries one of five labels. This is not decoration — the project's
failure mode is believing a setting is controllable because it appeared in a property
listing, and libgphoto2 **fabricates** 60 such properties for every Fuji body
([D006](DECISIONS.md)).

- **Confirmed** — directly verified, reproducible, evidence attached.
- **Observed** — seen once or in one configuration; not yet reproduced.
- **Inferred** — follows from other evidence but not directly tested.
- **Unknown** — open question, named next step.
- **Disproved** — tested and false. Just as valuable as Confirmed; record it.

A verdict additionally has to survive four guards before it is printed — see
[`docs/AGENT-GUIDE.md`](docs/AGENT-GUIDE.md) §1 and
[`docs/RESEARCH.md`](docs/RESEARCH.md) §6, which is the log of what happened before those
guards existed.

New findings go in `docs/findings/` as `F0NN-slug.md` using
[`docs/FINDINGS_TEMPLATE.md`](docs/FINDINGS_TEMPLATE.md).
