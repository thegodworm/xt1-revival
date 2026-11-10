# Firmware menus — the approach change, and what is actually in the way

**Date:** 2026-11-10 · **Status:** approach changed on the owner's instruction · **Camera:**
not touched by anything in this document. No image was flashed and none can be yet.

The owner asked to stop driving the body from the host and instead *modify the firmware* to
add menus for dial mode and ISO, plus custom recipes. This is what that request runs into,
measured rather than assumed, and it contains one finding that changes the shape of the
request itself.

---

## 1. The menus the request asks for already exist in stock firmware

`F011` located a 407-slot UI-state table, and re-checked today against the vendor image we
hold (`carve-0x00700000-0x00840000.bin`, flash base `0x00700000`):

| slot | name | flash address | means |
|---|---|---|---|
| 0 | `RECSTART` | `0x82d984` | first slot in the table |
| 10 | `ISOMENU` | `0x82dab0` | **the ISO menu screen** |
| 22 | `DRVMENU` | `0x82dc18` | **the drive-mode menu screen** |
| 319 | `ISODIAL` | `0x82fee6` | the dial's own state |
| 406 | `MAX` | `0x830918` | last slot; NUL fill after it |

Slot stride is 30 bytes, table extent `0x82d984 .. 0x830918`. All five names are present in
the image we hold, at exactly the offsets `F011` derived from three independent anchors.

**So "add a menu for ISO and drive mode" is probably not the right description of the gap** —
with one caveat that must travel with that sentence, because an earlier draft of this
document stated the stronger version and it was not supported.

The names are in the enum. **That is all membership proves** (`D038`, `F011` §3). The same
table carries the whole `IRDA*` family, thirteen `DPS*` PictBridge slots, `3D2RECSEQUENCE`,
`PETSEARCH` and `SELFTIMERLOVEMODE` — features this body does not have. So `ISOMENU` and `DRVMENU` are evidence that Fujifilm's shared UI-state
namespace contains ISO and drive screens, **not** proof that this build can display them.

- **Confirmed:** both strings exist in the image at those offsets, in that table.
- **Unknown:** whether this body implements either screen, and whether any surviving control
  can reach it. `F014` found **zero** code references to either name, searching the
  relocated main module — consistent with the names being emitted by a module we have not
  mapped, and equally consistent with the screens not existing on this build.

The cheap resolution is not firmware work; it is pressing buttons (§5, and
`docs/MENU-ROUTE-CHECK.md`). If the menu route works, the gap is a *binding* problem, and if
it does not, the gap is a *build* problem. Nothing should be designed before that is answered.

That distinction decides the cost of everything below: reaching an existing screen is a
binding problem, while building a new one from scratch inside a 40 MiB image with no section
table is a much larger one.

## 2. The four gates, with today's status

| gate | question | status (2026-11-10) |
|---|---|---|
| **G1 checksum** | can a modified image carry a valid container checksum? | **Demoted, not solved.** 294 candidates found no hash (§6a), because there is none to find: FujiHack's patcher *shifts* the field by the sum difference of the bytes it changes and never recomputes it (`F048`). A repack is a procedure, not a discovery — but whether the camera checks anything at all is still unknown, and `F047` §2 says the one X-T1 datapoint is a brick. |
| **G2 injection point** | where would a patch go? | **Partly known.** The UI table is located and verified; the container has **no section directory** and there is no module table (`RESEARCH.md` §5), so the mapping from flash address to file offset is per-carve, not systematic. |
| **G3 recovery** | what happens when it fails? | **Absent.** `F008` §7: `ffre` unfinished and unpublished, X-T1 unsupported for FujiMod dual-boot, and the one public X-T1 5.52 datapoint is a permanent brick. |
| **G4 acceptance** | does the owner accept an unrecoverable body? | **Satisfied.** The owner accepted an unrecoverable body on 2026-11-10 (`D075`). A flash is now their decision, not a gate — but nothing exists to flash yet: no X-T1 injection address (`G2`) and no recovery (`G3`). First experiment is the one-byte version bump in `FIRST-FLASH.md`. |
\n
G1 is the one that blocks even a *test*: without the algorithm, any repack carries a field
we are guessing, and the only way to learn whether the camera checks it is to flash it.

## 3. Three routes, cheapest first

### Route A — reach the existing menus (no firmware)

The X-T1's own MENU/SELECT buttons are separate from the dead dials. Two things to establish,
both free:

1. **Does the stock menu open, and does it contain ISO?** On this model ISO is a shooting-menu
   item as well as a dial. If the menu is reachable, ISO is already solved and no firmware is
   involved.
2. **`DRVMENU`'s only door is in the dead cluster.** Whatever control opens the drive
   screen — on the owner's report the drive control itself is dead along with the ISO and
   shutter-speed dials — is unavailable, so whether *another* surviving control can open it
   is unknown. So is whether the tethering opcodes `0x902B`, `0x902C`, `0x902D` (advertised
   only in PC SHOOT mode, `F004`) drive it. Those are **vendor opcodes with unknown
   semantics**, and `SAFETY.md` forbids fuzzing them speculatively, so they are a gated
   investigation, not a sweep.
3. **The host cannot watch the screen.** `0xD212 FUJI_CurrentState` is exactly the property
   that would mirror the UI, and the camera answers its query with `0x201b` — every session
   on record, in both MTP and PC SHOOT profiles. There is no read-only UI-state channel,
   which is why the check below is done by eye and written down.

### Route B — patch the binding (firmware, small)

If a surviving button can be made to emit the drive-menu state, that is a small patch: one
handler, one table entry. It is the *smallest* firmware change that answers the request, and
it is blocked by G2 and G3 (G1 is a procedure, G4 is given) like every other firmware change. Worth preferring over "build a new
menu" purely because it touches one code path instead of a UI framework.

### Route C — custom recipes inside the camera (firmware, large)

Recipes are already implemented and working on stock firmware: `host/python/xt1bridge/recipe.py`
applies eight look parameters and verifies them against the camera (`F005`). Putting them in
the camera's own menu means a new UI screen plus stored settings plus the parameter writes —
a new feature in a monolithic image, not a binding change. **The host-side version delivers
the same outcome today**, which is why it should not wait on G1.

## 4. What this project will and will not do

Allowed now, no camera contact: static analysis, disassembly, patch drafting, offline
verification, repack *tooling*. The owner's instruction lifts `D029`'s bar on *the work*.

Barred, unchanged: `xe2 firmware`, `cfgdata write`/`save`, and any flash of modified code.
Not because firmware modification is philosophically wrong, but because the arithmetic above
is unfinished and the failure mode is the only copy of this body.

## 5. Next actions, in the order their cost justifies

1. **Owner test, free:** open the camera menu and report whether ISO is settable there, and
   what the drive dial area does now. This may close half the request with no firmware at all.
2. **G1 attack, free:** keep hunting the checksum. It is a 32-bit field; a correct algorithm
   will reproduce it on the second image as well, which is the test that makes a hit credible.
3. **G3 read-only survey:** the jig protocol reads RAM and boot ROM on stock firmware
   (`F008` §7) and `fffw` is not installed here. Installing it is a read-only capability and
   the only plausible route to recovery, so it is the highest-value prerequisite to chase.
4. **Then, and only then,** a patch on paper: which handler to change, what it emits, how to
   verify it without flashing.

**Update (D075):** this paragraph originally said that nothing here authorised a flash and
that G4 was the owner's sentence to write. That sentence has been written: flashing is now
the owner's documented decision, not a gate. What remains is technical — no X-T1 injection
address (`G2`) and no recovery (`G3`) — and the first experiment is the one-byte version
bump in [`FIRST-FLASH.md`](FIRST-FLASH.md), which changes no payload and no checksum.

## 6. What "bruteforce the firmware" can and cannot mean

The owner's instruction was to brute-force the old firmware into one *whose response we know*.
That phrase contains three different programmes. Only the first is available, and the third is
the one the hardware now forbids.

### (a) Brute-force the checksum — available, bounded, running

`tools/fw-checksum-probe.py --deep` sweeps the plausible constructions over seven candidate
spans, with the MSB-first CRC computed through a reflection shortcut that is validated against
published check values (`CRC-32/BZIP2`, `MPEG-2`, `ISO-HDLC`, `JAMCRC`, POSIX `cksum`) before it
reports anything, and cross-checked against a table-driven reference on random data.

The statistics are worth stating, because they cut both ways:

- **A hit is credible.** Any single candidate matches a 32-bit field by chance with probability
  2⁻³². Even a few hundred candidates leave coincidence at roughly 1 in 10⁷, so a match deserves
to be taken seriously rather than dismissed as numerology.
- **A hit is not yet a confirmation.** One image is one equation. A candidate that reproduces it
  must also reproduce the field on a **second** image at a different version before anything is
  repacked — otherwise it is a coincidence with a plausible story.
- **A miss is a real result.** It disproves the families tested over the spans tested, and says
  nothing about keyed constructions, checksums over data we cannot see (an intermediate
  compression stage), or a field that is not a checksum at all — a build id, a timestamp, a
  version stamp.

**Result, 2026-11-10.** 294 candidates over seven spans — **no match.** The families now
excluded over those spans: reflected and non-reflected CRC-32 at both initial registers and both
final-xor forms, POSIX `cksum` (byte count appended), adler32, byte and word sums in both byte
orders, ones-complement forms, and the first and last four bytes of MD5 / SHA-1 / SHA-256 /
SHA-512 / BLAKE2b in both byte orders — plus every comparison against the byte-swapped field.

The tool's self-test rejected **three** wrong implementations of its own before any of those
numbers was printed (a reflection that also reversed byte order, a calibration on a
page-periodic sample, and a `cksum` expectation that confused `cksum(1)` with CRC-32/POSIX).
That is the only reason this miss is worth citing: an unvalidated sweep would have produced the
same sentence with none of the standing.

**There is one image on disk.** That is the binding limitation on this whole line of attack, and
it is fixable without the camera: a second official `.DAT` for this model at a different version
is the difference between a guess and a proof.

### (b) Brute-force patch variants — unavailable, and the hazard is the unknown

Flashing variant after variant is not a plan. There is one public datapoint of an X-T1 on this
exact version dying permanently, no recovery path, and no second body. But the reason to refuse
is sharper than risk aversion:

**It is not known whether the updater verifies this field at all.**

- If it **does** verify, a bad repack is a cheap refusal at the update screen.
- If it **does not**, a bad repack flashes and bricks.

Those are opposite outcomes from the same unknown, and the difference decides whether a checksum
error is a safe probe or a fatal one. That is not a reason to try it — it is the reason the
question must be answered offline first: **disassemble the update path and look for the verify
routine.** If no verification exists, the checksum stops being a gate for flashing and becomes
merely a field to carry forward unchanged. That is the single most valuable offline result
available, it requires no camera, and it is blocked on a disassembler (Ghidra is not installed;
`tools/install-ghidra-opt.sh` exists for that purpose).

**Update, same day — the first bullet is now the unlikely one.** `fujimod` issue #12 reports an
X-T1 on 5.52 taking a modified DAT, *reporting a successful update*, and dying with no LED, no
USB service mode, and no working SD diagnostic. Inferred: the updater does not effectively verify
the field. The single datapoint in existence on this model is **brick**, not refusal — so the
"cheap probe" reading of this gate should be treated as disconfirmed until someone demonstrates a
refusal. See `F047`.

### (c) "A firmware whose response we know" — the premise is now in doubt

`F046` records that this body enters panorama and advanced-filter modes **on its own**, with no
host and no input. A build can only have a *known* response on an instrument that injects no
events of its own. On this body, an unexplained behaviour after a flash could not be attributed
to the patch, to the fault, or to the flash procedure — which is `SAFETY.md` rule 10's scenario,
now with hardware behind it.

That does not cancel the firmware work. It reorders it: **isolating the damaged cluster is worth
more than any patch**, because until the body is deterministic there is no way to tell whether a
patch worked.

### (d) The repack is reproducible — `tools/fw-repack.py`

Built and checked on 2026-11-10. It moves the stored field by the payload sum delta and refuses to
write unless the result satisfies its own invariants *and* its negative controls fire.

- **Self-test, both images: 26/26.** Identity repack is byte-exact; a one-byte payload edit moves the
  field by exactly the change in `Σ(plain)` and leaves `K` intact; a field off by one is rejected; a
  header write is refused. The negative controls matter more than the positives here: the tool's
  first run **failed** on a sign error in the delta (it computed `Σplain_old − Σplain_new`), and the
  changed-region-versus-whole-payload disagreement check caught it before a file was written.
- **Parity with the upstream patcher, byte-for-byte.** `node cli.js … "increment version"` and
  `--version-bump` produce identical files: `4cf56ba6…` → `0ba90a70…` on X-T1 5.52 (5.52 → 5.53,
  field untouched at `0x7b9a6a21`), and identical output on X-A2 1.30 (1.30 → 1.31, field untouched
  at `0x8fd4b3a3`). The patcher recognises the X-A2 as `xa2_130` and reports "no C header info file
  found" for the X-T1 — as F048 §4 predicted — yet the version bump still works on both, because it
  needs no model header.
- **Cross-model.** Two different constants (`0xf7336111` on X-T1, `0x1fa7fd33` on X-A2) survive
  edits to their own image, so the rule is not tuned to one file.

What parity does **not** establish: that a camera accepts the output. Both runs change only `0x208`,
so nothing here exercises the payload path a real patch would use, and G2 (where to write) and G3
(recovery) are untouched. The tool prints that caveat on every write and refuses to overwrite its
input.
