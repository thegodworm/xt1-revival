"""
xt1bridge — the Linux/Python control bridge for a Fujifilm X-T1 with dead dials.

Milestone 02. Stock camera firmware; nothing in this package writes firmware, touches
calibration memory, or speaks the service protocol.

Start here:

    from xt1bridge import MockBackend, GPhoto2CliBackend, Outcome

    with GPhoto2CliBackend() as cam:
        state = cam.get_camera_state()
        if state is None or not state.control_surface_live:
            ...                               # no verdict may be drawn (D009/D050)
        result = cam.set_iso("400")
        if result.outcome is Outcome.CONFIRMED:
            ...                               # and ONLY then

The one thing to know before using it: **a write never returns a bool.** See
`outcomes.py` — the module docstring explains why, and it is the reason this package
is shaped the way it is.
"""

from .backend import CameraBackend
from .classify import classify_write
from .gphoto2_cli import GPhoto2CliBackend, camera_on_bus
from .log import CommandLog
from .mock import MockBackend
from .outcomes import (
    CameraState,
    Outcome,
    PropertyValue,
    WriteNotConfirmed,
    WriteResult,
)
from .properties import REGISTRY, PropertySpec, spec_for, to_wire
from .recipe import Recipe, RecipeOutcome, RecipeResult

__all__ = [
    "CameraBackend",
    "CameraState",
    "CommandLog",
    "GPhoto2CliBackend",
    "MockBackend",
    "Outcome",
    "PropertySpec",
    "PropertyValue",
    "REGISTRY",
    "Recipe",
    "RecipeOutcome",
    "RecipeResult",
    "WriteNotConfirmed",
    "WriteResult",
    "camera_on_bus",
    "classify_write",
    "spec_for",
    "to_wire",
]

__version__ = "0.1.0"
