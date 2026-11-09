# XT1 Revival — what this is, in plain language

**For:** anyone, including you when you come back to this in three months. No electronics
or programming knowledge assumed. Nothing here is addressed to an agent.

If you want the engineering detail, read [`RESEARCH.md`](RESEARCH.md) afterwards. If you
*are* an agent picking this project up, read [`AGENT-GUIDE.md`](AGENT-GUIDE.md) instead —
this document is deliberately not precise enough to work from.

**As of 9 November 2026.** Written after 35 investigations over seven days.

---

## 0aa. No, the firmware was never touched — and this computer has been holding your camera

Two answers, because you asked one of them directly on 8 November.

### The firmware is untouched, and here is how that is known rather than claimed

Every time your camera is plugged in, Linux writes down the firmware version the camera
announces about itself — before any program talks to it, and independently of anything
we run. Across **53 connections between 24 October and 9 November, it has said `5.52`
every single time.** Not one different value, including the connection six minutes before
this was written.

On top of that: no command that could write firmware has ever been sent. The three that
could — two that write the camera's calibration memory, one that uploads firmware — were
blocked from the start, and the block was tested by actually trying them against your
camera and watching them be refused.

Your settings have changed. Twice, and both times it was your camera doing it to itself:
a factory reset on 6 November, and the clock and language going each time the battery
comes out, because the little backup cell inside no longer holds a charge. Settings are
not firmware. The firmware is the same firmware.

### This computer takes control of your camera about a second after you plug it in

This one is new, it was never looked for, and it is measured rather than suspected.

Pop!_OS has a built-in photo service that spots any camera on the cable and immediately
opens a connection to it, so that the camera can show up in your file manager. It then
**holds that connection for as long as the camera stays plugged in.** Checked on
9 November with nothing of ours running: it had your camera, and had had it for four
minutes.

That matters because of how the `PC SHOOT` modes work. In those modes the camera hands
control to whichever computer program opens the connection first. On this machine that
has been the file manager's photo service — which takes control and then never does
anything with the camera. So your camera has been obeying a program that was only ever
going to look at it.

**It is released now.** And there is a one-line permanent fix that stops the grabbing
without stopping anything useful — it is in [`RECOVERY.md`](RECOVERY.md), Step 1b, and it
writes nothing to the camera.

**Being honest about how much this explains.** Not the whole power-switch problem. Your
camera was unplugged for the ten hours before you reported it, and no computer was
holding it then. The connection mode itself is the better suspect: `PC SHOOT FIXED` keeps
the camera *thinking* it is tethered even with the cable out. Putting it back to
`MTP(PTP)` is Step 2 on the same page.

**And one thing I cannot explain at all:** the display drawing its widgets on top of each
other. I have no mechanism for that and I am not going to invent one. There is a free
check that would narrow it — does it also happen in `MTP(PTP)`?

---

## 0a. Right now, the camera itself is the blocker

Read this before section 0, because it changes what the next step is.

**Updated 8 November, afternoon: the charged battery worked, and it split the problem in
two.** The camera is alive again — it fires the shutter. What it still does is fire
**twice**, and strand the second frame on a black screen.

So there were two faults stacked on each other, and only one of them was the battery:

| | what was wrong | where it stands |
|---|---|---|
| **1** | nothing at all — no shutter, no computer, power switch ignored | **fixed by a charged battery** |
| **2** | fires twice, second frame stuck, screen goes black | **still here.** It has now survived two battery changes |

That split is useful rather than disappointing. Fault 2 was first reported on the evening of
7 November, while the camera was still talking to the computer normally — so it was never a
power problem, it was merely *hidden* underneath one. The battery is now eliminated as a
suspect by test rather than by assumption.

**It also settles the service-mode question without you having to look at anything.** The
camera has two ways of behaving: its normal one, and the service mode used for the
calibration backup. Service mode runs no camera software at all — that is why its screen is
blank — so **in service mode the shutter cannot fire.** Yours fires. Therefore it is not in
service mode, and putting it there would be actively unhelpful: service mode takes away both
the shutter and the computer connection, which are the two things the remaining fault needs
in order to be measured at all. Service mode is a read-only tool in this project. It cannot
repair anything.

**It is also not the cable or the socket.** A different USB device — an external SSD — was
plugged into the very same port at midday on 8 November and worked normally. That port and
the computer's end are proven fine by a device that isn't the camera.

### Updated 8 November, evening — the suspect changed to the shutter button *(and then you disproved it — read the next section too)*

> **Superseded later the same evening.** You cleared the fault yourself by pressing `MENU`
> repeatedly while switching the camera on. A button press cannot un-stick a stuck
> electrical contact, so the explanation below is **no longer the leading one**. It is left
> here because the reasoning that replaced it only makes sense next to it. Jump to
> *"You fixed it, and that changes the diagnosis"* below if you only want the current
> picture.

Two things happened on the evening of the 8th, and between them they turned the
explanation around.

**You told me there is no press.** The fault had been described all along as *fires twice
from one press*. Your words: *"no pressing it does it automatically once turned on."* That
is a different fault. A shutter that produces a photograph while nobody is touching it is
a shutter button that is **electrically stuck closed** — and your camera's shutter button
is the one part that has already had a physical repair.

It accounts for everything with one mechanism, which nothing else does:

| what you see | a stuck-closed shutter button explains it |
|---|---|
| fires with no press | the camera sees a press the moment it powers up |
| power switch does nothing | the camera won't shut down in the middle of taking a picture |
| menu presses "don't come through" | the camera is busy taking pictures, not sitting in a menu |
| survives battery changes | it's a physical fault, not a setting |

**And the count of two now has an explanation too.** I said on the 8th that nothing
accounted for it being exactly two, and I wasn't going to invent one. There's now a
candidate that needs nothing invented, because both halves are faults you already have.
Your DRIVE dial is dead and stuck in a position nobody chose — and one of the positions on
that dial is **multiple exposure**, which takes exactly two pictures and then waits on a
screen for you to accept or retry. A stuck shutter button in that position gives: one
picture, a second picture, then a camera sitting on a screen that won't move on.

That is your description, in order, including the number. It is a good fit and it is *not*
proven — nobody has established which position that dead dial reports.

**And the earlier explanation has lost its footing.** I had told you the camera was
stranded in `PC SHOOT FIXED`, where pictures go only to an attached computer and so have
nowhere to go without one. When your camera appeared on the cable I checked, and **it is
not in that mode — it is in `MTP(PTP)`**, the ordinary card-reader mode. I don't know when
that changed or who changed it, so this doesn't rule the old explanation out; it does
remove the fact it was standing on. I'm withdrawing it as the leading cause rather than
leaving it in place because it was mine.

Two other things measured off the camera while it was connected:

* **Battery is at the top of its scale**, read from the camera itself. Power is not a
  current factor.
* **Your memory card is completely empty** — not one picture, and not even the `DCIM`
  folder a camera creates the first time it saves one. It had fourteen pictures on it on
  5 November. So it has been formatted since. **Nothing this project ran did that** — I
  audited every command ever issued and there is no delete, no format and no upload
  anywhere in them. If you formatted it, that closes the question; if you didn't, it's
  worth knowing.

### Updated 8 November, late — you fixed it, and that changes the diagnosis

You pressed `MENU` repeatedly while turning the camera on, and the camera came back: screen
alive, menu working, and you set it to `PC SHOOT FIXED`. It then stayed on the cable for
an hour without faulting.

**That rules out the explanation directly above.** A shutter button that is electrically
stuck closed cannot be un-stuck by pressing a different button. So whatever was wrong was a
**state the camera was in**, not a broken part — and states can be cleared, which is
exactly what you did.

Two of the four things I claimed in support of the stuck-button story were simply wrong:

* I said menu presses *"don't come through"*. They did come through — that is what fixed it.
* I said it *"survives battery changes, so it's physical, not a setting"*. **That argument
  does not work on this camera, and I had already written down why.** Settings on this body
  live in flash memory, which a battery pull does not touch; only the clock and language sit
  on the little backup cell. I established that at lunchtime on the 8th and then argued the
  opposite of it that evening. A setting that fires the shutter by itself would survive every
  battery change too, so the symptom proves nothing either way.

**What is still possible:** a contact that sticks *intermittently*. Handling and
power-cycling the camera could have freed it, with the `MENU` press a coincidence. I can't
rule that out — it just no longer explains more than the alternatives.

**Your camera did not take any photographs.** This is the thing worth knowing, and it is
measured rather than argued.

Your camera keeps its own count of how many times the shutter has ever fired.

> **Correction, 9 November 00:27.** The paragraph that used to sit here said that count
> "only ever goes up", and that a single reading therefore tells you about every hour since
> the last one. **I have had to withdraw that.** The count was read as **48860** twice, and
> then as **48859** five minutes later, after the camera's USB connection was reset. It went
> *down*.
>
> Why that matters here: if the camera can forget a count when it restarts, then a count
> that hasn't moved **no longer proves that no photographs were taken** — and your camera
> restarted many times across the days nobody was watching.
>
> **The conclusion below still holds, but for a different reason.** There is a separate,
> simpler piece of evidence: one menu setting on your camera (`SHOOT WITHOUT LENS`) had
> reverted to `OFF`, and with it off the camera **physically refuses to open the shutter**
> on your manual lens. A camera that cannot open its shutter cannot take a photograph, and
> that argument does not rely on the counter at all. That is now what the finding rests on.
>
> One thing did get *better*: the counter is **not broken**. A test photograph taken from
> the computer moved it 48859 → 48860 and produced a real image file, so the readings are
> coming from a working instrument.

| | |
|---|---|
| 6 November, 23:18 — *before you first reported the fault* | **48859** |
| 9 November, 00:04 — *after you cleared it* | **48859** |

**Zero.** Not one exposure, across 49 hours that contain every occurrence you described —
including the fresh-battery one on 8 November, and the one where it fired with nobody
touching it.

So whatever those "two shoots" were, **the camera was not photographing.** That is good
news in the obvious ways: no shutter wear, no pictures taken, nothing filling up. And it
moves the suspicion to a different kind of fault — not the shutter going off, but the
camera **failing to finish starting up**, with the mechanical shutter cycling as part of
that and the body never reaching the point where it answers the power switch. That fits the
screen staying black and the buttons not responding better than anything previously on the
list.

The honest alternative, which I can't yet rule out: if the count is only taken when a
photograph is *finished*, then frames that finish nowhere would never be counted, and the
old explanations survive. There's a ten-minute test that separates those two, and it needs
nothing from you but the cable.

**And I have to withdraw what I told you last time.** I said the thing worth checking first
was `INTERVAL TIMER SHOOTING` — the setting whose whole job is firing the shutter by itself
— and called it the candidate I should have thought of first. **An interval timer takes real
photographs.** Your camera took none. The number that settles it was already readable, I'd
read it nine times before, and I proposed the idea without checking it against the evidence
I already had. It's not impossible, but it no longer leads, and it isn't worth your trip to
the menu.

**And no, the scrolling USB logo wasn't me.** Nothing of this project's was running while
your camera was connected — I checked the process list and the fact that not one file was
written in those three hours. That animation is the camera's own "connected" screen. The
only thing that spoke to it was Pop!\_OS's own photo service, which probes any camera that
appears.

Procedure written down, if you want it: [`RECOVERY.md`](RECOVERY.md).

**One thing has got easier.** You no longer have to plug in at an agreed moment. The
computer keeps a timestamped record of every USB appearance, so you can plug in whenever
suits you and I can establish afterwards whether the camera came up, and in which mode.
No window to hit.

---

## 0. The whole project in six lines

- **The problem.** An X-T1 whose ISO dial, DRIVE dial and shutter-speed dial no longer
  report anything. Replacing the top plate costs more than the camera.
- **The plan.** Give the camera its controls back from *outside*, electronically, without
  touching its own software.
- **What is settled.** A computer can set this camera's ISO over the USB cable and the
  camera really shoots at that value. Proved from the photographs themselves.
- **What is not.** Whether a picture taken by pressing **the camera's own shutter button**
  honours that ISO. Five attempts, no valid answer yet — each time something unrelated
  broke first.
- **Why that one question matters.** Yes → a camera you carry, with a small box on top.
  No → a camera that only works tethered to a desk.
- **What it needs.** Ten minutes, the cable, and you in the room — **once the camera is
  responding again.** See 0a above; that is the actual next step.

## 1. What is broken

A Fujifilm X-T1 from 2014. The camera works. What has failed is the **top-left group of
controls**: a thin printed circuit under those dials has worn through, so the camera no
longer receives anything when you turn them.

Two things are lost there:

- **The ISO dial.** ISO is how sensitive the sensor is to light. Low for daylight, high
  for a dim room. It is one of the three settings you change constantly when shooting.
- **The DRIVE dial.** Single shot, burst, bracketing, panorama, the filter modes.

A third dial, on the **top right**, is also not reporting: the shutter-speed dial reads
`A` wherever you put it. The practical effect is that the camera is stuck in **aperture
priority** — you choose the aperture, the camera chooses the shutter speed, and you cannot
override it.

**Added 7 November:** the **album (playback) and delete buttons** are on the left of the
back panel, and they are dead too. So you cannot review a picture on the camera, and you
cannot delete one. That brings it to **five dead controls in three places** — the two
top-left dials, the top-right shutter dial, and these two rear buttons.

That one has a silver lining and a sting.

- **The silver lining: reviewing and deleting already work on a computer, today, with
  nothing built.** Connect the camera, set `PC CONNECTION MODE` to `MTP(PTP)`, and the SD
  card appears in your file manager like a memory stick. The camera itself reports that it
  supports both download *and* deletion in that mode. Of everything found this week, this
  is the only item that improves things for you immediately.
- **The sting:** with no playback button you cannot check, on the camera, how a picture
  actually came out. That makes the problem in §5 considerably worse than it would
  otherwise be.

What still works: the aperture ring on the lens, the exposure-compensation dial, the other
rear buttons, the screen, the card, and the shutter button (which was already repaired by
hand).

So the camera takes pictures today. It just takes them at **one fixed ISO you cannot
change**, in **one exposure mode you cannot leave**, and you cannot look at them
afterwards without a computer.

One more thing the five dead controls tell us, and it is not good. The hope has been that
the fault might be a single worn-through track under the ISO dial — in which case a
careful solder bridge could make the camera think that dial was set to `A`, switching on
automatic ISO for the price of a few minutes' work and no electronics at all. Five dead
controls spread across three different places looks much more like **one shared part
failing further upstream** than like one worn track. If that is right, bridging the dial's
contacts would achieve nothing, because the break is not there. Nobody has looked inside,
so this is a reasonable reading rather than a fact — but the cheap fix got less likely.

## 2. Why not just fix it

Replacing the top plate costs more than the camera is worth. That is the whole reason this
project exists: get the controls back **electronically**, from outside, without opening
the camera up again.

## 3. What we are trying to build

Three possible outcomes, from least to most ambitious. We are still deciding between the
first two, and that decision is waiting on one test (see §6).

1. **A tethered rig.** Camera connected by cable to a computer; the computer sets ISO.
   Fine on a desk, useless on a walk. **This already works today.**
2. **A small box that lives on the camera.** A tiny controller with a screen and two
   knobs — one for ISO, one for DRIVE — attached to the camera, replacing the dead dials.
   This is the goal you chose. It needs the test in §6 to come back positive.
3. **Modified camera software.** Reprogramming the camera itself to accept controls
   elsewhere. **Deliberately not attempted** — see §8.

## 4. What works today — this is the real result

**A computer can change this camera's ISO, and the camera takes the picture at that
value.** That was the open question the whole project hung on, and the answer is yes.

It is not inferred from a settings list. It was proved by taking photographs and reading
the ISO recorded inside the image files: two frames, one at ISO 400 and one at ISO 200,
both values sent from the computer, neither reachable from the broken dial.

More came with it, unasked:

| | |
|---|---|
| **Shutter speed** | can be set from the computer — so the **stuck aperture-priority problem disappears** when connected. Full manual control. |
| **Exposure mode** | can be set to manual or aperture-priority at will |
| **Auto-ISO** | works when the computer asks for it, even though the camera's own menu refuses to offer it |
| **Remote shutter** | the computer can take the picture |
| **Live preview** | the computer can see through the lens |
| **All the "film recipe" settings** | film simulation, highlight, shadow, colour, sharpness, noise reduction, dynamic range, white balance — all settable, all verified in real photographs |

That last row matters more than it looks. Building a film-recipe system was planned as a
late, maybe-impossible stage of the project. It turns out the camera already accepts every
one of those settings from outside, today, with its original software.

### 4a. And the film-recipe system is now built

Written on 8 November, while the camera was unavailable. A recipe is a small text file —
a name and a set of looks — that can be stored, checked, applied to the camera in one go,
and read back off the camera into a new file.

```
recipe list                  the library of saved looks
recipe show "Factory default"   what a recipe contains
recipe validate my-look.json    check a file without a camera
recipe apply "Factory default"  send it to the camera
recipe capture -o mine.json     read the camera's current look into a new file
```

Three things about it are worth knowing in plain terms.

**`recipe capture` is the settings backup this camera doesn't otherwise have.** Later
Fujifilm bodies have a "save my settings" connection mode; yours doesn't — that mode arrived
a processor generation after the X-T1. So when the camera factory-reset itself on 6 November
and wiped your picture settings, there was nothing to restore from. There is now, for the
eight settings that make up a look. It's worth running once the camera is healthy, before
anything else disturbs it.

**It refuses to half-apply a recipe.** If any one setting in a file can't be sent, nothing is
sent. A recipe half-applied leaves the camera looking like *no* recipe — not the old one and
not the new one — and nothing on the camera's own screen would tell you, because the playback
button is dead. So it either does all of it or declines and says which field stopped it.

**Two fields from the original project brief can't be applied, and it says so rather than
guessing.** One is noise reduction: the camera's scale for it is not the scale the seven
neighbouring settings use, and we got that wrong once already — a `0` was sent and the camera
photographed at "strong". Rather than guess the mapping again, the recipe layer refuses that
field until it has been measured against real photographs. The other is a white-balance value
the brief suggested that this camera doesn't actually offer.

**What it is not: tried on the camera.** Everything is tested against this project's own
recorded logs and a stand-in camera built from your body's real readings — 136 checks, all
passing. No recipe has been applied to the actual camera and no photograph has been taken
through one, because the camera has not been reachable since 7 November. Detail:
[`recipes/README.md`](../recipes/README.md).

## 5. What does not work

- **The DRIVE dial has no replacement yet — and we have been blaming the wrong machine.**
  Ten attempts to change it were recorded as "the camera refused". On 7 November we read
  the raw conversation between computer and camera and found that **the request was never
  sent.** The software on the computer checked the value against its own list, didn't find
  it, and gave up before saying anything to the camera. The camera has never actually been
  asked. That is not good news — it may still say no — but it turns a closed door back
  into an untried one, and there is a way to ask it directly. It stays last in priority,
  because the broken dial happens to be stuck on *single shot*, the setting you would pick
  if you got to choose.
- **ISO does not stay.** Unplug, and the camera goes back to its own value. This is not a
  bug to fix; it is a fact to design around. It means the end product is **"camera plus
  attached controller"**, not "repaired camera". The controller has to stay connected.
- **Unplugging leaves the camera in a silly mode — and this is the worst news of the
  week.** You noticed on 7 November that disconnecting while in one of the PC modes leaves
  the camera set to **Toy Camera**, one of the novelty filter effects, at a random ISO.

  Why that is worse than it sounds: you cannot get out of it with the DRIVE dial, because
  the DRIVE dial is dead — and you cannot *notice* it by reviewing a shot, because the
  playback button is dead too. So the way the little controller fails is not "the camera
  stops working". It is **"the camera quietly takes filtered photographs at an ISO nobody
  chose, and nothing on the camera tells you"**.

  This is now a hard requirement on the thing we build rather than a nicety: it has to put
  the camera back into a known state when it disconnects, and its own little screen has to
  show you what the camera is set to. That also settles a question that had been open —
  whether that screen was redundant with the camera's own display. It is not, because the
  camera's display is the thing you can no longer navigate.

  There is a likely fix for getting out of Toy Camera: the exposure-mode setting we can
  already change from the computer should be able to put it back to manual. Untested from
  that state, which is the only state where testing it would mean anything.

  **The question I need from you:** how do *you* currently get the camera out of Toy
  Camera? If switching it off and on again clears it, this is something to design around.
  If nothing reliably clears it, it is a trap, and the rule becomes "never let the
  controller disconnect while it is in charge".
- **The camera sometimes refuses settings changes.** Intermittent: a change will work,
  then the camera starts answering "busy" to everything while still happily answering
  questions. It clears on its own when the cable is re-seated or the camera restarts. This
  is currently the single biggest practical obstacle, and it is the reason the test in §6
  has failed three times for reasons that had nothing to do with the question.

## 6. The one thing still unknown — and it decides the product

Every photograph proving ISO works was triggered **by the computer**. Nobody has yet
established what happens when you **press the camera's own shutter button** while the
computer has set a different ISO.

- If the camera honours it → outcome 2 above. A camera you take out with a small box on
  top. **Objective solved.**
- If only computer-triggered shots honour it → outcome 1. A studio rig. Real, useful, but
  not a camera you carry.

This has been attempted **five times** and **not once produced a valid answer** — not a
negative answer, no answer. Each time something unrelated failed first: the frames went to
the card instead of the computer; the camera's shutter was inhibited by an unrelated menu
setting; the ISO change was refused; and on the fifth, the attempt was set up and the
session running it died before the camera was touched. Two of those obstacles are now
fixed and verified. The remaining one is the "busy" problem in §5 — and that is now the
*only* thing in the way.

Worth knowing, because it is the nearest thing to a cure: the ISO change is **refused by
the camera, not always**. It worked at 15:54 on 6 November and was refused seventy seconds
later; it worked again at 23:18 that night. The pattern across every session is that the
**first** request after the camera appears on the cable tends to succeed. So the next
attempt spends that first request on the thing that matters instead of on checking that
requests work.

It needs about ten minutes with the camera, the cable and you in the room. It is the
highest-value ten minutes left in the project.

## 7. What else we got along the way

**A backup of the one thing that cannot be replaced.** Every camera leaves the factory
with adjustment data unique to *its* sensor and *its* shutter. If that is lost, no
download restores it — not even from Fujifilm. We found an undocumented service mode in
the camera, confirmed it works on this body, and read that data out: 4.1 MB, verified as
genuinely from this camera because the serial number inside it matches the one the camera
reports by a completely different route.

Two honest caveats: it is **a copy that has never been restored**, so it is a very good
insurance policy and not a proven one — proving it would mean writing to the camera, which
we will not do. And **it exists on one disk.** Please copy it somewhere else:

```
~/Projects/XT1-Revival/calibration/cfgdata-20261106-025113.bin
```

**A map of the camera's own software.** The official firmware was downloaded, taken apart,
and is now readable as program code rather than as a wall of bytes. This is background
work toward the DRIVE dial and toward understanding the camera's colour processing. It has
produced good structural knowledge and **no practical gain for the dials yet**.

## 8. What we have deliberately not done

**We have not modified the camera's software, and are not going to on this body.**

Someone on the internet tried exactly that, on an X-T1, on the same firmware version as
yours. Their camera has been dead since: black screen, no response, every recovery route
tried, none worked. The safe way to do this kind of thing — running modified software from
the memory card while the camera's own copy stays untouched — exists for other Fujifilm
models but **not for the X-T1**.

Also not done: nothing has been bought, and no wires have been connected to the camera's
internal contacts.

## 9. Your side of it

Things only you can do, because they involve hands and eyes:

| | Status |
|---|---|
| Copy the calibration backup off this machine | **still outstanding** |
| Set `AUTO POWER OFF` to `OFF` — the camera keeps falling asleep mid-experiment | **done**, reported 6 Nov |
| Fix the camera's clock — it is 12 hours out, so photo timestamps read as PM | 20 seconds, cosmetic |
| The ten-minute shutter test in §6 | **the important one** |
| **Try reviewing and deleting photos on the computer** — `MTP(PTP)` mode, then open the card in Files | worth five minutes; replaces the dead album and delete buttons when you are at a desk |
| **Tell me how you get the camera out of Toy Camera** — see §5 | one sentence, and it sets how serious that problem is |

One thing that costs you nothing and keeps saving sessions: when you put the camera on the
cable, **say which `PC CONNECTION MODE` it is in**. Half of the invalid results in this
project trace back to that one unrecorded detail, including a whole session on 6 November
whose evidence is otherwise perfectly good and permanently unusable.

The camera also **reset itself to factory defaults** on 5–6 November. That was its backup
battery going flat with the main battery out — normal for a camera this age, and the
camera asking you for the date on power-on is the giveaway. It was not caused by anything
we did. It did cost us a session, because one of the settings it reset was the one that
lets the shutter fire with a manual lens attached.

## 10. On the connection-mode guide you found

Useful, and it answered a question we had been treating as settled — but it describes the
**X-T2, X-T3 and X-T4, which have five connection modes. Your X-T1 has three**, and the
differences matter:

- The **"USB RAW convert / backup restore"** mode — the one that can save and restore your
  camera settings — **is not on your camera.** It arrived with a later processor
  generation. So there is no easy official way to back up the settings the factory reset
  wiped. (The calibration backup in §7 is a different and lower-level thing; it is not a
  settings backup.)
- **"Turn off auto power off" is the genuinely useful tip**, and we should have found it
  ourselves. The camera falling asleep and dropping off the cable has interfered with
  roughly half the experiments on record.
- One line in that guide reframes the goal, and not in our favour: in the tethered mode we
  use, **photographs are saved only to the computer, not to the memory card.** A camera
  you take out needs its pictures on the card. The other tethered mode saves to the card —
  and nobody has tested whether settings can be changed in *that* mode. That is now a
  real, named question, and it came out of your reading rather than ours.

## 11. Short glossary

| Term | What it means here |
|---|---|
| **USB / PTP** | the language cameras and computers speak over a cable. How we set ISO. |
| **Tethering** | camera connected to a computer that is controlling it |
| **`PC SHOOT FIXED`** | the camera menu setting that opens that control. Without it the camera pretends to be a card reader and nothing works. |
| **EXIF** | the settings recorded inside every photo file. Our proof — the camera's own account of what it did. |
| **Service / jig mode** | an undocumented diagnostic mode, the one Fujifilm's repair centres use |
| **Calibration data** | per-camera factory adjustment numbers. Irreplaceable. |
| **Firmware** | the camera's own software |
| **Confirmed / Observed / Inferred / Unknown / Disproved** | how sure we are of a claim. Used strictly throughout. "Confirmed" means it was verified directly and can be reproduced. |

## 12. Where to read next

- **The engineering detail, and the reasoning** → [`RESEARCH.md`](RESEARCH.md)
- **Every individual investigation, in its own words** → [`findings/`](findings/)
- **Why the project does things the way it does** → [`../DECISIONS.md`](../DECISIONS.md)
- **What is left to do** → [`../TASKS.md`](../TASKS.md)


## 9 November, overnight — a black screen does not mean a dead camera

Tonight the screen went black moments after a photograph was taken from the computer. That is
the symptom you have been reporting from the start, so it matters that this time we could see
which half failed.

**The camera kept working.** While the screen was dark it listed a photograph, handed that
photograph over, cleared its buffer when asked, and reported how many photographs it has taken
in its life. The picture-taking half was running the whole time. What went dark was the screen,
not the camera.

**So you can see through it anyway.** `tools/xt1-liveview-window.py` puts the camera's view in
a window on the laptop: about one picture a second, sometimes a few, which is enough to frame a
shot and see what you are pointing at. Close the window before running anything else, because
it holds the camera while it is open. Add `--serve` if you would rather have it in a browser.

**Why it probably happened, and it may have been us.** In `PC SHOOT FIXED` the camera hands
itself over to the computer, screen included — that is what the mode is for. Taking a
photograph from the computer is exactly when that shows. The camera has been left in that mode
since 4 November, and it cannot be changed from a screen that will not light up.

**The free thing to try:** unplug the cable and press a button. If the screen comes back, it
was the handover and nothing is broken. If it stays dark with the cable out, it is the old
problem and tonight's photograph is innocent.

One warning: do not press the shutter while it is unplugged and still in that mode. With no
computer attached the photograph has nowhere to go, which is one of the ways this camera gets
stuck in the first place.

**The loose end is closed: it is automatic ISO.** You looked at the body and it was on
automatic ISO with the program on A. The camera was choosing the ISO for the scene, which is
exactly its job — the "random ISO" was that, working. Three reads a second apart later
returned 2500, 2000, 2000 with nothing happening, which is a meter moving, not a fault. The
one catch: while automatic is in charge, sending the camera a specific ISO does not stick, so
a computer cannot pin it — that needs the dead dial.

**Update, 10 November — it happened again, and now we know what it costs.** A photograph
taken from the computer worked — a real 2.7 MB frame — and the screen went black straight
afterwards, same as before. After that the camera would still answer questions: ISO, the
shutter count, the file list. It would still hand over files. What it would not do was take
another photograph, or accept any setting. So the dark screen is not cosmetic: for now it is
**one photograph per plug-in**, and we have seen it twice. That matters for what this project
can build, because a replacement shutter button cannot need the cable pulled between shots.
The next thing to try is whether the camera can be woken without unplugging it.
