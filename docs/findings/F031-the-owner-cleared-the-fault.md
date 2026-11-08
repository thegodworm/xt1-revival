# F031 — The owner cleared the fault from the camera's own buttons, and that contradicts the leading cause

**Date:** 2026-11-08 (evening) · **Experiment:** none run (camera left the bus before this
run began) · **Agent:** Lhan (01/06)
**Camera touched:** nothing. No `04cb` device was present at any point during this run.
Nothing was connected, read or written. Verified three ways — `lsusb`, the kernel log, and
the absence of any file written in the window.

---

## Task

At 20:44 the owner reported, unprompted:

> lol now I have usb logo translating upward and coming from down to up in loop what are you
> doing..... HAHA I bruteforced the problem I just pressed repeateadly menu while turning on
> the camera. it fixed it. now camera connected and pc fixed mode

Three things to establish: whether anything this project was running caused the animation;
what the clearance does to the ranked list of causes; and what is now unblocked.

## Hypothesis

`F029` and `OVERVIEW.md` §0a named the **already-repaired shutter button, electrically
stuck closed**, as the leading cause, on the strength of the owner's earlier report that the
body fires with nothing touching it. The table offered there made four predictions. One of
them was explicit: *"survives battery changes — it's a physical fault, not a setting."*

A physical fault predicts that **no sequence of button presses can clear it**. That is the
prediction under test, and the owner tested it without meaning to.

## Method

Three read-only checks on this host, plus interpretation of the owner's report:

1. `lsusb`, and a scan for any live process of this project's.
2. `tools/xt1-bus-history.sh` — the camera's full USB history across boots.
3. `find -newermt` over the repository for anything written during the camera's window.

## Results

### Nothing of this project's was running. The animation was not us.

```
ps -eo pid,etimes,cmd | grep -Ei 'gphoto|ff80|xt1|exp-[0-9]|fffw'
  4481  19132  /usr/libexec/gvfs-gphoto2-volume-monitor
```

One process, and it is **Pop!\_OS's own** camera volume monitor — the desktop service that
probes any camera appearing on the bus. It has been up 5h 18m, predating the camera. No
`gphoto2`, no `ff80`, no experiment script, no watcher.

Corroborated independently: **no file anywhere in the repository was written between 20:40
and 23:45.** Every camera-touching tool here writes a log before it talks to the body, so a
command that ran would have left one. The previous agent run terminated at 19:50, 59 minutes
before the camera appeared.

The scrolling USB indicator is the body's own connected screen, and the desktop's probe is
the only thing that spoke to it.

### The camera was reachable for an hour, and nothing was there to use it

```
nov 08 20:19:48   NORMAL   04cb:02bf     <- before the owner's fix
nov 08 20:47:51   disconnect
nov 08 20:49:39   NORMAL   04cb:02bf     <- after the fix; present for 59 minutes
nov 08 21:48:13   disconnect
nov 08 21:48:59   NORMAL   04cb:02bf     <- 1 second
nov 08 21:49:00   disconnect
```

Nothing since. The window from 20:49 to 21:48 was the longest uninterrupted availability
this body has offered since 6 November, and it passed with no agent alive. That is a cost of
this run's predecessor failing, not of anything the owner did.

### The fault was cleared by button presses, and that falsifies the leading cause

The owner pressed `MENU` repeatedly while powering on, and the body came back — screen
alive, menu navigable, connection mode changed to `PC SHOOT FIXED`, and it then sat on the
cable for an hour without faulting.

**A contact that is physically closed cannot be opened by pressing a different button.** So
the *permanent* stuck-closed reading is **Disproved**: whatever state produced the fault was
reachable and clearable from the camera's own controls, which is what software state is and
is not what a shorted switch is.

Two of that hypothesis's four rows are now contradicted outright:

| `F029`'s claim | what the clearance shows |
|---|---|
| menu presses "don't come through" | `MENU` presses **did** come through, repeatedly, and changed the body's state |
| survives battery changes → physical, not a setting | **invalid as stated** — see below |

What survives of it: an **intermittent** contact. Handling the body and power-cycling it
could have freed a sticking switch, with the `MENU` press coincidental. That cannot be
excluded by this evidence and the owner's own repair makes it plausible — but it is no
longer the *leading* account, because it no longer explains more than its rivals.

### The reasoning error underneath it, which was mine and was already written down

`F029` used *"survives battery changes"* as evidence for a hardware fault. That inference
only excludes **volatile** state. It does not exclude a **flash-stored setting**, and this
project had already established that distinction and published it:

> `D059` / 8 November 12:59 — the clock and language live on the backup cell and are lost
> on a battery pull; `PC CONNECTION MODE`, the drive mode and the shooting menu live in
> **flash** and survive one. Measured: the body held `PC SHOOT FIXED` across a battery
> change on 6–7 November while losing *"time and language"*.

So a setting that fires the shutter by itself would survive every battery change too, and
the symptom discriminates nothing. I wrote that correction at 12:59 and used its negation as
evidence at 19:43, six hours later, in the same day's record. Recorded as `D070`.

This is the **third** instance of one specific habit: re-deriving a fact the repository
already held, and getting it less right the second time. The other two — the self-timer
delay that my own capability matrix had already flagged as a mis-mapping, and the battery
level I reported as `100%` when `F004` recorded a 0-to-3 scale — were both named at the time
as one-offs. Three makes it a mechanism, and the mechanism is identifiable: I read a tool's
current output, or my own most recent message, instead of the finding, and the finding was
the more authoritative of the two.

### A candidate that fits better and that nobody has considered: the interval timer

If the fault is state rather than a shorted switch, something has to account for a body that
produces frames with nothing touching it. There is a setting whose entire purpose is exactly
that: **interval-timer shooting**, which fires a configured number of frames, by itself,
with no press, at a set start time.

Against the four symptoms:

| symptom | interval timer |
|---|---|
| fires with no press | **this is what it does** |
| exactly two frames, then stops | the frame count is a parameter; `2` is a legal value |
| survives battery changes | it is a menu setting — flash, see above |
| screen black / blank | the body sleeps the display between frames in interval standby |
| power switch ignored | **not explained** |

Four of five, and the fifth is the one the stuck-switch story explained. So no single
candidate accounts for everything, and I am not going to force one to.

**Evidence from the firmware image, and its limit.** Three interval-timer screens appear in
the body's own screen-name table in official firmware 5.52 — including one that names a
**recording count**, which is the frame-count parameter this hypothesis needs:

```
254  0x82f748  INTERVALSETMENU
255  0x82f766  INTERVALTIMEANDRECCOUNT
256  0x82f784  INTERVALRECSTARTTIME
 27  0x82dcae  INTERVALREC
402  0x8308a0  AUSG_REC_INTERVALREC_EVF_H
```

**Per `D038` that is weak and must not be read as a capability claim.** That same table
contains five infrared-transfer screens on a body with no infrared port — it is a namespace
shared across Fujifilm's line, not an inventory of this camera. It is consistent with the
hypothesis; it does not support it.

What settles it is one look at the menu, which is now reachable: **`SHOOTING MENU` →
`INTERVAL TIMER SHOOTING`**. If it is set, that is the fault, and `SHOOTING MENU RESET`
clears it. If the body has no such item, the candidate is dead. Either answer is decisive
and costs nothing — which is more than can be said for the inference chain above it.

### `PC SHOOT FIXED` is set, and that unblocks three measurements

The owner's earlier answer to the connection-mode question was *"Cannot — the menu will not
respond"*, and three queued measurements were blocked on it. **That answer is superseded by
the owner's own fix.** The mode is now `PC SHOOT FIXED`, reported by the owner, and
`F029`'s finding that the body was in `MTP(PTP)` is a measurement of an earlier state rather
than a contradiction.

Unblocked, all three in one session and none needing anything further from the owner beyond
the cable:

1. `exp-21` — the drain attempt, which needs a `PC SHOOT` mode to mean anything.
2. `exp-20` — the actuation measurement, which needs `shuttercounter`; `MTP(PTP)` exposes no
   such property.
3. The `0xD201` DRIVE write, which needs the property to exist at all; it is absent in
   `MTP(PTP)`.

## Evidence

* `lsusb`, `ps`, `find -newermt` as quoted — all three run in this session.
* `tools/xt1-bus-history.sh`, 43 enumerations across boots, `--boot=all` (`D061`).
* `reverse-engineering/reports/ui-state-enum-407.tsv` — the five interval rows, with
  `D038`'s limit attached.
* Owner's report, 2026-11-08 20:44, quoted verbatim above.

## Confidence

* **Confirmed** — nothing this project runs was active while the camera was on the bus.
* **Confirmed** — the camera was present 20:49–21:48 and is absent now.
* **Disproved** — the *permanently* stuck-closed release. A button sequence cleared the
  fault; a shorted switch does not yield to one.
* **Observed** — the fault is clearable from the camera's own controls, by the owner's
  report. One occurrence, mechanism unknown.
* **Inferred, weak** — interval-timer shooting as the cause. Fits four of five symptoms;
  the firmware-table support is explicitly discounted by `D038`.
* **Unknown** — an intermittent release contact. Not excluded, no longer leading.

## Limitations

* **One occurrence, and no mechanism.** Nobody knows what pressing `MENU` at power-on does
  on this body. It may have backed out of a modal screen, interrupted a sequence, or done
  nothing while the handling freed a contact. The fault may recur.
* **The clearance is the owner's report**, not an instrument reading. There was no agent
  alive to witness it and the body has since left the bus.
* **Nothing here was measured on the camera.** Every ranked cause above is still waiting on
  `exp-20`, which has been built and tested since 8 November and has never run.
* The interval-timer candidate is an unverified reading of a menu nobody has looked at.

## Next action

1. **Ask the owner to look at `SHOOTING MENU` → `INTERVAL TIMER SHOOTING`.** One look,
   decisive in both directions, and the only step here that can close a cause outright.
2. **Camera on the cable in `PC SHOOT FIXED`** → `exp-21`, then `exp-20`, then the DRIVE
   write, in one session. The owner no longer has to press anything for `exp-20`: a counter
   that moves with nobody touching the body *is* the fault reproducing in front of the
   instrument (`D069`).
3. Correct `README.md`, `OVERVIEW.md` §0a, `TASKS.md` item 0 and `RECOVERY.md` Step 0b in
   the same commit as this finding — all four name the stuck-closed release as leading
   (`D048`).
