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

## Experiment 1 — Does the camera appear over USB? 🖐 user plugs in · 🤖 agent runs

**Question:** does libgphoto2 see and claim this body?

**Method:**

1. 🖐 On the camera: `MENU → SET UP → CONNECTION SETTING → PC CONNECTION MODE` (wording
   may vary) and select **USB TETHER SHOOTING AUTO** — *not* USB CARD READER. In card
   reader mode the camera presents a storage-only PTP profile with a minimal property
   set, which looks exactly like "remote control is impossible" but isn't. Record the
   exact menu options you see; this menu is on the undamaged rear controls.
2. 🖐 Connect the camera to the host with a **data** USB cable (the X-T1 uses micro-USB;
   many micro-USB cables are charge-only). Power on.
3. 🤖 `tools/exp-01-02-discover.sh`

**Watch for:** `Could not claim the USB device` means the desktop's `gvfsd-gphoto2`
auto-mounted the camera first. The script tries to release it; if it persists, close any
file manager window that popped up.

**Decides:** whether the USB channel exists at all.

---

## Experiment 2 — Which properties does the camera advertise? 🤖 agent

**Question:** `--list-config` is gated on the camera's own `DeviceInfo`, so it is the
camera's answer to "what can be addressed", not the driver's.

Run by the same script as Experiment 1. The three entries that decide the project:

| Config key | Objective | What its absence would mean |
|---|---|---|
| `iso` | #1 ISO control | ISO is not remotely addressable at all; fall back to Experiment 0's Auto-ISO route |
| `capturemode` | #2 DRIVE control | drive mode is not remotely addressable |
| `prioritymode` | dial authority | no vendor-sanctioned host handover; writes likely lose to the dials |

**Do not** mark anything controllable because it appears here. Appearing in
`--list-config` means addressable, not writable, and certainly not honoured.

**Decides:** what Experiments 3 and 4 can even attempt.

---

## Experiment 3 — Can ISO be written, and does it stick? 🖐 + 🤖 together

**The central experiment of Phase 1.** Needs the user watching the camera while the
agent sends commands, so it has to be a live session.

**Method:**

1. 🤖 Read and record the starting value: `--get-config /main/imgsettings/iso`
   (exact path from Experiment 2).
2. 🤖 If `prioritymode` is advertised, set it to `USB` first. This is Fujifilm's own
   "host is in charge" switch — see [F002 §2](findings/F002-libgphoto2-xt1-support.md).
   Record whether the set succeeds.
3. 🤖 Write a clearly different value: `--set-config iso=1600`.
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

## Experiment 5 — Why was the write refused? 🖐 needs root

Only if Experiment 3 or 4 fails. Captures the actual PTP exchange to distinguish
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
