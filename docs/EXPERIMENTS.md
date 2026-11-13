# Phase 1 experiment protocols

Experiments run in order. Each one either answers its question or produces a documented
reason it cannot be answered. A refusal is a result — record it with the **Disproved**
label rather than retrying hopefully.

Who does what: the agent can enumerate, send commands, read logs and capture traffic.
The agent **cannot** rotate a dial, press a camera button, or see the camera's LCD. Every
on-camera verification is the user's hands. Steps are marked accordingly.

---

## Experiment 0 — What position do the dead dials report? 🖐 user

**Question:** The ISO and DRIVE dials are physically stuck/dead, but the camera still
reads *something* from them. Which position? And is that position one whose value is
configurable from the undamaged rear menu?

**Why first:** this is the cheapest experiment in the project and it can retire
objective #1 outright. The X-T1's ISO dial positions `A` and `H` are pointers to
menu-stored values, not fixed values — see
[F002 §4](findings/F002-libgphoto2-xt1-support.md). If the dead dial reports `A`,
Auto-ISO is live and its range is set from the rear buttons: working ISO control,
no hardware, today.

**Method** (camera only, no computer, ~15 minutes):

1. Power on. Put the camera in **M** (manual) exposure mode so nothing is auto-adjusting
   on you.
2. Read the ISO shown in the viewfinder / on the rear LCD. Record it verbatim —
   including whether it displays as a number, `A`, `AUTO`, `H`, or blank/dashes.
3. Press `DISP/BACK` to cycle display modes if ISO is not visible, and check the
   `Q` (quick menu) screen — it shows ISO explicitly.
4. Open `MENU → SHOOTING MENU → ISO`. Record what it shows and whether it will let you
   change anything. On a working X-T1 this item is typically greyed out or absent because
   the dial owns ISO — if it is *not* greyed out, that is a significant finding.
5. Open `MENU → SHOOTING MENU → ISO AUTO SETTING` (AUTO1/AUTO2/AUTO3). Record whether
   you can enter it and edit the DEFAULT SENSITIVITY / MAX SENSITIVITY / MIN SHUTTER
   SPEED values.
6. Same for the DRIVE dial: what drive mode does the camera currently behave as? Take
   two frames holding the shutter — single frame or burst? Record which.
7. **If step 2 showed `A`:** set an ISO AUTO range, take a frame in low light and one in
   bright light, and confirm the ISO actually varies. That confirms Auto-ISO is live.

**Record:** `docs/findings/F003-dial-positions.md`.

**Decides:** whether objective #1 needs any hardware at all, and what the realistic
ceiling is for objective #2.

> Menu paths above are from the X-T1 as documented; the exact wording on firmware 5.52
> may differ slightly. Record what your camera actually says, not what this file says.

---

## Experiment 0 — RESULT

**Run 2026-11-04.** The ISO dial reports a fixed number and `ISO AUTO SETTING` is greyed
out, so the zero-hardware Auto-ISO route is **Disproved**. DRIVE is stuck at single frame
(benign). The camera is additionally stuck in **Av mode**, implying a third damaged
control. Tether menu wording: `MTP(PTP)` / `PC SHOOT AUTO` / `PC SHOOT FIXED` — use
**`PC SHOOT FIXED`** for all USB experiments. Full result:
[F003](findings/F003-dial-positions.md).

---

## Experiment 0b — Are there any menu-side ISO levers left? 🖐 user

**RESULT: both levers Disproved.** ISO *is* assignable to an Fn button and the `Q` menu
*does* show an ISO tile — neither will change the value. Shutter-speed dial confirmed dead
(display stays at `A`). See [F003 Experiment 0b](findings/F003-dial-positions.md) and
[D010](../DECISIONS.md).

**Question:** Experiment 0 killed the Auto-ISO route, but it was only ever one of the
possible menu-side workarounds. Two remain unchecked, both on the undamaged rear controls,
both a couple of minutes. If either works, objective #1 is solved with no hardware and no
protocol work at all, and the rest of Phase 1 becomes about shutter speed instead.

**Method** (camera only):

1. `MENU → SET UP → FUNCTION (Fn) SETTING` (wording may vary on 5.52). Open the
   assignable-function list for any Fn button and **look for `ISO`**. If it is there,
   assign it, press the button, and check whether you can actually change ISO — then
   confirm it took effect by shooting a frame and reading its EXIF.
2. Press `Q`. Find the ISO tile. Try to change it with the command dial. Record whether it
   is editable, display-only, or greyed out.

**Honest expectation:** **Unknown**, in both directions. Fujifilm had no reason to expose
ISO on an Fn button of a body that has a dedicated ISO dial — but they also ship one
firmware across a product line, and `PTP_DPC_FUJI_SetFunctionButton` (`0xD361`) exists as a
settable property, which means the assignment table is data rather than hard-wiring. Two
minutes of looking beats either guess.

**If the menu refuses but the property exists:** `0xD361` is writable over PTP in
principle, so "the menu will not let me assign ISO to an Fn button" is not necessarily the
end of that route. That is a Milestone 05 thread, not a Phase 1 one.

**Record:** append to [F003](findings/F003-dial-positions.md).

**Decides:** whether objective #1 is genuinely hardware-only.

---

## Experiment 1 — Does the camera appear over USB? 🖐 user plugs in · 🤖 agent runs

**Question:** does libgphoto2 see and claim this body?

**Method:**

1. 🖐 On the camera, set the PC connection mode to **`PC SHOOT FIXED`** — *not*
   `MTP(PTP)`. The menu's exact options on this body are now known
   ([F003 §3](findings/F003-dial-positions.md)): `MTP(PTP)` / `PC SHOOT AUTO` /
   `PC SHOOT FIXED`. `MTP(PTP)` presents a storage-oriented profile with a minimal
   property set, which looks exactly like "remote control is impossible" but isn't.
   `FIXED` is preferred over `AUTO` because it removes any question of whether the camera
   switched profiles at the right moment. This menu is on the undamaged rear controls.
2. 🖐 Connect the camera to the host with a **data** USB cable (the X-T1 uses micro-USB;
   many micro-USB cables are charge-only). Power on.
3. 🤖 `tools/exp-01-02-discover.sh`

**Watch for:** `Could not claim the USB device` means the desktop's `gvfsd-gphoto2`
auto-mounted the camera first. The script tries to release it; if it persists, close any
file manager window that popped up.

**Decides:** whether the USB channel exists at all.

---

## Experiment 2 — Which properties does the camera *actually* advertise? 🤖 agent

> **This protocol was rewritten on 2026-11-04.** Its first version said `--list-config` is
> "the camera's answer, not the driver's". That is false for Fuji. libgphoto2 injects 60
> property codes into every Fuji body's DeviceInfo, 44 of them observed on an **X-T3**.
> Following the old protocol would have produced a capability matrix full of properties
> this camera never claimed to support — the directive's §4 warning, reached by a route the
> directive did not anticipate. See
> [F002 §5](findings/F002-libgphoto2-xt1-support.md) and [D006](../DECISIONS.md).

**Question, in strict order:**

1. **Does the camera support opcode `0x902B` (`PTP_OC_FUJI_GetDeviceInfo`)?** If yes, the
   driver discards its fabricated list and replaces it with the camera's real one — and
   everything downstream is trustworthy. If no, every property needs individual
   confirmation. This is now the first thing the script reports.
2. What does the **raw** `GetDeviceInfo` response contain, read from the `--debug` log
   before the driver's fixup is applied?
3. For each candidate property, what does **`GetDevicePropDesc`** return? This is the
   authority: it carries the camera's own `GetSet` flag (read-only vs read-write) and the
   real allowed values, and it fails outright on a fabricated code.

Run by the same script as Experiment 1, which captures a full `--debug` log for exactly
this reason. The entries that decide the project, in [D007](../DECISIONS.md)'s revised
order:

| Config key | Objective | What its absence would mean |
|---|---|---|
| `iso` | #1 ISO control | ISO not addressable via gphoto2; next step is raw PTP to `0xD02A` (`FUJI_ExposureIndex`), not surrender |
| `shutterspeed` | the stuck Av mode | shutter speed not addressable; the camera stays in Av |
| `capturemode` | #2 DRIVE control | drive mode not addressable — least costly of the three, since it is stuck at single frame |
| `prioritymode` | dial authority | no vendor-sanctioned host handover; writes likely lose to the dials |

**Do not** mark anything controllable because it appears in `--list-config`. For this
vendor, appearing there does not even establish that the camera knows the property exists.

**Decides:** what Experiments 3 and 4 can even attempt, and whether the matrix can cite
`--list-config` at all.

### Experiment 1+2 — RESULT, first run

Run 2026-11-04 against the physical camera. **Firmware 5.52 verified from the camera**,
serial `59333130303415111953B03021E39A`, detected as the capture-flagged
`Fuji Fujifilm X-T1` entry. See
[F004](findings/F004-usb-enumeration-mtp-mode.md).

But the camera answered in its **`MTP(PTP)` storage profile** — 4 device properties, 24
operations, `No Image Capture`, empty `Capture Formats`, none of `0x500F` / `0xD201` /
`0xD207` / `0xD219` / `0x902B` advertised. The connection menu had never been changed from
the X-T1's default, so this is the exact false negative
[F002 §3](findings/F002-libgphoto2-xt1-support.md) was written to prevent.
**No verdict on ISO writability follows from it** ([D009](../DECISIONS.md)).

Confirmed as a side effect: libgphoto2 appends 60 fabricated Fuji property codes, and the
camera rejects every one with `0x200A DeviceProp_NotSupported` from `0x1014`. D006 is now
observation rather than inference.

---

## Experiment 2b — Re-enumerate, per USB mode 🤖 agent · 🖐 one menu change

Experiment 2 must be re-run once per camera-side USB connection mode, because the mode
determines the entire property set. Scripted:

```bash
tools/exp-02-mode-check.sh "PC SHOOT FIXED"
```

The mode label is a required argument and is recorded in the log name and output. The
script refuses to run without it — per [D009](../DECISIONS.md) rule 1, enumeration output
is inadmissible to the capability matrix unless the mode is recorded for that session.

What it does: `lsusb` → `--auto-detect` → debug `--summary`, then isolates the camera's
**pre-fixup** `DeviceInfo` (the first of the two dumps in the debug log) and checks it for
`0x500F`, `0xD207`, `0xD201`, `0xD219`, `0x100E`, `0x902B`, `0x1016`. Read-only: no
`SetDevicePropValue`, no vendor opcodes. It then prints one of three verdicts, and in the
negative case explicitly declines to run Experiment 3 rather than manufacturing a result.

**User action required first:** `MENU → SET UP → CONNECTION SETTING → PC CONNECTION MODE
→ PC SHOOT FIXED`. Rear controls only, so reachable on the damaged body. The camera may
need a cable re-seat or power cycle to re-enumerate afterwards.

**Decides:** whether objective #1 has a USB route at all. If `PC SHOOT FIXED` yields the
same four-property storage profile, USB is out and the Wi-Fi channel becomes primary.

---

## Experiment 3 — Can ISO be written, and does it stick? 🖐 + 🤖 together

**The central experiment of Phase 1.** Needs the user watching the camera while the
agent sends commands, so it has to be a live session.

**Method:**

> **Sequencing, and why it decides the verdict.** libgphoto2 performs the
> `prioritymode = USB` handover only inside `camera_prepare_capture()`, and *reverses* it
> afterwards. A bare `gphoto2 --set-config iso=1600` therefore writes while the camera is
> still in `Camera` priority — exactly the condition under which the dials are expected to
> win. And a PTP session does not outlive the process, so the handover and the write must
> be **one command line**. Getting this wrong produces a convincing false "Disproved".
> See [F002 §4b](findings/F002-libgphoto2-xt1-support.md) and [D008](../DECISIONS.md).
>
> ```bash
> # right: one session, handover then write
> gphoto2 --set-config prioritymode=USB --set-config iso=1600 --get-config iso
> # wrong: two sessions — the handover is gone before the write lands
> gphoto2 --set-config prioritymode=USB
> gphoto2 --set-config iso=1600
> ```

1. 🤖 Read and record the starting value: `--get-config /main/imgsettings/iso`
   (exact path from Experiment 2). Note whether it is flagged `READONLY` — for Fuji,
   gphoto2 drives ISO through the *generic* `_put_INT` setter on a plain integer field, so
   it will happily accept a value the camera will reject.
2. 🤖 Attempt the handover and the write **in a single invocation**, in this order:
   `prioritymode=USB`, then `iso=<new value>`. Record the handover's own success or
   failure as a result in its own right — if `prioritymode` cannot be set, nothing after
   it is interpretable. Where raw PTP is available, precede it with `0xD38C` ← 1.
3. 🤖 Choose the value deliberately: a legal ISO on the X-T1's native scale (200, 400,
   800, 1600, 3200, 6400) and at least two stops from whatever the dial is reporting, so
   that "did it change?" is unmistakable on the camera's display.
4. 🖐 **Look at the camera.** Does the displayed ISO change? This is the question. A
   `--set-config` that returns success proves only that the camera accepted the packet.
5. 🤖 Re-read the property. Does it report the new value?
6. 🖐 Take a frame. 🤖 Pull the EXIF off the resulting file. **Does the EXIF ISO match
   the value we set?** This is the only test that cannot be faked by a property cache —
   EXIF reflects what the sensor pipeline actually used.
7. 🤖 Unplug/replug and re-read. Does the value survive, or does the dial reassert?

**Four possible outcomes, all publishable:**

| Outcome | Meaning | Label |
|---|---|---|
| Write succeeds, display changes, EXIF matches, survives reconnect | objective #1 solved over USB | Confirmed |
| Write succeeds, display changes, EXIF matches, reverts on disconnect | solved *while tethered* — changes the product to "controller must stay attached" | Confirmed, with constraint |
| Write returns success, display/EXIF unchanged | the camera is lying, or the dial wins | Disproved for this interface |
| Write refused | ISO not writable on this body | Disproved; go to Experiment 5 |

Step 6 is why this experiment cannot be skipped or shortcut. Step 2 of the plan's
central concern — that a write is accepted and then reverted — is only detectable by
checking EXIF and by reconnecting.

**Record:** `docs/findings/F004-iso-write.md` and the capability matrix.

---

## Experiment 3 — RESULT

**Run 2026-11-04 in `PC SHOOT FIXED`. Confirmed.** ISO was written over PTP and the
camera exposed frames at the written value — `400` and `200`, two separate frames, both
in EXIF. Within-session read-back agreed; a fresh session reverted to `1600`, so the
write is **session-scoped**. Step 5 (EXIF) is the step that made the difference: steps
1–4 alone would have produced the wrong verdict. See
[F005](findings/F005-iso-write-confirmed.md) and [D015](../DECISIONS.md).

Shutter speed (`0x500D`, not the predicted `0xD219`) and exposure program were written
and honoured in the same session, which addresses the stuck-Av problem and retires
Experiment 3b.

---

## Experiment 4 — Can DRIVE mode be written? 🖐 + 🤖

Same structure as Experiment 3, against `capturemode`. Accepted values per the driver:
`Single frame`, `Continuous low speed`, `Continuous high speed`, `Self-timer`,
`Mup Mirror up`.

Verification is behavioural, not just a property read: 🖐 hold the shutter and count
frames. A property that reports "Continuous high speed" while the camera fires one frame
is a failed write that reported success.

**Note the ceiling:** the X-T1's physical drive dial has positions the driver has no
value for (BKT, ADV, multiple exposure, panorama, movie). Even a fully working
`capturemode` is a partial replacement. Record that honestly rather than claiming the
DRIVE dial is "restored".

---

## Experiment 5 — Why was the write refused? 🖐 needs root — **not needed for ISO**

**Status: retired for ISO.** The ISO write succeeded
([F005](findings/F005-iso-write-confirmed.md)), so there is no refusal to diagnose. Kept
on the books for DRIVE, where `0xD201` refuses every value but the one it reports, and
where the `--debug` route below is the cheap first move.

Only if a write fails. Captures the actual PTP exchange to distinguish
"the driver never sent it", "the camera returned an error code", and "the camera
accepted it and then changed it back".

```bash
sudo modprobe usbmon
sudo tshark -i usbmon1 -w protocol/captures/exp05-iso-refusal.pcapng
# then re-run the failing set-config
```

Needs a password, so it is a hands-on step. `gphoto2 --debug --debug-logfile=` gets most
of the way there without root and should be tried first — it logs the PTP opcodes and
response codes directly.

---

## Experiment 6 — The Wi-Fi channel 🖐 + 🤖

Not in the currently approved scope. Noted here because the local libgphoto2 build
includes the **`ptpip`** iolib ([F001](findings/F001-host-environment.md)), which is the
transport Fujifilm's wireless remote uses — so this channel is reachable with the tooling
already in place when it is approved.

---

## Risk and cost of everything still open — 2026-11-12

Requested before the next round, because the queue mixed experiments whose costs differ by three
orders of magnitude and whose risks differ by more. The point of this table is not to rank by
interest; it is to make sure **a cheap class is never skipped in favour of an expensive one, and an
expensive one is never spent on a question a cheap one already answers.**

### Risk classes

Each class names what can actually be lost, not how alarming it sounds.

| class | contact | worst case | undo |
|---|---|---|---|
| **R0** | none — desk only | hours wasted, and a finding that has to be retracted in public | the project already has 6 retractions; the cost is credibility, and it is real |
| **R1** | cable, **reads only** | a wedged session (`0x2019` on writes) | power cycle; this body has been through dozens |
| **R2** | property/setting **writes** | a setting silently not applied, and a *false finding* | write the old value back; the damage is to the evidence, not the camera |
| **R3** | card writes | the card's contents | reformat **in the camera** (exFAT, 128 KiB clusters — the body's own choice) |
| **R4-stock** | **flash**, stock payload | the update runs and writes **stock code** | nothing to undo: the body ends up running what it already runs |
| **R4** | flash, modified payload | a body that does not boot | **none.** `G3` stands: no boot-ROM recovery, `ffre` abandoned, one public X-T1 brick (`F047`) |
| **R4+** | flash a container **outside anything the body has seen** (wrong length, truncated) | a write that begins and cannot complete | none, and with the least warning of any class |

`G4` is satisfied (`D075`): the owner accepted an unrecoverable body in writing, so R4 is a decision
rather than a gate. That does **not** move R4+ into the same class — accepting a risk is not the same
as spending it on a question that has a cheaper form.

### The table

Ordered by risk class, then by cost. "Cost" is hands-on time including staging, not the run alone.

| # | experiment | class | cost | what it answers |
|---|---|---|---|---|
| 1 | **Did the screen show `NEW 5.5x` on the refusals?** (`F065` §4) | none | one question | early vs late field gate — decides whether the payload is read at all |
| 2 | **Send the drafted FujiHack/`fffw` ask** (`OUTREACH-ask-fujihack.md`) | none | 1 min, then waiting | possibly the checksum rule outright; at worst silence |
| 3 | `fw-find-proptable` re-run: **uint32 + byte-swapped** | R0 | ~5 min | whether `F019`'s negative was an encoding artefact |
| 4 | **Distinctness floor** on the discrimination check | R0 | ~30 min | makes any future proptable negative mean something |
| 5 | Normal-mode USB descriptor (`lsusb -v -d 04cb:02bf`) | R1 | ~1 min | PTP vs service interface contrast, measured rather than cited |
| 6 | `0xD01C` `GetDevicePropDesc` | R1 | ~2 min | the noise-reduction scale; unblocks recipes |
| 7 | **Experiment 11** — is reported ISO metered? | R1 | ~70 s | whether Auto-ISO is live on this body |
| 8 | ISO shown on the display (5 s, owner's eye) | R1 | 5 s | whether the OLED is redundant or the only honest surface |
| 9 | Restore white balance to `Automatic` | R2 | ~1 min | an owed restore, not a question |
| 10 | `AUTO POWER OFF` → `OFF` | R2 | ~1 min | removes the commonest cause of a lost session |
| 11 | Experiments 18 / 19 / 20 | R2 | 15–20 min each | the write-window model |
| 12 | **Experiment 7, run 5** — does the body's own button honour a host-written ISO? | R2 + press | ~10 min | the product's shape: camera accessory vs tethered rig |
| 13 | **Duration re-measure of the `5.57-bad-field` control** | **R4-stock** | ~10 min | **does a refusal follow a 42.6 MB read?** — the field-over-payload question, bought with an image that cannot change what runs |
| 13′ | **`5.59-stock-field`** — one payload byte edited, checksum field left at stock (`controls/5.59-stock-field/`) | **R4** | ~10 min | the one combination never crossed: **must the field track the payload?** Refused keeps payload patching blocked and kills the delta rule for good; accepted makes payload patching possible with the stock field, today |
| 14 | Head module third anchor (exception vector table) | R0 | 2–4 h | a base for the head, by a method that does not need pointer population |
| 15 | 407-run backward boundary; the `0x830adc` run | R0 | 1–2 h each | table extents (`F058` gave the forward end) |
| 16 | `cfgdata` region map; resolve `08 FW Version: 2.39` | R0 | ~1 h | what the dump's populated regions are |
| 17 | Film-simulation payload characterisation | R0 | days | the last unnamed region (`F061` mapped the rest) |
| 18 | `0xD201` from the values, not the table | R0 | hours | the surviving DRIVE lead |
| 19 | **Truncation ladder** (`0x214` / 1 MB / 10 MB) | **R4+** | 3 flashes, ~1 h | gate position — **but only if 13 and 1 leave it open** |

**Barred, not ranked:** vendor-opcode probes `0x900C`/`0x900D`/`0x901D` — `SAFETY.md` forbids
"vendor opcode fuzzing", and a single unknown opcode is indistinguishable from a setter until it has
been run. They stay closed until something establishes they are getters. `cfgdata write`, `ram write`,
`rtc write`, `xe2 firmware`: `D029`, unchanged.

### What the ordering is for

**1. Nothing above item 13 can hurt the camera.** That is the whole result: the largest block of
remaining questions — eleven items, from a 5-minute scan to a multi-day characterisation — is R0/R1,
and none of it is blocked on a flash.

**2. Item 13 exists because of item 19.** `F065` §6 proposed the truncation ladder as the follow-up to
an early/late answer. That was wrong in one respect: the ladder is **R4+**, and it is the only item in
this table where the body could receive a file unlike anything it has been given — a container whose
declared length and actual length disagree. The same question ("was the payload read before the
refusal?") is answerable by **timing a refusal that has already happened once**, using an image whose
payload is stock in all 42,598,940 bytes. If the verdict is `UPDATEERROR` after a 2–4 s pause rather
than sub-second, the payload was read. The ladder is only needed if the duration is ambiguous **and**
the `NEW` answer says the gate is late.

**3. A refusal is the cheapest flash there is.** `5.57-bad-field` was already refused once, and its
worst case is not a brick — it is the updater *writing stock code*, which leaves the body running what
it already runs. Measure it with a stopwatch and the power state written down, and the run costs
almost nothing in risk terms.

**4. R2 is not cheap either, in evidence terms.** Items 9–12 can produce a *false* result — a write
that reports success and is not honoured (`SAFETY.md` rule 6, `D049`). Each one needs a read-back and
an EXIF or display confirmation, which is why they are not free despite being reversible.

**5. Item 13′ is the only row here that spends the risk `D075` accepted.** Everything else either
cannot touch the body or cannot change what it runs. 13′ writes a payload the body has never run, and
`G3` stands: a body that will not boot is the end of this project for this body. That is not an
argument against the row — it is the question the project was started to answer, and the edit is one
byte inside a fixed-width string. It is an argument for running it **last**: every free item above it
either makes it unnecessary (a `fffw` answer at 2, an early gate at 1) or makes its result
interpretable (the duration at 13 separates *refused before reading* from *refused after reading*).
Ten minutes at the desk does not buy a one-way body.

The relative price, in one line: **items 1–12 and 14–18 cost desk hours and cannot end the project;
13 costs a card staging and cannot change what runs; 13′ costs the same staging and is one-way.**
Running the field check first is not caution for its own sake: it buys the cheaper half of the same
evidence, and its duration is what makes the probe's refusal interpretable if it is refused. The probe
is not expensive in time — it is expensive in what it can leave behind, which is why it belongs at the
end of the queue rather than at the front of it.

### One flash is not one action

Every R4 costing "10 min" in the table is really: format/copy card → re-read sha256 off the medium →
`5.5x-before` snapshot → cable out → card in → hold `DISP/BACK` → the button sequence → watch ~90 s or
less → power cycle → `5.5x-after` snapshot. That is why five rungs took a day, and why an R0 item that
answers the same question is worth several hours of desk work.

---

## Experiment 7 — Does the camera's **own shutter button** honour a host-written ISO? 🖐 + 🤖

**This is the most important experiment left in the project**, and it costs one shutter
press. [F005](findings/F005-iso-write-confirmed.md) proved the camera exposes frames at a
host-written ISO — but every one of those frames was triggered by the *host* via
`0x100E InitiateCapture`. Nobody has yet raised the camera and pressed its own button.

The two outcomes are different products:

| Result | What the project is |
|---|---|
| Camera's shutter button **honours** the written ISO | an ESP32 accessory makes this a **normally usable camera**. Objective #1 fully solved. |
| Only host-triggered captures honour it | the end state is a **tethered studio rig** — real, useful, but not a camera you take out |

It also settles two of F005's open limitations for free: what the camera's *display* shows
after a host write (governs whether the OLED is the only feedback surface or a redundant
one), and whether the value survives an unplug.

### Procedure

Camera in `PC SHOOT FIXED`, plugged in, `gvfs` released per
[D012](../DECISIONS.md).

1. 🤖 Write a **distinctive** ISO — one no dial detent and no previous session used, so
   the value's origin is unambiguous. `320` is ideal: it is in the camera's enumeration,
   it is not a full-stop value, and it was never used in F005.
2. 🤖 Hold a session open: `gphoto2 --set-config prioritymode=USB --set-config iso=320
   --capture-tethered`. The open session is what keeps the host in authority; the whole
   question is whether that authority covers the physical release.
3. 🖐 **Look at the camera's display and report what ISO it shows.** Before pressing
   anything. This is the datum nobody has collected.
4. 🖐 Press the camera's own shutter button.
5. 🤖 The tethered session downloads the frame; read its EXIF ISO.
6. 🖐 Unplug the cable. 🖐 Press the shutter again, 🤖 then re-read that frame's EXIF from
   the card to see whether `320` survived the disconnect.

### Recording rules

Per [D019](../DECISIONS.md): record requested vs observed side by side, with an explicit
match verdict. Per [D015](../DECISIONS.md): EXIF is the proof — the display reading in
step 3 is *additional* evidence about the UI, never a substitute for the frame.

Three outcomes to distinguish, and they are not the same:

- **EXIF `320`** → honoured. Accessory is viable; objective #1 is fully solved.
- **EXIF `1600` or the dial value** → the physical release re-reads the dial. Tethered-only
  product. Not a failure of the project, but a change of its shape.
- **No frame / shutter inert while tethered** → the open session blocks the physical
  release, which is its own finding and would need the write and the shooting to be
  separated in time.
