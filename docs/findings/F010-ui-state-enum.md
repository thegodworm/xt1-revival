# F010 — The table `ISODIAL` lives in is the UI state enum, not a settings table

> ⚠️ **CORRECTED 2026-11-06 by [F011](F011-isomenu-same-table-407-slots.md) — the
> extent below is wrong.** The table is **407 slots** at `0x82d984`–`0x830918`, not 232
> at `0x82ee06`. This walk stopped at index 174 (`PHOTOBOOKRESETOK`, which carries a
> `0x20` trailer its predicate rejected), missing the first **175** slots. Every number
> here is internally consistent with that shifted start — 407 − 175 = 232, and
> `ISODIAL`'s relative index 144 is absolute **319** — so self-consistency did not catch
> it. The `0x09` trailers called unexplained below are 3 of **21** (15 × `0x20`,
> 6 × `0x09`); they were the subset inside the truncated range.
>
> **What survives:** the identification of this array as the UI display-state enum
> (membership-based, and strengthened by the 175 recovered slots), the stride of 30, the
> `MAX` terminator, and the retraction of F008 §5's `ISODIAL` lead.
> **What does not:** the Confirmed extent, the `WLANSEARCHING` start, index 144, and —
> weakened per **D038** — point 2's "map of hidden screens". The enum also contains
> `IRDACONNECT` on identical footing, and the X-T1 has no infrared port.

- **Date:** 2026-11-05
- **Milestone:** 07 (static analysis — no camera involved)
- **Status:** **RUN** — static analysis of the publicly distributed vendor update image.
  The camera was not touched.
- **Artifacts:** `reverse-engineering/reports/ui-state-enum.tsv` (232 rows with offsets)
- **Headline:** **Retracts F008 §5's `ISODIAL` lead.** The table is the camera's
  **display-state enum** — 232 fixed-stride slots, `MAX`-terminated — so `ISODIAL` names
  *a screen*, not a stored setting. The lead evaporates. What replaces it is better than
  what it claimed to be: a complete, exactly-bounded enum with indices, which is a real
  asset for disassembly and for the hidden-screen hunt.

## Task

TASKS.md: *"Chase `ISODIAL` — the one firmware-side lead on objective #1."* Done while
waiting on the board's answer to the D030 step-2 gate, since it needs no camera and no
approval.

## Hypothesis

F008 §5 claimed `ISODIAL` sat in a **settings table**, and offered that as weak evidence
against D010's worry that ISO is a continuous derived read of the dial contacts with
nothing for a writer to write to. Expected to find the table's structure and ideally an
adjacent id or handler array.

## Method

Located `ISODIAL` at payload offset `0x82fee6` (one occurrence). Hexdumped the
surrounding region and measured the spacing between consecutive names:

```
0x82fe8c PCSAVESELECTVIEW      0x82feaa WLANSSIDSET      0x82fec8 WLANROUTERCHOICE
0x82fee6 ISODIAL               0x82ff04 WLANPASSSET      0x82ff22 ISOAUTOSET
```

Constant **0x1e = 30 bytes**. So it is a fixed-stride array of 30-byte name slots, not a
concatenated string blob. Walked the stride outward from the anchor while each slot held a
leading `A-Z` ASCII run followed by NUL padding, and dumped every slot with its index.

The first attempt stopped early at `ISOAUTOSET` because that slot carries a `0x09` byte
immediately after the name; the walk predicate was tightened to tolerate a short non-zero
trailer, which is what exposed the table's true extent.

## Results

**Table: payload `0x82ee06` – `0x830936`, 232 slots, stride 30.** First slot
`WLANSEARCHING`, last slot **`MAX`**.

A `MAX` sentinel at the end, and `LAST` at index 197, are the giveaway: this is a
generated enum-name array, and we therefore have its **exact** membership and ordering,
not a sample.

What is in it:

| Group | Examples |
|---|---|
| Menus | `RECMENU`, `MOVIEMENU`, `PLAYMENU`, `SETUP`, `RECQMENU`, `BUTTONSETTING`, `CONNECTSETTING` |
| Modal screens | `FORMAT`, `FORMATOK`, `RESETOK`, `SETDATETIME`, `SETLANGUAGE`, `VOLUMESET` |
| Display states | `LCDOFF`, `OSDOFF`, `OSDOFFTHUMB`, `OSDOFFNOERR`, `ENDING`, `LENSCLOSE` |
| Firmware-update screens | `UPDATEYES/NO/CANCEL`, `UPDATEPROCESSING`, `UPDATERETRYING`, `UPDATEERROR`, `UPDATEINITERROR`, `UPDATETARGETSELECT` |
| PictBridge / IrDA | `DPSSTART`, `DPSPRINTING`, `DPSDPOFPRINTCHK`, `IRDACONNECT`, `IRDAERR` |
| Wi-Fi / PC-save | ~40 `WLAN*` and `PCSAVE*` states |
| EVF guidance | 30 `AUSG_REC_*_EVF_H` / `_EVF_V` pairs — horizontal and vertical orientation variants |
| Sentinels | `LAST` (197), `LAST_MODEDIAL_ANIME` (198), `MAX` (231) |

**`ISODIAL` is index 144.** Its neighbours are `WLANROUTERCHOICE` (143) and
`WLANPASSSET` (145). That alone should have been the tell — a settings table does not
interleave an ISO entry between two Wi-Fi password screens, but a UI state enum ordered
by when features were added to the firmware does.

### The retraction

F008 §5's claim is **wrong**, and so is each of the two corroborations I attached to it:

- *"`ISODIAL` sits among setup/menu items"* — it sits among **screen names**. It denotes
  a display state for dial operation. That the firmware has a UI state for the ISO dial
  is unsurprising, and says nothing about whether ISO is **stored** or **derived**.
  **D010's open question is untouched by this** — neither strengthened nor weakened.
- *"`SHUTTERCOUNTER` is a value we have read over PTP, so the table is settings"* —
  `SHUTTERCOUNTER` here is a *shutter-count display screen* (a known hidden X-T1 screen).
  Reading a shutter count over PTP was never evidence about this table.
- *"`MOUNTADAPTER_*` matches the board's adapted lens"* — those four names are exactly
  the fields of the X-T1's real **MOUNT ADAPTOR SETTING** menu, i.e. menu *screens*. The
  match is real and means the opposite of what I used it for.

**The error, named:** I identified a table from its *neighbours* without establishing its
*extent*. Six adjacent names that happened to look configuration-ish were enough to label
232 slots. The fix was mechanical — measure the stride, walk to the sentinel — and cost
about ten minutes. It should have come before the claim, not after it.

This is a different failure from the three retracted verdicts (D019/D023/D027), which were
all "a downstream observation taken as evidence about an upstream action". This one is
**generalising from a local sample to a structure whose boundaries were never checked**.
Recording it as its own class, because the earlier guards would not have caught it.

### What the enum is actually worth

More than the claim it replaces, in three ways:

1. **It is complete and bounded.** `MAX`-terminated with stable indices, so any code that
   switches on a display state can be named from it once disassembly starts. Named states
   are the difference between reading a state machine and staring at integers.
2. **It is a map of hidden screens.** The board asked (request 3) about debug and hidden
   features. `SHUTTERCOUNTER`, `FUNCLOCK`/`FUNCLOCKSET`, `OSDOFF*` and
   `LAST_MODEDIAL_ANIME` are all screens that have no ordinary menu path on this body.
   Combined with F008's `OSD DEBUG MODE SCREEN SELECT` string, this is the surface to
   chase — and F009 confirmed service mode, which is plausibly how it is reached.
3. **It is a methodology test that passed.** Stride-and-sentinel extraction works on this
   image, so other generated tables in it can be bounded the same way — including the
   `ISOMENU` table at `0x82dab0`, which F008 also characterised from neighbours only and
   which should therefore be treated as unverified until it gets the same treatment.

> ⚠️ **F011: point 3 is wrong twice over.** The method did not pass — this walk was
> truncated at index 174, see the header. And there is no separate `ISOMENU` table to
> apply it to: `0x82dab0` is index 10 of *this* array. The method does work, but only
> with D037's additional requirement that the *stopping cause* be reported at each end,
> which is what distinguishes a measured boundary from a blind spot.

### An unexplained detail, recorded rather than explained

Exactly three of 232 slots carry a `0x09` byte immediately after the name:
`WLANNAMESET` (index 14, `0x82efaa`), `ISOAUTOSET` (index 146, `0x82ff22`) and
`SHUTTERCOUNTER` (index 154, `0x830012`). Nothing is claimed about why. It could be a flag, a
leaked field from an adjacent structure, or a build artifact. It is in the TSV so it is
not lost, and "three entries differ" is the kind of asymmetry worth having written down
before a theory exists for it.

> ⚠️ **F011: there are 21, not 3** — 15 carrying `0x20` and 6 carrying `0x09`. The three
> here are those at index ≥ 175, i.e. the ones inside this walk's truncated range. The
> other 18 are in the 175 slots it missed, and a `0x20` on `PHOTOBOOKRESETOK` (index 174)
> is what stopped it. Recording the asymmetry was right; it was a symptom of the
> truncation rather than an independent curiosity.
>
> A theory now exists, offered as Inferred: `0x09` is TAB and `0x20` is space, and the
> byte sits **inside** the name field, before the NUL — the stored string is literally
> `"ISOAUTOSET\t"`. That reads as stray whitespace in whatever source table generated the
> names. Its position is also what broke `fw-table-walk.py`'s first two attempts.

## Evidence

- `reverse-engineering/reports/ui-state-enum.tsv` — all 232 slots, payload offsets,
  trailer bytes, with the extraction parameters in the header comments
- Source image hash: `reverse-engineering/firmware/official/MANIFEST.sha256`
- Reproducible: the stride and bounds in the TSV header are sufficient to re-derive it

## Confidence

**Confirmed** that the table is a 232-slot, 30-byte-stride, `MAX`-terminated name array at
`0x82ee06`. Directly measured; the sentinel and the uniform stride are not matters of
interpretation.

> ❌ **RETRACTED by F011.** 407 slots at `0x82d984`. The stride and the `MAX` terminator
> stand; the slot count and the start do not. "Directly measured" was true of the stride
> and the terminator and **false of the start**, which no measurement established — the
> walk simply stopped there. Labelling a predicate's blind spot as Confirmed is the error
> D037 now exists to prevent.

**Observed / strongly inferred** that it is specifically the *display-state* enum. The
inference rests on membership — `LCDOFF`, `UPDATEPROCESSING`, `DPSPRINTING`, 30 EVF
orientation-variant guidance states — which admits no sensible reading as a settings
store. No disassembly has been done, so the code that indexes it has not been seen.

**Retracted:** F008 §5's `ISODIAL`-as-settings-entry lead, and the Inferred row for it in
F008's confidence summary.

## Limitations

- No disassembly. We have an enum, not its consumers. Ghidra is still not installed.
- The `ISOMENU` table at `0x82dab0` has **not** been bounded; F008's description of it
  rests on the same neighbour-reading method that failed here. Treat as unverified.
- Mapping enum indices to the values the firmware actually uses assumes the array order
  matches the enum order. Normal for generated tables, unverified here.
- Nothing here advances objective #1. The honest position on D010 is unchanged: whether
  ISO is stored or derived remains **Unknown** from the firmware side.

## Next action

1. Bound the `ISOMENU` table the same way, and re-examine F008 §5's claim about it.
2. Chase the hidden-screen set — `SHUTTERCOUNTER`, `FUNCLOCK`, `OSD DEBUG MODE SCREEN
   SELECT` — now that F009 confirms a service interface exists to reach them from.
3. Apply stride-and-sentinel extraction to the other generated tables before
   characterising any of them from neighbours again.
