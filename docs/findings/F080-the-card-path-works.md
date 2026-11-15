# F080 — The card path works: two frames written in `MTP(PTP)`, read back over PTP

- **Date:** 2026-11-15, 23:49–23:57 local
- **Milestone:** 02 (body health)
- **Status:** Confirmed, with one open question (§4).
- **Headline:** In `MTP(PTP)` — the mode in which the **host cannot fire the shutter at all**
  (`F079` §4, `0x2002`) — the **shutter button** wrote two frames to
  `/store_10000001/DCIM/100_FUJI`, and the host downloaded both intact. Write path and read path
  are both good; only the *host-initiated* capture is blocked by the profile.

## 1. What was written, and what came back (Observed)

| | `_DSF0001.JPG` | `_DSF0002.JPG` |
|---|---|---|
| bytes on card | 3,188 KB listed / **3,263,602 B** downloaded | 2,720 KB / **2,784,535 B** |
| dimensions | 4,896 × 3,264 (16.0 MP) | 4,896 × 3,264 (16.0 MP) |
| `Model` / `Software` | X-T1 / **`Digital Camera X-T1 Ver5.52`** | X-T1 / **`Digital Camera X-T1 Ver5.52`** |
| `ISO` / exposure | 800 / 1.7 s | 800 / 2.5 s |
| `FNumber` | **undef** (no lens fitted) | **undef** (no lens fitted) |
| `DateTimeOriginal` | 2014:01:06 22:36:24 | 2014:01:06 22:37:18 |
| completeness | ends **`ff d9`** | ends **`ff d9`** |
| thumbnail | 9,432 B — a lit monitor at an angle, text legible | 7,600 B — same scene, UI text legible |

The two captures are 54 s apart, so this is **two presses**, not one file duplicated. Both
thumbnails show real scene content (dark room, a glowing screen), not a black or noise frame.

## 2. What this establishes (Confirmed)

- **The body writes through to the card** in its normal mode, with no host involvement.
- **The host can read the card back over PTP** in the storage profile — list, then download, with
  the JPEG complete to the last marker.
- **The version is now witnessed from a card file's own EXIF**, which is the case that matters for
  a later patched container: a frame written by the body after a flash will carry whatever version
  the body reports, independent of USB descriptors.

## 3. Method note for the next reader (Recorded because it cost two attempts)

A bare `--get-file N <path>` against these files **waits on an overwrite prompt** in a
non-interactive shell and then exits with `-1` after the prompt times out — the listing shows the
files exist, the download looks like a failure, and nothing is written. The reliable read-back is
folder-scoped:

```
xt1-gphoto2 --folder /store_10000001/DCIM/100_FUJI --get-all-files --filename 'card.%f.%C'
```

The folder is three levels deep (`store_10000001/DCIM/100_FUJI`); a bare index is resolved against
`/`, which is empty, and returns `-107 Directory not found`.

## 4. The RAW question — narrowed by the medium, not answered

The two card frames are **JPEG only**, and that is now confirmed **on the medium** rather than from a
PTP listing: the card was later mounted read-only during the `5.59-field-fixed` staging, and
`DCIM/100_FUJI` holds exactly the two JPEGs — byte-for-byte the sizes downloaded here — and **no
`.RAF` at all**. So the candidate "the RAFs exist under a name the listing does not surface" is dead.

Twelve minutes earlier the tether capture in `PC SHOOT FIXED` produced a **RAW+JPEG pair** (`F079`),
which is the owner's required setting. Two candidates remain, and they are not equivalent:

- the image-quality setting is **JPEG-only** now (changed at some point between the two runs);
- the **tether path** writes RAW regardless of that setting, and the card path follows it.

Either is cheap to separate — read the body's quality setting, take one card shot, look for the RAF.
It matters **before** any repoint is judged: a frame that silently drops the RAF would meet the letter
of "it still shoots" while breaking the setting the camera is actually used with.

## 5. Limitations

- The clock reads **2014**, so EXIF cannot date or order these runs; the 54 s gap is real elapsed
  time, the absolute values are not.
- No lens was fitted, so metering/aperture are unexercised; both frames are long exposures in a dim
  room, which is a scene property, not a camera fault.
- Read-back proves the file on the card is complete and decodable; it does not prove the **card
  itself** is healthy under write stress (one pair is a small sample).

## 6. Next action

1. Resolve §4 — check the body's image-quality setting and whether a RAW appears for a card shot.
2. Stage and run `controls/5.59-field-fixed` (`75e70028…`) with the **power state recorded**
   (`F078` §5).
