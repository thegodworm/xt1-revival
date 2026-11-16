"""Device layer for the X-T1 Shoot Desk.

WHY THIS FILE IS SEPARATE FROM THE UI
-------------------------------------

The desk must run with no camera at all: the body is currently in service mode
(``04cb:ff80``, F087) and in pieces, and the project's honesty rules say a demo must
never look like a measurement. So there are two devices behind one small interface,
and the demo one is labelled as such everywhere it surfaces.

WHAT CAN BE WRITTEN
-------------------

Only the properties the bridge's allowlist carries, each with a stated reason:

* ``0x500F`` ISO — CONFIRMED in EXIF (F005); session-scoped.
* ``0x500D`` shutter speed — hidden from DeviceInfo, but the working route (0xD219
  rejects GetDevicePropDesc with 0x200A). CONFIRMED at 1/500 (F005).
* ``0x500E`` exposure mode — M, A and S all CONFIRMED (F005).
* ``0xD207`` authority — Camera=1 / USB=2. libgphoto2 writes 2 at session open; this
  desk does the same and hands 1 back on a clean close. Without it the body keeps its
  own shutter and refuses host capture and preview (F045, and exp-39 on 2026-11-16).
* ``0xD208`` capture trigger — not advertised, but the documented Fuji sequence:
  ``0x0200`` (focus), ``InitiateCapture(0,0)``, poll ``0xD209``, then ``0x0304``
  (shoot), ``InitiateCapture(0,0)``. Taken from libgphoto2's vendored source
  (``reference/library.c``), the path that delivered F079's frame.

Every write is followed by a read-back, and a mismatch is reported as a failure. The
camera's own response code is always shown; a host-side refusal and a camera refusal
never share a message.

PREVIEW
-------

libgphoto2's Fuji branch fetches live view as a synthetic object at handle
``0x80000001``: GetObjectInfo, optionally InitiateOpenCapture(0x101C, 0, 0),
GetObject, then DeleteObject. It is in the vendored source at
``protocol/usb-ptp/reference/library.c``, ``camera_capture_preview``, case
``PTP_VENDOR_FUJI``. This module follows that sequence, including the open-capture
transaction id so live view can be closed with TerminateOpenCapture (0x1018).

It is **not yet proven from this code on this body**. Every failure is returned with
the camera's PTP response, so the first live run produces evidence rather than a
guess.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
BRIDGE = REPO / "host" / "python"

PREVIEW_HANDLE = 0x80000001
DPC_AUTHORITY = 0xD207          # Camera=1 / USB=2 handover
DPC_CAPTURE_TRIGGER = 0xD208    # not advertised; 0x0200 focus, 0x0304 shoot
DPC_AF_STATUS = 0xD209
TRIGGER_FOCUS = 0x0200
TRIGGER_SHOOT = 0x0304
DT_UINT16 = 0x0004

PROGRAM_LABELS = {
    0: "not defined",
    1: "Manual",
    2: "Auto",
    3: "Aperture priority",
    4: "Shutter priority",
    5: "Program",
    6: "Action",
    7: "Portrait",
    8: "Landscape",
}

#: key, PTP code, label, why this code and not another.
PROP_DEFS = (
    ("iso", 0x500F, "ISO",
     "0x500F ExposureIndex — write CONFIRMED in EXIF (F005); session-scoped"),
    ("shutter", 0x500D, "Shutter speed",
     "0x500D ExposureTime — hidden from DeviceInfo, write CONFIRMED at 1/500 (F005)"),
    ("program", 0x500E, "Exposure mode",
     "0x500E ExposureProgram — M/A/S CONFIRMED in EXIF (F005)"),
)

PROP_KEYS = tuple(key for key, *_ in PROP_DEFS)


@dataclass
class Prop:
    key: str
    code: int
    label: str
    why: str
    current: Any = None
    datatype: int = 0
    writable: bool = False
    form: int = 0
    enum: list[int] = field(default_factory=list)
    minimum: Any = None
    maximum: Any = None
    step: Any = None
    available: bool = True
    error: str = ""


# --------------------------------------------------------------- value presentation

def shutter_label(value: Any) -> str:
    """Render 0x500D the way the evidence supports, and no further.

    The one measured anchor is 6 349 604 shown by libgphoto2 as ``63 sec``
    (``exp02-pc-shoot-fixed-20261115-142127.summary.txt``), i.e. 10 microsecond
    units. Writes use the camera's own raw enumeration values; this only formats
    labels, so a wrong unit could mislabel a value but never send one.
    """
    if value is None:
        return "—"
    try:
        raw = int(value)
    except (TypeError, ValueError):
        return str(value)
    if raw <= 0:
        return f"raw {raw}"
    if raw >= 40_000:                      # 0.4 s and slower read better in seconds
        seconds = raw / 100_000
        if seconds >= 10:
            return f"{seconds:.0f}s"
        return f"{seconds:g}s"
    return f"1/{round(100_000 / raw)}"


def label_for(key: str, value: Any) -> str:
    if value is None:
        return "—"
    if key == "iso":
        return "Auto" if int(value) == 0xFFFFFFFF else str(int(value))
    if key == "shutter":
        return shutter_label(value)
    if key == "program":
        return PROGRAM_LABELS.get(int(value), f"mode {int(value)}")
    return str(value)


def _demo_svg(frame: int) -> str:
    """A feed that cannot be mistaken for a photograph."""
    stamp = time.strftime("%H:%M:%S")
    hue = (frame * 11) % 360
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="hsl({hue},30%,20%)"/><stop offset="1" stop-color="#0a0b0d"/>
</linearGradient></defs>
<rect width="800" height="600" fill="url(#g)"/>
<rect x="24" y="24" width="752" height="552" fill="none" stroke="#e23b3b" stroke-opacity=".45"/>
<g stroke="#e23b3b" stroke-opacity=".8"><line x1="400" y1="270" x2="400" y2="330"/>
<line x1="370" y1="300" x2="430" y2="300"/></g>
<text x="44" y="62" fill="#f4f4f4" font-family="monospace" font-size="22">DEMO FEED — NO CAMERA</text>
<text x="44" y="90" fill="#b9b9b9" font-family="monospace" font-size="15">values are simulated; nothing is written</text>
<text x="44" y="548" fill="#9a9a9a" font-family="monospace" font-size="16">frame {frame:04d} · {stamp} · 800x600</text>
</svg>"""


# ------------------------------------------------------------------------- demo

class DemoCamera:
    """No USB. Seeded from this body's recorded enumerations, not tidy guesses."""

    mock = True
    authority = "demo"

    def __init__(self) -> None:
        self.model = "X-T1 (demo)"
        self.firmware = "5.52-demo"
        self.n_properties = 168
        self.profile = "PC SHOOT (demo)"
        self.battery: int | None = 87
        self.shots = 0
        self.props: dict[str, Prop] = {
            "iso": Prop(
                key="iso", code=0x500F, label="ISO", why=PROP_DEFS[0][3],
                current=400, datatype=0x0006, writable=True, form=2,
                enum=[200, 250, 320, 400, 500, 640, 800, 1000, 1250, 1600,
                      2000, 2500, 3200, 4000, 5000, 6400, 0xFFFFFFFF],
            ),
            "shutter": Prop(
                key="shutter", code=0x500D, label="Shutter speed", why=PROP_DEFS[1][3],
                current=200, datatype=0x0006, writable=True, form=2,
                enum=[25, 50, 100, 200, 400, 500, 800, 1000, 1600, 2000, 4000,
                      8000, 16000, 33333, 40000, 50000, 60000, 100000, 300000],
            ),
            "program": Prop(
                key="program", code=0x500E, label="Exposure mode", why=PROP_DEFS[2][3],
                current=1, datatype=0x0004, writable=True, form=2,
                enum=[1, 2, 3, 4],
            ),
        }
        self._seq = 0

    def open(self) -> None:
        """Nothing to open; the interface stays the same as the live camera's."""

    def set_value(self, key: str, value: int) -> tuple[bool, str]:
        prop = self.props.get(key)
        if prop is None:
            return False, f"{key} is not a desk property"
        if prop.enum and int(value) not in prop.enum:
            return False, f"{value} is not in the demo enumeration"
        prop.current = int(value)
        return True, f"demo: {prop.label} → {label_for(key, value)}"

    def capture(self) -> tuple[bool, str]:
        self.shots += 1
        return True, f"demo shutter fired (#{self.shots}); nothing was written"

    def preview(self) -> tuple[bytes, str]:
        self._seq += 1
        return _demo_svg(self._seq).encode(), "image/svg+xml"

    def stop_preview(self) -> None:
        pass

    def close(self) -> None:
        pass


# ------------------------------------------------------------------------- live

class PtpCamera:
    """The body, over ``xt1bridge.ptp_usb`` (libusb1, no libgphoto2)."""

    mock = False

    def __init__(self) -> None:
        if str(BRIDGE) not in sys.path:
            sys.path.insert(0, str(BRIDGE))
        try:
            from xt1bridge import ptp as bridge_ptp
            from xt1bridge.ptp_usb import HostRefusal, PTPDevice, PTPTransportError
        except ImportError as exc:  # pragma: no cover - depends on the host
            raise RuntimeError(
                "libusb1/xt1bridge is not importable by this interpreter. Run the "
                "desk with the project's venv (it has libusb1), or `pip install "
                "libusb1`. The demo mode does not need it."
            ) from exc

        self._ptp = bridge_ptp
        self._HostRefusal = HostRefusal
        self._PTPTransportError = PTPTransportError
        self._dev = PTPDevice()
        self._preview_txn: int | None = None
        self.notes: list[str] = []
        self.authority = "?"
        self._authority_before: int | None = None
        self._authority_written = False
        self.shots = 0
        self.battery: int | None = None
        self.model = "Fujifilm X-T1"
        self.firmware = "?"
        self.n_properties = 0
        self.profile = "unknown"
        self.props: dict[str, Prop] = {}

    # ------------------------------------------------------------------ lifecycle

    def open(self) -> None:
        self._dev.open()
        info, _ = self._dev.get_device_info()
        self.model = info.model or self.model
        self.firmware = info.device_version or "?"
        self.n_properties = len(info.device_properties)

        if self.n_properties <= 8 and not info.capture_formats:
            self.profile = "MTP(PTP) storage"
        elif self.n_properties > 100:
            self.profile = "PC SHOOT (tethering)"
        else:
            self.profile = f"unrecognised ({self.n_properties} properties)"

        for key, code, label, why in PROP_DEFS:
            prop = Prop(key=key, code=code, label=label, why=why)
            try:
                desc, exchange = self._dev.get_prop_desc(code)
            except Exception as exc:  # PTPCodecError or transport
                prop.available = False
                prop.error = f"descriptor failed: {exc}"
            else:
                if desc is None:
                    prop.available = False
                    code_name = (f"0x{exchange.response_code:04x} "
                                 f"{self._ptp.response_name(exchange.response_code)}"
                                 if exchange.camera_answered else "no answer")
                    prop.error = f"camera: {code_name}"
                else:
                    prop.datatype = desc.datatype
                    prop.writable = desc.writable
                    prop.form = desc.form
                    prop.enum = list(desc.enum or [])
                    prop.minimum = desc.minimum
                    prop.maximum = desc.maximum
                    prop.step = desc.step
                    prop.current = desc.current
            self.props[key] = prop

        self._take_authority()
        self.battery = self._read_battery()

    def _read_battery(self) -> int | None:
        try:
            desc, _ = self._dev.get_prop_desc(0x5001)
            if desc is None:
                return None
            value, _ = self._dev.get_prop_value(0x5001, desc.datatype)
            return int(value)
        except Exception:
            return None

    def close(self) -> None:
        try:
            self.stop_preview()
        except Exception:
            pass
        self._hand_back_authority()
        self._dev.close()

    # ------------------------------------------------------------------- authority

    def _take_authority(self) -> None:
        """Take USB authority, exactly as libgphoto2 does at session open.

        Measured on 2026-11-16 (exp-39): at ``0xD207 = 1`` the body refuses a bare
        ``0x100E``; after writing ``2``, GetObjectInfo(0x80000001) returns
        InvalidObjectHandle, InitiateOpenCapture succeeds, GetObject returns a
        34 242-byte JPEG, and TerminateOpenCapture succeeds.
        """
        try:
            desc, exchange = self._dev.get_prop_desc(DPC_AUTHORITY)
        except Exception as exc:
            self.notes.append(f"authority: descriptor failed: {exc}")
            return
        if desc is None:
            self.notes.append("authority: 0xD207 not exposed; capture and preview may refuse")
            return

        self._authority_before = desc.current
        if desc.current == 2:
            self.authority = "USB (2)"
            return

        try:
            exchange = self._dev.set_prop_value(DPC_AUTHORITY, 2, desc.datatype)
        except Exception as exc:
            self.notes.append(f"authority: write failed: {exc}")
            return
        if not exchange.ok:
            self.notes.append(f"authority: camera refused 0xD207=2: {exchange.describe()}")
            return

        readback, _ = self._dev.get_prop_value(DPC_AUTHORITY, desc.datatype)
        if readback != 2:
            self.notes.append(f"authority: accepted but read back {readback!r}")
            return
        self._authority_written = True
        self.authority = "USB (2)"
        self.notes.append("authority: USB taken for this session (0xD207 = 2)")

    def _hand_back_authority(self) -> None:
        """Restore Camera authority on a clean close, as an ordinary session leaves it."""
        if not self._authority_written or self._authority_before != 1:
            return
        try:
            exchange = self._dev.set_prop_value(DPC_AUTHORITY, 1, DT_UINT16)
        except Exception as exc:
            self.notes.append(f"authority: hand-back failed: {exc}")
            return
        if exchange.ok:
            self.authority = "camera (1)"
            self.notes.append("authority: handed back to the camera (0xD207 = 1)")
        else:
            self.notes.append(f"authority: hand-back refused: {exchange.describe()}")

    # -------------------------------------------------------------------- controls

    def set_value(self, key: str, value: int) -> tuple[bool, str]:
        prop = self.props.get(key)
        if prop is None:
            return False, f"{key} is not a desk property"
        if not prop.available:
            return False, f"{prop.label} is not available: {prop.error}"
        if not prop.writable:
            return False, f"{prop.label} is read-only per the camera's descriptor"
        try:
            exchange = self._dev.set_prop_value(prop.code, int(value), prop.datatype)
        except self._HostRefusal as exc:
            return False, f"this host refused: {exc}"
        if not exchange.camera_answered:
            return False, "no answer from the camera"
        if not exchange.ok:
            return False, (f"camera answered 0x{exchange.response_code:04x} "
                           f"{self._ptp.response_name(exchange.response_code)}")
        readback, _ = self._dev.get_prop_value(prop.code, prop.datatype)
        prop.current = readback
        if readback != int(value):
            return False, f"accepted, but read back {readback!r} instead of {value}"
        return True, f"{prop.label} → {label_for(key, readback)} (read back)"

    def capture(self) -> tuple[bool, str]:
        """The Fuji still sequence from libgphoto2, not a bare InitiateCapture.

        A bare ``0x100E`` is refused ``0x2019`` even by a healthy body (F045), which is
        exactly what the desk's first live run hit. ``reference/library.c`` does:
        set 0xD208=0x0200 (focus), initiate, poll 0xD209 AFStatus until it leaves 1,
        then set 0xD208=0x0304 (shoot) and initiate again.
        """
        exchange = self._dev.set_prop_value(
            DPC_CAPTURE_TRIGGER, TRIGGER_FOCUS, DT_UINT16)
        if not exchange.ok:
            return False, f"focus trigger refused: {exchange.describe()}"

        exchange = self._dev.transact(self._ptp.OP_INITIATE_CAPTURE, [0, 0])
        if not exchange.ok:
            return False, f"focus release refused: {exchange.describe()}"

        status: int | None = None
        deadline = time.monotonic() + 6.0
        while time.monotonic() < deadline:
            value, read = self._dev.get_prop_value(DPC_AF_STATUS, DT_UINT16)
            if read.ok:
                status = int(value)
                if status != 1:
                    break
            time.sleep(0.1)
        if status is None:
            return False, "AFStatus unreadable; shutter not sent"
        if status == 1:
            return False, "AFStatus stayed 1 (focus not completed); shutter not sent"
        if status == 3:
            return False, "AF failed (AFStatus 3); shutter not sent"

        exchange = self._dev.set_prop_value(
            DPC_CAPTURE_TRIGGER, TRIGGER_SHOOT, DT_UINT16)
        if not exchange.ok:
            return False, f"shoot trigger refused: {exchange.describe()}"

        exchange = self._dev.transact(self._ptp.OP_INITIATE_CAPTURE, [0, 0])
        if not exchange.ok:
            return False, f"shutter refused: {exchange.describe()}"

        self.shots += 1
        return True, ("shutter triggered via 0xD208 + 0x100E; the frame is left on the "
                      "camera, and one capture per session is this body's limit (F043)")

    # --------------------------------------------------------------------- preview

    def preview(self) -> tuple[bytes, str]:
        """One live-view JPEG via libgphoto2's Fuji object sequence."""
        if self._preview_txn is None:
            ready = False
            exchange = None
            for _ in range(10):
                exchange = self._dev.transact(
                    self._ptp.OP_GET_OBJECT_INFO, [PREVIEW_HANDLE])
                if exchange.ok:
                    ready = True
                    break
                if exchange.response_code != 0x2009:  # InvalidObjectHandle
                    raise RuntimeError(exchange.describe())
                time.sleep(0.005)

            if not ready:
                exchange = None
                for _ in range(5):
                    exchange = self._dev.transact(
                        self._ptp.OP_INITIATE_OPEN_CAPTURE, [0, 0])
                    if exchange.ok:
                        self._preview_txn = exchange.transaction_id
                        time.sleep(0.1)
                        break
                    time.sleep(0.2)
                if self._preview_txn is None:
                    detail = exchange.describe() if exchange else "no answer"
                    raise RuntimeError(f"no preview object; open capture: {detail}")

        exchange = None
        for _ in range(20):
            exchange = self._dev.transact(self._ptp.OP_GET_OBJECT, [PREVIEW_HANDLE])
            if exchange.ok and exchange.data:
                break
            if exchange.response_code in (0x2019, 0x200F):  # busy / too fast
                time.sleep(0.02)
                continue
            raise RuntimeError(exchange.describe())

        data = exchange.data if exchange else None
        if not data:
            raise RuntimeError("preview object returned no data")

        # Fuji sends the JPEG directly (FF D8 ... FF D9), but scan for the marker in
        # case a header appears — libgphoto2 does the same in save_jpeg_in_data.
        if not data.startswith(b"\xff\xd8"):
            start = data.find(b"\xff\xd8")
            if start < 0:
                raise RuntimeError(
                    f"preview data is not JPEG: {len(data)} bytes, starts {data[:4].hex()}")
            data = data[start:]

        # Keep the preview object alive between frames. libgphoto2 deletes it after
        # every frame; deleting it here made the second frame fetch a dead handle, and
        # leaving it in place is what lets one open stream serve the live loop.
        return data, "image/jpeg"

    def stop_preview(self) -> None:
        if self._preview_txn is None:
            return
        txn, self._preview_txn = self._preview_txn, None
        try:
            self._dev.transact(self._ptp.OP_TERMINATE_OPEN_CAPTURE, [txn])
        except Exception:
            pass
        try:
            self._dev.transact(self._ptp.OP_DELETE_OBJECT, [PREVIEW_HANDLE, 0])
        except Exception:
            pass
