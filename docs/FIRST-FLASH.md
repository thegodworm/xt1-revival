# First flash — the smallest modified image, and what each outcome buys

**Status:** rung 1 **performed 2026-11-11 and survived** — the body took a container built here,
completed the update and reset its settings. The version it reports did not move (`F051`), which
changes what these snapshot pairs are evidence *of*; the corrections are inline below.

The owner has accepted the risk of an unrecovered body (`D075`), so this is no longer a policy
question. It is still a sequencing question, and the sequence below is deliberate: **the first
flash is not a patch.** It is the stock 5.52 image with one header field moved from `0x52` to
`0x53`, which changes exactly one byte in 42.6 MB.

## Why this and not a code patch

Two things are separately unknown, and only one of them can be tested at a time:

1. **Does this body accept a container we built?** — the updater's gates, the write path, and
   whether the body survives a flash at all.
2. **Is our payload arithmetic accepted?** — the checksum rule (`F048`), and whether a modified
   payload boots.

A version bump answers (1) with the smallest possible surface and touches (2) not at all: the
payload is bit-identical and the checksum field is untouched, so a refusal cannot be blamed on our
sum and a success cannot be credited to it. If it works, (2) becomes the only remaining question
before a real patch — and if it fails, we learn the updater works differently from the model in
`F048` **without** risking a payload we believe in.

There is also a concrete reason a patch cannot be first: the X-T1 header now names an injection site,
but nothing has ever run there. Testing both unknowns at once would make a failure ambiguous — a
refusal could be the container or the payload, and there would be no way to tell (`G2`).

## The image to use

| | |
|---|---|
| path | `reverse-engineering/firmware/artifacts/5.53-version-only/FWUP0005.DAT` |
| sha256 | `0ba90a70d84a97c0d9ff901a5f73dee82d169eb256914ef632825291a909b4c6` |
| size | 42,599,472 bytes |
| built by | `tools/fw-repack.py --version-bump` from stock `4cf56ba6…` |
| differs from stock | **one byte, at `0x208`**: `0x52` → `0x53` (version 5.52 → 5.53) |
| identical to stock | payload (all 42.6 MB), model allowlist, checksum field, `device_type` |

Verified with `tools/fw-repack.py --verify`, which re-checks that the field still tracks the
payload and that the implied constant `K` is unchanged. It is the same arithmetic that produced
byte-identical output to the upstream patcher.

**The file name matters and must not be changed.** X-series bodies scan the card for the vendor's
own file name for that model — `FWUP0005.DAT` — copied into the card's root. `FPUPDATE.DAT` is the
older FinePix convention and this body will not find it. A browser that "helpfully" renames a
second download to `FWUP0005(1).DAT` produces a file the camera ignores, which is why the copy step
below names the exact file rather than a download.

## Before starting — stop if any of these is not true

- **The image is the one its directory claims.** Run
  `python3 tools/fw-repack.py --check --header reverse-engineering/patches/xt1_552.h reverse-engineering/firmware/official/FWUP0005.DAT`
  and require `VERDICT: holds`. It checks every staged file against its manifest hash, the version its
  directory name promises, the model allowlist and the checksum arithmetic, and it fails on a file
  present but unlisted. A truncated copy, a leftover from an earlier build, or a 5.54 file sitting in a
  5.53 directory all fail it — and a stale image is worse than a missing one, because it looks like the
  step you meant to take.
- **A fully charged battery**, in the body. Fujifilm's own caution: if the update is interrupted,
  the camera may stop working. This body takes no bus power, so the cell is the whole supply.
- **The body is behaving.** `F046` records it entering panorama/ADV and freezing on its own, and
  `F043`/`Step 1` record it holding the power switch after a capture. An update takes ~90 seconds
  and cannot be interrupted or cancelled. **If it has done either of those things in this session,
  do not start** — power-cycle, confirm it is stable, and try another day. This is the one
  precondition that is about this particular damaged body rather than about flashing in general.
- **A card formatted in the camera** (`SET UP → USER SETTING → FORMAT`). Formatting erases it.
  What the camera produces is whatever the body chooses: on 2026-11-11 this one formatted a 58.2 GiB
  SDXC as **exFAT with 128 KiB clusters**, label `disk`, empty root, no `DCIM` — not the FAT32 that
  older FinePix notes describe. "Formatted in the camera" is the requirement; the filesystem is the
  body's call, so do **not** reformat it on the host to force FAT32. An empty root straight after a
  format is normal here and is not evidence that the format failed.
- **Do not** leave a computer attached for the update, and do not press any button during it.

Expected and harmless: the clock and language reset, because this body's backup cell is failing
(`RECOVERY.md`, Step 3). Redo them afterwards.

## Step 0 — a version snapshot brackets every rung

The update erases the camera's answer to "what are you running?" and replaces it with our
claim. So write the answer down before the card goes near the body, and read it again after.
The label names the version being **installed**, not the one currently on the body, so each pair
reads as one line of the ladder:

```
tools/xt1-version-snapshot.sh 5.53-before   # camera on USB, cable in, card out
# ... unplug, run the update from the card ...
tools/xt1-version-snapshot.sh 5.53-after    # same rung, after the card comes out
```

It records two independent sources into `protocol/usb-ptp/logs/version-<label>-<time>/`:
`bcdDevice` from the USB descriptor read through sysfs (the kernel's account, no PTP
involved — the sysfs file holds the raw BCD digits `0552`, which the script decodes to `5.52`
exactly as the kernel's own log line does, the same figure `F035` found in 53 consecutive
enumerations), and `device version:` from the PTP `DeviceInfo` through libgphoto2. It runs the `D073` holder check
first and refuses if another process holds the body, releases gvfs with `pkill -x`, redacts
the serial, and exits `76` when there is no `04cb` device rather than guessing. Each run also
appends one line to `protocol/usb-ptp/logs/versions.tsv`, so a pair is read side by side in a
single file instead of across two directories. A label is the version plus `-before` or `-after`
and nothing else; the ladder table below uses exactly those names.

**The cable comes out before the card goes in.** The updater wants the body to itself; a
host session during the write is the one thing this procedure must not have.

**What a pair means, after the first measurement.** The rising-number reading above was the
hypothesis, and rung 1 **falsified** it for this body: the update completed and the number did not
move (`F051`). A flat pair is therefore the *expected* case here and is no evidence either way, so
the pair is no longer the rung's success signal — the rung's evidence is the completion message,
the settings reset that follows every update on this body, and whatever the rung was built to
observe. A **falling** pair is still a stop: nothing in this ladder should ever lower the reported
number.

**A rung whose `after` snapshot cannot be taken is still recorded.** Run it anyway: with no `04cb`
device on the bus the script writes a `no device` line to `versions.tsv` and exits `76`. That line
*is* the outcome — the body did not come back. A rung with neither an `after` line nor a `76` line
was not finished, whatever the screen said.

Whether the body's reported string tracks the container's `version2` was **Unknown** until
2026-11-11; it has now been measured once and the answer is **no** (`F051`). The pairs stay,
because what a rung leaves behind is still worth recording, but they are read as claims, not as
progress.

## Procedure (Fujifilm's X-series steps, unchanged)

1. Card in the camera. Power on while **holding `DISP/BACK`** — this is also the version-check
   screen, and it will show `CURRENT` / `NEW` if it has found the file.
2. With the card formatted and the camera off, put the card in a reader and copy
   `FWUP0005.DAT` into the **root** of the card. One firmware file only.
   Scripted, and it refuses anything that is not this body's card:

   ```bash
   tools/xt1-stage-card.sh --list     # identify: exFAT, label 'disk', 32-128 GiB
   tools/xt1-stage-card.sh            # dry run
   tools/xt1-stage-card.sh --write    # copy, sync, remount, hash off the medium
   ```

   It refuses a Ventoy stick by label (there is one on this desk), refuses a card whose
   root already holds another `.DAT`, and for the `5.57-bad-field` control it checks the
   field is **still deliberately wrong** (`217a9a7b`) rather than trusting a manifest —
   keyed on the image's own version byte, so renaming the file cannot bypass it.
   Tested by `tests/test-stage-card.sh` (guards) and `tests/e2e-stage-card-loop.sh`
   (a real 64 GiB exFAT loopback: mount → copy → unmount → remount → hash).
3. Card back in the body, power on while **holding `DISP/BACK`**.
4. `MENU/OK` → confirm `BODY` → `OK` → select **OK** with the up button → `OK`.
5. ~90 seconds. **Do not touch it, do not power it off, do not remove the card.**
6. On "UPDATE COMPLETE", power off, then power on holding `DISP/BACK` and **write down the literal
   wording whatever it says** — the run block in [`FLASH-LOGBOOK.md`](FLASH-LOGBOOK.md) is the
   form to fill in as it happens (a run missing any ◆ field is void, `F065` §4) — it is the camera's own account, and on a body that has blanked its
   screen before (`F038`) it may be the only one. Do not expect the number to have moved: on the
   first rung it did not (`F051`). Then card out, cable in, and the `-after` snapshot for **this
   rung** (Step 0) — `5.53-after` for the first flash, not `after`.
7. Format the card again in the camera before normal use.

## What each outcome means

| outcome | what it establishes | what happens next |
|---|---|---|
| **No update offered** (version screen shows only `CURRENT`, no `NEW`) | The updater did not accept our file at the scan stage — wrong name, wrong location, or a gate we have not modelled. Nothing is at risk. | We learn the scan stage is stricter than "any `FWUP0005.DAT`". Cheap, informative, no loss. |
| **Offers the update, then errors before writing** | The container is recognised and a later gate rejects it. Also no loss. | Narrow which field it dislikes — the version itself is the only thing we changed. |
| **Completes, reports 5.53** | The body accepts a container built on this desk, the write path works, and it survives a flash cycle. **This is the result that unblocks payload work.** | `G3`-independent flashing is now demonstrated for *containers*. The next question is the checksum rule (`F048`), which this test deliberately did not touch. |
| **Hangs or dies during the update** | The accepted risk. There is no recovery: `ffre` is unfinished and boot-ROM recovery has not been reverse engineered (`F048` §3). | The project ends for this body. Everything above stays true and documented. |

The third row is the whole point. The fourth row is why the first three rows are worth having
before a single byte of payload changes.

**Measured 2026-11-11 — a fifth row the table did not have.** The update completed (completion
message and a clock/language reset), and the body still reports **5.52**: on its own version
screen, in the USB descriptor and in the PTP `DeviceInfo`, with the pair `5.52 → 5.52`. The same
card offer again reads `5.52 → 5.53` without confirming, so the body keeps no version of its own
(`F051` §5). So the container is accepted and the write path works —
the first half of row three is **Confirmed** — but the reported number is not the `version2` field
we moved (`F051`). Row three's "reports 5.53" half is **Disproved**, and with it the assumption
that these pairs track the ladder.

**The next rung is not a version bump.** Everything above is header-only. Rung 4 changes one payload
byte with the field left at stock, and it is the step that decides whether payload work is possible at
all; see “Where rung 4 sits” below before staging it.

**Measured 2026-11-11, second run — `5.58-version-only`.** Offered as `NEW 5.58`, completed, body
works, screen still `5.52`. That was the first **modified** container this body has ever accepted:
stock payload, stock checksum field, only `0x208` moved. It settles the discriminator in `F053` §3 —
the checksum field does not cover the header — and it means a container with a moved version byte is
a safe, repeatable thing to flash. Payload edits are still refused, and are still the open question.

## The ladder, and the snapshot for each rung

```
5.52 stock  ->  5.53 container test  ->  5.54 + stub  ->  5.55 rollback
5.52 stock  ->  5.53 + stub          (skips the container test)
5.58 accepted -> 5.59 stock-field probe          (the only payload rung left worth running)
```

The two 5.53 images are alternatives for the first step, not a sequence: they carry the same version
number, so a body will take one and refuse the other. `5.54-stub` exists so that the container test
can be followed by the probe without skipping a version.

| rung | image (full sha256 in its `MANIFEST.sha256`) | lands at | `-before` reads | `-after` reads |
|---|---|---|---|---|
| **1** container test | `5.53-version-only/FWUP0005.DAT` (`0ba90a70…`) | 5.53 | `5.52` | `5.52` — **run 2026-11-11** |
| **1′** stub first, alternative to rung 1 | `5.53-stub/FWUP0005.DAT` (`117fc525…`) | 5.53 | `5.52` | `5.52` (not run; rung 1 took its place) |
| **2** the probe | `5.54-stub/FWUP0005.DAT` (`c6a685bd…`) | 5.54 | `5.52` | `5.52` |
| **3** rollback | `5.55-stock-payload/FWUP0005.DAT` (`534168b7…`) | 5.55 | `5.52` | `5.52` |
| **4** the stock-field probe | `controls/5.59-stock-field/FWUP0005.DAT` (`a7b34485…`) | 5.59 | `5.52` | `5.52` |

Every row is bracketed by its own pair, using the labels in that row: `tools/xt1-version-snapshot.sh
5.54-before` before the card goes in, `5.54-after` once it comes out (Step 0). The `lands at` column
is the **file's** version, which is what the updater compares; it is not what the body will report,
and after `F051` every `-after` in this table reads `5.52`. A `-before` must therefore match the
previous rung's `-after` — today always `5.52` — and a mismatch is still a **stop**, because it
would mean the body changed state between sessions on its own (`F026` has this body leaving a mode
behind). The number is bookkeeping; the evidence that a rung landed is the completion message, the
settings reset and the rung's own behaviour.

Rung 3 is not tied to the rung above it: it works from any version below 5.55, which is the whole
point of a rollback. What it must not read is `5.55` itself — the updater will refuse to reinstall
the version already on the body — or nothing at all.

### Where rung 4 sits, and why it is last

Rung 4 is the **first rung that changes the payload**, and it is deliberately the last one in the
ladder. Its file is `controls/5.59-stock-field/`, not `artifacts/`, because it violates `K` on
purpose: one byte at payload `0x00e9796` turns `FUJIFILM-X-T1-` into `FUJIFILM-X-T8-` in the
MakerNote template, `version2` moves `0x52` → `0x59`, and the checksum field stays at stock
`0x7b9a6a21` where every previous payload rung moved it.

It is last for two reasons, and neither is about difficulty — the staging is identical to any other
rung:

1. **It is the first rung whose payload differs from what the body runs.** Rungs 1–3 all keep the
   payload bit-identical — `5.53` and `5.58` moved the version byte, `5.55` restored stock code — so
   their worst case is a refused install. `G3` stands: there is no coming back from a bad rung 4,
   which is why everything cheaper that could make it unnecessary belongs before it.
2. **The payload rungs already built — `5.53-stub`, `5.54-stub`, `5.55-label-probe`,
   `5.56-model-probe` — must not be re-run.** Each edited the payload *and* shifted the field, so a
   refusal from any of them cannot say which of the two the body disliked. Re-running one adds
   nothing; rung 4 exists to separate those two causes in a single attempt.

What each outcome means is in that directory’s `README.md`, and it is short: refused in seconds means
the field must track the payload and payload patching stays blocked; accepted means the field is a
build stamp and payload patching works with the stock field from now on. The confirmation is a
JPEG’s `EXIF Model` reading `X-T8` — not the version screen, which does not follow `version2`
(`F051`).

## Rolling back

The updater will not reinstall a version the camera already has, so a straight re-flash of stock
5.52 will be refused. The rollback is **stock code under a higher version number**:

| | |
|---|---|
| path | `reverse-engineering/firmware/artifacts/5.55-stock-payload/FWUP0005.DAT` |
| sha256 | `534168b7…` (full value in that directory's `MANIFEST.sha256`) |
| content | stock 5.52 payload, unmodified, `version2 = 0x55` (displays as 5.55) |

It is the same procedure as any other rung, including the pair:

```
tools/xt1-version-snapshot.sh 5.55-before   # whatever it reads now, written down
# ... install 5.55-stock-payload from the card ...
tools/xt1-version-snapshot.sh 5.55-after    # must read 5.55
```

Its existence means "go back to stock behaviour" survives any later experiment, as long as the
body still runs its updater at all.

## What to report back

The literal on-screen text, whether the version line reads the number you flashed, and the pair
for every rung you ran — the whole of `versions.tsv`, which accumulates every run, plus the
`version-<label>-…` directories it points at. **Do not send only the `-after`.** The `-before` is
what makes the `-after` mean anything. If it refuses, the exact wording matters
more than anything else — it is the only evidence we will have about which gate rejected the
image. If the snapshots disagree with each other, say so rather than picking one.

## What this does not do

- It does not test the checksum rule. The field is untouched, so a success says nothing about
  whether our sum-based arithmetic is what the body wants (`F048`).
- It does not produce the requested ISO/drive menus. It is the step that decides whether that work
  can ever reach the body.
- It cannot be undone by re-flashing 5.52 (`D075`, and see "Rolling back").
