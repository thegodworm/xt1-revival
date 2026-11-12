# F051 — The body reports the payload's version, not the container's `version2`

- **Date:** 2026-11-11
- **Milestone:** first flash, rung 1 (container test) — performed on the body
- **Status:** the update completed and the body survived. Nothing in the payload was changed; the
  only byte moved was the header's `version2` at `0x208` (`0x52` → `0x53`).
- **Headline:** the updater installed a container whose version we raised and reported success —
  and the body still says **5.52** on its own screen, in the USB descriptor and in the PTP
  `DeviceInfo`. So `version2` is what the updater **compares**, not
  what the body **reports**. The ladder's `-after` numbers were a prediction, and it was wrong.

## 1. What happened, in order

1. Card: 64 GiB SDXC, formatted **by the body** (`FORMAT`, 11:03) — which produced **exFAT with
   128 KiB clusters**, an empty root and no `DCIM`, not the FAT32 the procedure had assumed. The
   precondition is "formatted in the camera", so this satisfied it.
2. `5.53-version-only/FWUP0005.DAT` (`0ba90a70…`, 42,599,472 B) copied to the card root and its
   sha256 re-read from the medium after an unmount/remount.
3. Cable out, card in, power on holding `DISP/BACK`: the screen offered `CURRENT 5.52` / `NEW 5.53`
   — the file's version is read and compared, and it is above the body's.
4. Update run to the completion message. The clock/language reset was reported at the time and then
   **withdrawn**: on both rungs the settings looked unchanged (owner, 2026-11-11). No setting change
   is evidence of anything on this body, so the completion message carries the claim alone.
5. Card back over PTP: the root holds **no files**. *Retracted, see §5:* this was read as "the
   updater consumed the file", and that is not supportable — PTP exposes media objects, not
   arbitrary files on the card, and the version screen still offers 5.53, which requires the file
   to be there. The listing says nothing about the file either way.
6. `5.53-after` (`protocol/usb-ptp/logs/version-5.53-after-20261111-110944/`):
   `bcdDevice` `0552` → `5.52`; `device version:` `5.52`; libgphoto2 summary `Version: 5.52`;
   ledger row `5.53-after  5.52  5.52  yes  0`.
7. Card out, power on holding `DISP/BACK`: the body's own screen reads **`BODY 5.52`**.

Three channels, one answer, after an update that demonstrably ran.

## 2. What it establishes

**Container acceptance — Confirmed.** A container built on this desk passed every gate we know of
(name, root, model allowlist, `device_type`, checksum field untouched, version above the body's) and
the write path ran to completion without bricking the body. This was rung 1's purpose and it is
answered.

**The reported number is not `version2` — Inferred, not Confirmed.** The competing explanation,
"the update silently did nothing", now has thin support to defeat: a completion message, which the
updater is assumed to produce only after a write cycle. The settings reset offered as a second
support has been withdrawn (§1.4). The flat reading itself is **Observed**; the explanation for it
is an inference, and §4's payload-version experiment is what would settle it. It cannot be excluded with certainty that the body wrote identical content and
skipped the version record, but that requires an updater that compares versions and then ignores
them, which is a stranger model than "the report comes from elsewhere".

## 3. What it changes about the ladder

- **The `-after` column was a prediction and is falsified.** `5.54-before` will read `5.52`, not
  `5.53`. A stop rule keyed on the table's numbers would fire falsely on a good rung, so
  `FIRST-FLASH.md` now requires each `-before` to equal the previous `-after` (today always
  `5.52`) and reads the number as bookkeeping, not evidence.
- **Progress evidence moves elsewhere:** the completion message, the settings reset that follows
  every update on this body, and whatever the rung was built to observe. The version screen stays
  worth writing down as the camera's own account — it is just no longer a progress signal.
- **The updater's gate still works in our favour.** It compares the *file's* `0x208` against the
  number the body reports (`5.52`), so `5.54` and `5.55` are accepted as newer. A practical
  consequence: a failed rung can be retried with the same image, which would not be true if the
  body's report advanced with each flash.
- **Rollback stays valid** (`5.55` > `5.52`), but "did the rollback land?" can no longer be read
  off the version. It has to be read off stock behaviour plus the settings reset.

## 4. Where the reported number actually lives

**Unknown.** Candidates, in order of plausibility:

1. a version string or field **inside the payload**, which we did not touch (all 42.6 MB identical
   to stock) — this is the simplest explanation and the one to test first;
2. a separate record the updater maintains outside the payload image;
3. a value the updater rewrites only when the payload's own version field changes.

The cheap offline next step is (1): search the payload for the ASCII `5.52` and the binary `0x0552`
in plausible structures and see whether a candidate exists that a later rung could move.

A name for such a structure has since turned up. Decoding the firmware's tokenised message table
(`F054`) recovers a record at `0x00601570` containing `Version` and **`FwVupInfo`**, and `FwVupInfo`
reads like a firmware-version structure rather than a UI label. It is a name in a data table, not a
consumer — nothing yet shows what reads it — but it is the first concrete candidate for (1).

> **Amended 2026-11-12 (`F067`):** the plan in §4 to *find the reported version string in the
> payload* is **not executable as a text search** — `5.52`, `Ver5` and `BODY ` have **zero** ASCII
> hits in 42,598,940 bytes. The reported version is tokenised or numerically derived. The observable
> channel that does exist is the `FUJIFILM-X-T1-` MakerNote template at payload `0x00e9793`, which a
> captured JPEG's `EXIF Model` would echo. Read `F067` before building any payload probe.

## 5. The gate probe, run 2026-11-11: the body keeps no version of its own

The same card went back in and the version screen was read **without confirming**:

- **Observed:** the info panel reads `5.52`, and selecting `BODY` offers `5.52` → `5.53` again.

So the body does **not** retain the version it was given — a body that had recorded 5.53 would
refuse 5.53 as not newer. The comparison runs against the number the body reports, which is the
payload's, so `version2` is read from the file at the gate and then forgotten. Two consequences:
re-flashing the same rung is always possible, and "did it land?" can never be answered by the
updater agreeing to install it.

It also retracts §1.5: the file is still on the card, so the earlier "consumed" reading was a PTP
listing that cannot show a non-media object, not evidence of anything.

## 6. Confidence

- **Confirmed:** `5.52` from the body's screen, the USB descriptor and the PTP `DeviceInfo` after
  the update attempt; the ledger row; the gate probe still offering 5.53; the body survived and
  still enumerates.
- **Observed:** a completion message at the end of the update (owner) — the only remaining sign that
  anything was written, since the settings reset was withdrawn.
- **Retracted:** "`FWUP0005.DAT` absent from the card over PTP" — a PTP listing cannot see a
  non-media file, and §5 shows the file is still being read from the card.
- **Inferred:** `version2` is the updater's comparison field only; the reported version is derived
  from the payload. This is the finding's headline and it is an inference, resting on one completion
  message.
- **Unknown:** the exact source of the reported number; whether the update rewrote every block;
  whether a patched payload (rung 2) is accepted or boots.
- **Observed (added 2026-11-11):** a second container — `5.58-version-only`, stock payload, stock
  checksum field, `version2` `0x58` — was accepted, and the body still reports `5.52`. A second
  independent flat pair with a different `version2`, which is what the §2 inference predicts.
- **Not claimed:** that the checksum arithmetic is accepted — this image did not move the checksum
  field, so `F048`'s rule is still untested against the body.
