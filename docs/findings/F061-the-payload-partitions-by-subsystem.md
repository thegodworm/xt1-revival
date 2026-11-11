# F061 — The payload is partitioned by subsystem, and string tables are walked, not loaded

- **Date:** 2026-11-11
- **Milestone:** the update-path hunt, fifth bite — following the pointers
- **Status:** **map produced**, one mechanism established, no camera contact. Read-only static work
  on the official image.
- **Headline:** of 448 absolute string references that resolve under the image-wide delta, the
  distribution is not random: everything below `0x700000` points at **WiFi/P2P** text, the main
  module owns the **font**, **sqlite** and **P2P-log** blocks, and **119 of 120** P2P slots have
  **no `ldr` site at all**. The strings are reached through a **table base**, so a missing load site
  says nothing about use — which also explains why the string chain could never find a consumer.

## 1. Method

Every dword whose value equals `string_offset + 0x0123ffb8`, with `0x0123ffb8` the delta `F060`
established image-wide; 12,612 printable runs of ≥8 bytes were candidates and **448 references**
resolved. Each target string was classified by keyword (WLAN/P2P, print/DPS, update, sqlite, font,
jpeg/exif, filesystem, network, UI/camera) and each source bucketed into 256 KiB regions.

## 2. What each region points at

| source region | refs | dominant targets |
|---|---|---|
| `0x140000` | 6 | WLAN/P2P 5 |
| `0x180000` | 8 | WLAN/P2P 7 |
| `0x1c0000` | 19 | other 11, WLAN/P2P 7 |
| `0x200000` | 13 | WLAN/P2P 7, other 6 |
| `0x380000` | 41 | other 25, **WLAN/P2P 16** |
| `0x500000` | 21 | **WLAN/P2P 14**, other 7 |
| `0x540000` | 9 | WLAN/P2P 7 |
| `0x600000` | 4 | other 2, WLAN/P2P 2 |
| `0x700000` | 9 | other 9 (main module) |
| `0x800000` | 22 | **font 17** |
| `0xa40000` | 46 | other 44 |
| `0xa80000` | 34 | other 24, **sqlite 10** |
| `0xac0000` | 84 | other 68, **sqlite 11**, update 4 |

Most-referenced targets:

| target region | inbound | contents |
|---|---|---|
| `0xa00000` | **192** | WLAN/P2P 119, other 73 — the WiFi message block |
| `0xac0000` | 101 | other 76, sqlite 20, update 4 |
| `0xa40000` | 66 | other 65 |
| `0x800000` | 33 | font 17 |
| `0x5c0000` | 11 | other 11 |

**Reading:** the payload is not one program. Everything under `0x700000` references WLAN/P2P text;
the main module at `0x700000+` holds the font tables (`0x800000`), the sqlite engine
(`0xa80000`/`0xac0000`) and the WiFi *message* block (`0xa00000`). The four `update` hits are
sqlite's own `UPDATE … SET` SQL plus the UI enum names — `F058`'s finding, arriving again from the
other direction.

## 3. The WiFi stack is wpa_supplicant-shaped

The P2P strings are not generic labels; they are the debug text of a known codebase:

```
'P2P: * Dialog Token: %d'          'p2p_group_client: dev=%02x:%02x'
'p2p_primary_device_type=%s\n'     'P2P: Parsing WPS IE'
'p2p_dev_capab=0x%x\np2p_group_c'  'P2P: Device Password ID: %d'
```

`p2p_group_client:`, `p2p_primary_device_type=` and `p2p_dev_capab=` are **wpa_supplicant /
hostapd** identifiers. **Inferred:** the `0x000000`–`0x6FFFFF` region carries a wpa_supplicant
derivative, which is why `F059` found no card loader there and no strings for one.

> **Correction, 2026-11-11 (`F062`).** Two things in this section are wrong. First, the *scan* was
> ARM-only, and the WiFi stack is **Thumb** — with Thumb included the figure is 126/132 without a
> consumer, not 119/120, so the observation survives but its precision does not. Second, and worse
> for the mechanism: the largest run of adjacent slots is **3 entries** and **no dword points at
> that run**, so there is no table to walk. The "logging framework indexes a message table" reading
> is **retracted**; what the 126 slots are consumed by is **Unknown**.

## 4. The mechanism that matters: 119 of 120 slots have no load site

| measurement | value |
|---|---|
| WLAN/P2P string references | 120 |
| sources by region | `0x380000` 16, `0x500000` 14, `0x180000` 7, `0x200000` 7, `0x400000` 7 |
| slots with **no** `ldr` site pointing at them | **119 / 120** |
| the single site | payload `~0x190920` (region `0x180000`) |

If each `printf`-style call loaded its own format string, every slot would have a site. They do
not. A table of string pointers, walked by one logger that takes the base plus an index, produces
exactly this: **many slots, almost no per-slot loads**. So the P2P block is a **message table for a
logging framework**, and the code that references it loads the *table*, not the entries.

Two consequences, both of which should change how strings are used in this project:

1. **A slot proves a table points at the string. A missing `ldr` site proves nothing** — the
   consumer may index the table instead of loading the entry. `F057`'s chain is sound about
   *slots* and weaker about *sites*.
2. **The card-path zeros get sharper, not softer.** `F057` found **0 slots** for
   `A:\FWUP`, `1.DAT`, `\FAUPxxxx`, `UTPRINT.MRK` and the record start. Zero *slots* means not even
   a table entry points at them, which the logging framework cannot explain away: these strings are
   not in any pointer table in the image. They are reached by arithmetic or not at all.

## 5. Answer to the question asked

**What references the P2P string block?** Its own subsystem's logging tables — 120 slots spread
across `0x180000`, `0x200000`, `0x380000`, `0x400000`, `0x500000`, consumed through a table base by
a wpa_supplicant-style logger. Not the updater, not the main app, and not a card reader.

**Which subsystem owns which region?** `0x000000`–`0x6FFFFF` WiFi/P2P (wpa_supplicant-shaped);
`0x700000`–`0xAFD000` the main application, containing font tables (`0x800000`), sqlite
(`0xa80000`+), and the WiFi message block (`0xa00000`); above `0xAFD000` mostly sqlite and tail
data. The card-loader is not in the WiFi stack, and `F059`'s secondary code is that stack.

## 6. Confidence

- **Confirmed:** 448 resolvable string references and the region×class distribution above; 119/120
  P2P slots having no `ldr` site; the one exception's location.
- **Inferred:** that the P2P block is a logging framework's message table (the slot/site ratio is
  the evidence, and no framework header has been read); that the WiFi stack is wpa_supplicant-derived
  (string identity, not symbol identity).
- **Unknown:** which function owns the logger; whether the update path shares this framework.
- **Not claimed:** that the update path is absent from `0x000000`–`0x6FFFFF`. The map labels what
  each region *references*, and a subsystem that never logs is invisible to it.
