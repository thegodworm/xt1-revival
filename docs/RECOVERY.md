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

## Step 2 — put the connection mode back

`MENU → SET UP (wrench) → CONNECTION SETTING → PC CONNECTION MODE → MTP(PTP)`

**Do this at the end of every session with me.** The two `PC SHOOT` modes hand control of
the camera to the computer, and Fujifilm's own guidance is that the camera "will no longer
function in the normal way" while it is in one. `PC SHOOT FIXED` is worse: it stays in
tethered mode *after* the cable is unplugged, and it writes photographs **only to the
computer, never to the memory card** — so a picture taken with no computer attached has
nowhere to go, and sits there unfinished.

We left your camera in `PC SHOOT FIXED` from 4 to 7 November. That was our mistake, and
it is a candidate cause of the state you found it in.

`MTP(PTP)` has a bonus: the memory card appears on the computer like a USB stick, so you
can review and delete photographs from there. That replaces the two dead rear buttons for
desk use today, with nothing built.

---

## Step 3 — the three settings to restore after any battery change

These revert to factory defaults whenever the battery comes out, and the first one makes
the camera look completely broken:

| setting | set it to | why |
|---|---|---|
| `SET UP → SHOOT WITHOUT LENS` | **ON** | Default is `OFF`, and with `OFF` **the shutter will not fire at all** on your manual lens. This cost a whole session to work out on 6 November. |
| `SET UP → POWER MANAGEMENT → AUTO POWER OFF` | **OFF** | Otherwise the camera drops off the cable mid-experiment. It has interfered with a large share of the sessions on record. |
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

Stop guessing at this point; it is measurable. Four different things produce "two shots
from one press", and they have four different fixes — one of them is your repaired
shutter button having failed, which is worth knowing for certain before anything else is
tried.

The camera counts its own shutter actuations, and I can read that count. Comparing
*actuations per button press* against *actuations per press triggered from the computer*
separates all four causes in one reading, because the camera cannot tell the two apart
anywhere except at the button itself.

That is `tools/exp-20-double-actuation.sh`. It needs the camera on the cable in
`PC SHOOT AUTO`, it needs you to press the shutter a few times whenever you feel like it,
and it writes nothing to the camera. Then back to Step 2.

---

## One quick sanity check, free

Try it **in bright light, pointed at a lamp or out of a window.**

If the double shot stops in bright light, the cause is exposure length — the camera is
taking a matching dark frame for noise reduction on a long exposure, which looks and
sounds exactly like a second shot and locks the controls while it processes. That is one
menu item: `SHOOTING MENU → LONG EXPOSURE NR → OFF`.

If it happens just as much in bright light, that cause is out, which is equally useful.
