"""
The backend interface — directive §3.3, with the signatures it specifies.

The directive asks for the controller interface to stay independent of the
communication protocol, with `USBPTPBackend` and `WiFiBackend` as separate
implementations. That shape is kept, with one change to the method contracts that is
not cosmetic:

    directive:  set_iso(value)
    here:       set_iso(value) -> WriteResult

Returning nothing, or a bool, cannot express the difference between "the camera is at
400" and "libgphoto2 never asked the camera" — and §3.3's own requirement that the
controller "must never display a setting as successfully changed until the camera
confirms it" is unimplementable without that distinction reaching the caller. See
outcomes.py.

Three implementations are planned; two exist:

    GPhoto2CliBackend   USB PTP via the gphoto2 CLI. Real, works, used today.
    MockBackend         No camera. For the ESP32 UI work (Milestone 03's "mock camera
                        mode") and for the parts of Milestone 02 that can be
                        developed and tested while the body is unavailable.
    RawPtpBackend       NOT WRITTEN. The only route to the DRIVE question, because
                        F021 established that no gphoto2 CLI path can issue 0x1016
                        with a data-OUT phase. Listed here so the gap is visible in
                        the architecture rather than discovered later.

WiFiBackend is not stubbed. The camera's Wi-Fi channel has never been exercised in
this project, so an empty class asserting the shape of an interface nobody has tested
would be a claim, not a placeholder.
"""

from __future__ import annotations

import abc
from typing import Optional, Sequence

from .outcomes import CameraState, Outcome, PropertyValue, WriteResult
from .properties import PropertySpec


class CameraBackend(abc.ABC):
    """
    One camera, one transport. Not thread-safe and not reentrant: the camera is a
    single shared resource behind an exclusive lock (D024), and two sessions in flight
    at once makes its state unattributable exactly when a verdict depends on it.
    """

    #: Human name for logs and for the controller's status line.
    name: str = "camera"

    # --- connection management --------------------------------------------------

    @abc.abstractmethod
    def connect(self) -> bool:
        """
        Establish whatever this transport means by a connection.

        Returns False rather than raising when the camera is simply absent — on this
        body that is the common case, not an exception. It re-enumerates every few
        minutes in PTP mode (D020), so callers are expected to retry rather than
        treat the first absence as final.
        """

    @abc.abstractmethod
    def disconnect(self) -> None:
        """
        Release the camera.

        Implementations must leave nothing holding the body. A PTP session that dies
        badly appears to leave the camera serving reads while refusing every write,
        until it re-enumerates (F007).
        """

    @property
    @abc.abstractmethod
    def connected(self) -> bool: ...

    # --- state ------------------------------------------------------------------

    @abc.abstractmethod
    def get_camera_state(self) -> Optional[CameraState]:
        """
        A snapshot, or None if the camera is unreachable.

        Must populate `tether_profile_size` from the camera's own config listing. A
        state whose mode is unrecorded makes every write verdict taken alongside it
        inadmissible (D050), and the owner's report of the menu setting is not a
        substitute — it has been accurate while the session was talking to a USB
        flash drive (D047).
        """

    @abc.abstractmethod
    def get_property(self, spec: PropertySpec) -> Optional[PropertyValue]:
        """One property as the camera reports it now, or None if unreadable."""

    @abc.abstractmethod
    def enumerate_property(self, spec: PropertySpec) -> Sequence[str]:
        """
        The values the camera will accept for this property **right now**.

        Always read live. These enumerations are dynamic (D043): the same ISO property
        offered 17 members on 2026-11-05 and 21 on 2026-11-06, and `expprogram`
        offered three values one day and one the next. A cached enumeration will
        reject values the camera would take, or offer values it will not — and a
        one-member enumeration is evidence about the body's current state, not about
        the property being unreachable.
        """

    @abc.abstractmethod
    def set_property(self, spec: PropertySpec, value: str) -> WriteResult:
        """
        Attempt a write and classify the outcome. Never raises on refusal.

        Implementations MUST read the value back after writing, in a way that cannot
        be reordered, and MUST return `Outcome.UNVERIFIED` when no read-back arrives.
        """

    def set_property_ui(self, spec: PropertySpec, ui_value: int) -> WriteResult:
        """
        Write from a recipe's *displayed* value, converting to the camera's wire scale.

        Refuses — `Outcome.BARRED`, nothing sent — for any property whose mapping is
        not established. Currently that is only NoiseReduction, and the refusal is the
        entire point: see `properties.NOISE_REDUCTION`, where guessing does not raise
        an error, it silently applies strong noise reduction to a recipe asking for
        low.

        Defined here rather than on each backend so there is **one** implementation.
        It previously existed only on `GPhoto2CliBackend`, which made the whole
        UI-scaled path unreachable from the mock and so untestable without the camera.
        Two copies of one behaviour is also the shape of the `xt1-env.sh` defect: a fix
        landed on the executable and silently missed the shell function shadowing it
        (D047).
        """
        from .properties import to_wire

        try:
            wire = to_wire(spec, ui_value)
        except ValueError as exc:
            return WriteResult(
                prop=spec.key,
                requested=str(ui_value),
                outcome=Outcome.BARRED,
                detail=str(exc),
            )
        return self.set_property(spec, str(wire))

    # --- the directive's named settings -----------------------------------------
    # Thin, typed wrappers over set_property/get_property. They exist because the
    # directive names them and because the ESP32 command interface will speak in
    # these terms rather than in PTP codes.

    def get_iso(self) -> Optional[str]:
        from .properties import ISO

        value = self.get_property(ISO)
        return value.current if value else None

    def set_iso(self, value: str) -> WriteResult:
        from .properties import ISO

        return self.set_property(ISO, str(value))

    def get_drive_mode(self) -> Optional[str]:
        from .properties import CAPTURE_MODE

        value = self.get_property(CAPTURE_MODE)
        return value.current if value else None

    def set_drive_mode(self, value: str) -> WriteResult:
        """
        Expected to return `REFUSED_BY_HOST` through any gphoto2 backend, and that is
        the correct answer rather than a bug — see properties.CAPTURE_MODE. Objective
        #2 is Unknown, not disproved: the camera has never been asked.
        """
        from .properties import CAPTURE_MODE

        return self.set_property(CAPTURE_MODE, str(value))

    def get_white_balance(self) -> Optional[str]:
        from .properties import WHITE_BALANCE

        value = self.get_property(WHITE_BALANCE)
        return value.current if value else None

    def set_white_balance(self, value: str) -> WriteResult:
        from .properties import WHITE_BALANCE

        return self.set_property(WHITE_BALANCE, str(value))

    def get_film_simulation(self) -> Optional[str]:
        from .properties import FILM_SIMULATION

        value = self.get_property(FILM_SIMULATION)
        return value.current if value else None

    def set_film_simulation(self, value: str) -> WriteResult:
        from .properties import FILM_SIMULATION

        return self.set_property(FILM_SIMULATION, str(value))

    # --- the independent witness -------------------------------------------------

    def get_shutter_count(self) -> Optional[int]:
        """
        The camera's own count of actuations, or None if unreadable.

        None is load-bearing. Any claim about a release is gated on this number
        moving (D021, D042); a caller that reads None must report INCONCLUSIVE, never
        "the shutter did not fire". An unreadable counter and a counter that did not
        move look identical to a caller that confuses them, and that confusion
        produced a retracted verdict on 2026-11-06.
        """
        from .parse import parse_int
        from .properties import SHUTTER_COUNT

        value = self.get_property(SHUTTER_COUNT)
        return parse_int(value.current) if value else None

    # --- context manager ---------------------------------------------------------

    def __enter__(self) -> "CameraBackend":
        self.connect()
        return self

    def __exit__(self, *exc) -> None:
        self.disconnect()
