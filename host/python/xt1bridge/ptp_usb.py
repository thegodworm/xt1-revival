"""USB bulk transport for the PTP codec in `ptp.py`, via libusb1.

WHY A SEPARATE MODULE
---------------------

`ptp.py` is pure bytes and can be tested without hardware. This file cannot: it needs a
camera on a bus. Keeping the boundary sharp means the untestable part is as small as
possible, and that nothing in the testable part depends on libusb being importable.

WHY THIS IS NOT THE BRIDGE'S USUAL TRANSPORT
--------------------------------------------

`gphoto2_cli.py` remains the transport for everything that works. This one exists for
exactly one job that libgphoto2 structurally cannot do: emit a `SetDevicePropValue` for
a value its own enumeration does not contain (F020). Using it where libgphoto2 works
would trade a mature, well-tested driver for 300 lines written in an afternoon, which
would be a bad trade. The CLI therefore reaches for this only on the DRIVE path.

ACCESS
------

No sudo, no new udev rule. Measured 2026-11-08 20:22 on this host:

    crw-rw-r--+ 1 root plugdev /dev/bus/usb/003/004
    user:thegodworm:rw-

libgphoto2's own packaged udev rules tag camera devices for the logged-in seat, and the
camera's normal personality (04cb:02bf) inherits that. The jig personality (04cb:ff80)
needed rule 60-fujifilm-jig.rules because it presents a vendor-specific class that
those rules do not match; this one does not.

SAFETY
------

Writes are allowlisted BEFORE the transport opens, in the ff80-guard.sh pattern and for
the same reason: a camera that cannot be re-bought should not be one typo from a
property nobody has reasoned about. The allowlist holds shooting parameters plus the
two codes the Fuji capture path needs (authority and trigger), each with a stated
reason. Any code outside it is refused by this host and reported as a HOST refusal —
never as the camera declining, which is the distinction F020 exists to preserve.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from typing import Any

from . import ptp

XT1_VID = 0x04CB
XT1_PID_NORMAL = 0x02BF
XT1_PID_JIG = 0xFF80

# USB interface triple for still-image capture. F009 recorded the jig personality as
# 255/33/255 (vendor specific) against this, which is how the two are told apart at the
# descriptor level rather than by product id alone.
USB_CLASS_IMAGE = 6
USB_SUBCLASS_STILL = 1
USB_PROTOCOL_PIMA = 1


# --------------------------------------------------------------------- write allowlist

# Property codes this transport will send a value for: shooting parameters, the
# authority handover, and the Fuji capture trigger — each with its own reason.
#
# 0xD201 is the point of the exercise. The other two are here so the tool can
# demonstrate its own write path against something already CONFIRMED writable by an
# independent route (F005, EXIF-verified) before anyone reads a DRIVE result from it —
# a write path that has never succeeded at anything cannot support a negative.
WRITE_ALLOWLIST: dict[int, str] = {
    ptp.DPC_FUJI_RELEASE_MODE: "DRIVE / release mode — the property F020 showed is unasked",
    ptp.DPC_EXPOSURE_INDEX: "ISO — CONFIRMED writable via EXIF (F005); the control case",
    ptp.DPC_EXPOSURE_TIME: ("shutter speed — hidden from DeviceInfo but CONFIRMED at 1/500 in "
                            "EXIF (F005); 0xD219 is the code that does not work"),
    ptp.DPC_EXPOSURE_PROGRAM: "exposure mode — M, A and S all CONFIRMED in EXIF (F005)",
    ptp.DPC_FUJI_PRIORITY_MODE: "Camera/USB authority handover",
    ptp.DPC_FUJI_CAPTURE_TRIGGER: (
        "capture trigger — libgphoto2's Fuji still path writes 0x0200 (focus) then "
        "0x0304 (shoot) around InitiateCapture; this body refuses a bare 0x100E "
        "(F045), and the sequence is the one that delivered F079's frame"
    ),
}

# Explicitly barred, with the reason, so a refusal explains itself. Nothing in the
# normal PTP personality can reach firmware or calibration — those live behind the jig
# protocol and ff80-guard.sh — but a device-reset opcode is still a thing to not send to
# a body that is currently misbehaving.
WRITE_BARRED: dict[int, str] = {
    0x1010: "ResetDevice — not to be sent to a body with an unexplained fault",
    0x1011: "SelfTest — same",
    0x100F: "FormatStore — ERASES THE MEMORY CARD",
}


class PTPTransportError(RuntimeError):
    """The transport failed. Distinct from a camera response code by construction.

    This separation is the module's whole contract: a raised exception means the
    exchange did not complete, and a returned response code means the camera answered.
    Collapsing those two is the error class behind five retracted verdicts in this
    project, so they cannot share a return channel.
    """


class HostRefusal(PTPTransportError):
    """THIS HOST declined, before anything was sent. The camera was not asked.

    Reported with its own exit code so it can never be read as a camera refusal — the
    exact confusion F020 found in ten recorded `capturemode` attempts.
    """


@dataclass
class Exchange:
    """One completed PTP transaction, as evidence rather than as a boolean.

    `sent` is the load-bearing field. It is True only if the command container was
    written to the bus. A verdict about the camera requires `sent and response_code is
    not None`; anything else is a statement about this computer (D045).
    """

    operation: int
    params: list[int]
    sent: bool
    response_code: int | None
    response_params: list[int]
    data: bytes | None
    note: str = ""
    #: The PTP transaction id this exchange used. Needed by callers that pair an
    #: InitiateOpenCapture with TerminateOpenCapture (0x1018 takes this number).
    transaction_id: int = 0

    @property
    def ok(self) -> bool:
        return self.response_code == ptp.RC_OK

    @property
    def camera_answered(self) -> bool:
        return self.sent and self.response_code is not None

    @property
    def camera_refused_value(self) -> bool:
        return self.camera_answered and self.response_code in ptp.CAMERA_REFUSED_VALUE

    def describe(self) -> str:
        op = ptp.OPERATION_NAMES.get(self.operation, f"0x{self.operation:04x}")
        if not self.sent:
            return f"{op}: NOT SENT — {self.note or 'host declined'}"
        if self.response_code is None:
            return f"{op}: sent, no response read — {self.note or 'transport incomplete'}"
        return (f"{op}: camera answered 0x{self.response_code:04x} "
                f"{ptp.response_name(self.response_code)}")


class PTPDevice:
    """A PTP session over USB bulk endpoints.

    Use as a context manager. Opening claims the interface and opens a PTP session;
    closing closes the session and releases the interface, in that order, so the camera
    is not left holding a session this process has stopped answering — F007 recorded
    writes being refused for 20 minutes after our tooling crashed mid-tether, so an
    orderly close is not cosmetic.
    """

    def __init__(self, vid: int = XT1_VID, pid: int = XT1_PID_NORMAL,
                 timeout_ms: int = 8000, verbose: bool = False) -> None:
        self.vid = vid
        self.pid = pid
        self.timeout_ms = timeout_ms
        self.verbose = verbose
        self._ctx: Any = None
        self._handle: Any = None
        self._interface: int | None = None
        self._ep_in: int | None = None
        self._ep_out: int | None = None
        self._ep_event: int | None = None        # interrupt IN, where PTP events arrive
        self._max_packet_event = 64
        self._max_packet_in = 512
        self._txn = 0
        self._session_open = False
        self.transcript: list[str] = []

    # ------------------------------------------------------------------ bookkeeping

    def _log(self, line: str) -> None:
        self.transcript.append(line)
        if self.verbose:
            print(f"  ptp: {line}", flush=True)

    def _next_txn(self) -> int:
        self._txn += 1
        return self._txn

    # --------------------------------------------------------------------- lifecycle

    def __enter__(self) -> "PTPDevice":
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def open(self) -> None:
        try:
            import usb1  # noqa: PLC0415  (optional dependency, by design)
        except ImportError as exc:
            raise PTPTransportError(
                "python libusb1 is not importable by this interpreter.\n"
                "On this machine it is installed in the project venv beside the repo:\n"
                "  ../.venv-emu/bin/python  (XT1-Revival/.venv-emu)\n"
                "Run this tool with that interpreter, or `pip install libusb1`."
            ) from exc

        self._ctx = usb1.USBContext()
        self._ctx.open()

        device = None
        for candidate in self._ctx.getDeviceIterator(skip_on_error=True):
            if candidate.getVendorID() == self.vid and candidate.getProductID() == self.pid:
                device = candidate
                break
        if device is None:
            self._cleanup_context()
            raise PTPTransportError(
                f"no {self.vid:04x}:{self.pid:04x} device on the bus. "
                f"{'The camera may be in service mode (04cb:ff80), which runs no PTP at all.' if self.pid == XT1_PID_NORMAL else ''}"
            )

        self._log(f"device {self.vid:04x}:{self.pid:04x} at bus {device.getBusNumber()} "
                  f"addr {device.getDeviceAddress()}")

        # Locate the still-image interface rather than assuming interface 0. On this
        # body they coincide, but assuming it would be an unmeasured premise in the one
        # place a wrong guess looks like a dead camera.
        for configuration in device.iterConfigurations():
            for interface in configuration:
                for setting in interface:
                    if (setting.getClass() == USB_CLASS_IMAGE
                            and setting.getSubClass() == USB_SUBCLASS_STILL
                            and setting.getProtocol() == USB_PROTOCOL_PIMA):
                        self._interface = setting.getNumber()
                        for endpoint in setting:
                            attrs = endpoint.getAttributes() & 0x03
                            address = endpoint.getAddress()
                            if attrs == 0x03 and address & 0x80:   # interrupt IN = events
                                self._ep_event = address
                                self._max_packet_event = (
                                    endpoint.getMaxPacketSize() or 64)
                                continue
                            if attrs != 0x02:          # bulk only
                                continue
                            if address & 0x80:
                                self._ep_in = address
                                self._max_packet_in = endpoint.getMaxPacketSize() or 512
                            else:
                                self._ep_out = address
                        break
                if self._interface is not None:
                    break
            if self._interface is not None:
                break

        if self._interface is None or self._ep_in is None or self._ep_out is None:
            self._cleanup_context()
            raise PTPTransportError(
                "no USB interface with class 6 / subclass 1 / protocol 1 and a bulk "
                "IN+OUT pair. A device presenting 255/33/255 instead is in service mode."
            )

        self._log(f"interface {self._interface}, bulk in 0x{self._ep_in:02x}, "
                  f"out 0x{self._ep_out:02x}, max packet {self._max_packet_in}")

        try:
            self._handle = device.open()
        except Exception as exc:  # usb1.USBError and friends
            self._cleanup_context()
            raise PTPTransportError(
                f"could not open the device: {exc}\n"
                "If this is a permissions error, check that /dev/bus/usb/<bus>/<dev> "
                "carries an ACL for your user — libgphoto2's packaged udev rules "
                "normally provide one for the logged-in seat."
            ) from exc

        try:
            self._handle.claimInterface(self._interface)
        except Exception as exc:
            self._cleanup_handle()
            raise PTPTransportError(
                f"could not claim interface {self._interface}: {exc}\n"
                "Something else holds it — almost always GNOME's gvfs gphoto2 backend "
                "(D012). Release it with `tools/xt1-env.sh`'s xt1-reap-orphans, or "
                "`gio mount -u gphoto2://...`, then retry."
            ) from exc

        self._open_session()

    def _open_session(self) -> None:
        exchange = self.transact(ptp.OP_OPEN_SESSION, [1], expect_data=False)
        if exchange.response_code == ptp.RC_OK:
            self._session_open = True
            self._log("session 1 open")
            return
        if exchange.response_code == 0x201E:  # SessionAlreadyOpen
            # A session the camera thinks is still open from a previous process. Close
            # and reopen rather than proceeding on top of someone else's transaction
            # numbering.
            self._log("camera reports a session already open — closing and reopening")
            self.transact(ptp.OP_CLOSE_SESSION, [], expect_data=False)
            time.sleep(0.3)
            exchange = self.transact(ptp.OP_OPEN_SESSION, [1], expect_data=False)
            if exchange.response_code == ptp.RC_OK:
                self._session_open = True
                self._log("session 1 open after reopen")
                return
        raise PTPTransportError(
            f"OpenSession refused: 0x{exchange.response_code or 0:04x} "
            f"{ptp.response_name(exchange.response_code or 0)}")

    def close(self) -> None:
        if self._handle is not None and self._session_open:
            try:
                self.transact(ptp.OP_CLOSE_SESSION, [], expect_data=False)
                self._log("session closed")
            except PTPTransportError as exc:
                self._log(f"session close failed: {exc}")
            self._session_open = False
        self._cleanup_handle()

    def _cleanup_handle(self) -> None:
        if self._handle is not None:
            try:
                if self._interface is not None:
                    self._handle.releaseInterface(self._interface)
            except Exception:
                pass
            try:
                self._handle.close()
            except Exception:
                pass
            self._handle = None
        self._cleanup_context()

    def _cleanup_context(self) -> None:
        if self._ctx is not None:
            try:
                self._ctx.close()
            except Exception:
                pass
            self._ctx = None

    # ------------------------------------------------------------------ transactions

    def _read_container(self) -> ptp.Container:
        """Read one complete container, following it across as many transfers as needed."""
        assert self._handle is not None and self._ep_in is not None
        chunk = self._handle.bulkRead(self._ep_in, self._max_packet_in, self.timeout_ms)
        buf = bytearray(chunk)
        if len(buf) < ptp.CONTAINER_HEADER_LEN:
            raise PTPTransportError(
                f"first bulk read returned {len(buf)} bytes, shorter than a container header")
        (declared,) = struct.unpack_from("<I", buf, 0)
        # A data phase may declare 0xFFFFFFFF for unknown length. Nothing this tool
        # issues does that, so treat it as a protocol surprise rather than guessing.
        if declared == 0xFFFFFFFF:
            raise PTPTransportError("camera declared an unknown-length data phase; unsupported here")
        while len(buf) < declared:
            want = min(declared - len(buf), 512 * 1024)
            more = self._handle.bulkRead(self._ep_in, want, self.timeout_ms)
            if not more:
                raise PTPTransportError(
                    f"transfer stalled at {len(buf)} of {declared} declared bytes")
            buf.extend(more)
        return ptp.parse_container(bytes(buf[:declared]))

    def read_event(self, timeout_ms: int = 500):
        """Read one PTP event from the interrupt endpoint, or None on timeout.

        READ-ONLY: it reads the interrupt IN endpoint and sends nothing. Events are how
        the camera announces property changes, captures and vendor notifications. If a
        control produces any host-visible signal at all, it surfaces here. Returns a
        tuple (code, [params]) or None. The event CODE is the PTP event namespace
        (0x40xx standard, 0xC1xx vendor) — NOT the firmware's internal UI key code, which
        no USB channel exposes (0xD212 is unreadable; see docs/MENU-ROUTE-CHECK.md).
        """
        if self._handle is None or self._ep_event is None:
            return None
        try:
            import usb1  # noqa: PLC0415
            raw = self._handle.interruptRead(
                self._ep_event, self._max_packet_event, timeout_ms)
        except Exception as exc:  # usb1.USBErrorTimeout among them
            if exc.__class__.__name__ == "USBErrorTimeout":
                return None
            raise PTPTransportError(f"interrupt read failed: {exc}") from exc
        if not raw or len(raw) < ptp.CONTAINER_HEADER_LEN:
            return None
        c = ptp.parse_container(bytes(raw))
        nparams = len(c.payload) // 4
        params = list(struct.unpack_from("<%dI" % nparams, c.payload, 0)) if nparams else []
        return (c.code, params)

    def has_event_endpoint(self) -> bool:
        return self._ep_event is not None

    def transact(self, operation: int, params: list[int] | tuple[int, ...] = (),
                 data_out: bytes | None = None, expect_data: bool = False) -> Exchange:
        """Run one PTP transaction and return it as evidence.

        A camera response code is RETURNED, never raised. A transport failure is
        RAISED, never returned. Callers therefore cannot accidentally read a broken
        exchange as a camera answer.
        """
        if self._handle is None or self._ep_out is None:
            raise PTPTransportError("transport is not open")

        txn = self._next_txn()
        params = list(params)
        command = ptp.pack_command(operation, txn, params)
        opname = ptp.OPERATION_NAMES.get(operation, f"0x{operation:04x}")
        pretty = ", ".join(f"0x{p:04x}" for p in params)
        self._log(f"-> {opname}({pretty}) txn={txn}"
                  + (f" +{len(data_out)}B data" if data_out is not None else ""))

        self._handle.bulkWrite(self._ep_out, command, self.timeout_ms)
        sent = True

        if data_out is not None:
            payload = ptp.pack_container(ptp.TYPE_DATA, operation, txn, data_out)
            self._handle.bulkWrite(self._ep_out, payload, self.timeout_ms)
            self._log(f"-> data phase, {len(data_out)} byte(s): {data_out.hex()}")

        data: bytes | None = None
        container = self._read_container()
        if container.ctype == ptp.TYPE_DATA:
            data = container.payload
            self._log(f"<- data phase, {len(data)} byte(s)")
            container = self._read_container()
        elif expect_data:
            self._log(f"<- NO data phase (got {container.type_name}) where one was expected")

        # An event container can arrive interleaved. Skip past it rather than mistaking
        # it for the response to this command.
        guard = 0
        while container.ctype == ptp.TYPE_EVENT and guard < 8:
            self._log(f"<- event 0x{container.code:04x}, skipping")
            container = self._read_container()
            guard += 1

        if container.ctype != ptp.TYPE_RESPONSE:
            raise PTPTransportError(
                f"expected a response container, got {container.type_name} "
                f"code 0x{container.code:04x}")
        if container.transaction_id != txn:
            raise PTPTransportError(
                f"response transaction id {container.transaction_id} != request {txn} "
                "— the stream is out of step")

        self._log(f"<- 0x{container.code:04x} {ptp.response_name(container.code)}")
        return Exchange(
            operation=operation, params=params, sent=sent,
            response_code=container.code, response_params=container.params,
            data=data, transaction_id=txn,
        )

    # --------------------------------------------------------------- high-level reads

    def get_device_info(self) -> tuple[ptp.DeviceInfo, Exchange]:
        exchange = self.transact(ptp.OP_GET_DEVICE_INFO, [], expect_data=True)
        if not exchange.ok or exchange.data is None:
            raise PTPTransportError(
                f"GetDeviceInfo failed: {ptp.response_name(exchange.response_code or 0)}")
        return ptp.parse_device_info(exchange.data), exchange

    def get_prop_desc(self, code: int) -> tuple[ptp.PropDesc | None, Exchange]:
        """Read a property descriptor. A None descriptor with a response code is a real
        camera answer (typically DevicePropNotSupported) and must be reported as such."""
        exchange = self.transact(ptp.OP_GET_DEVICE_PROP_DESC, [code], expect_data=True)
        if not exchange.ok or exchange.data is None:
            return None, exchange
        return ptp.parse_prop_desc(exchange.data), exchange

    def get_prop_value(self, code: int, datatype: int) -> tuple[Any, Exchange]:
        exchange = self.transact(ptp.OP_GET_DEVICE_PROP_VALUE, [code], expect_data=True)
        if not exchange.ok or exchange.data is None:
            return None, exchange
        value, _ = ptp.decode_value(exchange.data, 0, datatype)
        return value, exchange

    # -------------------------------------------------------------- the one write path

    def set_prop_value(self, code: int, value: Any, datatype: int) -> Exchange:
        """Send SetDevicePropValue unconditionally — no host-side value check.

        THIS IS THE POINT OF THE MODULE. libgphoto2 compares the requested value against
        its own enumeration and returns without emitting anything; F020 proved that is
        what every recorded DRIVE "camera refusal" actually was. Here the value goes on
        the wire whatever the enumeration says, and the camera's own response code is
        the answer.

        The allowlist is checked first, and a rejection raises HostRefusal so it can
        never be logged as the camera declining.
        """
        if code in WRITE_BARRED:
            raise HostRefusal(
                f"REFUSED by this host: 0x{code:04x} — {WRITE_BARRED[code]}")
        if code not in WRITE_ALLOWLIST:
            allowed = ", ".join(f"0x{c:04x}" for c in sorted(WRITE_ALLOWLIST))
            raise HostRefusal(
                f"REFUSED by this host: 0x{code:04x} is not on the write allowlist.\n"
                f"Allowed: {allowed}\n"
                "Add it deliberately in ptp_usb.WRITE_ALLOWLIST with a stated reason.")

        payload = ptp.encode_value(value, datatype)
        self._log(f"SetDevicePropValue 0x{code:04x} <- {value!r} "
                  f"as {ptp.DATATYPE_NAMES.get(datatype, datatype)} ({payload.hex()}) "
                  "— sent WITHOUT a host-side enumeration check")
        return self.transact(ptp.OP_SET_DEVICE_PROP_VALUE, [code],
                             data_out=payload, expect_data=False)
