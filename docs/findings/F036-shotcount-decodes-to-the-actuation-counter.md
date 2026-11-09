# F036 — `0xD154` carries the actuation counter in its upper 16 bits, and shutter speeds enumerate only in `M`

**Date:** 2026-11-09, 18:41–18:44 CET · **Experiment:** exp-02 (discover, read-only)
**Camera:** on the bus in normal mode (`04cb:02bf`), `usb:003,003`, enumerated 18:41:06
**Writes to the camera:** none, in either run. exp-02 opened no session at all; the exp-26
amendment opened read-only sessions — property reads only, no write, no release, no file
read, no card operation.
**Amended:** 2026-11-09, 23:18 — the `<<16` decoding is **Confirmed** by a second paired
read (`exp-26`). See §2.

---

## Task

The run that produced this finding was a routine `exp-02` discover sweep, and it is the last
thing this project did before it stopped on 9 November. It left five log files uncommitted
and no finding behind, so its contents existed only as raw output. Two questions were worth
asking of it:

1. **What state was the body actually in when the work stopped?** Every queued measurement
   is gated on the connection mode, and the mode has been mis-reported twice (`F029`,
   `D050`).
2. **Does a second read path agree with `shuttercounter`?** `F032`'s null was quoted for a
   day without a control for its own instrument (`F033` amendment), and `F034` then found
   the counter could move backwards. A second property carrying the same number is worth
   knowing about.

## Hypothesis

Going in: the profile would look like the 4 November capture in the same mode, with the
settings written on 4 November reverted by the 6 November factory reset. Nothing more was
expected.

**The second result below was not predicted.** `0xD154` was read as a pair of meaningless
large integers on two separate days and never looked at again; nobody had tried to decode
it.

## Method

Run on the host, camera pinned to its port:

```
source tools/xt1-env.sh
xt1-gphoto2 --debug --debug-logfile=<log>/…debug.txt --summary
```

gphoto2 2.5.28 against libgphoto2 2.5.31, both from the user-local prefix (`D001`), invoked
through `xt1-gphoto2` so the port is pinned and a missing Fujifilm device is refused
(`D047`). Output files:
`protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261109-184402.{summary,autodetect,lsusb,deviceinfo-raw,debug}.txt`.

Comparison instrument: the 4 November capture in the same mode,
`exp02-pc-shoot-fixed-20261104-221729.summary.txt`, diffed against this one with the
timestamp line excluded. The 6 November `--list-all` dump
(`exp-19-baseline-20261106-231749/02-listall.txt`) supplies a **same-session pair** of
`ShotCount` and `shuttercounter`, which is what turns the decoding below from a coincidence
into an observation.

## Results

### 1. The body is in `PC SHOOT FIXED`, confirmed from the camera

| | |
|---|---|
| `Device Capabilities` | `File Download, File Deletion, No File Upload` / **`Generic Image Capture, Open Capture`** |
| Storage | `store_10000001` `Still`, `store_10000002` `Live` — builtin RAM, **no `External Memory`** |
| `ReleaseMode(0xD201)` | present, `(readwrite)`, enumerating `[4]` |
| `SetUSBMode(0xD15D)` | `2` |
| `PriorityMode(0xD207)` | `2`, i.e. `USB` |

Image capture advertised, tethering-only properties served, and no card storage exposed —
this is the 168-property tethering profile, not `MTP(PTP)`'s four properties. **Confirmed**,
read from the camera rather than from the owner's report (`D009`, `D050`).

The run is the first full-profile capture after the desktop's `gvfsd-gphoto2` hold was
released (`F035`). Whether the desktop re-grabbed the device *during* this run was not
recorded at the time; nothing holds it now.

### 2. `0xD154 ShotCount` = the actuation counter shifted left 16 bits

Three readings exist. The middle one is paired, in the same `--list-all` dump, with the
status widget `shuttercounter` — which is the check that makes the rest meaningful:

| when | `ShotCount` as printed | unsigned | hex | `>>16` | paired `shuttercounter` |
|---|---|---|---|---|---|
| 4 Nov 22:17 | `3198812160` | 3198812160 | `0xBEAA0000` | **48810** | not read |
| 6 Nov 23:17 | `-1092943872` | 3202023424 | `0xBEDB0000` | **48859** | **48859** |
| 9 Nov 18:44 | `3202154496` | 3202154496 | `0xBEDD0000` | **48861** | not read in this run |

The low 16 bits are zero in all three. The 6 November widget prints the same 32-bit word as
a **signed** integer (`-1092943872`), while the summary prints it unsigned — that rendering
difference is the whole reason the value looked like noise on two previous days.

`TotalShotCount (0xD310)` carries the identical word in both summary captures, so the two
properties are one value read twice, not two counters.

**Confidence: Confirmed** — two paired sessions, the second one repeated inside the session.
The derivation above is left as it was written so the Observed → Confirmed step stays
auditable.

> **AMENDED 2026-11-09 23:18 — Confirmed, by the second paired read.**
>
> `tools/exp-26-counter-crosscheck.sh "PC SHOOT FIXED"` read both properties twice inside
> **one** gphoto2 invocation, so one PTP session, and the relation held in both:
>
> ```
> pair  shuttercounter   ShotCount      >>16    low16
> 1     48861            -1092812800    48861   0
> 2     48861            -1092812800    48861   0
> ```
>
> The 6 November pair is reproduced on another day. Two further things came out of it: the
> count was still **48861**, so nothing had fired in the four and a half hours since the
> 18:44 capture, and the body was still in the tethering profile — corroborated by `0xD154`
> answering at all, since `MTP(PTP)` exposes four properties and not this one. The mode
> label in the log is operator-supplied, as `D050` requires; the property set is what
> corroborates it.
>
> Log: `protocol/usb-ptp/logs/exp-26-counter-crosscheck-pc-shoot-fixed-20261109-231836/`.
> Because the pairing is now within one session *and* across two sessions, the only reading
> left open is what the zero low half means. See Limitations.

**What this does *not* buy.** It is a second **read path**, not a second witness. Both
properties almost certainly render the same firmware variable that `shuttercounter` already
exposes, so agreement between them says nothing about whether exposures were taken — `F032`'s
null still rests on `F033`'s mechanical gate, exactly as amended. What it does buy is that
the count can be read as an ordinary property read where the status widget is not in the
config tree.

### 3. The durable count has moved, and there is a new baseline

`F032` brackets the fault window at **48859** either side (6 Nov 23:18 → 9 Nov 00:04).
`F034` then saw 48860 twice and 48859 once, and withdrew monotonicity. At 18:44 on 9
November the stored count reads **48861** — 1 or 2 above the 00:24 readings.

So ordinary use on 9 November, after the fault was cleared, advanced the durable count.
Attribution of the increment is not possible: rising from 48860 by one and from 48859 by two
both land on 48861, and `F034`'s decrement means the two are indistinguishable. **Observed.**

**Consequence, and the reason this is the finding to resume from: the live baseline is
`48861`, not `48859`.** `TASKS.md` item 0a and `docs/RECOVERY.md` Step 5 both quote 48859 as
the figure to compare against; that is now a historical bracket point, correct for the fault
window and stale for anything measured from here on.

### 4. `0xD201` has never changed, across everything that has happened to this body

```
ReleaseMode(0xd201):(readwrite) (type=0x4) Enumeration [4] value: 4
```

Third reading — 6 November, 9 November 00:03 (`F032`), 9 November 18:44 — spanning a
factory reset, the fault, its clearance, and a change of connection mode. `current` and
`factory` were 4 in every one. This confirms `F032`'s note that the variation earlier
sessions saw was in libgphoto2's **label** (`single` vs `Self-timer`), never in the camera's
value.

### 5. `Exposure Time (0x500D)` enumerates nothing unless the exposure program is `M`

| run | `expprogram` (0x500E) | `0x500D` enumeration |
|---|---|---|
| 4 Nov 22:17 | `M` | manual shutter speeds enumerated, `30` … `32000000`; current `0.12 sec` |
| 9 Nov 18:44 | `A` | **`Enumeration []`** — zero members; current `2519842` |
| `MTP(PTP)` | not exposed | zero, for the unrelated reason that the property is absent |

`M` on 4 November was a state this project wrote (`F005`). The body's **resting** state is
`A`, which is the stuck-aperture-priority fault itself: the shutter-speed dial reports `A`
wherever it is put (`F003`). So the correlation has a candidate mechanism with nothing
invented — in `A` the camera derives the shutter speed, so it offers no legal values.

**Confidence: Inferred**, n=2 sessions in the same mode, plus a third row that is empty for a
different cause.

**Why it matters operationally:** `shutterspeed` is one of the writes `F005` verified in EXIF,
and it is now known to be offered an empty enumeration in the state the body actually sits in.
A host that validates against the enumeration would refuse it before the wire — the exact
`F020` failure mode, on a property known to work. The existing sequencing rule (`D008`,
`F002` §4b: handover and write in one invocation) already puts `expprogram` first and is now
measured rather than conventional.

### 6. The ISO enumeration is wider than the capability matrix records

`0x500F` on 9 November enumerates **21** members — `100 200 250 320 400 500 640 800 1000 1250
1600 2000 2500 3200 4000 5000 6400 12800 25600 51200` plus `4294967295` (Auto). The 4 November
capture enumerated **17**: `100`, `12800`, `25600` and `51200` were absent.

The wider set was already live at 00:22 on 9 November — `exp-25` logged `Choice: 0` …
`Choice: 20`, 21 entries. So this is not a change introduced during the 18:44 run.

The capability matrix quotes the 17-value list as *the* accepted set. That is a snapshot of
the body in one state, not a constant: the accepted ISO set is state-dependent like every
other enumeration here (`D043`). **Observed**; the mechanism is not established and no
candidate is offered.

### 7. Settings are at factory defaults, and two are not what 4 November recorded

The diff against 4 November is small and almost entirely explained by the 6 November factory
reset (`F032` recorded the same eight look settings at their defaults on 9 November):

| property | 4 Nov | 9 Nov | reading |
|---|---|---|---|
| `0xD001` Film Simulation | `4` | `1` (`PROVIA/Standard`) | reset |
| `0xD007` DRangeMode | `65535` (DR AUTO) | `100` | reset |
| `0xD136` FunctionLock | `3` | `1` | reset |
| `0x5005` White balance | `Automatic (2)` | `Automatic (2)` | unchanged — `exp-18`'s `Daylight` is not present, so that debt is discharged; by which event is **not** established here |
| `0x500E` Exposure program | `M` | `A` | written state, did not survive the reset |
| `0x500A` Focus Mode | `Manual Focus (1)` | `32769`, unnamed | **unexplained** |

Everything else in the two summaries is byte-identical, including the storage descriptors,
`MediaStatus 1`, the `0x5001`/`0xD242` battery queries refusing with `0x200A` (as they also did
on 4 November in this mode), and `0xD36A BatteryInfo1 = 4`.

### 8. The clock is one hour out, not twelve

Camera `0x5011` reads `20261109T194400` at a 18:44:02 host timestamp — **+1 h**, the same
offset the 4 November run shows (`20261104T231800` at 22:17:29). The 6 November session read
`20261107T111700` at 23:17, which is **+12 h**, and that is where the standing debt in
`docs/AGENT-GUIDE.md` §8 comes from.

That 6 November reading is where the standing debt comes from — it was taken on the evening
of the 6th, *after* the factory reset, so the reset did not produce it and the offset has
since been corrected to +60 min. **Observed**, three sessions total. A uniform +60 min is
what a stale daylight-saving setting looks like, and EXIF timestamps can be aligned against
host logs by subtracting one hour.

## Evidence

- `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261109-184402.summary.txt` — lines 37, 53–55,
  172, 180, 186, 192, 215, 254, 265
- `…-20261109-184402.lsusb.txt` — `Bus 003 Device 003: ID 04cb:02bf`
- `…-20261109-184402.autodetect.txt` — `xt1-gphoto2: pinned to usb:003,003`
- `protocol/usb-ptp/logs/exp02-pc-shoot-fixed-20261104-221729.summary.txt` — the diff's
  comparison side
- `protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt` — line 770
  `ShotCount … Current: -1092943872`; line 1205 `TotalShotCount` identical; line 119
  `/main/status/shuttercounter … Current: 48859`
- `protocol/usb-ptp/logs/exp-25-iso-drift-20261109-002223/01-iso-entry.txt` — `Choice: 0` …
  `Choice: 20`
- `protocol/usb-ptp/logs/exp-26-counter-crosscheck-pc-shoot-fixed-20261109-231836/` —
  `03-paired-read.txt` (four reads, one invocation, exit 0), `04-pairs.tsv`, `VERDICT.txt`
- kernel log, `--boot=all`: camera enumerations after `F035`'s census at 10:39:32 —
  **11:49:49, 11:55:22, 11:58:35, 18:41:06**, every one `idVendor=04cb, idProduct=02bf,
  bcdDevice= 5.52`

## Confidence

| claim | label |
|---|---|
| the body was in `PC SHOOT FIXED` at 18:44, read from the camera | **Confirmed** |
| `0xD154 ShotCount` = actuation count `<< 16` | **Confirmed** — 2 paired sessions, 5 readings |
| the durable count is **48861** as of 18:44 on 9 November | **Observed** |
| `0xD201` current and factory have been `4` at every reading | **Confirmed** |
| `0x500D` enumerates values in `M` and none in `A` | **Observed** |
| the cause is that the camera derives shutter speed in `A` | **Inferred** |
| the accepted ISO set is state-dependent (17 → 21 members) | **Observed** |
| settings at factory defaults, consistent with the 6 November reset | **Confirmed** |
| the clock offset is +1 h on 9 November, was +12 h on 6 November | **Observed** |
| `Focus Mode = 32769` | **Unknown** — recorded, no mechanism offered |

## Limitations

- **The low 16 bits have only ever been zero.** Five readings across two paired
  sessions, consistent with the field being reserved — but a value that is zero
  every time cannot be ruled out from these samples, so the shift is Confirmed
  while the meaning of the low half stays Unknown.
- **Not an independent witness.** `0xD154`, `0xD310` and `shuttercounter` are three views of
  what is most likely one stored value, so the second read path does not strengthen `F032`.
- The `0x500D`/`0x500E` correlation is two sessions in one mode. The `MTP(PTP)` row is not a
  third data point — that property is absent there.
- Nothing in this run observed the fault, the release, or the power switch. It takes no
  exposures and writes nothing, so it is a baseline and not a measurement of anything wrong.
- `0xD201` was **not** asked. `D072` requires the owner present for the write, and no
  attempt was made; the enumeration above is a descriptor read.
- Whether the desktop's `gvfsd-gphoto2` re-grabbed the camera during this run was not
  recorded (`D073`). Nothing holds it now.

## Next action

1. **Use `48861` as the live actuation baseline.** Everything from here compares against it;
   48859 is the fault-window bracket and stays in `F032` unchanged.
2. ~~Read `shuttercounter` and `ShotCount` in the same session, once.~~ **Done 9 November
   23:18**, live, in the tethering profile: `tools/exp-26-counter-crosscheck.sh` confirmed
   the relation twice inside one session. The script is kept for re-checking after any
   event that restarts the body's firmware.
3. Then the queue as it stands: the `F032` (a)/(b) separating test, `exp-21`, `exp-20`, and
   Experiment 7 run 6 — all of which need the body in this same profile, which this run
   proves it was in two and a half hours before the work stopped.
