"""
The property registry — what this camera is known to have, and on whose authority.

Every entry cites where its facts came from. The authority for whether a property
exists and is writable is **the camera's own ``GetDevicePropDesc``**, never
libgphoto2's config listing: on Fuji bodies libgphoto2 appends 60 property codes to
*every* camera's DeviceInfo unconditionally, 44 of them commented "seen on xt3", and
this X-T1 rejects all 60 with ``0x200A PTP Device Prop Not Supported`` (D006, F004).

`ui_scale` is the multiplier from the recipe schema's displayed value to the wire
value. The directive's §6 example uses UI values (``"highlight": 1``) and the camera
takes ±20 in steps of 10, so most of the recipe surface is `10`.

`ui_scale = None` means **the mapping is not known and must not be invented.** Only
NoiseReduction is in that state, and the comment on it explains why guessing there
would produce a silently wrong photograph rather than an error.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class PropertySpec:
    #: The argument to ``--get-config`` / ``--set-config``. For the six recipe
    #: parameters with no named key this is the raw ``/main/other/<code>`` path —
    #: writing an invented name instead produces ``*** Error ***`` indistinguishable
    #: from a camera refusal (D016).
    key: str
    #: The label gphoto2 prints, used to locate the read-back block. Verified against
    #: protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt unless
    #: marked otherwise.
    label: str
    ptp_code: int
    name: str
    #: Confidence from the capability matrix, in the project's vocabulary.
    writable: str = "unknown"
    ui_scale: Optional[int] = 1
    #: Set when a write must not be attempted at all. See `BARRED` below.
    barred_reason: Optional[str] = None
    note: str = ""

    @property
    def is_barred(self) -> bool:
        return self.barred_reason is not None


# --- the control surface -----------------------------------------------------------

ISO = PropertySpec(
    key="iso",
    label="ISO Speed",
    ptp_code=0x500F,
    name="ISO",
    writable="confirmed",
    note=(
        "Objective #1. Confirmed in the EXIF of frames the camera took afterwards: "
        "400 and 200 on 2026-11-05 (F005). Session-scoped — the written value does "
        "NOT survive the PTP session ending, which is why the deliverable is "
        "'camera plus attached controller' and not 'repaired camera'. The accepted "
        "enumeration is dynamic and must be read live, never cached: 17 members on "
        "2026-11-05, 21 on 2026-11-06 (D043)."
    ),
)

SHUTTER_SPEED = PropertySpec(
    key="shutterspeed",
    label="Shutter Speed",
    ptp_code=0x500D,
    name="shutter speed",
    writable="confirmed",
    note=(
        "Confirmed at 1/500 in EXIF (F005). Hidden — the camera does not advertise "
        "0x500D in its DeviceInfo but answers GetDevicePropDesc for it and honours "
        "writes, which is why DeviceInfo is not the authority here. The "
        "Fuji-specific 0xD219 is the one that does NOT work: it rejects "
        "GetDevicePropDesc with 0x200A."
    ),
)

EXPOSURE_PROGRAM = PropertySpec(
    key="expprogram",
    label="Exposure Program",
    ptp_code=0x500E,
    name="exposure mode",
    writable="confirmed",
    note=(
        "M, A and S all landed (F005). Relevant to the owner's dead shutter-speed "
        "dial, which leaves the body stuck in Av: over the tether, full manual "
        "exposure is reachable regardless. Also the candidate remedy for the body "
        "landing in Toy Camera after a disconnect (F022) — untested from that state, "
        "which is the only state in which testing it would mean anything."
    ),
)

PRIORITY_MODE = PropertySpec(
    key="prioritymode",
    label="Priority Mode",
    ptp_code=0xD207,
    name="control priority",
    writable="confirmed",
    note=(
        "Camera-or-USB authority handover. NOT a precondition for a write: on "
        "2026-11-05 an ISO write landed while this property's write was refused "
        "with 0x2019 (F007). Entering PC SHOOT FIXED already asserts the handover, "
        "so the bridge does not set it by default — attempting it costs a round trip "
        "and, on a body that refuses writes intermittently, adds a failure that "
        "looks like the real one."
    ),
)

#: DRIVE. The honest state of objective #2.
CAPTURE_MODE = PropertySpec(
    key="capturemode",
    label="Still Capture Mode",
    ptp_code=0xD201,
    name="drive mode",
    writable="unknown",
    note=(
        "UNKNOWN, not disproved, and unreachable through this backend. Ten write "
        "attempts across two sessions 22 hours apart produced ZERO 0x1016 requests "
        "on the wire: libgphoto2 checks the requested value against its own copy of "
        "the camera's enumeration, fails to find it, and aborts host-side (F020, "
        "D049). F021 then closed both escape routes — --set-config-index resolves "
        "the index back into the same gated choice string, and /main/actions/opcode "
        "has no data-OUT phase to carry a value. So any attempt here will return "
        "REFUSED_BY_HOST, which is the correct and informative answer: it is this "
        "machine refusing, not the camera. Asking the camera needs a raw-PTP "
        "backend issuing 0x1016 directly — new code, not a flag."
    ),
)

# --- the film-recipe surface -------------------------------------------------------
# All eight verified to take effect in EXIF in one invocation on 2026-11-05 (F005),
# satisfying Milestone 06's dependency years earlier in the plan than expected.

WHITE_BALANCE = PropertySpec(
    key="whitebalance",
    label="WhiteBalance",
    ptp_code=0x5005,
    name="white balance",
    writable="confirmed",
)

FILM_SIMULATION = PropertySpec(
    key="filmsimulation",
    label="Film Simulation",
    ptp_code=0xD001,
    name="film simulation",
    writable="confirmed",
)

HIGHLIGHT_TONE = PropertySpec(
    key="/main/other/d320",
    label="HighLightTone",
    ptp_code=0xD320,
    name="highlight tone",
    writable="confirmed",
    ui_scale=10,
)

SHADOW_TONE = PropertySpec(
    key="/main/other/d321",
    label="ShadowTone",
    ptp_code=0xD321,
    name="shadow tone",
    writable="confirmed",
    ui_scale=10,
)

COLOUR = PropertySpec(
    key="/main/other/d008",
    label="ColorMode",
    ptp_code=0xD008,
    name="colour",
    writable="confirmed",
    ui_scale=10,
)

SHARPNESS = PropertySpec(
    key="/main/other/5015",
    label="Sharpness",
    ptp_code=0x5015,
    name="sharpness",
    writable="confirmed",
    ui_scale=10,
)

DYNAMIC_RANGE = PropertySpec(
    key="/main/other/d007",
    label="DRangeMode",
    ptp_code=0xD007,
    name="dynamic range",
    writable="confirmed",
    ui_scale=1,
    note="Written as the displayed number: 100 / 200 / 400.",
)

NOISE_REDUCTION = PropertySpec(
    key="/main/other/d01c",
    label="NoiseReduction",
    ptp_code=0xD01C,
    name="noise reduction",
    writable="confirmed",
    ui_scale=None,  # deliberately not 10 — see below
    note=(
        "The write WORKS; its value mapping is what is not established. Writing 0 "
        "produced 'Noise Reduction: +2 (strong)' in EXIF where a steps-of-10 scale "
        "predicts '0 (normal)' (F005). The camera's own enumeration explains why: "
        "it offers five members in steps of 4096 — 0, 4096, 8192, 12288, 16384 — "
        "not ±20 in steps of 10 "
        "(protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:670). "
        "Two anchors agree on a DESCENDING mapping: 0 -> +2 (strong) from that EXIF, "
        "and 8192 -> 0 (normal) from this property reading 8192 on a body freshly "
        "factory-reset to defaults. That is Inferred from two endpoints; 4096 and "
        "12288 have never been written and the direction rests on a single frame. "
        "So ui_scale is None and a UI-scale value is REFUSED rather than converted. "
        "Guessing here does not raise an error — it silently applies strong noise "
        "reduction to a recipe asking for low, which is precisely what directive "
        "§3.3 forbids."
    ),
)

# --- read-only status --------------------------------------------------------------

SHUTTER_COUNT = PropertySpec(
    key="shuttercounter",
    label="ShotCount",
    ptp_code=0xD154,
    name="shutter count",
    writable="read-only",
    note=(
        "The independent witness for any claim about a release (D021, D042). "
        "'I pressed it' is an attempt; an increment is an actuation. On 2026-11-06 "
        "five release attempts left this at 48849 and the release was correctly "
        "reported as inhibited rather than as the owner's button having failed."
    ),
)

FIRMWARE_VERSION = PropertySpec(
    key="/main/other/d153",
    label="FirmwareVersion",
    ptp_code=0xD153,
    name="firmware version",
    writable="read-only",
)

# --- barred ------------------------------------------------------------------------

SET_USB_MODE = PropertySpec(
    key="/main/other/d15d",
    label="SetUSBMode",
    ptp_code=0xD15D,
    name="PC connection mode",
    writable="barred",
    barred_reason=(
        "D017. This is the PC CONNECTION MODE setting itself — the difference "
        "between a 4-property storage profile and the 168-property control surface. "
        "A write could drop the camera into the storage profile mid-session, and the "
        "only recovery is asking the owner to walk the camera's menus by hand. On "
        "this body the owner's menu access is itself unreliable, so that recovery is "
        "not dependably available."
    ),
)


REGISTRY: Dict[str, PropertySpec] = {
    spec.key: spec
    for spec in (
        ISO,
        SHUTTER_SPEED,
        EXPOSURE_PROGRAM,
        PRIORITY_MODE,
        CAPTURE_MODE,
        WHITE_BALANCE,
        FILM_SIMULATION,
        HIGHLIGHT_TONE,
        SHADOW_TONE,
        COLOUR,
        SHARPNESS,
        DYNAMIC_RANGE,
        NOISE_REDUCTION,
        SHUTTER_COUNT,
        FIRMWARE_VERSION,
        SET_USB_MODE,
    )
}

#: The properties a `get_camera_state()` snapshot reads. Deliberately short: each one
#: costs a PTP round trip on a body that re-enumerates every few minutes, and a
#: snapshot that takes long enough to straddle a disconnect is a snapshot of two
#: different camera states.
STATE_PROPERTIES: Tuple[PropertySpec, ...] = (
    ISO,
    SHUTTER_SPEED,
    EXPOSURE_PROGRAM,
    CAPTURE_MODE,
    WHITE_BALANCE,
    FILM_SIMULATION,
    SHUTTER_COUNT,
)


def spec_for(key: str) -> PropertySpec:
    """Look up a spec, raising on an unknown key rather than inventing one."""
    try:
        return REGISTRY[key]
    except KeyError:
        raise KeyError(
            f"{key!r} is not a registered property. Writing an unregistered key "
            f"produces an error indistinguishable from a camera refusal (D016). Add "
            f"it to properties.py with its authority first."
        ) from None


def to_wire(spec: PropertySpec, ui_value: int) -> int:
    """
    Convert a recipe's displayed value to the camera's wire value.

    Raises for any property whose scale is not established. That is the entire reason
    this function exists rather than callers multiplying by 10 inline.
    """
    if spec.ui_scale is None:
        raise ValueError(
            f"{spec.name} ({spec.key}) has no established UI-to-wire mapping, so a "
            f"displayed value cannot be converted. Pass the camera's own enumerated "
            f"wire value instead. Reason: {spec.note}"
        )
    return ui_value * spec.ui_scale
