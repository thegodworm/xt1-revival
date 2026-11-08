"""
A camera that is not there.

Two uses, both named in the directive:

* **Milestone 03's "mock camera backend"** — the ESP32 OLED and encoder work is meant
  to proceed against simulated camera data while the communication channel is still
  being investigated. The ESP32 talks to this host bridge, so the mock belongs here.
* **Developing Milestone 02 with the body unavailable**, which is the situation as of
  2026-11-08: the camera has not enumerated on USB since 22:03 on 2026-11-07.

The mock's defaults are **this** camera's recorded state, not plausible invented
values: the ISO enumeration is the 17 members the body actually returned on
2026-11-05, the drive mode is the single `Self-timer` member it returned on
2026-11-06, and the shutter count is the last one read off the real body. A mock with
tidy values would let code pass here and fail on the real camera for reasons the mock
had smoothed over.

It also reproduces the two behaviours most likely to break a naive caller:

* `drive_mode` refuses host-side, the way libgphoto2 does (F020) — so UI code that
  assumes a write either succeeds or the camera refused gets corrected here rather
  than on the hardware;
* a written ISO does **not** survive `disconnect()`, because on the real body it does
  not survive the PTP session ending (F005). Code that caches a written value and
  believes it across a reconnect is wrong, and the mock says so.
"""

from __future__ import annotations

from typing import Dict, Optional, Sequence

from .backend import CameraBackend
from .outcomes import CameraState, Outcome, PropertyValue, WriteResult
from .properties import (
    CAPTURE_MODE,
    COLOUR,
    DYNAMIC_RANGE,
    EXPOSURE_PROGRAM,
    FILM_SIMULATION,
    HIGHLIGHT_TONE,
    ISO,
    NOISE_REDUCTION,
    PropertySpec,
    SHADOW_TONE,
    SHARPNESS,
    SHUTTER_COUNT,
    SHUTTER_SPEED,
    STATE_PROPERTIES,
    WHITE_BALANCE,
)

#: The body's own ISO enumeration, 2026-11-05.
#: protocol/usb-ptp/logs/exp-10-unblock-20261105-113932/02-slow.txt:68
ISO_CHOICES_20261105 = (
    "200", "250", "320", "400", "500", "640", "800", "1000", "1250",
    "1600", "2000", "2500", "3200", "4000", "5000", "6400",
    "4294967295",  # 0xFFFFFFFF = Auto
)

#: The same property, 2026-11-06 — four more members at each end. Kept so a test can
#: assert that nothing in the bridge hard-codes either list (D043).
ISO_CHOICES_20261106 = (
    "100", "200", "250", "320", "400", "500", "640", "800", "1000", "1250",
    "1600", "2000", "2500", "3200", "4000", "5000", "6400", "12800",
    "25600", "51200", "4294967295",
)

#: The body's own film-simulation enumeration, verbatim.
#: protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:137
#:
#: The three filter members are **not** `+Ye Filter` — the camera prints
#: `Black & White+Ye Filter`, one choice string, no space around the `+`. This list
#: first carried the short forms, copied from a prose summary of the enumeration rather
#: than from the enumeration. The consequence was specific and bad: a recipe naming the
#: camera's real value would have been refused host-side as "not in the enumeration the
#: camera offered" — a refusal invented by the mock, for a value the camera accepts
#: (D064).
FILM_SIMULATION_CHOICES = (
    "PROVIA/Standard", "Velvia/Vivid", "ASTIA/Soft", "PRO Neg.Hi", "PRO Neg.Std",
    "Black & White", "Black & White+Ye Filter", "Black & White+R Filter",
    "Black & White+G Filter", "Sepia", "Classic Chrome",
)

#: The four `RANGE` recipe parameters, all identical on this body:
#: ``Bottom: -20  Top: 20  Step: 10`` — five positions, ±2 in the UI.
TONE_RANGE = dict(bottom=-20.0, top=20.0, step=10.0)

#: `DRangeMode` choices, verbatim. 65535 is `0xFFFF` = DR AUTO; the three numbers are
#: the displayed percentages. Note there is no 800 on this body.
DRANGE_CHOICES = ("65535", "100", "200", "400")

#: `NoiseReduction` choices, verbatim: five members in steps of 4096, which is why its
#: UI mapping is unestablished and a displayed value is refused rather than converted.
NOISE_REDUCTION_CHOICES = ("0", "4096", "8192", "12288", "16384")


class MockBackend(CameraBackend):
    """
    No camera. Classifies writes through the same taxonomy as the real backend.

    `profile_size` defaults to 119 — a `PC SHOOT FIXED` profile — so the control
    surface reads as live. Pass 4 to simulate `MTP(PTP)` and check that calling code
    correctly refuses to draw a writability conclusion from it (D009).
    """

    name = "mock (no camera)"

    def __init__(
        self,
        *,
        profile_size: int = 119,
        iso_choices: Sequence[str] = ISO_CHOICES_20261105,
        present: bool = True,
        session_scoped_iso: bool = True,
    ) -> None:
        self.profile_size = profile_size
        self.present = present
        self.session_scoped_iso = session_scoped_iso
        self._connected = False
        self._shutter_count = 48859  # last value read off the real body, 2026-11-07
        self._values: Dict[str, PropertyValue] = {
            ISO.key: PropertyValue(ISO.label, "1600", tuple(iso_choices), False, "RADIO"),
            SHUTTER_SPEED.key: PropertyValue(
                SHUTTER_SPEED.label, "1/250", ("1/15", "1/125", "1/250", "1/500"), False, "RADIO"
            ),
            EXPOSURE_PROGRAM.key: PropertyValue(
                EXPOSURE_PROGRAM.label, "M", ("M", "A", "S", "Action"), False, "RADIO"
            ),
            # One member, as the body reported on 2026-11-06. NOT a sign the property
            # is unreachable — the enumeration mirrors current state (D043).
            CAPTURE_MODE.key: PropertyValue(
                CAPTURE_MODE.label, "Self-timer", ("Self-timer",), False, "RADIO"
            ),
            WHITE_BALANCE.key: PropertyValue(
                WHITE_BALANCE.label, "Automatic",
                ("Automatic", "Daylight", "Shade", "Tungsten"), False, "RADIO",
            ),
            FILM_SIMULATION.key: PropertyValue(
                FILM_SIMULATION.label, "PROVIA/Standard", FILM_SIMULATION_CHOICES,
                False, "RADIO",
            ),
            SHUTTER_COUNT.key: PropertyValue(
                SHUTTER_COUNT.label, "48859", (), True, "TEXT"
            ),
            # --- the film-recipe surface, as the body enumerated it on 2026-11-06 ---
            # Present so a recipe apply can be developed and tested with no camera.
            # The four tone parameters are RANGE and carry bounds instead of choices;
            # a mock that gave them choice lists would validate recipes by a mechanism
            # the real camera does not use.
            HIGHLIGHT_TONE.key: PropertyValue(
                HIGHLIGHT_TONE.label, "0", (), False, "RANGE", **TONE_RANGE
            ),
            SHADOW_TONE.key: PropertyValue(
                SHADOW_TONE.label, "0", (), False, "RANGE", **TONE_RANGE
            ),
            COLOUR.key: PropertyValue(
                COLOUR.label, "0", (), False, "RANGE", **TONE_RANGE
            ),
            SHARPNESS.key: PropertyValue(
                SHARPNESS.label, "0", (), False, "RANGE", **TONE_RANGE
            ),
            DYNAMIC_RANGE.key: PropertyValue(
                DYNAMIC_RANGE.label, "100", DRANGE_CHOICES, False, "MENU"
            ),
            # 8192 is what the body read on a freshly factory-reset camera, i.e. the
            # wire value corresponding to the default "0 (normal)".
            NOISE_REDUCTION.key: PropertyValue(
                NOISE_REDUCTION.label, "8192", NOISE_REDUCTION_CHOICES, False, "MENU"
            ),
        }

    # --- connection -------------------------------------------------------------

    def connect(self) -> bool:
        if not self.present:
            self._connected = False
            return False
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False
        if self.session_scoped_iso:
            # F005: a host-written ISO does not survive the session ending. The real
            # body reverts to its own value, which is why the deliverable is "camera
            # plus attached controller" rather than "repaired camera".
            self._replace(ISO, "1600")

    @property
    def connected(self) -> bool:
        return self._connected

    # --- reads ------------------------------------------------------------------

    def get_property(self, spec: PropertySpec) -> Optional[PropertyValue]:
        if not self._connected:
            return None
        return self._values.get(spec.key)

    def enumerate_property(self, spec: PropertySpec) -> Sequence[str]:
        value = self.get_property(spec)
        return tuple(value.choices) if value else ()

    def get_camera_state(self) -> Optional[CameraState]:
        if not self._connected:
            return None
        return CameraState(
            properties={
                spec.key: self._values[spec.key]
                for spec in STATE_PROPERTIES
                if spec.key in self._values
            },
            tether_profile_size=self.profile_size,
            shutter_count=self._shutter_count,
            serial="59333130303415111953B03021E39A",
            firmware="5.52",
        )

    # --- writes -----------------------------------------------------------------

    def _replace(self, spec: PropertySpec, value: Optional[str]) -> None:
        old = self._values[spec.key]
        # Every field but `current` is carried over. Listing them rather than
        # reconstructing from the first five: dropping the range bounds here would make
        # a RANGE property validate on the first write and silently stop validating on
        # the second.
        self._values[spec.key] = PropertyValue(
            label=old.label,
            current=value,
            choices=old.choices,
            readonly=old.readonly,
            widget_type=old.widget_type,
            path=old.path,
            bottom=old.bottom,
            top=old.top,
            step=old.step,
        )

    def set_property(self, spec: PropertySpec, value: str) -> WriteResult:
        value = str(value)

        def result(outcome: Outcome, **kw) -> WriteResult:
            return WriteResult(prop=spec.key, requested=value, outcome=outcome, **kw)

        if spec.is_barred:
            return result(Outcome.BARRED, detail=spec.barred_reason or "")

        if not self._connected:
            return result(
                Outcome.INVALID, detail="not connected; nothing was sent"
            )

        current = self._values.get(spec.key)
        if current is None:
            return result(
                Outcome.UNVERIFIED, detail="property not present on this mock"
            )

        if current.readonly:
            return result(
                Outcome.REFUSED_BY_CAMERA,
                observed=current.current,
                ptp_code=0x2019,
                detail="the camera reports this property read-only",
            )

        if spec.key == CAPTURE_MODE.key:
            # Reproduce F020 exactly: libgphoto2 checks the value against its own copy
            # of the enumeration, fails to find it, and never transacts.
            if value not in current.choices:
                return result(
                    Outcome.REFUSED_BY_HOST,
                    observed=current.current,
                    detail=(
                        "libgphoto2 rejected the value against its own copy of the "
                        "camera's enumeration and never transacted — the camera was "
                        "not asked (F020)"
                    ),
                )

        # Tri-state: None means this property offered nothing to check against, and a
        # value is then sent rather than refused on no grounds (see
        # PropertyValue.accepts).
        if current.accepts(value) is False:
            if current.choices:
                detail = (
                    f"{value!r} is not in the enumeration the camera offered "
                    f"({len(current.choices)} members); gphoto2 gates on its own copy "
                    f"of that list and would not transact"
                )
            else:
                detail = (
                    f"{value!r} is outside the range the camera offered "
                    f"({current.bottom:g}..{current.top:g} step {current.step:g})"
                )
            return result(
                Outcome.REFUSED_BY_HOST, observed=current.current, detail=detail
            )

        self._replace(spec, value)
        return result(Outcome.CONFIRMED, observed=value)

    # --- release ----------------------------------------------------------------

    def trigger_capture(self) -> bool:
        """Advance the witness, so release-counting code has something to count."""
        if not self._connected:
            return False
        self._shutter_count += 1
        self._replace(SHUTTER_COUNT, str(self._shutter_count))
        return True
