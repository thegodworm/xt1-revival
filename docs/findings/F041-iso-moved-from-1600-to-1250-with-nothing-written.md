# F041 — ISO moved from 1600 to 1250 with nothing written

**Date:** 2026-11-09, between 23:33 and 23:40 · **Experiment:** none — noticed in passing
**Amended:** 2026-11-10 00:30–00:37 — **answered: automatic ISO, not a fault**
**Camera:** `PC SHOOT FIXED`, `usb:003,005` then `003/007`, `003/008`
**Writes to the camera:** **none on 9 November.** No property was written since the capture
in `F037`, which triggers a release and writes nothing else. The 10 November runs wrote
`iso` once as a test (see §6) and touched nothing else.

---

## Task

Not a task — a reading that did not match its predecessors. The live-view window's title bar
(`F042`) reported `ISO 1250` at 23:40, where every previous read that evening had said 1600.
A setting moved and nobody moved it, which on this body is a claim worth pinning down rather
than shrugging at.

## Method

Three consecutive reads, then the surrounding state, then the camera's own enumeration:

```
xt1-gphoto2 --get-config iso            x3, one second apart
xt1-gphoto2 --get-config expprogram
xt1-gphoto2 --get-config capturemode
xt1-gphoto2 --get-config shuttercounter
xt1-gphoto2 --get-config iso            # Choice list
```

## Results

### 1. It is stable, and it is a legal value

```
iso read 1 : 1250
iso read 2 : 1250
iso read 3 : 1250

expprogram  : A
capturemode : Self-timer
counter     : 48861
```

`1250` is **choice 9** in the camera's own 21-entry list (`0 100` … `9 1250`, `10 1600`).
It is a value one step below where the body was, not a corrupted read.

### 2. We did not write it

Nothing in this session writes a property. The only mutations were a shutter release, a file
retrieval, a bus reset and an object deletion — `F037`, `F039`. `0x500F` (ISO) was last
written on 5 November, with EXIF proof (`F005`).

### 3. The timeline narrows the interval

| time | ISO | what happened |
|---|---|---|
| 23:17 | **1600** | session baseline, `F036`'s exp-26 context |
| 23:33 | **1600** | read alongside `capturemode`, after both re-enumerations |
| 23:34–23:36 | — | two live-view runs, 3 frames each (`F042`) |
| 23:40 | **1250** | title bar of the live-view window |
| 23:48 | **1250** ×3 | confirmed stable |

**The re-enumerations at 23:31–23:32 are before the 1600 read, not after it.** So the
obvious story — "the body came back from a disconnect in a different state" — does not fit
the measurement. What the interval does contain is **three preview sessions**.

### 4. Three candidates, and the one that fits best

**(a) Auto ISO, with the exposure mode on `A`.** `expprogram` reads `A`. If the ISO setting
is on its automatic position — which this project cannot see from the read, because the
property reports the *chosen* value — then the body picks ISO per scene, and 1250 beside 1600
is simply the meter moving. **Inferred, and it is the most likely explanation.** It would also
give the owner's *"random ISO"* report (`F022` §2) a mundane cause: an auto setting, doing its
job, on a body whose dials cannot tell them which mode they are in.

**(b) libgphoto2's preview path writing behind our backs.** The delete trace (`F039`) shows
libgphoto2 firing `0x1016 SetDevicePropValue` for `0xd38c` and `PriorityMode` around a *file*
operation, without being asked. A preview can plausibly do the same. **Not excluded.**

**(c) The body changing state on its own**, as `F022` concluded for Toy Camera. **Not
excluded**, but it is now the last resort rather than the first, because (a) explains the
same fact without inventing a fault.

The finding cannot choose between them, and it would be the same mistake `F022` made to pick
the dramatic one without a test.

### 5. What is unaffected

`F005`'s ISO **write** result stands: those frames carried EXIF ISO 400 and 200 as written, and
EXIF is independent of what the property reports now. The dial-independence story (`F032`,
`F036`) also stands — this is a property changing, not a dial producing a value.

### 6. Amendment, 10 November — the dull explanation was the right one

Three readings, in the order they arrived.

**(a) The owner read the setting off the body: ISO is on automatic, program `A`.** That is
on-camera ground truth and the project's best evidence class for a dial or menu position.
`expprogram` returned `A` over USB in the same run, independently.

**(b) The value moves at rest, with nothing happening at all.** `exp-31`'s predecessor
(`exp-30`, device `003/007`) read ISO three times one second apart:

```
iso read 1 : 2500
iso read 2 : 2000
iso read 3 : 2000
```

No preview, no write, no enumeration between those reads — the camera was idle apart from
being asked. **This is the measurement that closes the question.** The drift is not a
consequence of previewing, and it is not a single transition: it is what an automatic ISO
does when the meter moves. §Limitations below assumed one transition; that assumption is
now wrong.

**(c) The preview does not write ISO.** One traced preview (`--capture-preview --debug`,
2,985 lines) contains `0x1016 SetDevicePropValue` exactly three times, all of them
libgphoto2 settling the session:

```
0.142122  0x1016  (0xd38c)   session open
0.143837  0x1016  (0xd207)   session open
0.886665  0x1016  (0xd207)   after 0x1018 Terminate open capture
```

`0x500f` (Exposure Index / ISO) appears twice and **both are the capability listing**
printed by `print_debug_deviceinfo`, not a write. So libgphoto2 does write properties behind
the caller's back during a preview — `0xd38c` and `0xd207` — but **never ISO in this trace**.
Candidate (b) is Disproved for ISO, and remains live only as a general warning.

### 7. The consequence that matters for the revival

`--set-config iso=1600` returned **0** and the body read back **2000**. The write is accepted
at the protocol level and immediately superseded, because the automatic setting is in charge
and the property reports the chosen value rather than a commanded one.

So while ISO is automatic, **the property is not a hold-this-value channel**. Pinning ISO
from the host would first require taking ISO off automatic — and that setting is on the dead
dial. Whether any PTP route can turn automatic *off* is **Unknown**; nothing in this
project has tried, and `iso`'s own choice list contains no "AUTO" entry to select.

That is a real constraint on the accessory, not a defect in the camera: an exposure the host
sets can be *informed* by EXIF but not *reproduced* while the meter is choosing.

One counterweight, from the same night: the `0.6 s` capture in `exp-31` carried **EXIF ISO
1600**, the value the body chose. Automatic ISO does not corrupt the frame; it only makes
the frame's settings unknowable in advance.

## Evidence

- Reads quoted above, 9 November 23:33–23:48
- `protocol/usb-ptp/logs/exp-27-a-b-separating-20261109-232159/03-baseline.txt` — ISO 1600
- `protocol/usb-ptp/logs/exp-28-delete-object-20261109-232700/02-delete-debug.txt` — the
  unrequested `0x1016` writes
- `protocol/usb-ptp/logs/liveview-20261109-233449/`, `.../liveview-20261109-233604/`
- `protocol/usb-ptp/logs/exp-30-iso-provenance-20261110-003309/` — the three idle reads
  (`02-baseline.txt`), the traced preview (`03-preview-debug.txt`), the write read-back
  (`05-set-iso.txt`, `06-iso-after-write.txt`)
- `protocol/usb-ptp/logs/exp-31-shutter-20261110-003731/06-capture-a.txt` — EXIF ISO 1600
- Owner, 10 November, looking at the body: *"now camera is in A (automatic) mode"*

## Confidence

| claim | label |
|---|---|
| ISO read 1250 at 23:40 and 23:48, stable | **Confirmed** |
| ISO read 1600 at 23:33 | **Confirmed** |
| this project wrote no property in between | **Confirmed** — no write was issued |
| 1250 is a legal value for this body | **Confirmed** — camera's own enumeration |
| the body is in `A` with ISO on automatic | **Confirmed** — owner, on-camera; `expprogram=A` over USB |
| ISO changes at rest with no host activity | **Confirmed** — `2500/2000/2000`, one second apart |
| automatic ISO is what moves it | **Inferred** — the only candidate that fits, and the property cannot report "automatic" |
| libgphoto2 writes ISO during a preview | **Disproved** — no `0x1016` for `0x500f` in a 2,985-line trace |
| `--set-config iso=1600` holds while automatic is on | **Disproved** — exit 0, reads back 2000 |
| any PTP route can turn automatic ISO off | **Unknown** — untested, and no AUTO choice is exposed |
| auto ISO explains the "random ISO" after a disconnect | **Inferred** — the same setting, the same mechanism |

## Limitations

- Automatic ISO is an owner reading, not a machine reading. The property reports a number,
  never "automatic", so the setting itself cannot be confirmed over USB — only inferred from
  behaviour that matches it exactly.
- The `0x500f` disproof covers **one** traced preview on `003/007`. It is strong (a 2,985-line
  trace catches every request) but it is one session.
- The idle-drift measurement is three reads. Enough to show it moves, not enough to
  characterise the rate.
- A single transition is no longer a limitation: drift is now the expected behaviour.

## Next action

1. **Do not treat `iso` as settable while the body is on automatic.** Every future
   experiment that wants a known ISO must either accept the body's choice and read it back
   from EXIF, or first find a property that takes ISO off automatic. Until then, record ISO
   with a timestamp beside every frame.
2. **The camera cannot be asked about its own ISO mode.** If a route to the automatic
   setting exists, it is in the firmware's config table rather than in the PTP property —
   the same place `DRVMENU` and `RECS1LOCKISO` were looked for and not found. Low odds,
   cheap to re-check when the next firmware pass happens.
3. Nothing else. The question that opened this finding is closed: **the ISO moves because it
   is on automatic, and that is not a fault.**
