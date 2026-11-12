# F067 — The reported version is not stored as ASCII, and three model strings are

- **Date:** 2026-11-12
- **Milestone:** planning a payload-carrying image — the observable channel
- **Status:** static, desk-only. No camera contact.
- **Headline:** `5.52`, `Ver5` and `BODY ` **do not appear as ASCII anywhere** in the 42,598,940-byte
  payload. `F051` §4's plan — *"find the reported version in the payload and change only that"* —
  cannot be executed by a text search, because the string is not text. Three model strings **are**
  present, and they are reachable through EXIF, which is a channel this desk controls end to end.

## 1. What was searched, and what came back

| pattern | hits | note |
|---|---|---|
| `5.52` | **0** | the reported version is not stored as ASCII |
| `Ver5` | **0** | ditto for the pibt descriptor's `Ver` prefix |
| `BODY ` | **0** | the on-screen `BODY 5.52` label is likewise absent |
| `X-T1` | 3 | `0x00e014e`, `0x00e01a4`, `0x00e9793` |
| `FUJIFILM` | 12 | two of them adjacent to `X-T1`, the rest inside data blobs |
| `X-T2`, `Fujifilm` | 0 | the model token is upper-case and single-model |

The three `X-T1` sites differ in shape, and the differences matter:

- `0x00e014e` — inside a packed record (`…\xcb\x04\x80\xff\x02\x03X-T1\x00…`), 4 of 36 bytes printable.
  A fixed-width field in a directory, not a rendered string.
- `0x00e01a4` — beside `SCFBLOG_DSF` and `R98`, i.e. a **DCF/EXIF directory** neighbourhood.
- `0x00e9793` — `FUJIFILM-X-T1-` followed by spaces to a fixed width, 29 of 36 printable. That is the
  **MakerNote model template** a camera copies into every JPEG it writes.

## 2. Why this changes a plan

`F051` §4 proposed the one experiment that separates "written but invisible" from "rejected": edit the
string the body reports and read it back. §1 says that string is not ASCII, so the plan as written
cannot be executed — the reported version must be **tokenised** (`F054` established that the message
region is a token table, not literal text) or **derived from a numeric field**. Do not spend a rung
looking for a text version string.

What does exist is a different observable: if a patched payload carries an edited
`FUJIFILM-X-T1-` template and the body writes a frame, the JPEG's `EXIF Model` reads it back. That is
read off the card on this desk — no screen, no label guessing, which is the property `F052` §8 asked
for after the invisible key rename.

## 3. What this does **not** establish

- That `0x00e9793` is the bytes the body actually copies into EXIF. The body may hold the model
  elsewhere and write it from code. A rename there could be as invisible as `_BODY` → `_BODX` was.
  **Unknown**, and it is the one assumption a probe would rest on.
- Where the reported `5.52` comes from. Three possibilities survive: a tokenised table entry, a
  numeric field rendered as `major.minor`, or a value in the container header that the body reads at
  scan time and keeps in RAM (`F051` §5 already showed the *file's* `0x208` is read, compared, and
  forgotten).
- That any of these bytes is safe to change. `0x00e014e` sits in a packed directory; a byte there may
  be a length or a type code.

## 4. Consequence for the next image

The decisive payload experiment — **a payload edit with the stock checksum field left untouched**,
which no rung has ever tried — needs an outcome readable without the screen. This finding supplies
one candidate channel (`EXIF Model`) and rules out the obvious one (the reported version string).
It does not make the experiment cheap: it is still a real payload write, and `G3` still means one
way.

## 5. Confidence

- **Confirmed:** zero ASCII hits for `5.52`, `Ver5`, `BODY `; the three `X-T1` offsets and their
  contexts; the fixed-width `FUJIFILM-X-T1-` template at `0x00e9793`.
- **Inferred:** that the reported version is tokenised or numerically derived; that the MakerNote
  template is the string EXIF would echo.
- **Unknown:** whether editing the template changes what the body writes; whether any of the three
  sites is safe to touch.
- **Not claimed:** that a payload edit is accepted — nothing here touches the field question, which
  is still the gate (`F053`).
