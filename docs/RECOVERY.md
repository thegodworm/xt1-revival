# Putting the camera back to normal

Plain language. This is the owner's document. If the camera is misbehaving after a
session, work down this page in order and stop when it is behaving.

Everything here uses the **rear** buttons, which work. Nothing here needs a computer,
and nothing here needs service mode.

---

## Read this first: service mode cannot fix settings

Service mode is a read-only tool in this project. The only service commands that could
change a stored setting are `cfgdata write` and `cfgdata save`, and both are permanently
barred — they write to the camera's **calibration memory**, which holds the adjustment
data unique to your sensor and shutter. Nobody, including Fujifilm, can reissue that.
A settings problem is never a reason to go near it.

The tool refuses both commands by name, and that refusal was tested against your live
camera on 6 November.

**And there is a second reason not to reach for it, asked directly on 8 November.** Service
mode runs no camera application at all — that is why the screen is blank in it and why the
shutter cannot fire. So putting the body into service mode does not just fail to help: it
**removes** the two things the useful work needs, a readable `shuttercounter` and a shutter
that fires. Everything below wants the camera in its **normal** USB personality.

---

## Step 0a — power, before anything else on this page

**Start here.** Every other step assumes a body that responds to something. On 8 November
this one did not respond on any channel — see F024 — and no amount of menu procedure helps
with that.

Put a **known-charged battery** in the body. Not the one that has been in it; a charged
one, or that one after a spell on the charger.

Two reasons this is first rather than a footnote:

* The X-T1 takes **no operating power from the USB port**. A flat cell means there is
  nothing to switch on and nothing to enumerate with, however good the cable is.
* **Service mode does not honour the power switch** — it runs no camera application to
  handle it. A body left in service mode stays powered until the cell is empty. This body
  entered service mode at 22:00 on 7 November and was last seen at 22:03.

**How to tell whether it worked, with no timing to coordinate:** plug the camera in and
tell me, whenever suits you. The computer's kernel log records every USB appearance with a
timestamp, so I can establish afterwards whether the body came up, and in which
personality, long after the fact. There is **no window to hit** (D058).

If it still shows nothing on the bus after a charged battery, say so — that is a real
result and narrows things considerably.

### What each outcome of the retest means — written down before it runs

This table exists because of D057: a question is not worth asking until every branch of
the answer has been costed. All three branches are costed here, in advance, so that no
outcome is a wasted trip to the camera.

**Procedure:** charged battery in, USB cable connected, power on **holding nothing**. Then
say so whenever convenient — the kernel log is read afterwards, so there is no window to
hit (D058).

| what appears on the bus | what it establishes | what happens next |
|---|---|---|
| **`04cb:02bf` — normal** | Power was the cause. The body is alive and in its imaging personality. | Experiment 21 runs in that same session: the drain attempt first, then the double-release measurement, with nothing further needed from you. |
| **`04cb:ff80` — service mode** | The body is **alive**, but still in service mode — which is why the screen is blank and the buttons do nothing. Not a fault. | Battery out five seconds, cable out, power on **holding nothing** (Step 0 below). This body has left service mode three times out of four before — see F026. |
| **nothing at all** | Power was **not** the cause, or not the only one. A real result, not a failed attempt. | Attention moves from the cell to the body. The port is already excluded by measurement — a foreign device enumerated on that same port on 8 November (F026) — and two different ports have worked for this camera before, so a port swap is cheap but not expected to matter. |

The third row is the one worth reading twice. A null there is **informative**, and it will
be reported as a result rather than dressed up as an inconclusive attempt.

### A matter of record about service mode, offered as evidence rather than encouragement

The camera's full USB history was recovered on 8 November (F026). Across 4–7 November it
enumerated **40 times**. Four of those were service mode, and **three of the four were
followed by a return to the normal imaging personality** — one of them within two minutes.

So entering service mode is a state this body has left, repeatedly, under exactly the
procedure in Step 0 below. The outstanding fourth entry is the one from 22:00 on
7 November. That history does not promise this one resolves the same way. It does mean
"stuck in service mode" has not previously been a terminal condition for this camera.

### What taking the battery out does and does not clear

Asked on 8 November: does pulling the battery clear the camera the way clearing a
motherboard's CMOS resets its BIOS? **Partly — and the half it does not clear is the half
that matters here.**

There is a CMOS-battery analogue. A small backup cell holds the clock while the main
battery is out, and on this body it is **failing**: the clock and language have now reset
twice across battery removals (6 and 7 November). Two occurrences makes that a property of
the camera, not an event.

But the analogy breaks at the important point. On a motherboard the BIOS *settings* live in
the cell-backed RAM, so cutting the cell resets them. On this camera the settings live in
**non-volatile flash**, which no power interruption touches. The camera demonstrates the
split itself:

| what | where it lives | survives a battery pull? |
|---|---|---|
| clock, language | backup cell | **no** — lost twice, observed |
| `PC CONNECTION MODE`, drive mode, shooting menu | flash | **yes** |

The second row is measured, not assumed: the body sat in `PC SHOOT FIXED` from 6 to 7
November *across a battery change*, and the owner reported losing "time and language" on 7
November — not the shooting settings.

**So the practical consequence, which is the reason this section exists:** a battery pull
**cannot** get the camera out of `PC SHOOT FIXED`, cannot clear a stuck drive mode, and
cannot fix a double release. Those need Step 2 and Step 4, which need the menu. What a
battery pull *does* clear is volatile state — a hung capture, and service mode.

That cuts one way worth knowing: the double release **persisted across battery changes**.
Had it been a transient hang, the first pull would have ended it. It did not, so something
persistent is re-creating it — which keeps all three remaining causes in Step 5 alive
(hardware, stuck drive mode, `PC SHOOT FIXED`) and rules out only "it hung once".

---

## Step 0 — if the screen is black and no button does anything

> ### ⭐ Try this first — it is the only thing on this page that has actually worked
>
> **Power the camera on while pressing `MENU` repeatedly.**
>
> The owner found this on 8 November at 20:44, after everything else on this page had
> failed. It brought the body back completely: screen alive, menu navigable, connection
> mode changeable, and it then sat on the cable for an hour without faulting.
>
> It is first because it is the **only** step here with a demonstrated success, it needs no
> computer, no cable and no menu, and it costs one power cycle. Repeat it a few times before
> concluding it hasn't worked — the owner's word was *"bruteforced"*, and nobody knows the
> timing that matters.
>
> **Nobody knows why it works.** It may back out of a modal screen the body was stuck on, it
> may interrupt a sequence, or the handling may have freed a sticking contact with the press
> being incidental. One occurrence, no mechanism (`F031`). It may not work next time — but
> it is still the cheapest thing on this page by a wide margin.
>
> If it works, carry on at **Step 2**. If the fault comes back, read **Step 5** first — the
> camera recorded **no exposures at all** across the whole episode (`F032`), which points at
> a failed start-up rather than unwanted pictures, and retires the menu check that used to
> be recommended here.

Come here **after Step 0a**, once the body is known to have power. **The rest of this page
assumes you can reach the menu, and that assumption was wrong on 8 November** — this step
exists because of that.

**Rule out service mode first.** This project's own probe script says, in the instructions
it prints to you: *"The screen may stay blank — that is expected in service mode, not a
fault."* Service mode runs no camera application at all, so a blank screen and buttons
that do nothing are what it is **supposed** to look like. If the camera is still in it, it
is not broken and nothing needs fixing.

To leave it:

1. **Battery out, five seconds, back in.**
2. **Unplug the USB cable.**
3. **Power on touching nothing else.** No shutter button, no arrows, no thumb resting on
   the four-way pad. Service mode is entered by holding Shutter + Up *at power-on*, so the
   way out is a power-on with nothing held.

**A check I offered here was half useless, and it is worth saying why.** It was: in service
mode the shutter cannot fire, so if the camera still takes photographs while the screen is
black, it is not in service mode. True — but **only the "yes" branch tells you anything.**
On 8 November the answer was "no, nothing fires", which is equally consistent with service
mode, a hung body, and a flat battery. It discriminated nothing, and it cost a trip to the
camera to find that out (D057).

**The check that actually works, and needs nothing from you but the cable:** plug the body
in. **Both** of its working states announce themselves on USB — the normal one as
`04cb:02bf`, service mode as `04cb:ff80`, which is exactly how service mode was discovered
in the first place. So:

| what the computer sees | what the body is doing |
|---|---|
| `04cb:ff80` | in service mode — not broken, see the exit steps above |
| `04cb:02bf` | running normally, whatever the screen shows |
| **nothing** | running **neither** — go back to Step 0a, this is a power question |

This reads the body's own behaviour instead of asking you to infer a state from a blank
screen, and there is no window to hit.

If the screen comes back, carry on at Step 2.

**If the screen is still black after that, stop power-cycling it.** Repeated battery pulls
cost you the clock and the three settings in Step 3 every time and buy no new information.
Go to Step 0b, which is the only remedy on this page that does not need the menu.

---

## Step 0b — the one fix that needs no menu: plug it into the computer

**Do this before Step 1.** It is the only thing on this page that can clear the stuck
frame without you reaching a menu, and it costs nothing.

> **Correction, 8 November evening.** This step used to open with "the mode the camera has
> been in since 4 November". That is **withdrawn**: when the body appeared on the cable on
> the evening of the 8th it was in **`MTP(PTP)`**, not `PC SHOOT FIXED` (`F029`). Nobody
> knows when it changed. The step is still worth doing and the mechanism below is still
> coherent — but it **only works in a `PC SHOOT` mode**, so if you can reach the menu, set
> `PC SHOOT FIXED` first. If you can't, run it anyway: it costs nothing and it establishes
> whether the body is reachable, which Step 5 needs regardless.
>
> **Second correction, 8 November late.** This block used to say the leading suspect was the
> **repaired shutter button, stuck closed**, and that nothing on this page could fix it
> because it was a workbench job. **Both halves are withdrawn.** The owner cleared the fault
> from the camera's own buttons (Step 0, starred), and a button press cannot un-stick a
> shorted contact — so the permanently-stuck reading is **Disproved** and the fix was on this
> page after all. An *intermittent* contact is still possible but no longer leads. The mode
> is now **`PC SHOOT FIXED`** by the owner's own hand, so the mechanism below applies again
> as written. See `F031` and `D070`.

The mechanism, where it applies. In `PC SHOOT FIXED` a photograph is written **only to the
computer, never to the memory card** — so a frame taken with no computer attached has
nowhere to go, and the camera will not finish it or release the power switch while it
believes a capture is still in flight. **Attaching a computer gives that frame somewhere to
go.**

Just plug the camera into this machine with the USB cable and tell me. I open a session and
wait; if the body is holding image data, it hands it over and should come back to life. I
write nothing and I do not fire the shutter — **please do not press the shutter during that
step**, because a frame you take then cannot be told apart from one the body was holding.

That is `tools/exp-21-drain-pending.sh`.

Honest about the odds: that the body *retains* the frame across the battery pulls since is
a reasonable guess, not something anyone has measured. If nothing comes over, that does not
clear the camera's name — it may simply have discarded the frame. Either way the attempt
establishes whether the body is reachable at all, and if it is, the measurement in Step 5
can run in the very same session with nothing further from you.

---

## Step 1 — if the camera will not switch off

Take the battery out. Wait five seconds. Put it back.

The camera holds the power switch when it believes a frame is still in progress. Pulling
the battery is the only interrupt, and it is safe — the camera has no write cache that
survives it.

**Taking the battery out also wipes your clock, language and set-up settings.** That is
not normal and it is not your fault: the small backup cell inside this body no longer
holds a charge. It has now happened twice. So expect to redo Step 3 every single time the
battery comes out.

---

### After a photograph taken from the computer: the screen lights, nothing answers

Measured on 10 November, twice. A photo taken from the computer arrives on it — a good,
full-size frame — and immediately afterwards the camera's screen goes dark. When the cable is
pulled the **screen comes back**, and then the buttons do nothing at all. It is not service
mode: service mode's screen stays blank, and this one lights up.

That is **Step 1**, not a new fault. The camera believes a frame is still being written, so it
holds the power switch and ignores its controls. Battery out, five seconds, back in — and
expect to redo your clock and language afterwards, for the reason in the note under Step 1.

Do not unplug and replug hoping it clears: that was tried for eight minutes on 10 November,
including a port reset, and it did not. Only removing the power did.

The finding behind this is `F043`. The short version: one photograph per battery pull, until
something fixes the state the computer leaves behind.

## Step 1b — the computer may be holding your camera, and this is new

**This machine takes control of the camera about a second after you plug the cable in,
and never gives it back.** Measured on 9 November: the desktop's own photo service had
opened a session on the camera and was holding its USB connection, with nothing of ours
running.

That matters because the two `PC SHOOT` modes hand authority to whichever computer owns
the session. On this machine that is the desktop file manager's photo service — which
takes the authority and then never drives the camera. So in a `PC SHOOT` mode, plugging
in has been putting your camera under the control of something that will never use it.

**The permanent fix is one line, and it writes nothing to the camera:**

```
sudo tee /etc/udev/rules.d/80-fujifilm-no-automount.rules >/dev/null <<'EOF'
ACTION=="add|change", SUBSYSTEM=="usb", ENV{ID_VENDOR_ID}=="04cb", ENV{ID_MODEL_ID}=="02bf", ENV{ID_GPHOTO2}="", ENV{GPHOTO2_DRIVER}=""
EOF
sudo udevadm control --reload-rules
```

Then unplug and replug the camera — the rule only binds at the next connection. The
camera still appears to the computer and our tools still reach it; it just stops being
grabbed automatically. The full file, with how to check it worked and how to remove it,
is `tools/80-fujifilm-no-automount.rules`.

**Being straight about how much this explains:** it is not the whole story for a camera
that will not switch off. Your camera was unplugged for the ten hours before you reported
that symptom, so no computer was holding it then. The mode itself (Step 2) is the better
suspect; this is an aggravator on top.

---

## Step 2 — put the connection mode back

`MENU → SET UP (wrench) → CONNECTION SETTING → PC CONNECTION MODE → MTP(PTP)`

**Do this at the end of every session with me.** The two `PC SHOOT` modes hand control of
the camera to the computer, and Fujifilm's own guidance is that the camera "will no longer
function in the normal way" while it is in one. `PC SHOOT FIXED` is worse: it stays in
tethered mode *after* the cable is unplugged, and it writes photographs **only to the
computer, never to the memory card** — so a picture taken with no computer attached has
nowhere to go, and sits there unfinished.

We left your camera in `PC SHOOT FIXED` from 4 November onwards, apart from one interval
when it was found in `MTP(PTP)` on the 8th, and it was back in `PC SHOOT FIXED` on the
9th. That was our mistake, and it is the leading candidate cause of the state you found
it in — it is the one explanation that works whether or not the cable is plugged in.

`MTP(PTP)` has a bonus: the memory card appears on the computer like a USB stick, so you
can review and delete photographs from there. That replaces the two dead rear buttons for
desk use today, with nothing built.

---

## Step 3 — the three settings to check after a settings loss

⚠️ **Corrected 8 November.** This step used to say these revert *"whenever the battery
comes out"*. **That is not supported**, and the section above sets out why: setup and
shooting settings live in flash and survive power interruption — this body held
`PC SHOOT FIXED` across a battery change. The claim generalised a single event (the 6
November settings loss, which came with a date/time prompt) into a rule about every
battery change.

They are still worth **checking** after any settings loss, and the first one makes the
camera look completely broken, so the checklist stays — only its stated reason was wrong:

| setting | set it to | why |
|---|---|---|
| `SET UP → SHOOT WITHOUT LENS` | **ON** | Default is `OFF`, and with `OFF` **the shutter will not fire at all** on your manual lens. This cost a whole session to work out on 6 November and it reverted again by 9 November. **Set correctly as of 9 November 00:18 — verified by the camera actually taking a photograph.** Re-check it after any battery change or reset. |
| `SET UP → POWER MANAGEMENT → AUTO POWER OFF` | **OFF** | Otherwise the camera drops off the cable mid-experiment. **Still the single biggest obstacle: seven sessions have now been cut short this way, including Experiment 7 run 5 on 9 November, which died ~3 minutes into a 15-minute window after the setting was reportedly already `OFF`.** If it is set to `OFF` and the body still leaves the bus, that is itself worth knowing — say so. |
| `SET UP → MOUNT ADAPTOR SETTING` | focal length (50 mm) | Puts a focal length in the photograph's EXIF, which is otherwise blank. |

And the clock, which is worth 20 seconds: your camera's time has been running **12 hours
out**, so photograph timestamps have been unusable for lining frames up against logs.
Check AM/PM.

---

## Step 4 — if the shooting mode is stuck (Toy Camera, or firing twice)

`MENU → SET UP → RESET → SHOOTING MENU RESET`

**Choose `SHOOTING MENU RESET`, not `SET-UP RESET`.**

- `SHOOTING MENU RESET` clears shooting parameters — film simulation, filters, noise
  reduction, dynamic range. This is the one that might clear a stuck filter or drive
  state.
- `SET-UP RESET` additionally wipes everything in Step 3, including `SHOOT WITHOUT LENS`,
  which will stop your shutter firing. If you run it, redo Step 3 immediately.

Honest limit: the drive mode (single / continuous / bracket / multiple exposure / the ADV
filters) is a **dial** position on this body, and your dial is dead. A menu reset may not
reach it. If it does not, that is useful information rather than a failure — tell me and
it narrows things down.

---

## Step 5 — if it still fires twice

**First, know this: as of 9 November the camera had recorded no exposures at all.**

Its own shutter count read **48859** before the fault was first reported (6 Nov 23:18) and
**48859** after it was cleared (9 Nov 00:04). **Zero actuations across 49 hours containing
every reported occurrence**, including the fresh-battery one. → `F032`

> **Updated 9 November, 18:44 — the count has moved since, so there is a new baseline.**
> The two `48859` readings above are what the fault argument stands on, and they hold: they
> bracket the episode. They are **not** the current value. The camera's own count read
> **`48861`** at 18:44 that evening — one or two actuations above the midnight readings — so
> ordinary use since has advanced it. Anything measured from here compares against
> **`48861`**. → `F036`

> **Updated 9 November, 23:22 — the "frames that were taken but never counted" alternative
> has now been tested, and it did not hold up.** A photograph was taken from the computer and
> deliberately left uncollected; the camera counted it anyway. So the reading that says
> "pictures were taken but the count never registered them" no longer fits, and the simpler
> one stands: the camera was not finishing photographs at all. One gap remains and the
> finding states it — during the fault no computer was attached, and this test had one.
> → `F037`

> **Amended 9 Nov 00:27.** The claim that the count "only rises" is **withdrawn** — it was
> observed going **48860 → 48859** across a USB reset, so an increment can be lost. A static
> count no longer proves no photographs were taken. → `F034`
>
> **The conclusion survives on different evidence**: `SHOOT WITHOUT LENS` had reverted to
> `OFF`, which gates the shutter shut on your manual lens. A body that cannot open its
> shutter cannot expose, and that does not depend on the counter. What is *not* pinned down
> is when that setting reverted, which decides how much of the fault window it covers.

So the body was very probably **not photographing**. Treat this as a camera failing to finish
**starting up** — shutter cycling as part of a boot sequence that then halts — rather than a
camera taking unwanted pictures. Nothing here wears the shutter out, and there are no stray
frames to find.

The alternative that survives: if the count is only taken when a photograph *finishes*, then
frames that finish nowhere go uncounted and the older explanations are untouched. A
ten-minute test separates them and needs only the cable.

> **Withdrawn — do not spend a trip to the menu on this.** An earlier version of this step
> sent you to `MENU` → `SHOOTING MENU` → `INTERVAL TIMER SHOOTING` as the first thing to
> check. An interval timer takes **real photographs**, and the count above says there were
> none. The number was already readable and had been read nine times before that advice was
> written (`D071`). Not impossible — under the "uncounted" reading above it would hide the
> same way — but it no longer leads and it is not worth the trip.

**Then, if it still fires twice:** stop guessing; it is measurable. Four different things
produce "two shots", and they have four different fixes — one of them is your repaired
shutter button having failed intermittently, which is worth knowing for certain before
anything else is tried.

The camera counts its own shutter actuations, and I can read that count. Comparing
*actuations per button press* against *actuations per press triggered from the computer*
separates all four causes in one reading, because the camera cannot tell the two apart
anywhere except at the button itself.

That is `tools/exp-20-double-actuation.sh`. It needs the camera on the cable and it writes
nothing to the camera. Then back to Step 2.

**It does, unfortunately, need one menu setting** — and that is a correction to what this
step said before 8 November. It claimed the measurement needed nothing changed on the
camera, on the grounds that the body was already in `PC SHOOT FIXED`. Two things about
that are now wrong:

* the body was found in **`MTP(PTP)`** on the evening of the 8th, not `PC SHOOT FIXED`;
* **`MTP(PTP)` does not expose `shuttercounter` at all** — 12 config entries, no actuation
  counter — and that counter *is* the instrument. In that mode the script cannot measure
  anything, and nor can Step 0b's drain.

So: **`PC CONNECTION MODE` → `PC SHOOT FIXED` or `PC SHOOT AUTO`** before either runs.
`AUTO` is preferred, because in `AUTO` frames still reach the card and that keeps cause 4
out of the picture.

> **Done, 8 November 20:44.** The owner set **`PC SHOOT FIXED`** after clearing the fault at
> Step 0. So this is no longer a blocker: all three queued measurements — the Step 0b drain,
> this one, and the `0xD201` DRIVE write — now need **only the cable**. `FIXED` rather than
> `AUTO`, which is the stronger mode for the drain attempt and costs nothing here.
>
> One thing to know while the body sits in `FIXED`: in that mode a frame has nowhere to go
> without a computer attached. If the self-firing comes back while it is unplugged, `FIXED`
> is the mode most likely to strand the frame again. If you want to park the camera safely
> rather than measure it, put it back to `MTP(PTP)` (Step 2) — in which the card also mounts
> on the computer, giving you photo review and delete back (`F022`).

**You no longer need to press anything, though.** Since the body fires with no press
(`F029`), a counter that moves while nobody touches the camera is the fault reproducing
itself in front of the instrument — which is the most informative outcome available. Just
power it on with the cable attached and leave it alone.

---

## One quick sanity check — done, 8 November, and it came back negative

Try it **in bright light, pointed at a lamp or out of a window.**

If the double shot stops in bright light, the cause is exposure length — the camera is
taking a matching dark frame for noise reduction on a long exposure, which looks and
sounds exactly like a second shot and locks the controls while it processes. That is one
menu item: `SHOOTING MENU → LONG EXPOSURE NR → OFF`.

**Result: it happens just as much in bright light.** So long-exposure noise reduction is
**excluded**, and with it the only cause on the list that was one menu item away from
fixed. Three candidates remain, and the one that now fits best is the repaired shutter
button itself — which is why Step 5 is worth the ten minutes.
