# F026 — The bus history was reading one boot while claiming the whole log

**Date:** 2026-11-08
**Agent:** Lhan (coordinator / documentation)
**Camera involvement:** none. The body has not been on the bus since 22:03 on 7 November.
Nothing was connected, read or written.

---

## Task

The owner is charging batteries and asked to retest whether power was the cause of the
body's silence. Pending that retest, re-check presence and make the retest decisive rather
than another null.

## Hypothesis

That nothing had changed since F024, and the wait could be spent making the next
measurement sharper.

Nothing had changed on the bus. The instrument turned out to be the thing that needed
attention.

## Method

1. `lsusb`, then `tools/xt1-bus-history.sh`.
2. `journalctl -k --since "2026-11-07 22:03" | grep "usb 3-1"` — any activity on the
   camera's own port since it vanished.
3. `journalctl --list-boots` — how much history the journal actually retains.
4. `journalctl -k --boot=all | grep idVendor=04cb` — the camera's full enumeration record.
5. Hand-verification of each derived count before changing the tool, then re-verification
   against the tool's output afterwards.

## Results

### 1. The camera is still absent — now with the port excluded by measurement

Zero enumerations since **22:03 on 7 November**. Sixteen hours at the time of reading.
F024's finding is unchanged.

What is new is the quality of the negative. A **Samsung Portable SSD T5** (`04e8:61f5`)
enumerated at high speed on **`usb 3-1` at 12:03:36 on 8 November** — the exact port the
camera last used, nine hours after it vanished.

```
nov 07 22:03:20  usb 3-1: USB disconnect, device number 9      <- camera leaves
nov 08 12:03:36  usb 3-1: idVendor=04e8, idProduct=61f5        <- Samsung T5, high speed
```

So the port, its cable path and the host controller are **working**, demonstrated by a
foreign device on that specific port rather than inferred from bus activity elsewhere. The
port is excluded as an explanation by measurement. **Confirmed.**

### 2. The tool was reading 16 hours of a 17-day journal

`journalctl -k` reads the **current boot only**. The tool passed no boot selector and then
printed `window examined : whole log`.

| | current boot | all retained boots |
|---|---|---|
| oldest kernel line | nov 07 21:23:14 | **oct 22 21:25:20** |
| `04cb` enumerations | 4 | **40** |

Five boots are retained, back to 22 October. The printed calibration count was `4`; the
true figure is `40`. **Confirmed**, and the instrument is fixed (D061).

The conclusions F024 drew are **unaffected and still stand** — the body's absence on
8 November, and the reconstruction of its 7 November history. Every reading was correct.
What was wrong was the claim about how much had been looked at, which for a tool whose
whole job is to make an *absence* trustworthy is the one thing it cannot afford to
overstate.

### 3. What the recovered history contains

**40 enumerations, 4–7 November.** 36 normal (`02bf`), 4 service mode (`ff80`).

**Two ports have worked.** 35 appearances on `usb 3-1`, and **5 on `usb 3-2`** on
6 November between 15:51 and 16:07. The body is not dependent on one port, and the port has
been changed before without trouble.

**Service mode is not a one-way door on this body.** Each service-mode entry and the next
enumeration after it:

| service entry | next enumeration | returned? |
|---|---|---|
| 05 nov 19:59:43 | 06 nov 02:48:21 `02bf` | yes |
| 06 nov 02:49:57 | 06 nov 10:17:58 `02bf` | yes |
| 06 nov 10:18:03 | 06 nov 10:20:08 `02bf` | yes, after 2 minutes |
| **07 nov 22:00:05** | **none** | **outstanding** |

**Three of four service-mode entries were followed by a return to the normal imaging
personality**, one of them within two minutes. **Observed**, by direct reading of the
record.

This is the most useful thing in the finding for the owner, who has a body that last
presented as service mode and has not been seen since. It does not promise that this
fourth entry will resolve the same way. It does establish that entering service mode is a
state this camera has left, repeatedly, under the same recovery procedure now written in
`docs/RECOVERY.md` Step 0.

## Evidence

- `journalctl --list-boots` — five boots retained, 5 November to present, plus log back to
  22 October
- `journalctl -k --boot=all | grep idVendor=04cb` — 40 lines, counted and classified
- Tool output before and after, both branches, in this finding's section 1 and 2
- Hand-derived counts (40 / 36 / 4 / 3 returns / 35+5 ports) computed independently of the
  tool and then matched against it

## Confidence

| claim | label |
|---|---|
| camera absent from the bus since 22:03 on 7 November | **Confirmed** — three instruments |
| the camera's own port `usb 3-1` is working | **Confirmed** — foreign high-speed device on it |
| the journal retains all boots back to 22 October | **Confirmed** |
| the tool read one boot while labelling it the whole log | **Confirmed** |
| 40 enumerations, 2 ports, 3 of 4 service entries returned | **Observed** — direct reading |
| the fourth service entry will also resolve | **Unknown** — not claimed |
| the body has a flat battery | **Inferred** — unchanged from F024, still untested |

## Limitations

- Everything here is **presence**. It says nothing about whether a write lands, a tether
  holds or a frame is delivered. Those still need a live session.
- The disconnect lines carry no vendor id and are correlated by port, not asserted.
- "Three of four returned" is a record of what happened, not a mechanism. Nobody has
  established *what* ended each service-mode episode; the battery-pull-and-plain-power-on
  procedure is the plausible account, not a measured one.
- The journal's retention is a host setting that could change. The tool now reports its
  own coverage, so a narrowing would be visible rather than silent.

## Next action

The retest, with its outcomes pre-committed (D057) in `docs/RECOVERY.md` Step 0a so that
whatever happens means something before it happens. Nothing else is blocked on it: the
control bridge (F025) needs no camera, and Experiments 20 and 21 remain built, tested and
unrun.
