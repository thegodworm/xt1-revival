"""
Parsing gphoto2's text output.

Every pattern in this file was taken from a log in this repository that a real X-T1
produced, not from gphoto2's documentation. The fixture each one came from is named in
a comment, and host/python/tests/ feeds those same files back through this parser.

The hard part is not the config blocks. It is **attribution**: deciding which property
an error line is about, and which machine raised it.

Why that matters more than it sounds. On 2026-11-05 at 11:22:48 a single invocation
wrote `prioritymode` and `iso`. `prioritymode` was refused with 0x2019 and `iso`
landed — read back as 320 from a camera that had been at 6400 (F007). A classifier that
asks "were there any errors?" marks that whole session failed and loses the one write
that worked; it was in fact reported to the owner as a failure and had to be corrected.
So errors are matched to properties by label, PTP code or config key, and an error
about `prioritymode` is not evidence about `iso`.
"""

from __future__ import annotations

import enum
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from .outcomes import PropertyValue

# ---------------------------------------------------------------------------
# config blocks
# ---------------------------------------------------------------------------

_LABEL = re.compile(r"^Label:\s*(.*)$")
_READONLY = re.compile(r"^Readonly:\s*(\d+)\s*$")
_TYPE = re.compile(r"^Type:\s*(\S+)\s*$")
_CURRENT = re.compile(r"^Current:\s*(.*)$")
_CHOICE = re.compile(r"^Choice:\s*(\d+)\s*(.*)$")

#: A `RANGE` widget prints bounds instead of a choice list. Four of the eight
#: film-recipe parameters are RANGE — HighLightTone, ShadowTone, ColorMode and
#: Sharpness — and these three lines were previously parsed and discarded, which left
#: those four with nothing the host could validate a recipe value against.
#: protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/02-listall.txt:656
_BOTTOM = re.compile(r"^Bottom:\s*(-?[\d.]+)\s*$")
_TOP = re.compile(r"^Top:\s*(-?[\d.]+)\s*$")
_STEP = re.compile(r"^Step:\s*(-?[\d.]+)\s*$")

#: gphoto2 prints this for a property the camera has no value for. Observed on
#: `F-Number` with a manual adapted lens, which is this body's normal state.
#: logs/exp-18-write-boundary-20261106-160239/state-before.txt:14
NULL_LITERAL = "(null)"


_PATH = re.compile(r"^(/main/[\w/]+)\s*$")


def parse_config_entries(text: str) -> List[PropertyValue]:
    """
    Parse concatenated gphoto2 config output into a list, in the order printed.

    This is the primitive; `parse_config_blocks` and `index_by_path` are views over it.
    A list rather than a dict because neither key is unique in a full
    ``--list-all-config`` dump and discarding duplicates here would hide that.

    Blocks are terminated by ``END``, by the next ``Label:``, or by end of input. All
    three forms occur in this repo's logs: full output from `--get-config` ends each
    block with END
    (protocol/usb-ptp/logs/exp-10-unblock-20261105-113932/02-slow.txt:67), while
    filtered captures contain only Label/Current pairs with no END at all
    (protocol/usb-ptp/logs/exp-09-autoiso-113414/01-slow.txt). Requiring END would
    silently return nothing for the second kind — an empty parse that reads exactly
    like a camera that answered nothing.
    """
    out: List[PropertyValue] = []

    path: Optional[str] = None
    pending_path: Optional[str] = None
    label: Optional[str] = None
    current: Optional[str] = None
    saw_current = False
    choices: List[str] = []
    readonly: Optional[bool] = None
    widget: Optional[str] = None
    bottom: Optional[float] = None
    top: Optional[float] = None
    step: Optional[float] = None

    def flush() -> None:
        nonlocal label, current, saw_current, choices, readonly, widget, path
        nonlocal bottom, top, step
        if label is not None and saw_current:
            out.append(
                PropertyValue(
                    label=label,
                    current=current,
                    choices=tuple(choices),
                    readonly=readonly,
                    widget_type=widget,
                    path=path,
                    bottom=bottom,
                    top=top,
                    step=step,
                )
            )
        label, current, saw_current = None, None, False
        choices, readonly, widget, path = [], None, None, None
        bottom, top, step = None, None, None

    for raw in text.splitlines():
        line = raw.rstrip()

        if line.strip() == "END":
            flush()
            continue

        m = _PATH.match(line)
        if m:
            # A path line introduces the *next* block, so it must not be consumed as
            # part of the one currently open.
            flush()
            pending_path = m.group(1)
            continue

        m = _LABEL.match(line)
        if m:
            flush()
            label = m.group(1).strip()
            path, pending_path = pending_path, None
            continue

        if label is None:
            continue

        m = _CURRENT.match(line)
        if m:
            value = m.group(1).strip()
            # The empty string is a real value for a text property (Comment,
            # Copyright). "(null)" is the camera declining to answer. They must not
            # collapse onto each other.
            current = None if value == NULL_LITERAL else value
            saw_current = True
            continue

        m = _CHOICE.match(line)
        if m:
            choices.append(m.group(2).strip())
            continue

        m = _READONLY.match(line)
        if m:
            readonly = m.group(1) != "0"
            continue

        m = _TYPE.match(line)
        if m:
            widget = m.group(1)
            continue

        m = _BOTTOM.match(line)
        if m:
            bottom = float(m.group(1))
            continue

        m = _TOP.match(line)
        if m:
            top = float(m.group(1))
            continue

        m = _STEP.match(line)
        if m:
            step = float(m.group(1))
            continue

    flush()
    return out


def parse_config_blocks(text: str) -> Dict[str, PropertyValue]:
    """
    {label: PropertyValue}. **Later blocks win**, deliberately.

    A command of the form ``--set-config iso=320 --get-config iso`` prints the label
    once, but a restore step prints it twice; the last occurrence is the one that
    postdates the write, which is what D027 requires of any read used as evidence.
    """
    return {entry.label: entry for entry in parse_config_entries(text)}


def index_by_path(text: str) -> Dict[str, PropertyValue]:
    """
    {path: PropertyValue} for output that carries path lines (``--list-all-config``).

    Preferred over label indexing when available — see PropertyValue.path for why
    labels are not unique in a full dump.
    """
    return {
        entry.path: entry
        for entry in parse_config_entries(text)
        if entry.path is not None
    }


def parse_config_paths(text: str) -> List[str]:
    """
    Parse ``--list-config`` output: one ``/main/...`` path per line.

    Used only to size the tether profile (CameraState.tether_profile_size), which is
    how the PC CONNECTION MODE is established from the camera rather than from the
    owner (D050). Lines that are not paths — the wrapper banner, error text — are
    ignored.
    """
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith("/main/")
    ]


# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------


class ErrorKind(enum.Enum):
    #: The camera itself raised a PTP response code. This is the ONLY kind that may be
    #: attributed to the camera (D049).
    CAMERA_REFUSED = "camera_refused"
    #: libgphoto2 gave up before sending anything. F020: ten `capturemode` attempts
    #: produced zero 0x1016 requests on the wire.
    HOST_ABORTED = "host_aborted"
    #: Names neither machine. D049's central example.
    SET_FAILED_UNATTRIBUTED = "set_failed_unattributed"
    #: The read-back could not be performed, so no value is known.
    PROPERTY_NOT_FOUND = "property_not_found"
    #: We are talking to something that is not this camera — classically a mounted USB
    #: mass-storage device with a DCIM folder (D047). Not a camera answer at all.
    WRONG_DEVICE = "wrong_device"
    OTHER = "other"


@dataclass(frozen=True)
class GPhotoError:
    kind: ErrorKind
    text: str
    label: Optional[str] = None
    ptp_code: Optional[int] = None
    response_code: Optional[int] = None
    config_key: Optional[str] = None
    value: Optional[str] = None

    def concerns(self, *, key: str, label: Optional[str], ptp_code: Optional[int]) -> bool:
        """
        Whether this error is about the named property.

        Three independent identifiers because the three error forms each carry a
        different one: the camera refusal carries a label and a PTP code, the
        unattributed failure carries the config key, and the host-side abort carries
        only the rejected value (so it is matched by the key on its own line context).
        """
        if self.ptp_code is not None and ptp_code is not None:
            return self.ptp_code == ptp_code
        if self.label is not None and label is not None:
            return self.label.casefold() == label.casefold()
        if self.config_key is not None:
            return self.config_key.casefold() == key.casefold()
        return False


# "The property 'Priority Mode' / 0xd207 was not set (0x2019: PTP Device Busy)"
#   protocol/usb-ptp/logs/exp-09-autoiso-113414/01-slow.txt:2
_RE_CAMERA_REFUSED = re.compile(
    r"The property '(?P<label>[^']*)'\s*/\s*(?P<ptp>0x[0-9a-fA-F]+)\s+was not set\s*"
    r"\((?P<rc>0x[0-9a-fA-F]+)\s*:\s*(?P<msg>[^)]*)\)"
)

# "Failed to set new configuration value USB for configuration entry prioritymode."
#   protocol/usb-ptp/logs/exp-09-autoiso-113414/01-slow.txt:5
_RE_SET_FAILED = re.compile(
    r"Failed to set new configuration value (?P<value>.+) for configuration entry "
    r"(?P<key>[^.\s]+)\.?"
)

# "Property 'prioritymode' not found."
#   protocol/usb-ptp/logs/exp-07-rearm-20261105-112809/attempt-1.txt
_RE_NOT_FOUND = re.compile(r"Property '(?P<key>[^']*)' not found\.?")

# "_put_Genericu16Table [config.c:874](0): failed to find value Single in list"
#   protocol/usb-ptp/logs/exp-19-baseline-20261106-231749/10-drive-debug.txt:1024
# This is the signature of F020: the host rejected the value against its own copy of
# the camera's enumeration and never transacted. It only appears with --debug.
_RE_HOST_ABORT = re.compile(r"failed to find value (?P<value>.+?) in list")

# "This camera does not provide any configuration options."
# A flash drive correctly reporting it has no settings. Indistinguishable from the
# MTP(PTP) profile if read as a camera answer (D047).
_RE_WRONG_DEVICE = re.compile(
    r"This camera does not provide any configuration options\.?"
)


def parse_errors(text: str) -> List[GPhotoError]:
    """Extract every recognised error from combined stdout+stderr."""
    errors: List[GPhotoError] = []

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("*** Error ***"):
            continue

        m = _RE_CAMERA_REFUSED.search(line)
        if m:
            errors.append(
                GPhotoError(
                    kind=ErrorKind.CAMERA_REFUSED,
                    text=line,
                    label=m.group("label"),
                    ptp_code=int(m.group("ptp"), 16),
                    response_code=int(m.group("rc"), 16),
                )
            )
            continue

        m = _RE_HOST_ABORT.search(line)
        if m:
            errors.append(
                GPhotoError(
                    kind=ErrorKind.HOST_ABORTED,
                    text=line,
                    value=m.group("value").strip(),
                )
            )
            continue

        m = _RE_SET_FAILED.search(line)
        if m:
            errors.append(
                GPhotoError(
                    kind=ErrorKind.SET_FAILED_UNATTRIBUTED,
                    text=line,
                    config_key=m.group("key"),
                    value=m.group("value").strip(),
                )
            )
            continue

        m = _RE_NOT_FOUND.search(line)
        if m:
            errors.append(
                GPhotoError(
                    kind=ErrorKind.PROPERTY_NOT_FOUND,
                    text=line,
                    config_key=m.group("key"),
                )
            )
            continue

        if _RE_WRONG_DEVICE.search(line):
            errors.append(GPhotoError(kind=ErrorKind.WRONG_DEVICE, text=line))
            continue

    return errors


# ---------------------------------------------------------------------------
# status values
# ---------------------------------------------------------------------------


def parse_int(value: Optional[str]) -> Optional[int]:
    """
    Parse a camera-reported integer, returning None rather than raising.

    Used for `shuttercounter`, the independent witness for a release (D042). A
    witness that throws on unexpected input is a witness that takes the verdict with
    it, so an unreadable counter must become None — which forces the caller into
    INCONCLUSIVE rather than letting it read an absence as "the counter did not move".
    """
    if value is None:
        return None
    m = re.search(r"-?\d+", value)
    return int(m.group(0)) if m else None
