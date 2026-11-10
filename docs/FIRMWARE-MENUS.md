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
table carries `IRDACONNECT`, `IRDACONNECT`/`IRDACONNECT`-class entries, thirteen `DPS*`
PictBridge slots, `3D2RECSEQUENCE`, `PETSEARCH` and `SELFTIMERLOVEMODE` — features this body
does not have. So `ISOMENU` and `DRVMENU` are evidence that Fujifilm's shared UI-state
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
| **G1 checksum** | can a modified image carry a valid container checksum? | **Blocked.** `tools/fw-checksum-probe.py` tried 91 combinations of algorithm, span and endianness against the stored `0x7b9a6a21`. None matched. |
| **G2 injection point** | where would a patch go? | **Partly known.** The UI table is located and verified; the container has **no section directory** and there is no module table (`RESEARCH.md` §5), so the mapping from flash address to file offset is per-carve, not systematic. |
| **G3 recovery** | what happens when it fails? | **Absent.** `F008` §7: `ffre` unfinished and unpublished, X-T1 unsupported for FujiMod dual-boot, and the one public X-T1 5.52 datapoint is a permanent brick. |
| **G4 acceptance** | does the owner accept an unrecoverable body? | **Not given.** `D029` requires it in as many words. |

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
it is blocked by G1–G4 like every other firmware change. Worth preferring over "build a new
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

Nothing in this document authorises a flash. G4 is the owner's sentence to write, and it
should be written with `F008` §2 in front of them.
