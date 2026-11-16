# Tasks

Phase 1 = Milestones 00 + 01. Approved workstreams: repo scaffold, Experiment 0,
USB/PTP investigation. Wi-Fi and firmware RE are in the roadmap, not started.

Legend: `[x]` done · `[~]` in progress · `[ ]` not started · `[🖐]` needs the user's hands

## The live queue — as of 2026-11-12

**Two workstreams, one queue.** The dial revival is **firmware-only** and owns the firmware section;
the camera-side items (Experiments 7/11/18/19/20, the property surface, recipes) belong to the paused
Milestone 02/03/06 product workstream. Nothing in the firmware route needs the camera except the
flash itself, so a camera-side item is never a prerequisite for firmware work. `F065` is the current
front of the firmware route.

Everything below this section is the full historical record. These are what is actually
next, in order. The rest of the file is reference.

0000. [🖐] **Stop this computer grabbing the camera, and hand the connection mode back.**
   Measured 9 November 10:41, with no agent running and no experiment in flight: the
   desktop's `gvfsd-gphoto2` was holding `/dev/bus/usb/003/003` with an open PTP session
   four minutes after the camera enumerated, and the camera was mounted at
   `/run/user/1000/gvfs/gphoto2:host=04cb_...`. In a `PC SHOOT` mode the camera hands
   authority to whichever host owns the session — so the tethering host has been the file
   manager's photo service, which takes authority and never drives the camera. → `F035`,
   `D073`
   **Released for now** (`pkill -x gvfsd-gphoto2`, confirmed not respawning over 30 s,
   interface free). **Permanent fix needs one `sudo` line from the owner:**
   `tools/80-fujifilm-no-automount.rules` — syntax-verified, heredoc form diffed
   byte-identical to the file, **not installed**, so its effect is unverified.
   Also owner-side, and the better suspect for the power switch:
   `PC CONNECTION MODE` → `MTP(PTP)`. `PC SHOOT FIXED` keeps the body in tethered mode
   even unplugged, which is the one account that works whether or not the cable is in —
   and the body was off the bus for the ten hours before the symptom was reported, so a
   held host session **cannot** be the whole cause. Inferred; premise is an X-T2/3/4 guide.
   Open and unexplained: the display drawing widgets over each other. No mechanism
   offered. The discriminator costs nothing — does it happen in `MTP(PTP)` too?
   Closed in the same session: **the firmware was never touched.** 53 normal-mode
   enumerations, 24 Oct – 9 Nov, every one `bcdDevice= 5.52`, read by the kernel from the
   camera's own USB descriptor. Plus a fresh census of every command ever sent. → `F035`

000. [🖐] **`MENU` → `SET UP` → `SHOOT WITHOUT LENS` → `ON`. Twenty seconds, and it is
   ahead of everything.** Measured 9 November 00:13–00:20: the body is on the cable in
   `PC SHOOT FIXED` (confirmed, 168 properties), **property writes land** (ISO 1250 → 320 →
   1250, restore verified), and **the shutter release is refused on every attempt** with the
   camera's own `0x2019`. That selectivity is the exact `F016` signature — the release is
   gated camera-side on this setting because the lens is manual with no electronic contacts,
   and the default is `OFF`. A factory reset reverts it; this body has reset itself at least
   once since the owner last set it. **Inferred from signature, not read from the menu.**
   → `F033`
   **Three measurements currently cannot run and would all return refusals that look like
   results:** the `F032` counter control, Experiment 7, and `exp-20`. Fixing one menu item
   unblocks all three.
   Also Disproved tonight: **`tools/xt1-usb-reset.py` does not clear this.** Run against a
   live blockade for the first time since it was written on 6 November — the reset succeeded,
   the body re-enumerated, the capture was refused again including in the first post-reset
   session. The standing "try re-enumeration first" advice is withdrawn for the release.
   While in the menu, finish `docs/RECOVERY.md` Step 4: `AUTO POWER OFF` → `OFF` (owner
   reports done 23:08, which accounts for the 00:06:53 disconnect) and `MOUNT ADAPTOR
   SETTING` → 50 mm.
   ✅ **CLOSED 9 November 00:18 — the owner set it, and the camera proved it by firing.**
   One host capture took `shuttercounter` **48859 → 48860** and delivered a real 568 KB
   frame (`X-T1`, `Ver5.52`, 1/250, **50 mm** — so the mount-adaptor item is done too).
   The `F032` counter control therefore **PASSED**: the counter is not frozen. All three
   measurements are unblocked. → `F034`
   *Two things came out of the same window and are now the live items:* the counter was
   subsequently read **48859** again, breaking monotonicity (item 0a below), and Experiment 7
   run 5 got its write to land for the first time before the body left the bus (item 0b).

0a. [🤖] **Re-measure the shutter counter across a deliberate `USBDEVFS_RESET`, reading it
   either side.** The count went **48860 → 48860 → 48859** on 9 November, the decrement
   bracketed by a host-issued bus reset *and* a spontaneous re-enumeration — neither
   separated. If an increment can be lost on a USB-stack restart, a static count does not
   prove zero exposures, which is why `F032`'s monotonicity pillar is withdrawn. Costs
   nothing but the cable and needs nobody present. → `F034`
   **The live baseline is `48861`, not `48859`.** Measured 9 November 18:44 from the
   camera's own `0xD154 ShotCount`, which decodes to the actuation count shifted left 16
   bits (`48861 << 16`), corroborated by a same-session pair against `shuttercounter` on
   6 November. `F032`'s fault window stays bracketed at `48859` either side and that
   finding is untouched — this only fixes what "now" means. Re-reading both properties in
   one session converts the `<<16` relation from Observed to Confirmed. → `F036`
   **Reset arm measured 9 November 23:22:** the count held `48862 → 48862` either side of a
   deliberate `USBDEVFS_RESET` (both instruments, +4 s and +7 s), and the body returned at
   the **same** device number — so this is F034's reset arm, not its re-enumeration arm.
   A bare reset is a poor suspect for the decrement; its cause stays Unknown. The other arm
   needs a real re-enumeration, i.e. one hand on the cable. → `F037`
   **Both arms now measured, 9 November 23:32:** the reset preserved `48862`, and then two
   disconnect/re-enumerate cycles took it to `48861`, where it stayed. The increment goes
   with the re-enumeration, and not with the reset. Power is confounded with enumeration —
   that separation still needs a deliberate test. **The rule that follows:** a counter read
   carries the device number, because `003/003` and `003/005` are not a comparison. → `F040`
   **Answered 10 November:** the ISO is on **automatic** (owner, on-camera) with the program
   on `A`, and three idle reads one second apart returned `2500/2000/2000` — the value moves
   with nothing happening at all. The drift is the meter, not a fault, and not the preview:
   `0x500f` is never written in a 2,985-line preview trace. The owner's "random ISO" report
   has the same mundane cause. **Consequence:** `iso` is not a hold-this-value channel while
   automatic is in charge (`--set-config iso=1600` returns 0 and reads back 2000), and taking
   it off automatic needs the dead dial. → `F041` §6
   **Opened 10 November 00:37:** the black screen recurred immediately after a successful
   host capture, and in that state `InitiateCapture` and every `0x1016` write return `0x2019`
   while property reads and file operations keep answering. One host capture per session
   until this is cleared, which makes it a constraint on the accessory, not a curiosity.
   → `F043`
   **Harness built 10 November, unrun:** `tools/exp-34-terminate-capture.sh` plus
   `xt1-ptp.py terminate-capture` ask whether the freeze is a *closeable* capture at all. The
   protocol says it probably is not — `0x1018` terminates an **open** capture (`0x101c`), which
   libgphoto2 opens only for preview, while a still is a one-shot `0x100e` with nothing to
   close. Arm A traces a still capture to settle it; arm B sends `0x1018` only if a `0x101c`
   appears; arm C retries. Unrun because the body is off the bus.
   **Ran, 10 November 01:14 — the write is refused.** `exp-35` fired a frame, confirmed the
   next capture was refused, then tried `0xD207 <- 1`: the camera answered `0x2019
   DeviceBusy` and the read-back stayed `2`. So the handback **cannot be delivered** while
   stuck, and the candidate moves from after the capture to before it. The stuck body reads
   `0xD207 = 2`, but **`factory = 2` in the same descriptor**, so that is not evidence of
   anything left behind. Also confirmed: the second capture in a session re-freezes the body
   (third occurrence), and the re-enumeration cost one counter increment (`48862 -> 48861`).
   → `F044`
   **The capture/write split, exp-37:** `0x100E` from our own client with **no property written
   at all** → `0xD207 1` before, capture 1 `refused`, capture 2 `refused`, `0xD207
   1` after, counter `48861`. Headline: the raw capture was not accepted — **and that refusal came from a healthy
   body**, which disproves the `0x2019`-on-`0x100E` probe used since exp-31. Next: take authority
   (`0xD207 <- 2`) and fire twice. → `F045`
   **Clean read taken, exp-36:** with the body freshly enumerated and **before any gphoto2
   session**, our own read-only client reported `0xD207 current: 1` (counter 48861). Two ordinary
   `--get-config` sessions then left it at `1` with no frame fired, so the `2` read while stuck
   belongs to the frozen state and not to libgphoto2's session open -- the confound that made
   `F044` §3 unreadable is excluded.

0b. [🖐] **Experiment 7 run 6.** Run 5 is the first run where the ISO write **landed**
   (`640`, read back in-session), so the question was genuinely put to the camera. It then
   hit `PTP I/O Error` and left the bus ~3 minutes into a 15-minute window, before any press.
   **The write is no longer the obstacle; bus stability is** — seven sessions have now been
   cut short this way. Also established: the write blockade lifts on a **genuine
   re-enumeration** (USB device number changes) and **not** on `USBDEVFS_RESET` (number
   unchanged), which is why the reset tool kept failing. → `F034`

00. [🖐] **Power. Ahead of every other item, including the ones below that claim to be
   first.** As of 8 November the body **has not appeared on the USB bus at all** — zero
   enumerations since 22:03 on 7 November, established by three independent instruments
   against a calibrated kernel log (`F024`). Both of its working states announce themselves
   on USB (normal `04cb:02bf`, service `04cb:ff80`), so a plugged-in body showing nothing
   is running **neither**. Every item below presumes a body that responds to something.
   Put a **known-charged battery** in it. → `docs/RECOVERY.md` Step 0a, `F024`, `D058`
   *And there is no window to coordinate any more:* presence is read after the fact from
   the kernel log (`tools/xt1-bus-history.sh`), so the owner plugs in whenever and is told
   what happened. Detection only — an open PTP session still needs a live script.
   ✅ **CLOSED 8 November 14:19 — the charged battery worked.** Owner: *"Charged battery in,
   and the camera is doing something again"*. The body fires the shutter, so it is running
   its camera application. This was the discriminating outcome written down in advance, and
   `F024`'s power inference is **vindicated for fault 1 and excluded for fault 2**: the
   double release survives a charged cell and two battery changes, and predates the flat
   battery entirely (first reported 7 November 21:06, while the body was still enumerating
   normally). **One fault was power; the remaining one never was.** → `F028`
   Still true and still useful: the camera's own port is **proven working** by a foreign
   device enumerating on it at 12:03 on 8 November, and the recovered cross-boot history
   shows **three of this body's four service-mode entries were followed by a return to
   normal**. → `F026`, `D061`

0. [🖐] **Get the camera healthy again — ahead of everything else.** Firing twice from one
   press, the second frame stranded on a black screen, the power switch ignored, and for most
   of 8 November **the menu unreachable**, so the procedure could not be entered at all.
   **As of 20:44 on 8 November the body is cleared and the menu responds** — the owner's own
   fix, now the starred first step of the procedure. The task stays open because the *cause*
   is unidentified and the fault may recur.
   Procedure, now with a `Step 0` for exactly that state:
   [`docs/RECOVERY.md`](docs/RECOVERY.md). No experiment runs until the body is behaving; a
   fault of unknown origin contaminates every measurement taken through it.
   **Narrowed 8 November:** survives a **charged** battery and two battery changes, so power
   is excluded (`F028`); `LONG EXPOSURE NR` excluded by the bright-light check (0d); service
   mode excluded by the body firing at all (0a).
   **Re-ranked 8 November evening, and the description of the fault itself changed.** The
   owner: *"no pressing it does it 'automatically' once turned on"*. There is **no press**.
   A release that produces an actuation with nothing touching it is a contact closed when it
   should be open — so **(a), the already-repaired shutter button**, was ranked leading, as
   the only candidate accounting for the ignored power switch and the unreachable menu without
   a second assumption. The count of two also gained a mechanism: the dead DRIVE dial carries
   a **multiple-exposure** position, two frames then a confirmation screen.
   **Re-ranked again 8 November 20:44 — and (a) is Disproved in its permanent form.** The
   owner cleared the fault from the camera's own buttons — `MENU` pressed repeatedly at
   power-on — after which the body ran for an hour on the cable without faulting. A button
   press cannot un-stick a shorted contact, so the state that produced the fault was
   **clearable software state**. Two of (a)'s supporting rows are contradicted: menu presses
   **did** come through, and *"survives a battery pull → physical"* is invalid on this body
   because settings live in flash — established in `D059` six hours before it was argued
   against (`D070`). An **intermittent** contact survives as **Unknown**.
   **Narrowed hard on 9 November, and it reframes the fault: the camera recorded ZERO
   shutter actuations across the entire episode.** Its own count read **48859 on 6 Nov 23:18**
   — before the first report — and **48859 on 9 Nov 00:04**, after the clearance. The counter
   **rose through** the 6 November factory reset (48825 → 48849), so it is reset-proof.
   **49 hours, every reported occurrence, zero exposures.** → `F032`
   ⚠️ **Amended 9 Nov 00:27: the monotonicity half of that is WITHDRAWN.** The counter was
   observed going **48860 → 48859** across a USB reset, so an increment can be lost and a
   static count no longer bounds the unwatched window on its own. The zero still stands, now
   carried by `F033`'s mechanical gate (`SHOOT WITHOUT LENS = OFF` → the release is shut, so
   the body cannot expose) rather than by the counter. The counter itself is **not frozen** —
   that control passed. → `F034`
   Two readings, not separated: **(a)** the "two shoots" were never exposures, which puts a
   **startup/initialisation fault** on the list for the first time and accounts for the black
   screen and the ignored power switch; or **(b)** stranded captures go uncounted, under which
   every old candidate survives. The separating test is a host-triggered capture in
   `PC SHOOT FIXED` with the download declined, then a counter read — ten minutes, writes no
   setting.
   **Interval-timer shooting is argued strongly against** and is withdrawn as the lead: it
   predicts real exposures and there were none. Proposed in `F031` without checking the
   hypothesis against an instrument already in hand and already trusted — `D071`.
   And **(d)'s premise is withdrawn**: the body was found in **`MTP(PTP)`**, not
   `PC SHOOT FIXED`, so "it has been in FIXED since 4 November" is retracted. That does not
   exclude (d) — the mode at the time of the fault is unknown — but (d) drops from leading to
   **Unknown**. The body is now **CONFIRMED in `PC SHOOT FIXED` from the camera** (168
   properties vs `MTP(PTP)`'s 4, measured 9 Nov 00:02), which **unblocks `exp-21`, `exp-20`
   and the `0xD201` write** — all three need only the cable. `exp-21` ran and returned
   **INCONCLUSIVE**: zero frames in 238 s but the body left the bus mid-wait, so the closing
   counter read failed and nothing is attributable. → `F032`, `F031`, `F029`, `F023` +
   addendum, `F028`, `D053`, `D054`, `D055`, `D070`, `D071`
0a. [x] ~~**Service mode — is the body still in it?**~~ ✅ **CLOSED 8 November 14:19, by
   mechanism.** The body **fires the shutter**, and service mode runs no camera application —
   which is why its screen is blank and its controls inert
   (`tools/exp-13-jigmode-probe.sh:67`), and why in it the shutter cannot fire. A body that
   fires is not in service mode. Corroborated twice: exiting service mode is *battery out,
   cable out, power on holding nothing*, which a battery change performs incidentally; and
   `F026` shows three of this body's four service-mode entries returning to normal.
   **Confirmed on one Inferred premise** — that the shutter cannot fire in service mode — and
   that premise is not worth measuring, since it would mean deliberately re-entering service
   mode. **The answer to "do you want it in service mode?" is no, permanently:** service mode
   removes the firing shutter, `shuttercounter` and the PTP session, which are the three
   instruments the outstanding fault needs; and its only state-changing commands
   (`cfgdata write`/`save`) are barred (`D029`). It is a read-only tool here.
   Note on the withdrawn discriminator: *"does it still take photographs while black?"* had
   only one informative branch, and on 8 November morning the answer was the worthless one.
   It has now paid out in the informative direction. `D057` stands regardless — the rule is
   to cost both branches before asking, not to avoid questions that happen to work.
   → `F028`, `F024`, `F026`, `D057`
0b. [🖐] **Experiment 21 — the one remedy that needs no menu: plug the camera in.** In
   `PC SHOOT FIXED` a frame is withheld from the card and written only to a host, so a
   frame taken with no computer attached has nowhere to go — a sufficient account of an
   unfinished frame and of a power switch the body will not honour. Attaching a host gives
   it a destination. Opens a session, waits, downloads whatever the body pushes; **writes
   no property and triggers no release**, so it cannot contaminate the actuation count
   Experiment 20 reads, and it records the counter either side so attribution is measured
   rather than assumed. `tools/exp-21-drain-pending.sh`, built and tested 8 November — all
   four verdict branches plus the no-camera path end to end.
   **Attempted 8 November 20:20 and could not run.** The body was on the cable, alive and
   answering — but in **`MTP(PTP)`**, which exposes 12 config entries and **no
   `shuttercounter`**. That counter is the script's proof-of-reach witness, so the run would
   have returned `INVALID` by construction; it was not run rather than run to produce a
   non-result. **Now blocked on one menu setting, not on the cable:** `PC CONNECTION MODE`
   → `PC SHOOT FIXED` (or `AUTO`, preferred).
   Verdict branch amended (`D069`): the old `AMBIGUOUS` outcome — frames delivered *and* the
   counter moved — is now `SELF-RELEASED` and reads as positive, because the owner has
   established the body fires with no press. A moving counter on a hands-off step is the
   fault reproducing in front of the instrument. A positive on the *drain* question is still
   strong and a negative still weak, and the verdict text says so. → `D056`, `D069`, `F029`
0c. [🖐] **Experiment 20** — one press, how many actuations? Decides between a failed
   shutter-button contact and a camera-side two-frame state by comparing
   actuations-per-button-press with actuations-per-host-trigger.
   **Correction, 8 November evening: it DOES need one menu setting.** This item previously
   said "needs no menu", on the premise that the body was already in `PC SHOOT FIXED`. The
   body is in **`MTP(PTP)`**, and that profile carries **no `shuttercounter`** — which is the
   instrument. `PC CONNECTION MODE` → `PC SHOOT FIXED` or `AUTO` is required. If the menu is
   unreachable, both this and 0b are blocked, and that is worth stating rather than
   discovering mid-run.
   **It no longer needs presses, though**: the body fires by itself (`F029`), so powering it
   on with the cable attached and leaving it alone is the whole of the owner's side.
   Writes nothing. `tools/exp-20-double-actuation.sh`, built and
   smoke-tested, not yet run. **Runs in the same session as 0b, immediately after it**
   (`D056`): the remedy and the measurement need the identical setup, so the owner is not
   asked to choose an order. The standing answer *"only if the recovery steps do not fix
   it"* is honoured by running 0b first — and if 0b clears the body, this measurement is
   still the only thing that can tell a failed button from a camera-side two-frame state,
   which is worth knowing either way.
0d. [x] ~~**Bright-light check** — does the double shot survive a short exposure?~~
   **Done, 8 November: it happens just as much.** `LONG EXPOSURE NR` — cause (c), and the
   only candidate that was one menu item from fixed — is **excluded**. Three remain, (a)
   the repaired shutter button still the leader. → `F023` addendum

0e. [~] **The Python control bridge (Milestone 02)** — selected by the owner as the
   meanwhile item while the body is out of action, and the only queue item that needs no
   camera. **First increment delivered 8 November:** `host/python/xt1bridge`, 11 modules,
   5 commands, no stubs. Writes return an eight-member outcome rather
   than a boolean, so `MISMATCH` and `UNVERIFIED` cannot be reported as success and host
   refusal cannot be reported as the camera's (`D060`). The `F020` defect is structurally
   unavailable here. **Unverified against hardware** — that is all that remains of this
   increment, and it is one read-only command. → `F025`, `D060`
0f. [~] **The film-recipe layer (Milestone 06)** — selected by the owner 8 November 14:19 as
   the next meanwhile increment (card answer `meanwhile: recipes`).
   **Delivered the same day:** `xt1bridge/recipe.py`, a `recipe` subcommand with six verbs
   (`list`/`fields`/`show`/`validate`/`apply`/`capture`), a schema in documented application
   order, a starter library, and **136 tests passing** across the whole package. Three
   properties that matter: an all-or-nothing apply, because a half-applied recipe leaves the
   body matching no recipe at all and the playback button is dead (`D062`); a parameter with
   no established UI mapping is **refused, never approximated** (`D063`, and `noise_reduction`
   is exactly that parameter — the `F005` error); host-side validation is **tri-state**, so
   "no grounds to check" is not reported as a refusal (`D066`). `recipe capture` is this
   body's **only settings backup** — the connection mode that provides one arrived a
   processor generation later (`F018`). **Unverified against hardware:** no recipe has been
   applied and no frame photographed through one. → `F027`, `D062`–`D066`
1. [🖐] **Experiment 7, run 5** — does the camera's own shutter button honour a
   host-written ISO? Five runs, no valid answer. Decides walkaround camera vs tethered
   rig, and the ESP32 build's shape depends on it. ~10 min with the owner in the room.
   Protocol: re-enumerate, then spend the **first** session on the write (the
   first-session effect in `F018`), an ISO value off the dial detents,
   `shuttercounter` as witness, EXIF as proof.
2. [🖐] **Experiment 19 properly** — do writes land in `PC SHOOT AUTO`, the mode that
   still saves frames to the card? Needs the mode label recorded (`D050`). One write, one
   read-back, no press. The only thing it needs from the owner is the label.
3. [~] **DRIVE — the client is built; the camera has still not been asked.** Both routes
   named in `F020` are **closed**: `--set-config-index` is bounded by the same enumeration,
   and `/main/actions/opcode` has no data-OUT phase (`F021`, `D051`). So the remaining route
   was a purpose-built PTP client — **selected by the owner 8 November 19:20** (card answer
   `meanwhile: drive-client`) and **delivered the same evening**.
   `xt1bridge/ptp.py` (pure codec, stdlib only, 39 new tests → **175 passing**),
   `xt1bridge/ptp_usb.py` (libusb1 transport, write allowlist), `tools/xt1-ptp.py`
   (`probe` / `desc` / `ask-drive`). Three things turned out better than expected: **no
   `sudo` and no new udev rule** — the normal personality already carries a user ACL from
   libgphoto2's packaged rules; `libusb1` was already staged; and the transport **worked
   live on the first attempt**, returning a serial byte-identical to F004's PTP read and
   F012's calibration anchor — a third independent stack, one number.
   Our write framing is asserted **byte-identical to libgphoto2's** against bytes it sent to
   this body, because a one-byte difference would make the camera's reply a statement about
   our bug. → `F030`, `D067`
   **Unrun against the camera.** `0xD201` is absent from the `MTP(PTP)` profile and
   `ask-drive` refuses with "this is NOT a DRIVE result" rather than recording a refusal.
   Blocked on the same one menu setting as 0b and 0c: `PC SHOOT FIXED`. Either outcome then
   is a result objective #2 has never had — an acceptance opens a route, and a
   value-specific refusal (`InvalidDevicePropValue`) would make **Disproved** defensible for
   the first time, with the host-side veto excluded by construction and the bytes in the
   transcript.
4. [x] ~~**Audit the capability matrix for unattributed refusals**~~ — **done, clean.**
   The `D049` defect is confined to `capturemode`; every other refusal carries a
   camera-raised `0x2019`. Found and removed one *unsourced* clause (`expprogram`'s
   "`P` refused"). → `F021` §3–4, `D051`
5. [x] ~~**Copy the calibration dump off this machine**~~ — **done, 8 November**, owner
   confirmed it is on a second disk. `cfgdata-20261106-025113.bin`, sha256
   `0a72d65b…c3ee1`, re-verified. Still an unverified copy, **not** a restore point.
6. [x] ~~**Ask the owner how they exit Toy Camera**~~ — **answered, 7 November, and it is
   the bad branch: _"nothing I have found reliably clears it."_** So this is a trap, not
   something to design around, and `D052` hardens accordingly: the accessory must hand the
   camera back to a known state on disconnect and must never disconnect while in charge.
   The remedy to test is `expprogram` → `M` from inside the toy-camera state (item 8 —
   free, and only meaningful from that state since the enumeration is dynamic, `D043`).
   → `F022` §4–5, `D052`
7. [ ] **Replace album/delete, desk version** — tell the owner that `MTP(PTP)` + the file
   manager already does this (storage is `External Memory`, `File Deletion` advertised).
   Costs nothing, improves their week. The *field* version needs the accessory, and
   whether `DeleteObject` reaches card objects from a **tethered** session is untested
   (storage is `Still` there). → `F022` §1
   **Object deletion proved, 9 November 23:27** (`F039`): one nominated frame in `Still` was
   deleted over PTP with `0x100B` traced and accepted, the folder empty afterwards and the
   counter unmoved. Note that `--capture-image-and-download` has been deleting implicitly
   since 4 November, so "never exercised" was too strong. What is still open is the **card**:
   `FIXED` exposes `Still` only, so the accessory-relevant version needs an `MTP(PTP)`
   session and a card object the owner nominates.
8. [ ] **Read `expprogram`'s enumeration from whatever state the camera is in**, before
   writing anything, next time it is on the bus. Free, piggybacks on item 1, and it is the
   only way `F022` §5's Toy-Camera remedy gets checked from the state that matters. The
   enumeration is dynamic (`D043`), so checking it from a healthy state proves nothing.
9. [ ] **Record shooting mode at session start**, alongside the connection-mode label
   `D050` already requires. No experiment ever logged it. → `D052`

~~Not in the queue on purpose: the firmware workstream. Its three live leads
(`ISOMENU` / `DRVMENU` / `RECS1LOCKISO`) all came back with zero references, the head
module's base is unsolvable by the existing tools (`F017`), and two sessions there
produced no advance on the dials. It is a background read-only workstream, not a route to
objective #1.~~
**Reopened 2026-11-15 by `F068`.** The "zero references" premise was searching the wrong
addressing mode: the screens are dispatched by **slot index**, not by the name string's
address. `0x01ac7f50` is a Ghidra-confirmed (v7) UI-state dispatcher called 721×; `DRVMENU`
(22) reaches it from **15 literal sites**, `ISOMENU` (10) from 3, and each has a real handler
pointer in the per-slot table `T1@0x01c938d0`. The firmware route to the dial revival now has a
concrete Route-B target. Live firmware front:
- [x] **Traced the 15 `DRVMENU` sites back to their parent** (`F069`): all sit in the drive
  controller `0x01aed690`, reached via three thunks in `RECDISP`'s (slot 21) handler sub-table
  `T2[21] @ 0x01c95b10`. So the drive menu is entered from the **live shooting screen**.
- [x] **Built a Unicorn unit-emulator** (`reverse-engineering/emulation/xt1emu.py`) — a
  recovery-free sandbox that sidesteps `G3`. Confirmed the chain **by execution**: each RECDISP
  thunk runs thunk→`0x01aed690`→dispatch slot 22, `r0=22` captured live, zero peripheral accesses
  (`F069`, `trace-drvmenu-chain.txt`).
- [x] **Read the event→handler map** (`F070`): controller `0x01aed690` opens DRVMENU when the
  context word `u16 @ 0x018bb99c == 0x11f` and the event `u32 @ 0x018bb99c+0x34` ∈ {`0x89`,`0x88`,
  `0x12`,`0x2d`,…}. Confirmed **in the emulator** — mapped codes dispatch slot 22, `0x99` does not
  (`trace-event-map.txt`). Event field is written by `0x01b24b10`/`0x01b24b50` (input-posting layer).
- [x] **Traced up from the event struct** (`F071`) — and it corrects `F070`: `0x01b24b10`/`0x01b24b50`
  are **PANORAMA (slot 39)** posters, not drive producers. **No main-module code** writes a drive code
  to `+0x34` or `0x11f` to `+0`; the producer reaches the struct by an **indirect pointer** = the
  input/event layer, which is not in the mapped module. So the event struct `0x018bb99c` is the
  input→UI boundary.
- [🤖] **Route B is now consumer-side:** patch the controller `0x01aed690` to dispatch slot 22 on a
  **surviving control's** event code (a few instructions, mapped + emulatable). The one missing input
  is that code — get it by (a) locating the input key-map table, or (b) **reading it off the live
  camera** (press a surviving button, correlate). Then verify the rebind in the emulator. → `F071` §8.
- [x] **Built + hardware-verified the live control-event probe** (`F072`): `xt1-ptp.py events`
  (interrupt-endpoint `read_event`, read-only) + `tools/exp-38-control-event-probe.sh`. Captures PTP
  events + property changes per control. Verified live (168 props, event endpoint found, snapshot now
  skips unparseable vendor descriptors). **Boundary confirmed:** it cannot read the internal UI code
  (`0xD212` unreadable), so menu-nav controls read SILENT — that points the code hunt at the static
  key-map, not the camera.
- [ ] 🖐 **Run `exp-38` with the owner** actuating each surviving control once (MENU/Q/Fn/selector/
  playback), recording SIGNAL/SILENT per control. Needs the owner's hands + camera on the cable.
- [x] **Menu-route check answered** (owner, on-camera): shooting menu has **Auto-ISO only** (not
  direct ISO), **no drive mode**; ADV effect selection **is** in the menu. So drive-mode needs the
  patch; direct ISO is tethered-solvable (`F005`); ADV already works. `F072` §7a.
- [x] **Built a validated patch-test emulator** (`F073`): `xt1emu.py --patch` applies a candidate
  byte-patch before running; proven by flipping the drive controller's dispatch 22→10. The drive menu
  is fully patch-testable on the desk.
- [x] **Route-B blocker CLEARED** (`F074`): `F073`'s wall was a **ROM/OS helper** (`0x009059c8`), not
  menu logic — the secondary base never mattered. The emulator now **stubs ROM calls** (`bx lr`), so
  the reachable ADV menu path runs and dispatches slot 54. Tried the cross-module-call-target base
  anchor first: **plateau** (7/252), confirming the called code is not in the payload (ROM/RAM). The
  menu logic itself is in the patchable main module.
- [x] **Patch PROVEN in emulation** (`F074`): one instruction at `0x01adb588` (payload `0x89b5d0`),
  `bl` ADV-ctrl → `bl` drive-ctrl (`97 54 00 eb` → `40 48 00 eb`), makes a **reachable menu entry
  dispatch slot 22 (DRVMENU)**. `trace-menu-repoint-poc.txt`.
- [🤖] **Build the non-sacrificial patch:** the owner named **IMAGE SIZE** and **IMAGE QUALITY** as
  items they never use (always max quality + RAW). `F075` mapped the action list around the proven
  patch site — run base `0x01c93fa0`, 16 entries, only entries 0/1 dispatch a slot (53/54), the other
  fourteen are state setters — but **could not attribute an entry to either item**, so no patch was
  built: item labels are tokenised (`F054`/`F056`) and `0x5003` has no code anchor (0 `movw` in the
  whole image). Next: read the REC-menu item table from its screen controller (message id → action
  pointer), then rewrite that entry's `bl` to `0x01aed690` and prove slot 22, as in `F074`. `F075` §8.
- [x] **Menu page selector located** (`F077`): the menu screens' `T1` entries are thunks writing a
  page-id word at `0x018bc38c+0x6e` (**2** SETUP, **3** EXFUNC, **4** Q, **5** REC); the state machine
  `0x1af0bb0` reads the input context `0x018bb99c`, writes a page index to `0x018ed63c+0x72` and
  dispatches **slot 57** (or 81). Emulated clean. Items are reached through those two halfwords, which
  is why the `F075` pointer hunt found nothing — attribution still not done.
- [x] **Card staged for C** (2026-11-15 23:15): `controls/5.59-stock-field` written to `/dev/sdc1` and
  verified off the medium `a7b344858784…` across an unmount/remount. The hub needed **PD** to come
  up: fed from a USB-A port it enumerates as a **Billboard** only (class 17, no hub, no reader) — a
  power/port problem, not a driver one.
- [x] **Three staging defects fixed while staging:** the fingerprint looked for the filesystem on the
  *disk* (this card carries it on `sdc1`); the label path depended on `blkid`/udev, neither of which
  has it here (the card has **no** exFAT label, so `--unlabelled` is now an explicit, recorded
  acceptance); and `udisksctl` returns no mountpoint in a headless root shell, so `--write` copied
  and then died before verification. A first run also staged the **5.57 control**, because `IMAGE=`
  before `sudo` is dropped by `env_reset`; that file was deleted before 5.59 was written.
- [x] **`5.59-before` snapshot** (`version-5.59-before-20261115-232439`): bcdDevice **5.52** and DeviceInfo
  **5.52**, the two sources agree, exit 0. The camera only enumerated on a root port; the first
  attempt (through the hub) recorded `no 04cb`, exit 76. 5.52 is the expected baseline (`F051`).
- [ ] **Attribute the item table by execution:** add `--watch-reads LO HI` to `xt1emu.py`, dispatch
  slot 57 with page id 4 / index 0, and log which in-image addresses the renderer touches. `F077` §7.
- [x] **A — recover the updater's verify routine from the image: bounded negative** (`F076`). The
  30-byte record walker is located (`0x01974dc4`; `(index-1)*15<<1`, copies `0x1f` bytes), but every
  anchor for the checksum code came back empty: the only `0x20C` literal is a data-record field, no
  `movw/movt` builds the payload length, and the four references to the update records are all data.
  The update flow is not a `0x01ac7f50` slot (indices stop at 94). Two explanations stay live — a
  ROM/separate updater verifier, or a mapped-buffer base. **A cannot unblock payload patching.**
- [x] 🖐 **C PERFORMED 2026-11-15 — refused at the payload stage.** The body parsed the container and
  offered `5.52 → 5.59` (so `0x208` is read and displayed), read ≈10 s, then showed "new firmware is
  broken"; no `UPDATEEND`. The container's implied `K` was `0xf733610a` against stock `0xf7336111` —
  off by exactly the 7 the one changed byte induces. Power state was not recorded, so this stays short
  of *attributable* by the project's own rule (`F065` §3); the timing, the offered `NEW 5.59`, and the
  `K` arithmetic are the durable parts.
- [x] 🖐 **`5.59-field-fixed` PERFORMED — REFUSED** (`F081`): same "new firmware is broken", with the
  field verified at stock `K = 0xf7336111` and the image one byte from the rung it repeats. **The
  field is not the gate.** Every stock-payload container was accepted unless its field was altered;
  every changed-payload container was refused, five with the arithmetic satisfied.
- [x] **Container route closed** (`F081` §4): the updater accepts this container only if the payload
  is **byte-identical to stock**, so the repoint — which needs rewritten code bytes — cannot be
  delivered through it. `F048`'s `K` hunt explained one refusal and fails to explain five; `F076`'s
  "verifier not in the image" is what a ROM-side signature check would look like.
- [ ] ⚠ **The only remaining write path is the service (`ff80`) personality** — a different risk
  class: `F047` records a brick from exactly this tooling, there is **no verified jig write** (only
  RAM/boot-ROM reads, `F009`/`F013`), a failed write leaves no updater path back, and the bricked body
  in `F047` never reappeared on `ff80` — so service mode is **not** a recovery route.
  `D075` already accepts an unrecovered body, which makes this a **sequencing** decision, not a policy
  bar: [`docs/OWNER-DECISION-service-write.md`](docs/OWNER-DECISION-service-write.md).
- [x] 🖐 **Owner recorded B** (`D077`, 2026-11-15): the service path is authorised as a **ladder** —
  read-only → `ram write` → code execution from RAM — each rung its own approval. **`xe2 firmware`,
  `cfgdata write`/`save`, `rtc write` and calibration remain barred**; a persistent flash is a
  separate decision. First real step: install `fffw` on this host (the guard reports it missing) and
  establish whether the tool has any write path for the **X-T1**, since its only firmware-upload
  command is named for the X-E2.
- [x] **Tooling installed and audited** (`F082`): `fffw` cloned to `~/.local/xt1-tools/fffw`
  (`ccee949`), `ff80 -h` read with no camera attached. **The one firmware-upload function is a stub**
  (`print("Easy way to brick the camera -- do not use!!!"); return`), with its protocol still TODOs —
  so **no persistent write path exists in public tooling**. What does exist: `ram read/write/dump`,
  `xe2 hack load/exec`, and a `bootrom` model list that includes the **X-T1**. B can therefore
  **prove** the repoint from RAM and cannot make it survive a power cycle.
- [ ] ⚠ **Owner's choice re-opened by `F082`**: RAM proof only / implement the upload protocol
  (separate, irreversible-first project) / A. No tool touches `ff80` until that is recorded; the
  camera is in normal PTP mode and nothing has been run against the service personality.
- [x] **Rung 1 of `D077` — read-only service contact** (`F083`, 2026-11-16 00:05): body entered
  `04cb:ff80` first try (Shutter + Up). `info` → **X-T1**, service firmware field **2.39**, Device
  Type CAMERA, serial matching the PTP identity, Framework 1.00; `ping` → `4905` / `nop`. Both
  `reads_only`, exit 0, logged. Guard fixed: its provenance line said `fffw: unknown` because root's
  `git -C` refuses the user-owned clone; now passes `-c safe.directory` (HEAD `ccee949`).
- [x] **Patch site's live address confirmed** (`F084`, 2026-11-16 00:07): payload `0x89b5d0` +
  `0x0123ffb8` = **`0x01adb588`**; a read-only `ram read` returned **`975400EB080050E3`**, exactly the
  image's bytes, and `97 54 00 eb` occurs **once** in a 64 KB window — so the module sits at its link
  address, not relocated. Current instruction `bl 0x01af07ec`; patch is `bl 0x01aed690`
  (`40 48 00 eb`). Guard gained `ram read`/`ram dump` as `reads_only`; `ram write` still barred.
- [x] **Rung 2 gate opened** (2026-11-16): `ram write` stays barred except the exact tuple
  `ram write 0x01adb588 404800EB` under `XT1_ALLOW_RAM_PATCH_SITE=1`. Any other address or data is
  refused before the tool starts, with the authorised tuple echoed back; the gate is an exact match,
  not a permission. Negative paths and the allow path were tested **without sending anything to the
  body** by pointing `FFFW_DIR` at a nonexistent directory.
- [x] ⛔ **Rung 2 — blocked by physics, not by approval** (`F085`, 2026-11-16): the write is ready in
  the guard, but service mode runs **no camera application** — blank screen, inert controls — so the
  menu cannot be opened to see the patch, and the only way out of service mode is a power cycle, which
  reinitializes RAM from flash. The four bytes would be written into mapped-but-idle code and erased
  before any menu could draw. The RAM rung can prove the **write path** and nothing about the patch.
  The one advertised hand-back, `xe2 jig off`, was **a parser stub** when `F085` was written; it now
  has a handler and a one-shot gate (`D078`, below). Observing the drive screen otherwise needs a
  **persistent** write: a separate decision (`D077`), and `F082` says the public tool's upload is a stub.
  **PERFORMED 2026-11-16 00:50** (`F087`): `ram write 0x01adb588 404800EB` was accepted and read back
  `404800EB080050E3` 26 s later, so the write path is measured; `xe2 jig off` was then **refused** by
  the firmware (`err1 0x1, err2 0x3`) and the body stayed `04cb:ff80`. Write path proven, observation
  route closed by the body's own reply.
- [ ] 🖐 **Identify the flash part** (`F086`, 2026-11-16): **not identifiable from the artifacts** —
  not in the firmware image (UI "flash" strings only), not in the FCC filing (`W2Z-02000002` is the
  Wi-Fi module), no public X-T1 board teardown with markings, not in the boot ROM. Needs one photo
  session: mainboard top and bottom, macro of every large IC, the SoC marking, and whether a shield
  can covers the board. The **package** decides the dump route — TSOP-48 → adapter; BGA/eMMC/PoP →
  chip-off or ISP. No tool purchase before that photo; the software read route does not need the part
  number at all. **Four photos arrived 2026-11-16 00:41 and were read as 3× crops** (`F086`, photographs section): the
  top-plate flex board and the main PCB's *top strip* (SD cage, FPC connectors, passives) — nothing
  larger than a SOT/SON package is in frame, so still no part. The board continues under the metal
  chassis; the next shots must be its **component side or underside**, lit at a grazing angle.
  **Full documentation session planned:** the owner is shooting the whole board with an Olympus
  E-M10 II + macro, for this project and the community. Protocol, shot list and landing place:
  [`hardware/pcb/README.md`](hardware/pcb/README.md) — originals off-repo, derivatives and index in git.
- [x] 🖐 **One-shot: the JIG key event — SENT, REFUSED** (`D078`, `F087`, 2026-11-16): `xe2 jig off` now calls
  `debug_send_key('JIG','off')` — the tool's own "send a key or change mode" channel, the name from its
  own key map, no invented opcode — and the guard admits exactly one `off` under
  `XT1_ALLOW_JIG_OFF=1`. Sequence: patch RAM → re-read → `JIG off` → look at the body. If it leaves
  jig mode without a reset, the patch is live and the menu can be checked. If it ignores the event or
  resets, the RAM route is closed by evidence.
  **Result 00:50:02** (`F087`): the event was sent against the patched body and the firmware answered
  `{'_mem': '0x200001', 'err1': '0x1', 'err2': '0x3'}`; the body stayed `04cb:ff80` for the next 40 s.
  The event is spent — no second one without a new decision. The tool logs the refusal as `exit 0`
  (`ff80.py:189` swallows the exception), so read the reply, not the exit code.
- [ ] 🖐 **The body is in service mode** (since 00:50, `F087`): it ignores the power switch. Exit =
  battery out, cable out, power on holding nothing.
- [x] **After-snapshot for the field rung** (`version-5.59-field-fixed-after-20261115-235652`):
  bcdDevice **5.52**, DeviceInfo **5.52**, the two sources **agree**, exit 0. The earlier 23:55
  attempt recorded `no 04cb`, exit 76. The refusal wrote nothing the body reports; the shutter has
  not been re-exercised since this one.
- [x] **Body health after the refusal — measured** (`F079`, 2026-11-15 23:45): `PC SHOOT FIXED` (168
  properties), shutter counter **48896 → 48897** (Δ **1**), one actuation producing **RAW+JPEG**
  (`DSCF0001.raf` 33,352,192 B; `DSCF0002.jpg` 4896×3264, 16.0 MP, `ff d9` complete). EXIF `Software`
  reads **`Digital Camera X-T1 Ver5.52`** — a **third** independent 5.52 witness, after `bcdDevice`
  and `DeviceInfo`. The first attempt in `MTP(PTP)` could not capture at all (4 properties, no
  `0x100E`, counter `-1`, capture `-6`): the `F004` mode gate, logged as a verdict, not a body fault.
- [x] **Card write + read-back in `MTP(PTP)`** (`F080`): two shutter presses landed `_DSF0001.JPG` and
  `_DSF0002.JPG` in `/store_10000001/DCIM/100_FUJI` (3,263,602 / 2,784,535 B, 4896×3264, ISO 800),
  both downloaded intact over PTP (`ff d9`), thumbnails showing real scene content. **No `.RAF`
  beside them**, though the tether capture 12 min earlier produced one — cause not established, and
  it matters because RAW+JPEG is the owner's required setting. Method trap recorded: a bare
  `--get-file N` blocks on an overwrite prompt in a non-interactive shell; use `--folder <path>
  --get-all-files`.
- [x] **Card staged for the field rung** (night of 2026-11-15→16): `controls/5.59-field-fixed` written
  to `/dev/sdb1` (58.2 GiB, no exFAT label, `--unlabelled`), sha read back **off the medium**
  `75e700286501…`, 42,599,472 B — then verified again by an independent read-only mount. Card root
  also holds `DCIM/100_FUJI` with `F080`'s two frames: **the staging card is the card that was in the
  body for the shutter test**, which is how `F080` §4 got its medium-level answer (2 JPG, **0 RAF**).
  No other firmware file in the root. Run still needs the cable out, a charged battery, and the
  **power state recorded**.
- [x] **Staging defect fixed** (`F076` §5): `xt1-stage-card.sh` used `xxd`, which is not installed,
  so the 5.57 control check compared empty strings and would have passed any image. Now `od`;
  `--simulate` re-verified against the 5.59 hash.
- [ ] Flashing still gated by `G3`/`F047` — the patch is desk-provable, not yet safe to flash.
- [🤖] **Point the dispatcher locator at `0x01d04e54`** — the *second* dispatcher, carrying the
  erase/album cluster (`PLAYSTART`, `DIRECTERASE`); `0x01ac7f50` does not. → `F068` §8
- [ ] **Re-analyse the main module at `v7`** to recover functions a v5t import broke on
  `movw/movt` (`F068` §7).
- [ ] **Emulator next uses:** a PTP-responder variant for host-bridge development without the body;
  and (larger, uncertain, scoped separately) full-system boot once a peripheral map exists.
Flashing gates `G3`/`F047` are untouched; all of this is desk work that makes a *patch* designable
and testable offline, not a reason to flash.

## Milestone 00 — initialization

- [x] Create repo with the directive's directory structure
- [x] Commit `PROJECT_DIRECTIVE.md` verbatim
- [x] `README.md`, `ROADMAP.md`, `TASKS.md`, `DECISIONS.md`
- [x] Findings template enforcing the section-8 format and confidence labels
      → `docs/FINDINGS_TEMPLATE.md`
- [x] Safety rules → `docs/SAFETY.md`
- [x] Record host and OS facts → `F001`
- [x] Working gphoto2 on this host (rootless workaround) → `F001`, `tools/xt1-env.sh`
- [x] Record camera firmware version — **5.52 confirmed from the camera** → `F004`
- [x] Record camera serial → `F004`

**Milestone 00 is complete.**

## Milestone 01 — camera communication discovery

### Done without the camera

- [x] Establish X-T1 support level in libgphoto2 → `F002`
- [x] Identify the exact config keys for ISO, DRIVE and host handover → `F002`
- [x] Find the dial-authority override mechanism (`prioritymode`) → `F002`, `D003`
- [x] Write experiment protocols → `docs/EXPERIMENTS.md`
- [x] Write the discovery script → `tools/exp-01-02-discover.sh`
- [x] Open the capability matrix → `protocol/usb-ptp/capability-matrix.md`

- [x] **Experiment 0 answered** — dials report fixed ISO / single-frame DRIVE → `F003`,
      `D005`. Zero-hardware Auto-ISO route **Disproved**
- [x] Correct our own `--list-config` methodology error before it poisoned the matrix
      → `F002 §5`, `D006`
- [x] Research the newly-discovered stuck Av mode → `F002 §6`, `F003 §4`, `D007`
- [x] Establish the correct write sequencing (one session, handover first) → `F002 §4b`,
      `D008`
- [x] Write the ISO-write experiment script → `tools/exp-03-iso-write.sh`
      *(interactive, dry-run default documented, restores the starting value)*

### Done with the camera

- [x] 🖐 **Experiment 0b** — Fn-button ISO + `Q`-menu ISO tile: **both Disproved** →
      `F003`, `D010`. Shutter-speed dial confirmed dead
- [x] **Experiment 1** — detected, identified, firmware + serial captured → `F004`
- [x] **Experiment 2 (`MTP(PTP)`)** — 4 properties, no capture. Decided nothing about
      ISO, and correctly produced **no verdict** → `F004`, `D009`
- [x] **Experiment 2 (`PC SHOOT FIXED`)** — 168 properties, image capture present,
      `0x902B` still absent → `F005`, `D013`
- [x] 🖐 **Experiment 3 — ISO write. CONFIRMED.** Written over USB PTP and honoured by
      the camera's metering: frames exposed at ISO 400 and ISO 200, both in EXIF →
      `F005`, `D015`. **Objective #1 has a working route**
- [x] **Experiment 3b** — shutter speed writable via `0x500D` and honoured in EXIF
      (1/80, 1/500). Exposure program writable `M`/`A`, so the stuck-Av state does not
      constrain the tethered path → `F005`
- [x] 🖐 **Experiment 4** — DRIVE write: **Disproved.** `0xD201` is flagged read-write but
      enumerates exactly one legal value and refuses all six attempts → `F005`, `D014`
- [x] Unplanned, same session: remote shutter release, Auto-ISO over PTP (which `D005`
      had disproved *via the menu*), and all 8 film-recipe parameters → `F005`
- [x] **Experiment 5** — retired for ISO; no refusal left to diagnose
- [x] Phase 1 verdict + go/no-go for the ESP32 build → **go**, `D018`
- [x] Audit `F005`'s prose against its own logs; fixed two false-success claims → `D019`

### Needs the camera — next session

- [x] **Experiment 7, run 4 (2026-11-06 15:53–16:00) — INVALID.** Release works, delivery
      works: the owner's presses took the counter `48851 → 48854` and **2 frames reached
      the host**. But every write was refused (`0x2019`), so the frames carry the camera's
      own ISO 1600 and the question was never asked. **The write blockade is now the only
      remaining obstacle to Experiment 7** → `F018 §4`
- [ ] 🖐 **Experiment 7, run 5 — the one that matters.** New protocol from `F018 §5`:
      re-enumerate with `tools/xt1-usb-reset.py`, then spend the **first** session on the
      write that matters — **no capability probe first**, which is what appears to have
      defeated run 4 — and hold it open for the press. ~10 min with the owner present.
      **Highest value left in the project**
- [ ] **Experiment 19 — does a property write land in `PC SHOOT AUTO`?** New, cheap,
      never attempted in that mode. `PC SHOOT FIXED` does **not** write frames to the SD
      card, which is wrong for the walkaround shape the owner chose; `AUTO` does. One
      session, one ISO write, one read-back, no press → `F018 §2`
- [ ] **Experiment 20 — is the first-session write pattern real?** `F018 §5`: one write
      landed at 15:54:18, then four refused within 70 s with nothing else changed. Two
      mechanisms predict it ("first session after enumeration wins" vs "a session that
      ends badly wedges the next") and they imply different remedies. Host-only, needs
      only a connected camera → `tools/xt1-usb-reset.py`
- [ ] **Experiment 18 — is the blockade per-property or session-global?** A
      white-balance write appears to have landed while ISO and shutter speed were
      refused, which would change the model substantially. **Unverified**, deliberately
      excluded from F018's conclusions; the run recorded a starting state and did not
      complete → `logs/exp-18-write-boundary-20261106-160239/`
- [ ] 🖐 **Recommend `AUTO POWER OFF` → `OFF` before the next camera session.** The body
      dropping off the bus has interfered with a large fraction of the experiments on
      record. Rear-menu, undamaged controls. Found by the owner, not by us → `F018 §3`
- [ ] 🖐 **Restore white balance to `Automatic`** — currently `Daylight` from the
      incomplete exp-18 run. Owed to the owner

- [x] **Experiment 7, run 3 (2026-11-06) — INVALID.** The ISO 320 write *landed* this
      time (readback `320`, twice), the user pressed the body shutter inside two open
      windows — and `shuttercounter` never moved from **48849**. A host-side capture and
      two `--trigger-capture` attempts were refused too: **the release is inhibited on
      every path**, so the run says nothing about the body button. Reads, ISO writes and
      live preview all worked in the same session → `F015`, `D042`
- [x] **Release UNBLOCKED (2026-11-06). Cause confirmed: `SHOOT WITHOUT LENS` was `OFF`.**
      The operator found it off, set it `ON`, power-cycled — and the body shutter fired
      on the first press, delivering a 620 KB frame to the host (`X-T1`, `Ver5.52`,
      ISO 1600, 1/250, **FocalLength 50 mm** — the mount-adaptor setting reached EXIF
      too). F015's leading hypothesis was right → `F016`
- [x] **exp-16's 10:57 "STILL INHIBITED" verdict — RETRACTED.** Its capture invocation
      exited 127 and never reached the camera: `xt1-gphoto2` was a bash function and
      `timeout` execs directly. Fixed by making it a real executable, and the verdict is
      now gated on proof the invocation ran → `D044`, `D045`
- [ ] 🖐 **The write blockade is the LAST obstacle to Experiment 7.** Reads answer fine;
      every property write refused with `0x2019 PTP Device Busy` at 11:01, though ISO
      writes worked earlier the same day. On 5 November the identical blockade lifted the
      moment the camera re-enumerated (F007). `tools/xt1-usb-reset.py` tests that remedy
      host-side with nobody at the cable — **written, not yet run** (the camera left the
      bus first) → `F016` next action
- [x] **Experiment 7, run 2 — INVALID, retracted.** Not a negative result: the ISO 320
      write failed with `PTP Device Busy`, so the camera was never asked the question.
      Script fixed to gate its verdict on write success → `F006 §2`, `D023`
- [x] **A physical shutter press DOES deliver frames to the host** inside an open
      session — 10 frames, counter `48816` → `48825`. The 10:28 delivery worry is
      closed → `F006 §1`, **Confirmed**
- [x] **An ISO write DID land today, at 11:22:48** — `iso=320` written and read back as
      `320`, from `6400`, before the blockade. The capability is intact on today's
      battery and cable. Also: the write was accepted **even though the `prioritymode`
      handover failed**, so the handover is not a precondition → `F007 §1`, **Confirmed**
- [x] **The blockade cleared itself at 11:44:34** as the body re-enumerated
      (`010` → `011`), and a `shutterspeed` write landed and its restore verified inside
      that window. Write capability is intact → `F007 §6`, **Confirmed**
- [ ] 🚧 **…and returned by 11:47:05.** The wedge is **recurrent**, with no tether of
      ours dying in between. Characterising the writable window — how long it lasts,
      what ends it — is now the main technical risk to the walkaround product shape.
      Read-only, so never blocked → `F007 §7`, `D025`
- [x] **Auto-ISO "DISPROVED" verdict RETRACTED** — the 3-stop test perturbed and measured
      inside one second, in a single gphoto2 invocation, so its null result was equally
      consistent with "not metered", "not yet re-metered" and "read preceded write". Then
      contradicted: ISO travelled `6400 → 1600 → 1250` with writes refused. Test removed,
      not fixed → `F007 §6`, `D027`, third invalid verdict of the project
- [x] **Serialise camera access.** `xt1-gphoto2` now takes an exclusive bounded `flock`
      and `xt1-reap-orphans` clears scripts orphaned by dead agent runs. Two experiment
      scripts were in flight against one body inside the same ten minutes on
      2026-11-05 → `F007 §5`, `D024`
- [ ] 🖐 **Experiment 7 — does the camera's own shutter button honour a host-written
      ISO?** *Still the most important experiment left*, and still unanswered. Re-run
      once writes work; the script is now verdict-gated
- [ ] 🖐 **5 seconds, free:** ISO shown on the camera's display. Host reads `1250`
      (as of 11:51; it moves — see Experiment 11). If
      they agree, the ESP32's OLED is redundant for ISO; if not, it is the only honest
      feedback surface. Answers a Milestone 03 design question outright → `F006` *Next
      action* 2
- [ ] 🖐 **Experiment 11 — is the reported ISO live-metered or stored?** 70 seconds,
      operator covers the lens then aims at something bright. **Read-only, so the write
      blockade does not block it** — this replaces the 3-stop write test as the way in.
      A `LIVE` verdict means Auto-ISO is working on this body today and objective #1 has
      a partial zero-hardware answer → `tools/exp-11-metering-probe.sh`, `F007 §4`, `D026`
- [ ] ~~3-stop `shutterspeed` test to settle whether ISO is being metered~~ — superseded
      by Experiment 11, which asks the same question with no writes → `D026`
- [ ] Enumerate `GetDevicePropDesc` on `0xD01C` to learn the noise-reduction scale
      before any recipe code is written — `D019`
- [ ] Verify / redo the unverified post-experiment restore (`F005 §11`); owed to the
      operator, blocked by the write blockade. Current state: `PRO Neg.Hi`, `M`, `1/125`,
      `ISO 1600`
- [ ] Probe `0x900C`, `0x900D`, `0x901D` — three unidentified vendor opcodes

### ISO is moving on its own — partially explained

- [x] **Mostly not us — corrected.** `2500` / `2000` / `1600` / `1250` were never written
      by this project. But the `6400 → 320` step **was** us: the 11:22:48 write landed.
      Our writes: `400`, `200`, `Auto`, and `320` (succeeded 11:22:48, failed 11:28) →
      `F007 §1`, correcting `F006 §4`
- [x] **It moves under read-only polling.** `1600 → 1250` between two reads 16 s apart
      with nothing writing, then steady while the scene was steady. Whole-day series
      `6400 → 2500 → 2000 → 1600 → 1250`, monotonically down through a brightening
      morning in 1/3-stop steps → `F007 §4`, **Observed**
- [x] **Not the dial either.** The tether register is 1/3-stop; the physical dial is
      full-stop only, so `2500` and `2000` are not dial positions → **Confirmed**
- [ ] Leading explanation: `Auto` latched from `F005` and is metering in `M` mode.
      **Inferred**, decisive test named above

### Open question with the owner

- [x] 🖐 Exact ISO number the dead dial reports — **6400**
- [x] 🖐 Whether the shutter-speed dial is dead — **dead**, display stays at `A`.
      Was `Inferred`, now **Observed**

## Milestone 07 — firmware (board asked for this 2026-11-05 10:58)

Static, desk-only work. Nothing here touches the camera. See
[F008](docs/findings/F008-firmware-image-and-the-dump-circularity.md).

- [x] Acquire + verify the official 5.52 image — `FWUP0005.DAT`, version field matches
      what the body reports over PTP (F004)
- [x] Parse the container; de-obfuscate the payload (`tools/fw-unpack.py`)
- [x] Cross-check firmware symbols against our PTP findings — film sims corroborate F005;
      DRIVE modes present. ~~`ISODIAL` / `ISOMENU` are **separate** table entries~~
      **retracted (F011): one table, indices 10 and 319**
- [x] Establish the risk picture for flashing — **D029: barred.** An X-T1 on 5.52 is
      bricked and unrecovered in `fujimod#12`
- [x] Chase `ISODIAL` — **done, and it retracts the lead.** The table is the UI
      display-state enum (~~232~~ **407** slots, stride 30, `MAX`-terminated), so
      `ISODIAL` names a *screen*, not a setting.
      [F010](docs/findings/F010-ui-state-enum.md), D033.
      Objective #1 gains nothing; D010 stays **Unknown** from the firmware side
- [x] Bound the `ISOMENU` table at `0x82dab0` — **done, and there is no such table.**
      It is index 10 of the same 407-slot enum that holds `ISODIAL` at 319, so F008 §5 is
      now fully retracted. The same walk corrects F010's own extent: 232 → **407**, 175
      slots short. [F011](docs/findings/F011-isomenu-same-table-407-slots.md), D037, D038.
      Tool: `tools/fw-table-walk.py`
- [ ] Settle the 407-run's backward boundary — `RECSTART` `0x82d984` is bounded by
      structured non-name bytes at `0x82d950`, not by a sentinel, so it is **Observed**
      and not Confirmed (D037). Decode those bytes
- [ ] Bound the separate 116-slot run at `0x830adc` (`CLOCKMARKON` … `MAX`) before
      characterising it (D033/D037)
- [ ] Re-audit F008's remaining neighbour-read claims — two of two examined have failed
- [ ] Chase the stock debug surface — `OSD DEBUG MODE SCREEN SELECT`, `C:\DEBUG`, and the
      enum's no-menu-path screens: `SHUTTERCOUNTER`, `FUNCLOCK`, `OSDOFF*`,
      `LAST_MODEDIAL_ANIME`. F009 confirms a service interface exists to reach them from.
      **Weaker than it looked:** per D038 the same enum lists `IRDACONNECT` and the X-T1
      has no infrared port, so membership alone proves nothing about reachability
- [x] Install Ghidra — **12.2 PUBLIC, runs on this host.** Verified by launching
      `analyzeHeadless`, not by reading the version requirement: Ghidra declares
      `java.min=25` with no maximum and the host has JDK 26.0.1. One firmware carve is
      already imported into `~/Projects/XT1-Revival/ghidra-projects/XT1.gpr`.
      [`reverse-engineering/ghidra/README.md`](reverse-engineering/ghidra/README.md)
- [x] 🖐 **Ghidra installed to `/opt` — DONE by the operator** 2026-11-06 ~03:24, via
      `tools/install-ghidra-opt.sh`. Verified afterwards rather than taken on trust:
      `/opt/ghidra -> /opt/ghidra_12.2_PUBLIC`, `/usr/local/bin/{ghidra,ghidra-headless}`
      both resolve, the download folder holds no Ghidra copy, and a headless
      import → analyse → script round-trip completes with a real (unpiped) exit 0
- [x] Ghidra scripting works on a stock install — **`.java`, not `.py`.** 12.2 ships
      PyGhidra but no Jython, and PyGhidra needs a pip install before `-postScript
      foo.py` runs at all. `scripts/DumpDisasm.java` (read-only reporting) and
      `scripts/ForceDisasm.java` (asserts code, changes the DB) are deliberately
      separate so the artifact records which addresses Ghidra found unprompted. F013
- [x] **Processor architecture — ARM32 little-endian, CONFIRMED** from the boot ROM:
      765 instructions, 23 analyser-found functions, and a reset path that disassembles
      correctly (`b 0x80000028` → `msr cpsr_c,#0xd3` = SVC with IRQ+FIQ masked →
      `ldr sp`). **This was the binding constraint on the whole firmware workstream.**
      [F013](docs/findings/F013-bootrom-captured-arm32-confirmed.md)
- [x] **Main application is ARM32 too — CONFIRMED** same session, F013 §4. Recorded as
      *Inferred* first with "check it, do not assume", then checked. Carve
      `0x00700000–0x00840000` as `ARM:LE:32:v5t`: **24216 instructions, 1702
      analyser-found functions**, and — the part that actually settles it — four
      compiler idioms a wrong architecture cannot fake: a jump-table switch
      (`cmp r1,#0x7` / `ldrls pc,[pc,r1,lsl #0x2]`), APCS frame pointers with an offset
      matching the registers pushed, `bx lr`, and a field-by-field struct copy.
      ⚠ Scoped to **this carve**. Other regions of the 42.6 MiB payload are untested
- [x] **Virtual load base — CONFIRMED `0x0193ffb8`** (payload `0x00700000`), so
      `vaddr = payload_offset + 0x0123ffb8`. Two independent anchor types agree:
      jump-table entries against their PC-relative default label (**1937 votes vs 127**,
      15.3×) and function pointers landing on function prologues (**15.4× chance**,
      collapsing to 0.0× at ±4 bytes). Demonstrated at the mechanism level — re-imported
      at the real base, Ghidra now resolves the indexed jump and reclassifies the jump
      table as data, both of which it got wrong before, hitting the five targets
      predicted by hand beforehand.
      **This was the blocker F013 predicted, and it is gone.**
      [F014](docs/findings/F014-main-module-load-base-solved.md), D041
- [x] **Main module re-imported and re-censused at the real base:** 3.99 MiB,
      **192043 instructions / 10455 functions** against 24216 / 1702 over a region 3.19×
      smaller — 2.5× better coverage per byte, because pointers now resolve. Also
      upgrades F013 §4's ARM32 result from one 1.25 MiB carve to the module's full 4 MiB.
      Module extent ≈ payload `0x700048`–`0x00afc140` (Observed; lower bound from table
      agreement, upper from where content stops). F014
- [x] **The F011 leads, checked and weakened.** With references finally resolvable, all
      five — `ISOMENU`, `DRVMENU`, `RECS1LOCKISO`, `ISODIAL`, `ISOAUTOSET` — have **zero**
      references, searching both absolute pointers *and* PC-relative ADR so that one
      addressing mode could not produce a false negative. Observed, not Disproved: see
      F014's limitations, chiefly that only this module's base is known, so a reference
      from an unbased module would be invisible. `tools/fw-xref.py`,
      `reverse-engineering/reports/f011-leads-xref.txt`
- [ ] **DRIVE from the other side — the real lead now.** `FUJI_ReleaseMode 0xD201`
      enumerates exactly one legal value on this body (F005). The code building that
      enumeration is now in addressable, disassembled territory. The operator already
      chose firmware-RE as DRIVE's route
- [x] Solve bases for the **other** modules in the payload — **answered, in the
      negative, and the premise was wrong.** There is no module table in the container,
      so "the other modules" had never been located; the plural in F014's limitation was
      an assumption. Measuring code location first:
      **3.69 MiB of code in the 40.6 MiB payload (9.1%)**, in exactly **two** regions —
      the head (`0x40000`–`0xb0000`, 3 islands) and the known main module. The 29.6 MiB
      tail holds essentially **zero** ARM function idioms (5 matches in 16.62 MiB).
      The head's base is **not solvable by either anchor**, for a measured reason rather
      than a tooling failure: both anchors require an absolute-pointer population, and
      the main module has 6029/4041 self-pointer words where the head has none (D046).
      My own first scan was wrong in both directions — it nominated a 5.6 MiB data
      region as "module 2" (136 idioms/MiB vs 3815) and missed the head entirely,
      because the head contains zero jump tables (D038 again, new instrument).
      Two further hypotheses formed and refuted in the same session: head islands B/C
      as duplicates (**57.2% of bytes differ** — Disproved), and the MARGINAL regions as
      main-module pointer tables (**18–22% resolve, against a ~25% chance level** —
      not supported). `tools/fw-code-map.py`,
      [F017](docs/findings/F017-code-map-and-why-the-head-base-is-unsolvable.md), D046
- [ ] **The head module needs a third anchor** — both existing ones are structurally
      inapplicable there, so this is new technique, not a re-run. Candidate: an ARM
      exception vector table (eight words at a known architectural layout), which fixes
      a base without needing any pointer population. Not attempted. F017
- [ ] **Characterise the remaining unnamed payload** — `F061` mapped it far enough to stop calling
      it uncharacterised: below `0x700000` is **WiFi/P2P** text, `0x800000` **font**, `0xa00000` a
      192-slot **P2P message block**, `0xa80000`+ **sqlite**, and 448 string references resolve under
      the image-wide delta. What is left is the film-simulation lookup data (`F017`'s guess), and the
      question is now narrow and checkable: find a table whose entries are plausibly curves rather
      than strings. No camera. `F061`, `F017`
- [ ] Ask FujiMod / `fffw` about existing X-T1 analysis rather than re-deriving it

### Needs the board, and needs the camera

- [x] 🖐 **Experiment 13 — jig-mode probe. CONFIRMED** 2026-11-05 19:59:44, first
      attempt, 53s in. `04cb:ff80`, vendor-specific interface `255/33/255`. D030 step 1
      done. Nothing written; the script stopped itself on detection.
      [F009](docs/findings/F009-jig-mode-confirmed.md), D032
- [x] Write the udev rule — `tools/60-fujifilm-jig.rules`, `TAG+="uaccess"` scoped to
      `04cb:ff80` only. One `sudo install` for the operator; writes nothing to the camera
- [ ] Capture this body's **normal-mode** USB descriptor (`lsusb -v -d 04cb:02bf`) so the
      PTP-vs-service interface-class contrast is measured, not cited (F009 limitation)
- [x] Udev rule **installed and effective** — confirmed 2026-11-06 02:49 by the ACL
      `user:thegodworm:rw-` on the device node at a post-install enumeration. F012
- [x] 🔒 `ff80 info` / `ping` — **CONFIRMED** 2026-11-06 02:50. Transport answers;
      serial matches PTP's. Jig interface is the project's second working channel. F012
- [x] 🔒 **Calibration-data backup** (`ff80 cfgdata dump`) — **DONE** 2026-11-06 02:51.
      4,325,376 bytes `[0x0..0x420000]`, sha256 `0a72d65b…c3ee1`, hash in
      `protocol/jig/MANIFEST.sha256`, blob gitignored. Verified two ways: a second
      independent read is byte-identical, and the image carries this body's serial at
      `0x11b` matching the PTP serial from F004 (D039). The X-T1 was **not** in this
      command's tested-model list — it is now.
      [F012](docs/findings/F012-calibration-data-captured.md)
      ⚠ Still an **unverified copy, not a restore point** (D031) — restoring needs
      `cfgdata write`, barred by D029
- [ ] 🖐 **Operator: copy the dump off this machine.** Second copy at
      `~/Projects/XT1-Revival/calibration/` (moved there by D040), but both copies are
      still on one disk. The only artifact in this project nobody can re-download
- [x] 🔒 **Boot-ROM dump — DONE** 2026-11-06 02:59, on the operator's explicit answer
      to the one-byte debug-RAM question (`debugflag: both`, 02:57) *after* that exposure
      was corrected on the card. 16384 bytes at `0x80000000`; `JASM_A_1` trailer at
      `0x3ff0` (a **trailer**, not a header — the tool's magic check reads
      `addr+0x3ff0`). **SHA-1 matches `fffw`'s independently recorded FF4227 value
      `bed698ed…32cce` exactly**, verified with `sha1sum` rather than trusting the
      tool's own message; second read byte-identical (D039). The strongest-verified
      artifact in the project, and anchored differently from F012's — to a third party's
      hash of the same part rather than to this body's serial. Correspondingly it is
      **not** per-body and **not** a safety artifact.
      [F013](docs/findings/F013-bootrom-captured-arm32-confirmed.md)
- [x] 🔒 Native debug logging (`ff80 syslog`) — **ran, returned 0 bytes.** Twice, once to
      a file and once to the console. Not refused and not unsupported: the flag write
      demonstrably worked, since `bootrom` succeeded in the same session by the same
      mechanism. **Recorded as a null result, explicitly not as "syslog is unsupported
      on the X-T1"** — an empty buffer is equally consistent with no subsystem, an empty
      log, and a log needing a trigger we have not found (D023/D027). The 0-byte file is
      kept so the null is auditable. F013 §3
- [ ] Leave `syslog` alone until there is a hypothesis that predicts output — chasing an
      empty buffer with no theory is how the three retracted verdicts happened
- [ ] Resolve `08 FW Version?: 2.39` from jig `info` against the camera's `Ver5.52`
      — different field, not a contradiction, unexplained (F012 limitation)
- [ ] Map the dump's populated regions (`0x0–0x80000`, `0x100000–0x140000`,
      `0x380000–0x420000`) against a published X-T1 `cfgdata` layout if one exists.
      Offline, needs no camera
- [ ] Confirm how to **leave** jig mode (presumably a power cycle — untested, F009)
- [ ] ⛔ **Barred by D029:** `cfgdata write`/`save`, `ram write`, `rtc write`,
      `xe2 firmware`. Not on the table, in the same tool as the items above

## Firmware route to DRIVE — attempted, negative

Board-selected workstream (`fw-next: drive`). Camera-free throughout.

- [x] **Experiment 21 — locate the PTP property-code table. NEGATIVE** → `F019`.
      Dense-run scan against the 168 codes the camera itself reported. Main module: one
      qualifying hit, and it is **one code repeated 37 times**. Full payload: shuffled
      control sets scored **identically (10498 vs 10498)** and produced *more* qualifying
      runs than the real set, so the tool **refused to report a location**. Per `D038`
      this is not evidence the table is absent
- [x] Built `tools/fw-find-proptable.py` with control sets and measured stride, so a
      negative is distinguishable from a non-discriminating instrument
- [ ] Re-run with **uint32 and byte-swapped** encodings — the obvious untested gap
- [ ] **Add a distinctness floor to the discrimination check.** The main-module run scored
      `real/control = ∞` on a single repeated code. Named failure to test against: that
      run must be rejected automatically → `F019` next action 2
- [ ] **Approach `0xD201` from the values, not the table** — search for the literal
      `capturemode` enumeration the camera reports. Different camera-supplied ground
      truth, independent of the table existing as a run. Most promising firmware route
- [ ] Re-test the six DRIVE write refusals host-side, given that enumerations are now
      known to be **dynamic** (`F018 §6`, `D043`). Cheaper than the firmware route

## Retired 2026-11-12 — moot, not abandoned

Each entry names the finding that made it unnecessary. Nothing here was done badly; the question it
asked either got answered, or stopped being answerable by the method it named.

- **DAT checksum algorithm, 6 variants (`F008 §4`)** — superseded by `F053`: 294 candidates across
  seven transforms and regions, no match, against a self-tested instrument. The field is **checked**
  (`5.57-bad-field`), so the open question is what the *body* computes, which is behavioural, not a
  checksum hunt on this desk.
- **`ffun dat2elf` for a Ghidra-ready ELF** — `F047` found `ffun` unpublished and `ffre`
  XE2-only/abandoned, and `F014` achieved the thing dat2elf would have given: the main module
  imported at its true base, `0x0193ffb8`, with pointers resolving and 10,455 functions found.
- **Island map at thresholds 10 and 40** — `F062` measured the image as **mixed ISA** (WiFi and
  sqlite Thumb, main app ARM). An island map counted in ARM idioms answers a question about a
  different image; re-running it at other thresholds would refine a number that no longer means what
  it says. Every ARM-only census in `F057`/`F059`/`F061` carries the same qualification.
- **G3: confirm the jig reads RAM/boot ROM** — done in `F013`: 16,384 bytes at `0x80000000`, `JASM_A_1`
  trailer, **SHA-1 matching a third party's independent value** for the same part, second read
  byte-identical. `G3` as "no route known" is dead; boot-ROM *writing* was never in scope.
- **Which 5.53 variant goes first** — decided by events, not by argument (`F050`→`F051`→`F052`):
  version-only ran first and was accepted, the stub followed as `5.54`, rollback staged as `5.55`.
- **Five-mode connection guide reconciled** — `F018 §1` concluded it: this body has **three** modes
  and **no settings backup/restore mode**. The task's own text was the answer.
- **"BLOCKER: property writes refused, power-cycle to test"** — `F007 §6` cleared it at 11:44:34 and
  `F031` recorded the operator clearing the fault; the body has been power-cycled many times since.
  The surviving half — how long a writable window lasts — belongs to the **paused product
  workstream** (`F007 §7`, `D025`), not to the dial revival, and is not a firmware prerequisite.
- **Cross-reference firmware symbols against the 168 PTP properties** — done in the only form that
  can work: `F011`/`F014` found **zero** code references to the five UI names, and `F058` located the
  update names in the 30-byte enum rather than in code. Name → code is the wrong direction; the
  value-anchored search for `0xD201` (still open, §"Firmware route to DRIVE") is the surviving one.

## Documentation — the human/agent split (Milestone 00 + Agent 06)

Requested by the owner 2026-11-06: *"gather all the observations and make an abstract
overview for non-techies … and a technical in-depth research … separate infos for humans
vs infos for agents."* Decision recorded as `D048`.

- [x] **`docs/OVERVIEW.md`** — plain language, no jargon, for the owner and anyone else
- [x] **`docs/RESEARCH.md`** — technical synthesis across F001–F018 with the reasoning,
      including §6, the error record: 3 retracted verdicts and 7 corrected claims
- [x] **`docs/AGENT-GUIDE.md`** — agent operating manual: the four verdict guards, the
      hard limits, camera handling, tooling invariants, session checklist
- [x] **`README.md` rewritten as a router** — and its status table **corrected**: it still
      said ISO writability was `Unknown`, two days after `F005` confirmed it. That
      staleness is what `D048` exists to prevent
- [x] Every link target in the four documents verified to exist
- [ ] Keep them current: a conclusion that changes for a human is propagated in the **same
      commit** as the finding (`D048` rule 2, `AGENT-GUIDE.md` §7)

## Blocked on a decision, not on work

- [ ] Hire a dedicated USB/PTP specialist agent — separate approval; not requested yet
- [ ] Wi-Fi / Camera Remote protocol workstream — in roadmap, not approved
- [x] Firmware RE workstream (read-only, static) — **requested by the board** 10:58;
      static half proceeding, camera-touching half gated above

## Unblocked by Experiment 3, awaiting the board's go-ahead

The gate on these was "a confirmed writable channel". That gate is now passed.

- Milestone 02 Python bridge — **unblocked.** The property surface it wraps is known
  rather than hypothesised
- Milestone 03 ESP32 prototype — **unblocked** in principle; hardware selection and any
  purchase is a separate board approval (`D018`)
- Milestone 06 film recipes — **unblocked earlier than planned**: all 8 parameters are
  host-writable. Gated only on the `0xD01C` scale question above
- Milestones 04, 05, 07 — see `ROADMAP.md`

## Convenience item for the user

- [ ] 🖐 `sudo apt install gphoto2 libgphoto2-dev tshark` — replaces the `D001`
      workaround and unblocks `usbmon` capture. Not blocking Experiments 0–4.


## Firmware menus — the approach change (2026-11-10)

- [x] **Checksum gate tested.** `tools/fw-checksum-probe.py`: 91 candidate algorithms/regions
      against `0x7b9a6a21`, **no match**. A repack cannot carry a valid field yet.
- [x] **The menus already exist.** `ISOMENU` (slot 10) and `DRVMENU` (slot 22) are in the
      407-slot UI table at `0x82d984`, verified in our own carve. The gap is *reaching* them
      without the dead dials, not adding them. → `docs/FIRMWARE-MENUS.md`
- [x] **D074** amends D029: firmware work is allowed on the desk; flashing stays barred.
- [ ] **Owner test, free:** does the stock menu open, and is ISO in it? Full procedure and a
      fill-in table in `docs/MENU-ROUTE-CHECK.md`. This may close half the request, or all of
      it, with no firmware at all.
- [x] **Correction to the entry above:** the enum carrying `ISOMENU`/`DRVMENU` proves the
      strings are in the binary, not that this build shows them — the same table carries
      `IRDACONNECT` and 13 PictBridge slots on a body with no IR port (D038). `F014` found zero
      code references to either name. §1 of `docs/FIRMWARE-MENUS.md` amended.
- [x] **No host-side observer exists.** `0xD212 FUJI_CurrentState` is advertised but answers
      `0x201b` on query in both logged sessions, so the screen state cannot be read over USB.
      The check is done by eye.
- [x] **Deep checksum sweep** — `tools/fw-checksum-probe.py --deep`: non-reflected CRC-32
      (BZIP2/MPEG-2/cksum), truncated MD5/SHA-1/SHA-256/SHA-512/BLAKE2, byte-swapped field
      comparison, over seven spans. Self-tested against published check values before reporting.
      **Result: 294 candidates, no match.** The self-test rejected three wrong implementations of
      its own before printing that number.
- [x] **Only one firmware image exists on disk** — so a checksum hit can be *credible* but not
      *confirmed*. A second `.DAT` at a different version is the cheapest fix; no camera needed.
- [x] **The hazard is not the checksum, it is the unknown verifier.** If the updater checks the
      field, a bad repack is refused; if it doesn't, a bad repack bricks. Disassembling the
      update path settles that offline, and is the highest-value firmware-side task. Ghidra
      still not installed (`tools/install-ghidra-opt.sh`).
- [x] **F046: the body enters panorama/ADV on its own** (owner's report). Spurious input means
      a patched build cannot be validated by unexplained behaviour, and a dial-binding patch may
      fire at random if a shorting control is the author. → `docs/findings/F046-the-body-enters-panorama-on-its-own.md`
- [ ] Owner: 10 minutes hands-off, watch for mode changes at rest (F046 §4) — this decides
      whether the body is deterministic enough to observe at all.
- [x] **Prior art surveyed** (F047): fujimod's repo is open but its mod is not; the X-T1 5.52
      record is static analysis only (11 of 12), not a mod or emulator target.
- [x] **`ffun` is the G1 answer and it is unpublished** — DAT repack "restoring compression and
      checksums". `ffre` (SD recovery) is abandoned, XE2-only partial. Ask for both on the
      FujiHack Discord; both are read-only asks.
- [x] **Payload is not compressed** — entropy 4.63 bits/byte, ~13 MiB blank tail from `0x1c00000`.
      So "the checksum covers decompressed bytes" does not explain our 294-candidate miss.
- [x] **Issue #12 is the flash prior**: a modified X-T1 5.52 DAT was *accepted*, said success, and
      bricked. Treat the "bad repack is a cheap refusal" hope as disconfirmed until shown otherwise.
- [x] **Ask drafted** — `docs/OUTREACH-ask-fujihack.md`: ready-to-paste message, the two
      attachments worth adding, the identifiers that must not be posted (our serial is in every
      gphoto2 log), and what each possible answer changes. Sending is the owner's call.
- [x] **FujiHack surveyed** (`F048`): its patcher shifts the checksum by a sum delta instead of
      recomputing it, so `G1` is a *procedure* — the absolute value and its constant `K` are never
      needed. Measured: `Σ(plain payload)` misses the stored field by `0xf7336111` on X-T1 5.52 and
      `0x1fa7fd33` on X-A2 1.30, so the wiki's "add up all the bytes" is wrong as stated even for a
      model the project supports.
- [x] **Second official image obtained** for cross-checking: X-A2 1.30 `FWUP0006.DAT`,
      38,405,156 bytes, `sha256 1fcde485…`, held in `/tmp` (vendor file, not committed).
- [x] **No X-T1 model header** in `fujihack/model/` or `data.js`: the X-T1 is parseable but not
      patchable with existing tooling. A port needs a model code, a dead function to inject into and
      a PTP dispatch site — that is `G2` stated concretely, and the X-A2 (same EXR Processor II
      family) is the closest template.
- [x] **`0x210` explained:** the wiki struct calls it `device_type`; our image and the X-A2 both read
      `1`. Inferred: 1 = camera, 2 = lens.
- [x] **Delta repack helper built** — `tools/fw-repack.py`: shifts the field by the payload sum
      delta, self-tests **26/26** on both images (with negative controls), and its
      `--version-bump` output is byte-identical to the upstream patcher's on X-T1 5.52 and
      X-A2 1.30 (`4cf56ba6…` → `0ba90a70…`). Its first run failed on a delta sign error and the
      disagreement check caught it before writing — see `FIRMWARE-MENUS` §6(d).
- [x] **`G4` satisfied** (`D075`): the owner accepted an unrecovered body in writing. Flashing is now
      their documented decision; `G2` (no X-T1 injection address) and `G3` (no recovery) still stand.
- [x] **First-flash image staged** — `artifacts/5.53-version-only/FWUP0005.DAT` (`0ba90a70…`): stock
      payload, one byte changed at `0x208` (5.52 → 5.53), checksum field untouched. Built with the
      same tool that matches the upstream patcher byte for byte.
- [x] **Rollback image staged** — `artifacts/5.55-stock-payload/FWUP0005.DAT`: stock code under a
      higher version, because the updater will not reinstall a version it already has.
- [x] **A modified container was accepted by the body** — `artifacts/5.58-version-only/FWUP0005.DAT`
      (`0b38321d…`): stock payload, **stock checksum field**, `version2` `0x52` → `0x58`. Offered as
      `NEW 5.58`, completed, the body works, and the screen still reads `5.52`. First modified image
      this body has ever taken, and it answers `F053`: the field does not cover the header. What
      remains is the payload function, or a separate payload-integrity gate.
- [x] **Readable text recovered; the grammar behind it disproved** — `tools/fw-strings.py` scrapes
      `A:\FWUP…`, `\FAUPxxxx`, `FPUPDATE.`, `FwVupInfo`, `Version`, `Drive path is not specified`.
      The `[code][attr][len][literal]` form proposed in `F054` failed `tools/fw-encode-test.py
      --differential`: **0 of 135** bytes of the `A:\FWUP` record parse from its own start, and real
      data scores *worse* than its own 2-byte shift (6.5 vs 10.2 bytes). LZSS recovers no known
      string either. Encoding **Unknown**; the file form of the region is 38 % ASCII against 17.6 %
      decoded, so the uniform XOR model does not describe it (`F056`).
- [x] **No static route into the coded region** — `RangeRefs.java` finds **0** references into
      `0x5f0000`–`0x620000` from the `0x00700000` carve; no dword points at the `A:\FWUP` record; no
      offset constant exists; the stream runs straight through `0x5f0000` with no boundary and no
      hidden ARM code (9.7 % ARM-like, below the 12.5 % chance rate). `0x80`/`0x7f` immediates
      select 73 and 517 instructions and identify nothing. The blob must be reached through a
      runtime-computed base, so the next target looked like the resource loader (`F055` §7).
- [x] **The "resource loader" premise is dead too** — no `(offset,length)` chunk directory exists
      (0 ascending runs; the aligned-value runs are memset filler), no code names the region's page
      bases (0 instructions for `0x580000`/`0x5fc000`/`0x600000`/`0x680000`), and `0x5fc000` occurs
      nowhere in the image. `F017` already recorded that the container has no section directory;
      this extends it to the message data, so there is **no chunk base to compute**. Order of work
      changes: settle the **encoding and boundaries** first, then a base becomes a nameable number
      (`F055` §8, which supersedes §7).
- [x] **Bit-level stream tested and not supported** — `fw-encode-test.py --bits --zlib`. Symbol
      entropy is flat at every width 2–7 and dips only at `w=8` (6.88 vs 6.98), which any
      non-uniform bytes do. Inflate at **16,384** offsets in `0x5f0000..0x5f4000` (raw and zlib
      framed): **0 streams**, 0 with a known string. And the entropy metric itself is **blind**:
      a one-bit shift of high-bit-clear bytes is a bijection (2.0 vs 1.9999864), so it cannot
      detect a byte-aligned code; the self-test now asserts that (`F056` §9).
- [x] **The card-path string is not reachable, and two instruments were blind** (`F057`).
      Prologue census: **0** in `0x5fc000..0x600000`, code concentrated at `0x700000..0xa00000`.
      A pc-relative search for string references finds **2** in 4 MiB of known-base code, because
      ARM loads the address from a literal pool — so it could never have seen one. Replaced by the
      chain string → absolute slot → `ldr` site (`tools/fw-strref.py`, control: 1 slot / 1 site).
      Under the shared base: **0 slots for all five card-path anchors**. The candidate-base scan
      returned a **plateau** of neighbouring bases at 10/10, so it is **Invalid**, not negative.
      `F054`'s "this is the updater's filename" is **downgraded to Unknown**: its neighbours are
      printer strings and `A:\FWUP`/`1.DAT` are separate runs.
- [x] **Update screens are indexed, not pointed at** (`F058`). The `UPDATE*` names sit in the
      30-byte UI-state enum `0x830030..0x830918` (`FUNCLOCK` … `MAX`); base and every entry have
      **0 slots**. Only one address in that window repeats, and it is the font table at `0x82d7b0`
      (`FONT`, `SIZE`, `BITMAP`, …), whose real loader is a **length-keyed token dispatcher** with a
      22-case jump table and `"2.2"`/`"2.1"` comparisons — not the updater. One of the two reported
      "loaders" is data (Ghidra disassembles nothing at `0x0194dae8`), so `fw-strref.py` now says a
      site must be disassembly-confirmed. Next angle: behaviour (the body refuses on demand) or the
      `0x000000` secondary code, not another static string walk.
- [x] **Secondary code at `0x000000` surveyed — no card loader** (`F059`). The 747 prologues sit in
      four blocks (`0x040000` 100, `0x050000` 89, `0x080000` 279, `0x0a0000` 279) and the region's
      head is **not** a vector table. **0** card/update strings in `0x000000..0x200000`, so the
      string chain has nothing to anchor on. `fw-find-base.py` finds **0 jump tables** -> base
      unsolved, correctly reported as "nothing concluded". The header-offset cluster scan was
      retired: its two best clusters (6-7 of 7 offsets, 23 accesses) are Ghidra's
      `str r1,[r11,#-0x204]` — **negative stack-frame** displacements that mirror header offsets;
      431 of 893 loose hits were negative. Strict filter leaves 7 clusters, none above 4 offsets,
      kept as leads only. Cheapest next step: base-solve a `0x000000..0x300000` carve.
- [x] **Secondary base unsolvable, but the image is one linear space** (`F060`). Control on the
      main module returns `0x0193ffb8` at 15.7× (tool is sound); `0x000000..0x300000` has **0**
      usable jump tables, so that method has nothing to vote with. The prologue-anchor substitute
      gives 4,090 candidate deltas — a **plateau**, so **Invalid**. The same scan settles the
      question underneath: **208** dwords outside the main module resolve to main-module string
      vaddrs under delta `0x0123ffb8` (chance ≈51), clustered on the P2P string block, so the
      delta is image-wide (**Inferred**). Consequence: the card-path zeros under that delta are a
      **real negative**, not a coordinate error; and the secondary region is the WiFi/P2P stack,
      so the card loader is unlikely to be there.
- [x] **Payload mapped by subsystem; string tables are walked, not loaded** (`F061`). 448 string
      references resolve under the image-wide delta: everything below `0x700000` points at
      **WiFi/P2P** text (`p2p_group_client:`, `p2p_primary_device_type=` → wpa_supplicant-shaped,
      **Inferred**), the main module owns font (`0x800000`), sqlite (`0xa80000`+) and the WiFi
      message block (`0xa00000`, 192 inbound). **119 of 120** P2P slots have **no ldr site**, so the
      block is a logging framework's message table reached by table base + index. Consequence: a
      missing site proves nothing, but `F057`'s **zero slots** for the card path still means      not even a table entry points at those strings.
- [x] **Logger not found, and the image is mixed ISA** (`F062`). The single ARM `ldr` site for a
      P2P slot is **data** (ARM decode collapses after 4 instructions); a Thumb-aware re-scan finds
      **6/132** candidates and the top one disassembles to `udf` and a Thumb-2 4-byte `pop` on an
      **ARMv5T** core, so it is data too. **0 verified consumers.** The widening measured the real
      result: WiFi stack and sqlite are **Thumb** (`0x180000` 69 vs 2; `0xa80000` 495 vs 151), the
      main app is **ARM** (`0x700000` 231 vs 10). That **qualifies** every ARM-only census in
      `F057`/`F059`/`F061`, and it **retracts** `F061`'s table-walker mechanism (largest slot run is
      3 entries; nothing points at it). Next object: the startup relocation/loader, not more
      string scanning.
- [x] **No startup relocation loader** (`F063`). Three signatures searched and none fired: copy
      loops **Invalid** (69,914 hits — Thumb `0xC8xx`/`0xC0xx` pairs match data); duplicated
      pointer-bearing 128 B blocks **0 of 644,315** (alignment-limited: same stride class only);
      `(src,dst,len)` descriptors into slot regions **2, both nonsense** (`src == dst`). Structural
      reason it would not exist: `F060`'s linear delta means pointers are already correct in place,
      so a copy would have nothing to fix. Surviving mechanism: **base loaded once, then `add`
      scaled index** — a *different* search from any tried so far, and it does not need string
      references at all.
- [x] **Switch to the behaviour side** (`F065`). The update UI's state vocabulary is a closed set
      of **twelve** records (`0x83017a..0x8302c4`): `UPDATETARGETSELECT`, `UPDATEYES`/`NO`/`CANCEL`,
      `UPDATEACBATTERYATTENTION`/`UPDATEACATTENTION`/`UPDATEPOWERATTENTION`, `UPDATEPROCESSING`,
      `UPDATERETRYING`, `UPDATEEND`, and **`UPDATEINITERROR` vs `UPDATEERROR` as distinct states**.
      **No container-specific state exists**, so the screen can name the *phase* and never the field.
      Two findings that cost nothing: (a) **`NEW`-shown was never recorded for any refusal**, and it
      is the single bit that places the field gate before or after the version offer; (b) the four
      refusals never recorded a **power state**, and `UPDATEACBATTERYATTENTION` is a live confound
      for all of them — `F053`'s attribution is qualified in place, the observation stands.
- [ ] 🖐 **Zero-cost, retrospective: did the screen show `NEW 5.5x` on any of the four refusals?**
      Owner's memory, no camera, no card — **the record itself has been searched and does not have
      it** (`F066`: every finding, the versions ledger, `logs/`, and nine revisions of `F052`/`F053`;
      the one apparent hit was a sentence inside a "Predictions:" list). Answer places the field gate:
      shown → late gate, payload read plausible; not shown → scan/parse gate, header-only. Record the
      answer as **Observed (retrospective)**, never Confirmed. Decision table in `F065` §6.
- [x] **Reconstruction attempt — negative** (`F066`). `versions.tsv` holds four rows, **all rung 1**;
      rungs 2–4 and the control have no snapshot pair, because `FIRST-FLASH` step 0 was written after
      rung 1 ran. Two independent instruments (`F065`'s screen record, this ledger) each miss the same
      four runs.
- [ ] **Next flash logs three things it must log** — literal screen wording (match `F065` §1's
      twelve keys), a start/finish timestamp, and the power state — or the run is void. The form is
      [`docs/FLASH-LOGBOOK.md`](docs/FLASH-LOGBOOK.md): one page, ◆ fields mandatory, and it also
      captures the stopwatch number that `EXPERIMENTS.md` item 13 wants.
- [ ] 🖐 **Insert the SD card** — staging is scripted (`tools/xt1-stage-card.sh`) but the card was
      **not in the reader** on 2026-11-12, so nothing could be written. The only removable device
      present is a 466 GB **Ventoy** stick, which the tool names and refuses by label at partition
      level. When the card is in: `tools/xt1-stage-card.sh --list` → `--write`.
- [x] **The version string cannot be found as text** (`F067`). `5.52` / `Ver5` / `BODY ` have **0**
      ASCII hits in 42.6 MB, so `F051` §4's payload-visible probe is not executable as a string
      edit — the version is tokenised or numerically derived. Three `X-T1` sites exist; the
      `FUJIFILM-X-T1-` MakerNote template at `0x00e9793` is the one a JPEG's `EXIF Model` would echo.
- [x] **Stock-field payload probe BUILT, not flashed** —
      `reverse-engineering/firmware/controls/5.59-stock-field/FWUP0005.DAT`,
      sha256 `a7b34485…`, 42,599,472 B. Stock payload with **one** byte changed (payload `0x00e9796`,
      decoded `X-T1` → `X-T8` in the MakerNote template, `F067`), `version2` `0x52`→`0x59`, and the
      **checksum field left at stock** `0x7b9a6a21`. Diff vs stock: exactly two bytes. Implied K
      `0xf7336111`→`0xf733610a`, a deliberate violation — it lives in `controls/` so `--check` never
      sees it. Its README carries the three outcomes and the risk.
- [ ] **The stock-field payload probe** — the experiment no rung has ever run: a payload edit with
      the **stock checksum field untouched**. Every payload edit so far shifted the field by the
      delta rule, so the two cases are untested: accepted → the field is **not** payload-derived and
      payload patching works today; refused → the field is payload-derived, or a separate integrity
      gate exists. Observable over `EXIF Model` (`F067`), so no screen guessing. **`R4`** — a real
      payload write, and `G3` means one way.
- [ ] **Duration re-measure of the `5.57-bad-field` control** — `R4-stock`, the cheapest flash in the
      queue because its worst case is writing **stock code**. Stopwatch + power state + literal screen
      wording. A 2–4 s pause means the 42.6 MB was read; sub-second means the header decided. This
      buys the same answer a truncated container would, without a file unlike anything the body has
      seen. `docs/EXPERIMENTS.md` §"Risk and cost", item 13.
- [ ] **Truncation ladder** (only if the `NEW` answer and the duration above both leave the gate
      position open): stock field, stock version+1, payload cut at `0x214` / 1 MB / 10 MB. **`R4+`** — the
      only item in the queue where the body could begin a write it cannot complete.

- [x] **Scaled-index search run — not found** (`F064`). 8 loose matches, both checked are false
      positives: `0x70de3c` is a **numeric parser** (`add r1,r1,r1,lsl #2` = ×9, `'-'`/`' '` digit
      checks), and `0x21c1c4` is **data** (1 ARM / 3 Thumb pushes per 64 KiB; its "table" at
      `0xa382a0` is packed ASCII, not pointers). **0 verified instances.** Two detector bugs named:
      the ARM `add` mask accepted `rn == rm`, and the table test compared an *offset* against a
      *vaddr*. Stricter spec recorded in `F064` §5. The P2P consumer stays **Unknown**; no further
      string-side probing without that spec being satisfied.
- [x] **Correct vendor file name established**: X-series bodies scan for the vendor name for the
      model (`FWUP0005.DAT`) in the card root — *not* `FPUPDATE.DAT`, which is the older FinePix
      convention. A mis-named file is simply not offered.
- [x] **X-T1 model header drafted and loadable** — `reverse-engineering/patches/xt1_552.h`: exact
      `MODEL_CODE` (55 chars, produced by the patcher's own trimming rule), injection site
      `0x009f9244` (2 588 bytes, unreferenced entry *and* body, passes `checkFuncSignature`),
      `MODEL_LOAD_DELTA` 0x0123FFB8. Loaded into the real patcher it prints `Fujifilm X-T1`, and a
      version bump from that load reproduces `0ba90a70…`. Hacks and screen primitives are
      deliberately undefined: asking for one exits 7 on a `ReferenceError` and writes no output file
      (`F049` §4).
- [x] **First injectable stub built** — `reverse-engineering/patches/xt1-552/stub-delay.S`: 24 bytes
      at payload `0x009f9244`, no load/store/literal pool (it cannot fault on memory), r4 saved and
      restored, LR preserved. `tools/fw-build-stub.py` assembles with clang and then decodes every
      instruction with its own decoder, refusing anything outside the six reviewed forms or any
      relocation (`edbc1134…`). Not in any image yet — it exists so the container test has something
      to be followed by (`F050`).
- [x] **Load delta is not an X-T1 quirk** — the X-A2 image solves to `0x00b5ffb8`, so the patcher's
      "address is also a file offset" assumption is false on both supported models. Injected code
      must be PC-relative (`F049` §3).
- [ ] **PTP dispatch site** — FujiHack's `MEM_PTP_9805` is a run-time RAM address (its X-A2 value
      lands on float data in the file), so it cannot be copied. Static searches all empty (`F049` §5).
      Next move is a camera-side RAM scan from our own stub, not more static search.
- [x] **Injection path + 5.53 stub image** — `tools/fw-repack.py --inject STUB --header …` writes a
      stub at `FIRM_IMG_PROPS` through the existing delta rule, XOR-encoded to the container's stored
      form, refusing unaligned/partial/oversized writes and any collateral byte (the collateral check
      caught the version bump itself). `artifacts/5.53-stub/FWUP0005.DAT` (`117fc525…`): 5.53 with the
      24-byte probe, differing from the version-only image at exactly the stub window and the field.
- [x] **`--check` sweep over the staged artifacts** — `fw-repack.py --check --header xt1_552.h`
      validates each directory against its manifest hashes, the version its name promises, the model
      allowlist, K and the field arithmetic, decodes "stub" images back to `stub-delay/stub.bin`, and
      fails on unlisted files. Real tree: five directories hold. Four deliberate faults — an edited
      byte, a renamed directory, a stray `.DAT`, a stray `.bin` — each fail it with exit 1.
- [x] **Version snapshot step in the flash procedure** — `tools/xt1-version-snapshot.sh 5.53-before|5.53-after`:
      records `bcdDevice` from the USB descriptor (sysfs, no PTP; the raw `0552` word decoded to
      `5.52` the way the kernel's log line does) and `device version:` from the PTP
      `DeviceInfo` (libgphoto2 debug), runs the `D073` holder check, releases gvfs with `pkill -x`,
      redacts the serial, distinguishes "agreed", "one source only" and "sources disagree", and
      appends a line per run to `protocol/usb-ptp/logs/versions.tsv` so before and after are read
      in one file.
      `FIRST-FLASH` step 0 now brackets **every rung** with a labelled pair — `5.53-before`/`5.53-after`,
      `5.54-…`, and the `5.55-…` rollback — and the ladder table states what each side should read, so a
      `-before` that does not match the rung below is a stop rather than a judgement call. Whether the
      reported string even tracks the container's `version2` stays **Unknown** until one of these runs.
- [x] **Run the first flash** (`docs/FIRST-FLASH.md`) — **done 2026-11-11, body alive.** The updater
      took `5.53-version-only`, completed, and reset clock and language. The pair is **flat:
      `5.52 → 5.52`** on the body's own screen, over USB and over PTP, so the reported version is not
      the field we moved (`F051`). The gate probe (same card, not confirmed) still offers
      `5.52 → 5.53`, so the body keeps no version of its own and the file was never consumed.
      Container acceptance is **Confirmed**; payload work is now reachable and the remaining question
      is the checksum rule (`F048`).
      **Rung 2, same day: `5.54-stub` did not brick it, and whether it was written is open.** The
      owner first reported the body broken, then found it powers on and shoots. So the first payload
      change was either **rejected** by the updater (stock code still running) or **written** and the
      24-byte stub at `0x009f9244` is harmless so far (`F052`). The settings did **not** visibly reset
      on either rung, so that signal is withdrawn; the decisive test is a payload edit to the version
      string the body reports, not another screen.
      **Card prepared 2026-11-11 (after a false alarm on 2026-11-10).** Through the hub reader the
      same card failed reads on `p1`'s first block and the backup GPT and dropped off the bus; in
      the laptop's own SD slot it mounts with no I/O errors, so the hub was the fault, not the
      medium. It carried 59 × 1 GiB `f3` test files (62,520,688,640 B, written 22:01→01:43, filling
      it to 100%), which were deleted. The body then formatted it (`FORMAT`, 11:03) — and that
      format is **exFAT with 128 KiB clusters, not FAT32**: label `disk`, empty root, no `DCIM`.
      That is the body's own choice, so it satisfies the precondition; `FIRST-FLASH.md` now says so
      rather than assuming FAT32. `5.53-version-only` was copied to the root as `FWUP0005.DAT`
      (42,599,472 B) and its sha256 re-read from the medium after an unmount/remount, matching the
      manifest (`0ba90a70…`). The card is unmounted and ready to insert.
