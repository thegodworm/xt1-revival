# F072 — A read-only live probe for surviving-control signals, and the boundary of what it can see

- **Date:** 2026-11-15
- **Milestone:** 02/07 bridge — the camera-side half of the Route-B rebind
- **Author:** agent (Opus 4.8)
- **Status:** tooling built and **verified against the live camera**, read-only. Nothing written.
- **Headline:** `xt1-ptp.py events` + `tools/exp-38-control-event-probe.sh` capture every PTP event
  the body pushes and every property that moves while a named control is actuated. It is the
  camera-side instrument for *which surviving control to rebind* (`F071`). It **cannot** read the
  firmware's internal UI key code (the `0x89`-namespace, `F070`) — no USB channel exposes it — so a
  menu-navigation control may read **SILENT**, and that silence is a real datum, not a failure.

## 1. Task

`F071` reframed Route B as a consumer-side patch needing one input: a **surviving control's event
code**. The owner chose to pursue it on the live camera. This builds that probe — and establishes,
honestly, the ceiling of what the live camera can contribute to it.

## 2. What was built

- **Transport (`xt1bridge/ptp_usb.py`):** the still-image interface's **interrupt IN endpoint** is
  now located at open, and `read_event(timeout_ms)` reads one PTP event from it (returns
  `(code, params)` or `None`). Read-only — it sends nothing.
- **`xt1-ptp.py events`:** snapshots all readable properties, listens on the event endpoint for a
  window while the owner actuates a control, then re-snapshots and diffs. Verdict `SIGNAL` or
  `SILENT`. Writes nothing, triggers no release.
- **`tools/exp-38-control-event-probe.sh`:** the owner-facing harness — releases `gvfsd-gphoto2`
  (`pkill -x`), refuses service mode (`04cb:ff80`, no app running there), verifies PC SHOOT FIXED
  (168 properties) from the camera, and probes each named control in turn.

## 3. Verified against hardware (Confirmed)

Camera live on the bus (`04cb:02bf`, PC SHOOT FIXED, 168 properties). Read-only runs:

- Event endpoint located; a no-action listen returns **0 events** and closes the session cleanly.
- The property snapshot is robust to vendor descriptors this codec cannot parse: one such descriptor
  (`"ends before its form flag"`) aborted the first run; the snapshot now **skips and counts** them
  (measured: 42 values captured, 10 unparseable skipped) instead of crashing.
- A no-action diff correctly reports **no property changed**.

175 bridge unit tests pass with the transport change.

Two environment facts corrected in passing: the prior machine's libusb1 path
(`/home/thegodworm/.local/xt1-tools/...`) does **not** exist here; the interpreter is the project
venv beside the repo (`XT1-Revival/.venv-emu`), and the transport's error hint now says so.

## 4. The boundary — what the live camera cannot give (Confirmed by prior findings)

The internal UI key code the drive controller switches on (`0x018bb99c+0x34`, codes `0x89`/`0x88`/…,
`F070`) is **not** reachable over USB:

- `0xD212 FUJI_CurrentState` — the one property that would mirror UI state — answers `0x201b` on
  query in every logged session (`MENU-ROUTE-CHECK.md`).
- The jig/service channel can read RAM, but in service mode the body runs **no camera app**, so the
  event struct is not live there.
- PTP events are the PTP namespace (`0x40xx`/`0xC1xx`), not the firmware's internal codes.

So this probe answers **"is this control visible to the host, and what does it move?"** — not
**"what internal code does it emit?"**. A control that only navigates menus is expected to be
**SILENT**, which is itself the finding: its code must come from the **static key-map**, not here.

## 5. How it serves Route B

- A **SIGNAL** control (one that moves a PTP property) is directly useful: it is demonstrably
  functional and host-observable, a good rebind candidate, and its effect is logged.
- A **SILENT** control is not wasted: combined with the owner confirming it physically works, it
  tells us the control functions but is invisible to PTP — so its internal code is obtained from the
  static key-map table, and the probe has narrowed *which* control to look up.
- Either way the **consumer patch** (`0x01aed690`, add `cmp +0x34,#<code> → dispatch 22`) is tested
  in the emulator (`F070`'s `--poke` method) before any image is built.

## 6. Evidence

- `host/python/xt1bridge/ptp_usb.py` — `read_event`, interrupt-endpoint discovery.
- `tools/xt1-ptp.py` — the `events` subcommand; logs under
  `protocol/usb-ptp/logs/exp-38-control-events-*`.
- `tools/exp-38-control-event-probe.sh` — the harness.
- Smoke-test logs from this session (read-only, 0 events, SILENT) in the log dir above.

## 7. Limitations

- **Property-visibility only.** Most rebind-relevant controls (MENU/Q/Fn/selector) are navigation
  and will likely be SILENT. The probe confirms visibility; it does not decode internal codes.
- **The snapshot reads ~42 of 168 properties** — the rest return no current value or an unparseable
  descriptor. The diff only sees the readable subset, so a change in an unreadable property is
  invisible. Named which were skipped, not papered over.
- **Unrun with the owner.** No control has been actuated through it yet; the hardware verification is
  the instrument working, not a control result.

## 7a. Run result (2026-11-15): SILENT (Observed)

The owner ran the probe with controls actuated: **no PTP events received.** This is the predicted
outcome (§4) now measured, not inferred: the surviving controls produce no host-visible PTP signal,
so the camera-side route to an internal control code is **empirically closed**. One rigor caveat
stands — a setting-changing control (e.g. the exposure-comp dial) would confirm the capture path
itself fires a `DevicePropChanged`; it was not run — but it does not change the conclusion for Route
B, which needs the internal key code the camera does not expose either way.

Same session, the owner answered the menu-route check (`MENU-ROUTE-CHECK.md`): the shooting menu
exposes **Auto-ISO parameters only** (max/min/default sensitivity, min shutter), **not** a direct ISO
value, and **not** drive mode; ADV (artistic filter) effect selection **is** in the menu. So drive
mode genuinely needs the firmware route; direct ISO is tethered-solvable (`F005`) or needs the patch;
ADV is already reachable.

## 8. Next action

Run `exp-38` with the owner actuating each surviving control once (MENU, Q, each Fn, the selector,
playback, etc.), and record SIGNAL/SILENT per control. In parallel — and this is the higher-yield
half — locate the **static input key-map** table (control → internal code), which names the codes
the probe cannot read, including the dead drive dial's. The two together give the one input the
consumer patch needs.
