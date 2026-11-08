"""
The outcome taxonomy — the part of this package that exists because of the error record.

READ THIS BEFORE USING THE REST.

Milestone 02's acceptance criteria include "no false success reporting". This project
has retracted three verdicts and corrected nine claims in four days (RESEARCH.md §6),
and every retraction had the same shape: *a downstream observation read as evidence
about an upstream action that never happened*.

A boolean return value cannot express that distinction. `set_iso(320) -> True` has to
mean "the camera is at 320", and the only honest way to say that is to read the value
back off the camera and compare it. So there is deliberately **no API in this package
that returns a bool for a write**. Every write returns a `WriteResult` carrying one of
the `Outcome` members below, and three of those members are failures that would each
have been reported as a plain `False` — and two are *non*-failures that would each have
been reported as a plain `True`.

The six guards from docs/AGENT-GUIDE.md §1 map onto this enum directly:

    D045  did the invocation reach the camera?      -> INVALID
    D023  did the action under test land?           -> REFUSED_BY_CAMERA / REFUSED_BY_HOST
    D019  does observed match requested?            -> MISMATCH vs CONFIRMED
    D049  which machine refused?                    -> REFUSED_BY_CAMERA vs REFUSED_BY_HOST
                                                       vs UNATTRIBUTED
    D027  does the observation postdate the write?  -> enforced by the caller ordering
                                                       the read after the write in ONE
                                                       invocation (see gphoto2_cli)
    D050  was PC CONNECTION MODE recorded?          -> CameraState.tether_profile

`CONFIRMED` is the only member that means the camera is at the requested value.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Optional, Sequence


class Outcome(enum.Enum):
    """
    What happened to a write. Ordered from "the camera is at the requested value" to
    "nothing is known".

    The three members that are NOT self-explanatory:

    UNVERIFIED
        The write was sent and nothing contradicted it, but the read-back did not
        arrive, so the value is unknown. This really happens: a failed `--set-config`
        in the same command line makes the following `--get-config` print
        ``Property 'iso' not found.`` rather than a value
        (protocol/usb-ptp/logs/exp-07-rearm-20261105-112809/attempt-1.txt). It is NOT
        a success and NOT a refusal. Treating it as either is the project's recurring
        mistake with a new noun.

    UNATTRIBUTED
        gphoto2 printed ``Failed to set new configuration value X for configuration
        entry Y.`` and nothing else. That sentence **names neither machine** (D049).
        On `capturemode` it means libgphoto2 never sent the write at all (F020); on
        other properties it has accompanied a genuine camera refusal. With no
        camera-raised code and no host-side abort signature, the honest answer is that
        we do not know who refused.

    INVALID
        The invocation never reached the camera: no device on the bus, the exclusive
        lock was held, the wrapper was missing (exit 127 — this produced a retracted
        "STILL INHIBITED" verdict on 2026-11-06, see D044/D045), or the command timed
        out before transacting. `INVALID` is a first-class outcome. Print it.
    """

    CONFIRMED = "confirmed"
    MISMATCH = "mismatch"
    REFUSED_BY_CAMERA = "refused_by_camera"
    REFUSED_BY_HOST = "refused_by_host"
    UNATTRIBUTED = "unattributed"
    UNVERIFIED = "unverified"
    INVALID = "invalid"
    BARRED = "barred"

    @property
    def is_success(self) -> bool:
        """True for exactly one member. This is the whole point of the module."""
        return self is Outcome.CONFIRMED

    @property
    def is_camera_answer(self) -> bool:
        """
        Whether this outcome is evidence *about the camera* at all.

        `INVALID` and `BARRED` never reached the body, and `REFUSED_BY_HOST` was
        stopped on this machine, so none of the three may be cited as the camera's
        behaviour. `UNATTRIBUTED` is excluded for the same reason: D049 permits
        attribution to the camera only on a response code the camera itself raised.
        """
        return self in (
            Outcome.CONFIRMED,
            Outcome.MISMATCH,
            Outcome.REFUSED_BY_CAMERA,
        )


@dataclass(frozen=True)
class WriteResult:
    """
    The result of one write attempt. Never a bool.

    `observed` is what the camera read back *after* the write, or None if no read-back
    arrived. `requested` is what we asked for. The two being equal is what earns
    `Outcome.CONFIRMED`, and nothing else does.
    """

    prop: str
    requested: str
    outcome: Outcome
    observed: Optional[str] = None
    detail: str = ""
    ptp_code: Optional[int] = None
    log_path: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.outcome.is_success

    def __str__(self) -> str:
        line = f"{self.prop}: {self.outcome.value.upper()}"
        if self.outcome is Outcome.CONFIRMED:
            return f"{line} at {self.observed}"
        line += f" (requested {self.requested}"
        if self.observed is not None:
            line += f", camera reads {self.observed}"
        line += ")"
        if self.ptp_code is not None:
            line += f" ptp=0x{self.ptp_code:04x}"
        if self.detail:
            line += f" — {self.detail}"
        return line

    def assert_confirmed(self) -> "WriteResult":
        """
        For callers that genuinely require the value to be set — a recipe apply, or an
        ESP32 command that must not acknowledge until the camera agrees (directive
        §3.3: "must never display a setting as successfully changed until the camera
        confirms it").
        """
        if not self.ok:
            raise WriteNotConfirmed(self)
        return self


class WriteNotConfirmed(RuntimeError):
    """Raised by WriteResult.assert_confirmed for any outcome but CONFIRMED."""

    def __init__(self, result: WriteResult) -> None:
        super().__init__(str(result))
        self.result = result


@dataclass(frozen=True)
class PropertyValue:
    """
    One property as the camera currently reports it.

    `current` is None when the camera answered with ``(null)`` — seen on `F-Number`
    with a manual adapted lens (logs/exp-18-.../state-before.txt). The string
    "(null)" must never be stored as a value; a caller comparing it to a requested
    value would get a confident mismatch out of a property the camera simply has no
    answer for.

    `choices` is whatever the camera enumerated **in this session**. It is never
    cached across sessions and never hard-coded. These enumerations are *dynamic*
    (D043): two logs in this repo show the same ISO property enumerating 17 members on
    2026-11-05 and 21 on 2026-11-06. Hard-coding either one would make the bridge
    reject values the camera would have accepted, or offer values it would not.
    """

    label: str
    current: Optional[str]
    choices: Sequence[str] = field(default_factory=tuple)
    readonly: Optional[bool] = None
    widget_type: Optional[str] = None
    #: `RANGE` properties carry bounds instead of a choice list. Four of the eight
    #: film-recipe parameters are RANGE — HighLightTone, ShadowTone, ColorMode and
    #: Sharpness all report ``Bottom: -20  Top: 20  Step: 10``
    #: (protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt) — so
    #: without these fields a recipe asking for highlight `+5` has nothing to be
    #: checked against and reaches the camera unexamined.
    bottom: Optional[float] = None
    top: Optional[float] = None
    step: Optional[float] = None
    #: The ``/main/...`` path this block was printed under, when the output carried one
    #: (``--list-all-config`` does; a targeted ``--get-config`` does not). Prefer this
    #: over `label` for identification: labels are **not unique** in a full dump —
    #: `Film Simulation` and `Exposure Program` each appear twice, once under a named
    #: key and once as the raw ``/main/other/<code>`` entry
    #: (protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:133,529).
    path: Optional[str] = None

    @property
    def answered(self) -> bool:
        return self.current is not None

    @property
    def has_range(self) -> bool:
        return self.bottom is not None and self.top is not None

    def accepts(self, value: str) -> Optional[bool]:
        """
        Whether the camera said, in this session, that it would take `value`.

        **Tri-state, and the third state is the point.** `None` means *this property
        gave us nothing to check against* — a `TEXT` widget, or a camera that answered
        with no choice list and no bounds. It is not a soft no.

        A caller that collapses `None` to `False` invents a refusal this machine has
        no grounds for and attributes it to the camera (D049). A caller that collapses
        it to `True` claims the camera approved a value it was never asked about. Both
        are the project's recurring mistake; the recipe planner treats `None` as
        "send it and let the camera answer", which is the only honest option.
        """
        if self.choices:
            return value in tuple(self.choices)
        if self.has_range:
            try:
                number = float(value)
            except (TypeError, ValueError):
                return False
            if not (self.bottom <= number <= self.top):
                return False
            if self.step:
                # Tolerance because the bounds arrive as decimal text. The step grid is
                # anchored at `bottom`, not at zero: a property reporting
                # Bottom -20 / Step 10 accepts -20, -10, 0, 10, 20.
                offset = (number - self.bottom) / self.step
                if abs(offset - round(offset)) > 1e-6:
                    return False
            return True
        return None


@dataclass(frozen=True)
class CameraState:
    """
    A snapshot of the camera, as read. Includes the two things that make a snapshot
    admissible as evidence later.

    `tether_profile_size` is the number of config entries the camera offered. It is
    the only trustworthy way to know which PC CONNECTION MODE the body is in (D050,
    D009): four properties means `MTP(PTP)` and nothing in it bears on control;
    ~119 means `PC SHOOT FIXED` and the control surface is live. The owner's report of
    the menu setting is not a substitute — it has been correct while the session was
    talking to a USB flash drive (D047).

    `shutter_count` is the independent witness for any claim about a release (D021,
    D042). "I pressed it" is an attempt; a counter increment is an actuation.
    """

    properties: dict
    tether_profile_size: int
    shutter_count: Optional[int] = None
    serial: Optional[str] = None
    firmware: Optional[str] = None
    read_at: Optional[str] = None

    MTP_PROFILE_SIZE = 4
    FIXED_PROFILE_MIN = 60

    @property
    def tether_profile(self) -> str:
        """
        Name the mode from the camera's own answer, never from the owner's report.

        The threshold is deliberately loose. The two observed profiles are 4 and
        119/168 entries; anything in between has never been seen and is reported as
        unrecognised rather than guessed at.
        """
        n = self.tether_profile_size
        if n == 0:
            return "no-profile"
        if n <= self.MTP_PROFILE_SIZE:
            return "MTP(PTP)"
        if n >= self.FIXED_PROFILE_MIN:
            return "PC SHOOT FIXED"
        return f"unrecognised ({n} entries)"

    @property
    def control_surface_live(self) -> bool:
        """Whether a write verdict taken in this state is admissible at all (D009)."""
        return self.tether_profile_size >= self.FIXED_PROFILE_MIN

    def get(self, key: str) -> Optional[PropertyValue]:
        return self.properties.get(key)
