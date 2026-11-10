# The menu route — what to press, and what each answer means

**Date:** 2026-11-10 · **Status:** awaiting the owner's observation · **Camera:** can stay off
the cable. Nothing here writes, flashes or opens a PTP session.

This is the cheapest test in the project: it needs no firmware, no host session and no
approval, and it decides which half of the owner's request is even a firmware question.

---

## 1. The instrument, and why it is the only one

`0xD212 FUJI_CurrentState` is the property that would report the current screen. It is
**advertised** — it appears in `DeviceInfo` in five separate logs — and libgphoto2 queries it
at every session open, where the camera answers **`0x201b`**: `exp02-pc-shoot-fixed-20261104-221729`
and again `...-20261109-184402`, two sessions 22 h apart, same refusal.

So: advertised, not readable, on both profiles we use. Reading it any other way means the
vendor opcode space, which `SAFETY.md` puts off limits for speculation. **There is no
host-side channel for "what is on the screen right now."** The observation is by eye, and it
has to be written down at the time — this project has already been bitten once by describing
a table from its neighbours (`F008` §5 → retracted twice, `F010`, `F011`).

## 2. What the enum predicts — a hypothesis, not a map

Slots that bear on this question, from `reverse-engineering/reports/ui-state-enum-407.tsv`
(30-byte stride, `0x82d984..0x830918`):

| slot | name | would mean, if this build implements it |
|---|---|---|
| 229 | `RECMENU` | the shooting menu exists as a screen |
| 238 | `RECQMENU` | a quick menu exists |
| 48 | `WBMENU` | white balance has a menu screen |
| 302 | `DISPFNSET` | Fn button configurable |
| 304 | `FNCUSTOMIZESETMENU` | Fn can be *reassigned* |
| 306 | `BUTTONSETTING` | button assignment exists |
| 235 | `SETUP` | setup menu |
| 261 | `MODE_SELECT` | a mode selector screen |
| 257 | `DRVBKT` | drive / bracket selection |
| **10** | **`ISOMENU`** | **ISO screen** |
| **22** | **`DRVMENU`** | **drive-mode screen** |
| 373 | `LAST_MODEDIAL_ANIME` | animation for the last mode-dial move |

**Read this table only as a list of things worth trying.** The same enum holds
`IRDACONNECT`, thirteen `DPS*` print slots, `3D2RECSEQUENCE` and `PETSEARCH` on a body with
no IR port, no PictBridge and no pets. Membership proves the string is in the binary and
nothing else (`D038`). And `F014` found **zero** references to `ISOMENU`, `DRVMENU`,
`RECS1LOCKISO`, `ISODIAL` and `ISOAUTOSET` in the relocated main module — so there is no
disassembly evidence for a caller, either.

## 3. The check, in order — stop at the first outcome that answers a question

Do these with a charged battery and the card in, camera in normal stills mode, lens on.
Nothing here can damage anything; the only cost is the shutter counter if you press the
shutter, which you do not need to.

1. **MENU button.** Does a menu open? Which tabs are along the top (shooting / playback /
   setup)? Move into the shooting tab: **is ISO an item there**, and does selecting it change
   the ISO shown in the viewfinder?
2. **Q button.** Does a quick-menu grid open? **Is ISO in it? Is DRIVE / bracketing in it?**
3. **Fn button.** Does it open anything? If it is configurable, can it be pointed at ISO or
   at the drive setting?
4. **The drive control itself.** Press it: does anything at all appear — an overlay, a flash
   of an icon, a change in the viewfinder — or is it completely inert?
5. **The ISO and shutter-speed dials.** Rotate each with the body awake: does the *displayed*
   value ever move, even inconsistently? This separates "dead switch" from "dead display
   path", and the two have different next steps.

## 4. Record it here, at the time

| # | control | opens a screen? | ISO reachable? | DRIVE reachable? | notes / photo |
|---|---|---|---|---|---|
| 1 | MENU | | | | |
| 2 | Q | | | | |
| 3 | Fn | | | | |
| 4 | drive control | | | | |
| 5 | ISO dial | — | | — | |
| 5 | shutter dial | — | — | — | |

A phone photo of each screen that does open is worth more than the row, because it names the
menu structure without anyone having to interpret a memory of it.

## 5. What each outcome unlocks

| outcome | what it means |
|---|---|
| **ISO is in a menu that opens** | The ISO half of the request is already satisfied on stock firmware. The firmware question shrinks to drive mode alone. |
| **DRIVE is reachable from Q / Fn** | The whole request is satisfied without firmware. Stop; nothing is gated on the checksum any more. |
| **Menus open, but neither ISO nor DRIVE appears** | The screens exist in the namespace but not on this build — or are reached only from the dead cluster. Route B (bind a surviving control) becomes the target, still behind G1–G4. |
| **No menu opens at all** | The fault is broader than three dials, and `F003`/`F041` should be re-read before any firmware plan. This would be the most informative and least welcome result. |

## 6. What this cannot establish

- Whether `ISOMENU`/`DRVMENU` are **displayable states of this build** or namespace
  leftovers. A dead path proves the path is dead, not that the screen is absent.
- Anything about ISO storage vs derivation (`D010`) — untouched by this check.
- Whether a host can drive the screen. `0xD212` is unreadable and `0x90xx` is off limits.

## Confidence

- **Confirmed:** `ISOMENU` and `DRVMENU` are slots 10 and 22 of the 407-slot enum in the 5.52
  image; `0xD212` is advertised and answers `0x201b` on query in two logged sessions.
- **Unknown:** everything the check is designed to answer.
- **Inferred:** that a menu route, if it exists, is cheaper than any firmware route by orders
  of magnitude. That inference does not need the check to be true of the *route*; it is why
  the check comes first.
