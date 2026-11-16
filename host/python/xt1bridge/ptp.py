"""Pure PTP protocol codec — no USB, no I/O, no dependencies outside the stdlib.

WHY THIS EXISTS
---------------

F020 established, from 88 031 bytes of PTP debug trace across two sessions 22 hours
apart, that the ten `capturemode` write attempts recorded as "the camera refused" NEVER
REACHED THE CAMERA. libgphoto2 checks a requested value against the enumeration it
holds and returns without emitting `SetDevicePropValue` at all. So the camera has never
been asked whether it will change release mode — objective #2 rests on a door nobody
has knocked on.

F021 then closed both cheap routes around that: `--set-config-index` is fenced by the
same list, and the driver's `opcode` action has no way to send a data phase.

What is left is to speak PTP directly. That is this module's reason to exist, and the
scope is deliberately narrow: enough of PTP to read a property descriptor and to send
one `SetDevicePropValue` that no host-side list can veto.

WHAT IS HERE AND WHAT IS NOT
----------------------------

Here: container framing, the typed value codecs, the DeviceInfo and DevicePropDesc
parsers, and the response-code table. All pure functions over bytes.

Deliberately NOT here: USB. Keeping the codec free of I/O is not tidiness — it is the
only way this layer can be tested at all. The camera has been reachable for a few
minutes at a time across five days; a protocol layer that could only be exercised
against live hardware would be exercised approximately never. Every parser below is
tested against bytes recorded from this body or hand-built from the PTP spec.

AUTHORITY
---------

PIMA 15740:2000 (PTP) clauses 9 and 13 for the container, operation and response
codes; the vendor-extension codes are from libgphoto2's ptp.h as cited in F002.
Where this project has measured something that contradicts the spec, the measurement
wins and says so at the point of use.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any

# --------------------------------------------------------------------------- containers

CONTAINER_HEADER_LEN = 12

TYPE_COMMAND = 1
TYPE_DATA = 2
TYPE_RESPONSE = 3
TYPE_EVENT = 4

TYPE_NAMES = {
    TYPE_COMMAND: "command",
    TYPE_DATA: "data",
    TYPE_RESPONSE: "response",
    TYPE_EVENT: "event",
}

# ------------------------------------------------------------------------- operations

OP_GET_DEVICE_INFO = 0x1001
OP_OPEN_SESSION = 0x1002
OP_CLOSE_SESSION = 0x1003
OP_GET_OBJECT_INFO = 0x1008
OP_GET_OBJECT = 0x1009
OP_DELETE_OBJECT = 0x100B
OP_INITIATE_CAPTURE = 0x100E
OP_GET_DEVICE_PROP_DESC = 0x1014
OP_GET_DEVICE_PROP_VALUE = 0x1015
OP_SET_DEVICE_PROP_VALUE = 0x1016
OP_TERMINATE_OPEN_CAPTURE = 0x1018
OP_INITIATE_OPEN_CAPTURE = 0x101C

OPERATION_NAMES = {
    OP_GET_DEVICE_INFO: "GetDeviceInfo",
    OP_OPEN_SESSION: "OpenSession",
    OP_CLOSE_SESSION: "CloseSession",
    OP_GET_OBJECT_INFO: "GetObjectInfo",
    OP_GET_OBJECT: "GetObject",
    OP_DELETE_OBJECT: "DeleteObject",
    OP_INITIATE_CAPTURE: "InitiateCapture",
    OP_GET_DEVICE_PROP_DESC: "GetDevicePropDesc",
    OP_GET_DEVICE_PROP_VALUE: "GetDevicePropValue",
    OP_SET_DEVICE_PROP_VALUE: "SetDevicePropValue",
    OP_TERMINATE_OPEN_CAPTURE: "TerminateOpenCapture",
    OP_INITIATE_OPEN_CAPTURE: "InitiateOpenCapture",
}

# -------------------------------------------------------------------------- properties

# The two codes this project cares about, plus one safe read-only witness.
#
# 0x5001 BatteryLevel is the witness: it is the ONE property this body answers in every
# connection mode measured so far, including the MTP(PTP) storage profile (F004, and
# re-measured 2026-11-08 at 100%). That makes it the right target for proving a
# transport works without needing the camera to be in a shooting mode.
DPC_BATTERY_LEVEL = 0x5001
DPC_EXPOSURE_TIME = 0x500D           # shutter speed — hidden from DeviceInfo, write CONFIRMED (F005)
DPC_EXPOSURE_PROGRAM = 0x500E        # exposure mode — M/A/S CONFIRMED (F005)
DPC_EXPOSURE_INDEX = 0x500F          # ISO — standard PTP, write CONFIRMED (F005)
DPC_FUJI_RELEASE_MODE = 0xD201       # DRIVE — never actually asked (F020)
DPC_FUJI_PRIORITY_MODE = 0xD207      # Camera=1 / USB=2 handover
# 0xD208 is not advertised and has no name in the Fuji property list; libgphoto2 uses
# it as the still-capture trigger (0x0200 focus, 0x0304 shoot) around InitiateCapture.
DPC_FUJI_CAPTURE_TRIGGER = 0xD208
DPC_FUJI_AF_STATUS = 0xD209

PROPERTY_NAMES = {
    DPC_BATTERY_LEVEL: "BatteryLevel",
    DPC_EXPOSURE_TIME: "ExposureTime (shutter)",
    DPC_EXPOSURE_PROGRAM: "ExposureProgram (mode)",
    DPC_EXPOSURE_INDEX: "ExposureIndex (ISO)",
    DPC_FUJI_RELEASE_MODE: "Fuji ReleaseMode (DRIVE)",
    DPC_FUJI_PRIORITY_MODE: "Fuji PriorityMode",
    DPC_FUJI_CAPTURE_TRIGGER: "Fuji CaptureTrigger",
    DPC_FUJI_AF_STATUS: "Fuji AFStatus",
}

# --------------------------------------------------------------------- response codes

RC_OK = 0x2001
RC_DEVICE_PROP_NOT_SUPPORTED = 0x200A
RC_ACCESS_DENIED = 0x200F
RC_DEVICE_BUSY = 0x2019
RC_INVALID_DEVICE_PROP_FORMAT = 0x201B
RC_INVALID_DEVICE_PROP_VALUE = 0x201C

RESPONSE_NAMES = {
    0x2001: "OK",
    0x2002: "GeneralError",
    0x2003: "SessionNotOpen",
    0x2004: "InvalidTransactionID",
    0x2005: "OperationNotSupported",
    0x2006: "ParameterNotSupported",
    0x2007: "IncompleteTransfer",
    0x2008: "InvalidStorageID",
    0x2009: "InvalidObjectHandle",
    0x200A: "DevicePropNotSupported",
    0x200B: "InvalidObjectFormatCode",
    0x200C: "StoreFull",
    0x200D: "ObjectWriteProtected",
    0x200E: "StoreReadOnly",
    0x200F: "AccessDenied",
    0x2010: "NoThumbnailPresent",
    0x2011: "SelfTestFailed",
    0x2012: "PartialDeletion",
    0x2013: "StoreNotAvailable",
    0x2014: "SpecificationByFormatUnsupported",
    0x2015: "NoValidObjectInfo",
    0x2016: "InvalidCodeFormat",
    0x2017: "UnknownVendorCode",
    0x2018: "CaptureAlreadyTerminated",
    0x2019: "DeviceBusy",
    0x201A: "InvalidParentObject",
    0x201B: "InvalidDevicePropFormat",
    0x201C: "InvalidDevicePropValue",
    0x201D: "InvalidParameter",
    0x201E: "SessionAlreadyOpen",
    0x201F: "TransactionCancelled",
    0x2020: "SpecificationOfDestinationUnsupported",
}


def response_name(code: int) -> str:
    """Human name for a response code, never raising and never inventing one."""
    known = RESPONSE_NAMES.get(code)
    if known is not None:
        return known
    if 0xA000 <= code <= 0xAFFF:
        return f"VendorExtension(0x{code:04x})"
    return f"Unknown(0x{code:04x})"


# A response that means THE CAMERA CONSIDERED THE VALUE AND DECLINED IT. This set is the
# whole point of the module: these are the answers F020 showed we have never received,
# because nothing was ever sent. Distinguishing them from a transport failure or a
# host-side veto is what makes an objective-#2 verdict possible at all.
CAMERA_REFUSED_VALUE = frozenset({
    RC_INVALID_DEVICE_PROP_VALUE,
    RC_INVALID_DEVICE_PROP_FORMAT,
    RC_ACCESS_DENIED,
})


# ------------------------------------------------------------------------- data types

DT_INT8 = 0x0001
DT_UINT8 = 0x0002
DT_INT16 = 0x0003
DT_UINT16 = 0x0004
DT_INT32 = 0x0005
DT_UINT32 = 0x0006
DT_INT64 = 0x0007
DT_UINT64 = 0x0008
DT_INT128 = 0x0009
DT_UINT128 = 0x000A
DT_STR = 0xFFFF

_SCALAR_FORMATS = {
    DT_INT8: "<b",
    DT_UINT8: "<B",
    DT_INT16: "<h",
    DT_UINT16: "<H",
    DT_INT32: "<i",
    DT_UINT32: "<I",
    DT_INT64: "<q",
    DT_UINT64: "<Q",
}

DATATYPE_NAMES = {
    DT_INT8: "INT8", DT_UINT8: "UINT8",
    DT_INT16: "INT16", DT_UINT16: "UINT16",
    DT_INT32: "INT32", DT_UINT32: "UINT32",
    DT_INT64: "INT64", DT_UINT64: "UINT64",
    DT_INT128: "INT128", DT_UINT128: "UINT128",
    DT_STR: "STR",
}

FORM_NONE = 0
FORM_RANGE = 1
FORM_ENUM = 2


class PTPCodecError(ValueError):
    """Malformed bytes. Raised rather than guessed at.

    D037's lesson in protocol form: a parser that silently tolerates a short buffer
    produces a self-consistent structure anchored to nothing. Three of this project's
    retracted claims came from exactly that shape, so every length check below is
    fatal.
    """


def pack_container(ctype: int, code: int, transaction_id: int, payload: bytes = b"") -> bytes:
    """Frame one PTP container. `payload` is already-encoded parameters or data."""
    length = CONTAINER_HEADER_LEN + len(payload)
    return struct.pack("<IHHI", length, ctype, code, transaction_id) + payload


def pack_command(code: int, transaction_id: int, params: list[int] | tuple[int, ...] = ()) -> bytes:
    """Frame a command container. PTP allows at most five UINT32 parameters."""
    params = list(params)
    if len(params) > 5:
        raise PTPCodecError(f"PTP permits at most 5 command parameters, got {len(params)}")
    payload = b"".join(struct.pack("<I", p & 0xFFFFFFFF) for p in params)
    return pack_container(TYPE_COMMAND, code, transaction_id, payload)


@dataclass(frozen=True)
class Container:
    length: int
    ctype: int
    code: int
    transaction_id: int
    payload: bytes

    @property
    def params(self) -> list[int]:
        """Parameters, for command and response containers."""
        n = len(self.payload) // 4
        return list(struct.unpack_from("<" + "I" * n, self.payload, 0))

    @property
    def type_name(self) -> str:
        return TYPE_NAMES.get(self.ctype, f"unknown({self.ctype})")


def parse_container(buf: bytes) -> Container:
    """Parse one container header and the payload that follows it.

    A container whose declared length exceeds the buffer is an error, not a truncation
    to be papered over: a short read means the transfer did not complete, and that is a
    different outcome from any legitimate response.
    """
    if len(buf) < CONTAINER_HEADER_LEN:
        raise PTPCodecError(
            f"container shorter than its {CONTAINER_HEADER_LEN}-byte header: {len(buf)} bytes")
    length, ctype, code, txn = struct.unpack_from("<IHHI", buf, 0)
    if length < CONTAINER_HEADER_LEN:
        raise PTPCodecError(f"declared container length {length} < header length")
    if length > len(buf):
        raise PTPCodecError(
            f"declared container length {length} exceeds the {len(buf)} bytes received "
            "— the transfer did not complete")
    return Container(length, ctype, code, txn, buf[CONTAINER_HEADER_LEN:length])


# -------------------------------------------------------------- typed value codecs

def decode_value(data: bytes, offset: int, datatype: int) -> tuple[Any, int]:
    """Decode one typed value. Returns (value, new_offset)."""
    fmt = _SCALAR_FORMATS.get(datatype)
    if fmt is not None:
        size = struct.calcsize(fmt)
        if offset + size > len(data):
            raise PTPCodecError(
                f"{DATATYPE_NAMES.get(datatype, datatype)} needs {size} bytes at offset "
                f"{offset}, buffer has {len(data) - offset}")
        (value,) = struct.unpack_from(fmt, data, offset)
        return value, offset + size

    if datatype in (DT_INT128, DT_UINT128):
        if offset + 16 > len(data):
            raise PTPCodecError(f"128-bit value needs 16 bytes at offset {offset}")
        signed = datatype == DT_INT128
        value = int.from_bytes(data[offset:offset + 16], "little", signed=signed)
        return value, offset + 16

    if datatype == DT_STR:
        return decode_string(data, offset)

    raise PTPCodecError(f"unsupported PTP datatype 0x{datatype:04x}")


def encode_value(value: Any, datatype: int) -> bytes:
    """Encode one typed value for a data phase.

    Range is checked here rather than left to struct, so an out-of-range request fails
    on this host with a clear reason instead of becoming a malformed data phase that
    the camera answers with a confusing code. That is a host-side refusal and must be
    reported as one — never as the camera declining.
    """
    fmt = _SCALAR_FORMATS.get(datatype)
    if fmt is not None:
        try:
            return struct.pack(fmt, value)
        except struct.error as exc:
            raise PTPCodecError(
                f"{value!r} does not fit {DATATYPE_NAMES.get(datatype, datatype)}: {exc}"
            ) from exc

    if datatype in (DT_INT128, DT_UINT128):
        signed = datatype == DT_INT128
        try:
            return int(value).to_bytes(16, "little", signed=signed)
        except OverflowError as exc:
            raise PTPCodecError(f"{value!r} does not fit 128 bits: {exc}") from exc

    if datatype == DT_STR:
        return encode_string(str(value))

    raise PTPCodecError(f"unsupported PTP datatype 0x{datatype:04x}")


def decode_string(data: bytes, offset: int) -> tuple[str, int]:
    """PTP string: UINT8 character count (including the NUL), then UCS-2LE."""
    if offset >= len(data):
        raise PTPCodecError(f"string length byte past end of buffer at offset {offset}")
    nchars = data[offset]
    offset += 1
    if nchars == 0:
        return "", offset
    nbytes = nchars * 2
    if offset + nbytes > len(data):
        raise PTPCodecError(
            f"string declares {nchars} chars ({nbytes} bytes) at offset {offset}, "
            f"buffer has {len(data) - offset}")
    raw = data[offset:offset + nbytes]
    offset += nbytes
    text = raw.decode("utf-16-le", errors="replace")
    return text.rstrip("\x00"), offset


def encode_string(text: str) -> bytes:
    if text == "":
        return b"\x00"
    raw = (text + "\x00").encode("utf-16-le")
    return bytes([len(text) + 1]) + raw


def decode_uint16_array(data: bytes, offset: int) -> tuple[list[int], int]:
    """PTP array: UINT32 element count, then the elements."""
    if offset + 4 > len(data):
        raise PTPCodecError(f"array count needs 4 bytes at offset {offset}")
    (count,) = struct.unpack_from("<I", data, offset)
    offset += 4
    if count > 0xFFFF:
        raise PTPCodecError(f"implausible array count {count} — refusing to allocate")
    if offset + count * 2 > len(data):
        raise PTPCodecError(
            f"array declares {count} UINT16 at offset {offset}, buffer has "
            f"{len(data) - offset} bytes")
    values = list(struct.unpack_from("<" + "H" * count, data, offset))
    return values, offset + count * 2


# ----------------------------------------------------------------- property descriptor

@dataclass
class PropDesc:
    """A parsed GetDevicePropDesc payload.

    `writable` is the camera's OWN read-only/read-write flag, which is the authority
    D006 nominated after libgphoto2 was found appending 60 fabricated property codes to
    every Fuji body's DeviceInfo. It is reported as the camera's claim, not as proof a
    write will succeed — F005 recorded 0xD201 flagged read-write and every attempt
    refused, and F020 then showed those refusals were the host's. Both lessons apply:
    the flag is evidence about the camera's claim and nothing more.
    """

    code: int
    datatype: int
    writable: bool
    factory_default: Any
    current: Any
    form: int
    minimum: Any = None
    maximum: Any = None
    step: Any = None
    enum: list[Any] = field(default_factory=list)

    @property
    def name(self) -> str:
        return PROPERTY_NAMES.get(self.code, f"0x{self.code:04x}")

    @property
    def datatype_name(self) -> str:
        return DATATYPE_NAMES.get(self.datatype, f"0x{self.datatype:04x}")

    @property
    def form_name(self) -> str:
        return {FORM_NONE: "none", FORM_RANGE: "range", FORM_ENUM: "enum"}.get(
            self.form, f"unknown({self.form})")

    def describe(self) -> str:
        lines = [
            f"property   : 0x{self.code:04x}  {self.name}",
            f"datatype   : {self.datatype_name}",
            f"camera says: {'READ-WRITE' if self.writable else 'READ-ONLY'}",
            f"current    : {self.current!r}",
            f"factory    : {self.factory_default!r}",
            f"form       : {self.form_name}",
        ]
        if self.form == FORM_RANGE:
            lines.append(f"range      : {self.minimum!r} .. {self.maximum!r} step {self.step!r}")
        elif self.form == FORM_ENUM:
            lines.append(f"enumerates : {len(self.enum)} value(s)")
            for v in self.enum:
                mark = "  <- current" if v == self.current else ""
                lines.append(f"             {v!r}{mark}")
        return "\n".join(lines)


def parse_prop_desc(data: bytes) -> PropDesc:
    """Parse a GetDevicePropDesc data phase (PTP clause 13.3.1)."""
    if len(data) < 5:
        raise PTPCodecError(f"property descriptor too short: {len(data)} bytes")
    code, datatype = struct.unpack_from("<HH", data, 0)
    getset = data[4]
    offset = 5
    factory, offset = decode_value(data, offset, datatype)
    current, offset = decode_value(data, offset, datatype)
    if offset >= len(data):
        raise PTPCodecError("property descriptor ends before its form flag")
    form = data[offset]
    offset += 1

    desc = PropDesc(
        code=code, datatype=datatype, writable=bool(getset),
        factory_default=factory, current=current, form=form,
    )

    if form == FORM_RANGE:
        desc.minimum, offset = decode_value(data, offset, datatype)
        desc.maximum, offset = decode_value(data, offset, datatype)
        desc.step, offset = decode_value(data, offset, datatype)
    elif form == FORM_ENUM:
        if offset + 2 > len(data):
            raise PTPCodecError("enumeration form declares no count")
        (count,) = struct.unpack_from("<H", data, offset)
        offset += 2
        values = []
        for i in range(count):
            try:
                value, offset = decode_value(data, offset, datatype)
            except PTPCodecError as exc:
                raise PTPCodecError(
                    f"enumeration declares {count} values but ran out of bytes at "
                    f"element {i}: {exc}") from exc
            values.append(value)
        desc.enum = values
    elif form != FORM_NONE:
        # Not fatal: an unrecognised form flag leaves the trailing bytes unparsed, but
        # code / datatype / writable / current are already established above and are
        # what callers act on. Reporting an unknown form is better than refusing a
        # descriptor we have substantially understood.
        pass

    return desc


# --------------------------------------------------------------------- device info

@dataclass
class DeviceInfo:
    standard_version: int
    vendor_extension_id: int
    vendor_extension_version: int
    vendor_extension_desc: str
    functional_mode: int
    operations: list[int]
    events: list[int]
    device_properties: list[int]
    capture_formats: list[int]
    image_formats: list[int]
    manufacturer: str
    model: str
    device_version: str
    serial_number: str

    def describe(self) -> str:
        return "\n".join([
            f"manufacturer : {self.manufacturer}",
            f"model        : {self.model}",
            f"firmware     : {self.device_version}",
            f"serial       : {self.serial_number}",
            f"vendor ext   : 0x{self.vendor_extension_id:08x} {self.vendor_extension_desc}",
            f"operations   : {len(self.operations)}",
            f"properties   : {len(self.device_properties)}",
            f"capture fmts : {len(self.capture_formats)}",
        ])

    def supports_property(self, code: int) -> bool:
        """Whether the CAMERA's own DeviceInfo lists this property.

        D006/F004: libgphoto2 appends 60 property codes to every Fuji DeviceInfo, 44 of
        them commented as seen on an X-T3. This reads the camera's unmodified list,
        because nothing here goes through libgphoto2 — so a `False` is the camera's
        answer rather than a driver artifact.
        """
        return code in self.device_properties


def parse_device_info(data: bytes) -> DeviceInfo:
    """Parse a GetDeviceInfo data phase (PTP clause 5.5.1)."""
    if len(data) < 8:
        raise PTPCodecError(f"DeviceInfo too short: {len(data)} bytes")
    offset = 0
    (standard_version,) = struct.unpack_from("<H", data, offset); offset += 2
    (vendor_id,) = struct.unpack_from("<I", data, offset); offset += 4
    (vendor_version,) = struct.unpack_from("<H", data, offset); offset += 2
    vendor_desc, offset = decode_string(data, offset)
    (functional_mode,) = struct.unpack_from("<H", data, offset); offset += 2
    operations, offset = decode_uint16_array(data, offset)
    events, offset = decode_uint16_array(data, offset)
    properties, offset = decode_uint16_array(data, offset)
    capture_formats, offset = decode_uint16_array(data, offset)
    image_formats, offset = decode_uint16_array(data, offset)
    manufacturer, offset = decode_string(data, offset)
    model, offset = decode_string(data, offset)
    device_version, offset = decode_string(data, offset)
    serial_number, offset = decode_string(data, offset)
    return DeviceInfo(
        standard_version=standard_version,
        vendor_extension_id=vendor_id,
        vendor_extension_version=vendor_version,
        vendor_extension_desc=vendor_desc,
        functional_mode=functional_mode,
        operations=operations,
        events=events,
        device_properties=properties,
        capture_formats=capture_formats,
        image_formats=image_formats,
        manufacturer=manufacturer,
        model=model,
        device_version=device_version,
        serial_number=serial_number,
    )
