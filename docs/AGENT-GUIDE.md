# XT1 Revival — agent operating guide

**For: an agent picking this project up.** Not for the owner — the human-facing documents
are [`OVERVIEW.md`](OVERVIEW.md) (plain language) and [`RESEARCH.md`](RESEARCH.md)
(technical synthesis). Do not send the owner here, and do not answer the owner *from* here:
this file is procedure, not findings.

Read in this order, then stop and plan:

1. **this file**, all of it — it is short on purpose
2. [`RESEARCH.md`](RESEARCH.md) §6 **the error record**, before anything else in that file
3. [`../DECISIONS.md`](../DECISIONS.md) — newest first; D042–D050 are the live tripwires
4. the findings you actually need, from `RESEARCH.md` §8's index

---

## 1. The one rule

**This project's failure mode is not being wrong. It is producing a confident verdict a
measurement could not support.** Three verdicts have been retracted and seven claims
corrected in four days (`RESEARCH.md` §6). Every one of the three retractions had the same
shape: *a downstream observation read as evidence about an upstream action that never
happened.*

So before printing any verdict, answer all six in writing:

| | Guard |
|---|---|
| Did the invocation **reach the camera**? Name the property it read back, or the PTP code the camera itself raised. | **D045** |
| Did the **action under test land**? A refused write means `INVALID`, which is **not** `NEGATIVE`. | **D023** |
| Does the **observed value match the requested** one? Presence is not agreement; mismatch is a third outcome. | **D019** |
| Does the observation **postdate the perturbation**, and by enough time? | **D027** |
| If it failed — **which machine refused?** Attribute to the camera only on a response code the camera raised (`0x2019`, `0x200a`, …). gphoto2's `Failed to set new configuration value …` names neither machine, and on `capturemode` it means libgphoto2 never sent the write at all. | **D049** |
| If the result depends on `PC CONNECTION MODE`, is the mode **recorded in the log**? Pass it as a required argument — an unrecorded mode makes otherwise-good evidence inadmissible. | **D050**, D009 |

For a release specifically: **`shuttercounter` is the independent witness.** "I pressed it"
is an attempt; a counter increment is an actuation (**D021**, **D042**).

`INVALID` is a first-class outcome. Print it. It has saved this project twice.

## 2. Hard limits — not negotiable without the owner

| | |
|---|---|
| **No firmware flashing on this body.** An X-T1 on this exact firmware was bricked this way and never recovered | **D029** |
| **Never invoke `ff80` directly.** Only via `tools/ff80-guard.sh`, whose allowlist is checked before the tool starts | **D029** |
| `cfgdata save`, `xe2 firmware`, `0xD15D SetUSBMode` are barred | D029, **D017** |
| No GPIO on unidentified camera contacts; no writes to unidentified memory; no purchases | directive §6 |
| The camera is never an uncontrolled test environment. Every camera-touching step is a named experiment | directive §6 |

**Approval is scoped, and scope does not widen by itself.** The owner approved jig-mode
`info`/`ping`/`cfgdata dump` separately from `bootrom`/`syslog`, and the second approval was
re-requested after a card that had described those two as read-only turned out to be wrong —
they write one byte to config RAM. If you discover an approval was obtained against a wrong
description, **re-ask**; do not fold it in on the strength of the old yes.

## 3. Camera handling

**The camera is a shared, flaky, stateful resource. Treat every session as hostile.**

- **One talker.** Camera access is serialised behind an exclusive lock with orphan cleanup
  (**D024**). Scripts outlive the run that launched them; two experiments in flight in the
  same ten minutes makes the camera's state unattributable exactly when a verdict depends
  on it.
- **Release gvfs first.** `gvfsd-gphoto2` holds USB interface 0 on sight (**D012**).
- **Never `pkill -f`.** It matches the issuing shell's own command line and kills it. This
  has happened twice, in different sessions. Match on exact process name.
- **Never edit a running bash script.** Bash reads lazily by byte offset; a loop already
  executing will later run garbage from the shifted file.
- **Mode first, always.** `PC SHOOT FIXED` only (**D013**). Verify it *from the camera* —
  a 119-entry config profile and a 21-entry ISO enumeration mean the gate is open; four
  properties mean `MTP(PTP)`. Never from the owner's report alone, and never assume it
  survived a factory reset. No writability verdict from an uncontrolled mode (**D009**).
- **Use `xt1-gphoto2`, never bare `gphoto2`.** It pins the USB port and refuses to run with
  no `04cb` device present. Bare gphoto2 will happily send your session to a mounted USB
  stick with a `DCIM` folder and answer *"This camera does not provide any configuration
  options"* — indistinguishable from the `MTP(PTP)` profile (**D047**).
- **Reconnect-tolerant, not long-window** (**D020**). This body re-enumerates every few
  minutes in PTP mode. Re-arm in a loop; never ask the owner to hit a window.
- **Close sessions cleanly.** A session that dies badly appears to leave the camera refusing
  writes until it re-enumerates (**D025**). Report the wedge; do not retry into it.
- **Writes are state-dependent and can fail at any time** (**D022**). The accessory design
  must assume this; so must your experiment.
- **Prefer experiments that need no writes** over experiments that wait for one (**D026**).

### The owner's hands vs yours

You can enumerate, send commands, capture traffic, read logs and read EXIF. You **cannot**
rotate a dial, press the camera's button, or read the camera's LCD. Every "verify
on-camera" step is the owner's hands.

So: **do all host-only work first, then arm a self-driving watcher, then ask once.** Do not
ask the owner to coordinate with a window — the re-arm loop exists so that extra presses
are free and duplicates are discarded. And do not arm a 30-minute watcher into an empty
room; check when the owner last spoke.

## 4. Evidence rules

- **EXIF is the only accepted proof of a write** (**D015**) — the camera's own account of
  what it did, read off the file yourself rather than trusting the capture tool's message.
- **A bulk read is accepted only on determinism plus an identity anchor from another
  protocol** (**D039**). Re-read and `cmp`; then find something in it that a different
  stack independently reported.
- **Report the check that failed**, not only the one that landed. Reporting only the
  successful anchor is how a convergence claim gets manufactured.
- **Report tests that failed to discriminate**, labelled as such in the tool's own output,
  so nobody later reads them as support.
- **Keep retracted artifacts** next to their retraction. F010's superseded TSV is kept
  rather than overwritten; the wrong verdict stays on disk. The correction must be auditable.
- **Never trust a pipeline's exit status.** `rc=${PIPESTATUS[1]}` is `tee`, which always
  succeeds (**D036**). `analyzeHeadless` **exits 0 even when the script errors**.
- **An absence in a derived scan is not an absence in the image** (**D038**). Calibrate the
  instrument against something known to be present before quoting a null — a search for a
  known menu label found 0 ASCII hits for `SILENT MODE`, `FILM SIMULATION`, `MOUNT ADAPT`
  and `SELF-TIMER`, all of which exist on this body.
- **A prediction is conditional and an observation is past tense** (**D076**). If a sentence
  describes what the body does, it is claiming that something happened; if it describes what a
  hypothesis implies, it must say `would`. Quotations of anyone's text — including our own older
  findings — go in blockquotes and are never admissible as evidence. `tools/doc-tense-check.py`
  enforces this over `docs/findings`; it exists because a `git -S` hit inside a *Predictions:* list
  was nearly quoted as the missing `NEW`-shown datum (`F066`).

### Firmware-specific

- **Bound a table before characterising it** (**D033**), and report **what stopped the walk**
  at each end (**D037**). An extent without a sentinel at both ends is Observed, never
  Confirmed. Converge from several independent anchors.
- **Membership in a firmware name table is not evidence the feature exists on this body**
  (**D038**). The standing counter-example is `IRDACONNECT`, on a camera with no infrared
  port.
- **Quote real virtual addresses for the main module**, not carve offsets: base
  `0x0193ffb8`, i.e. `vaddr = payload_offset + 0x0123ffb8` (**D041**).
- **A base-address claim requires an absolute-pointer population to exist first** (**D046**).
  Without one the data anchor returns plausible-looking garbage and does **not** fail loudly;
  only the peak ratio distinguishes it. Refuse rather than quote.

## 5. Tooling invariants

```
tools/bin/xt1-gphoto2    the ONLY gphoto2 entry point. Real executable on PATH (D044),
                         because `timeout`/`env`/`nohup`/`xargs` cannot see a bash function
tools/xt1-env.sh         sources the env; its xt1-gphoto2 function is a THIN DELEGATE to
                         the executable. Do not let it grow a second implementation (D047)
tools/ff80-guard.sh      the only ff80 entry point; allowlist checked before launch
tools/xt1-usb-reset.py   host-side USBDEVFS_RESET. Sends no PTP command. UNTESTED against
                         a live blockade
tools/exp-*.sh           one script per experiment; each refuses to run unattended and
                         prints every command before running it
tools/fw-*.py            static analysis. Limits are in each file's header — read them
tools/60-fujifilm-jig.rules   udev, scoped to 04cb:ff80 only. Installed.
```

- **One behaviour, one implementation.** The port-pinning fix landed on the executable and
  silently missed an independent copy of the same wrapper carried as a function. If you fix
  a wrapper, grep for other copies of it.
- **Anything that must outlive a run goes under the real user's home**, not `$HOME` —
  `$HOME` is a per-run temp directory that is destroyed between runs (**D035**). The
  `gphoto2` prefix and the `fffw` clone live at `/home/thegodworm/.local/xt1-tools`.
- **Every command handed to the owner is absolute-path and copy-pasteable** (**D034**). A
  relative path plus a prose "run this from inside the repo" produced an `ENOENT` that reads
  exactly like *the file was never created*. That has cost a round trip twice.
- **Large binaries live outside the repo**, beside it, so that no `.gitignore` rule is the
  only thing keeping them out of a commit (**D040**). Commit hashes, not blobs. A
  `.gitignore` rule for firmware images once matched neither the file (`FWUP0005.DAT` is
  uppercase) nor its location (a single `*` does not descend).

## 6. Where things are

```
~/Projects/XT1-Revival/
├── xt1-revival/      this repo
├── calibration/      cfgdata-*.bin — THIS camera's adjustment data, irreplaceable.
│                     Never committed. An unverified COPY, never a restore point
├── ghidra-projects/  XT1.gpr + XT1.rep
├── tools ->          ~/.local/xt1-tools (D035 — do not move without a sweep)
└── IDEA.md
```

Ghidra: `/opt/ghidra`, with `ghidra` and `ghidra-headless` on PATH.

Hashes: `reverse-engineering/firmware/official/MANIFEST.sha256` (firmware blobs) and
`protocol/jig/MANIFEST.sha256` (the calibration dump and boot ROM). **Re-verify both, plus
the calibration dump's `sha256 0a72d65b…c3ee1`, before every commit.**

**The two manifests use different path conventions**, which has produced a false
"file not found" twice. Run each from the right place:

```bash
( cd reverse-engineering/firmware/official && sha256sum -c MANIFEST.sha256 )  # bare names
sha256sum -c protocol/jig/MANIFEST.sha256                                     # repo-relative
sha256sum ~/Projects/XT1-Revival/calibration/*.bin                            # 0a72d65b…c3ee1
```

And **do not chain a hash check into a commit with `&&` through a `grep -c`** — a count of
zero exits non-zero, and on this host `grep` on the localised `Réussi`/`Échec` output is
its own trap. Read the verification, then commit as a separate step.

## 7. Session checklist

Start:

- [ ] `lsusb | grep -i 04cb` — which personality, or none
- [ ] **who else holds the camera (D073).** Not just our own processes — the desktop's
      photo service grabs this body within about a second of the cable going in and holds
      an open PTP session for as long as it stays plugged in. In a `PC SHOOT` mode that
      makes it the tethering host. Produces *no error*; produces camera behaviour that
      looks like the camera's own:
      ```
      pgrep -ax gvfsd-gphoto2
      ls -l /proc/<pid>/fd | grep usb
      ls -1d /run/user/1000/gvfs/gphoto2*
      ```
      Release with `pkill -x gvfsd-gphoto2` — **`-x`, never `-f`**, which has killed this
      project's own shell twice. Do not call the camera "under our control" until all
      three return nothing.
- [ ] read any logs left by the previous run **before acting**; a killed run often left real
      results and sometimes left a wrong verdict needing retraction
- [ ] `git status` — a previous run may have died mid-commit
- [ ] check when the owner last spoke, before arming anything that waits for them

Finish:

- [ ] every claim carries a confidence label
- [ ] every verdict passes the four guards in §1
- [ ] hashes re-verified; tree clean; no blobs tracked
- [ ] new findings in `docs/findings/F0NN-slug.md` in the directive's §8 format
- [ ] new rules appended to `DECISIONS.md`; **a rule only earns an entry if an existing one
      would not have caught the failure** — say which, and why not
- [ ] if a human-visible conclusion changed, update `OVERVIEW.md` and `RESEARCH.md`. They
      are the owner's view; a stale one is worse than a missing one (**D048**)

## 8. Standing debts to the owner

Carry these forward until discharged:

| | |
|---|---|
| **Copy the calibration dump off this machine** — one disk is not a backup | outstanding since 6 Nov |
| White balance is currently `Daylight` from an experiment; the factory default is `Automatic` | owed restore |
| `AUTO POWER OFF` → `OFF` would remove the single most common experiment spoiler | recommended |
| The camera's clock is ~12 h out, so EXIF timestamps cannot be lined up against host logs | cosmetic |
| A 33 MB RAW frame is in git history — the owner approved rewriting history to drop it | approved, not done |
