#!/usr/bin/env python3
"""XT-1 Shoot Desk — a small browser control desk for PC SHOOT FIXED.

    python3 apps/xt1-shoot-desk/shoot_desk.py --demo
    python3 apps/xt1-shoot-desk/shoot_desk.py --selftest
    python3 apps/xt1-shoot-desk/shoot_desk.py            # live, needs libusb1

The UI is served on 127.0.0.1 and opened in the default browser. There is no native
toolkit: that is what makes it the same app on Linux, macOS and Windows, and this host
has no tkinter anyway.

WHAT IT TOUCHES
---------------
ISO (0x500F), shutter speed (0x500D) and exposure mode (0x500E) — all CONFIRMED
writable in this project's EXIF record (F005) — plus the USB authority handover
(0xD207), InitiateCapture (0x100E) and the Fuji capture trigger (0xD208), the sequence
libgphoto2 uses. No firmware, no calibration, no jig protocol, no 0xD201 write.

WHAT IT DOES NOT DO
-------------------
It does not download frames. In PC SHOOT FIXED the camera sends files to the host; this
desk fires the shutter and leaves the object where it is. The README says so plainly.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from camera import PROP_KEYS, DemoCamera, PtpCamera, label_for

APP = Path(__file__).resolve().parent
WEB = APP / "web"
REPO = APP.parents[1]


# ----------------------------------------------------------------------------- desk

class Desk:
    """State + one camera + one lock. The HTTP threads never touch PTP directly."""

    def __init__(self) -> None:
        self._lock = threading.Lock()          # state and log
        self._dev_lock = threading.RLock()     # camera operations
        self._cam: DemoCamera | PtpCamera | None = None
        self._live_on = False
        self._live_stop = threading.Event()
        self._burst_stop = threading.Event()
        self._burst: threading.Thread | None = None

        self._log_lines: deque[str] = deque(maxlen=250)
        self._preview = b""
        self._preview_mime = "image/jpeg"
        self._preview_seq = 0
        self._preview_error = ""
        self._shots = 0
        self._battery: int | None = None
        self._model = ""
        self._firmware = ""
        self._profile = ""
        self._n_props = 0
        self._mock = False
        self._connected = False
        self._busy = ""
        self._notice = ""

    # ------------------------------------------------------------------ bookkeeping

    def log(self, line: str) -> None:
        stamped = f"[{time.strftime('%H:%M:%S')}] {line}"
        with self._lock:
            self._log_lines.append(stamped)
        print(stamped, flush=True)

    def _set(self, **fields) -> None:
        with self._lock:
            for key, value in fields.items():
                setattr(self, "_" + key, value)

    # -------------------------------------------------------------------- lifecycle

    def connect(self, mode: str) -> tuple[bool, str]:
        if mode not in ("demo", "live"):
            return False, f"unknown mode {mode!r}"
        self._set(busy=f"opening {mode}")
        self.log(f"connect: {mode}")
        with self._dev_lock:
            self._close_locked()
            try:
                cam = DemoCamera() if mode == "demo" else PtpCamera()
                cam.open()
            except Exception as exc:
                self._set(connected=False, busy="", notice=str(exc), mock=False)
                self.log(f"connect failed: {exc}")
                return False, str(exc)

            self._cam = cam
            self._shots = 0
            self._preview = b""
            self._preview_seq = 0
            self._preview_error = ""
            self._battery = cam.battery
            for note in getattr(cam, "notes", []):
                self.log(note)
            if hasattr(cam, "notes"):
                cam.notes.clear()
            self._set(
                connected=True, mock=cam.mock, model=cam.model,
                firmware=cam.firmware, profile=cam.profile,
                n_props=cam.n_properties, busy="", notice="",
            )

        warning = ""
        if cam.profile.startswith("MTP"):
            warning = (
                "This is the MTP(PTP) card-reader profile. The tether controls are not "
                "exposed here — set MENU → CONNECTION SETTING → PC CONNECTION MODE → "
                "PC SHOOT FIXED, then reconnect."
            )
            self._set(notice=warning)
        self.log(f"connected: {cam.model} {cam.firmware} — {cam.profile}, "
                 f"{cam.n_properties} properties")
        return True, f"connected: {cam.model}"

    def disconnect(self) -> tuple[bool, str]:
        self.set_live(False)
        self.stop_burst()
        with self._dev_lock:
            self._close_locked()
        self.log("disconnected")
        return True, "disconnected"

    def _close_locked(self) -> None:
        cam, self._cam = self._cam, None
        if cam is not None:
            try:
                cam.close()
            except Exception as exc:
                self.log(f"close: {exc}")
            for note in getattr(cam, "notes", []):
                self.log(note)
        self._set(connected=False, mock=False, model="", firmware="", profile="",
                  n_props=0, battery=None, authority="")

    # --------------------------------------------------------------------- controls

    def _props_json(self) -> list[dict]:
        cam = self._cam
        if cam is None:
            return []
        out = []
        for key in PROP_KEYS:
            prop = cam.props.get(key)
            if prop is None:
                continue
            out.append({
                "key": prop.key,
                "code": f"0x{prop.code:04x}",
                "label": prop.label,
                "why": prop.why,
                "available": prop.available,
                "error": prop.error,
                "writable": prop.writable,
                "current": prop.current,
                "current_label": label_for(key, prop.current),
                "choices": [{"value": v, "label": label_for(key, v)}
                            for v in prop.enum],
                "min": prop.minimum,
                "max": prop.maximum,
                "step": prop.step,
            })
        return out

    def set_prop(self, key: str, value: int) -> tuple[bool, str]:
        with self._dev_lock:
            cam = self._cam
            if cam is None:
                return False, "connect first"
            try:
                ok, message = cam.set_value(key, value)
            except Exception as exc:
                ok, message = False, f"{type(exc).__name__}: {exc}"
            self.log(f"set {key}={value}: {message}")
            return ok, message

    def _shoot_once(self) -> tuple[bool, str]:
        with self._dev_lock:
            cam = self._cam
            if cam is None:
                return False, "not connected"
            try:
                ok, message = cam.capture()
            except Exception as exc:
                ok, message = False, f"{type(exc).__name__}: {exc}"
            self._shots = cam.shots
            self._set(shots=cam.shots)
        self.log(f"shoot: {message}")
        return ok, message

    def start_burst(self, count: int, interval: float) -> tuple[bool, str]:
        if self._burst is not None and self._burst.is_alive():
            return False, "a burst is already running"
        count = max(1, min(int(count), 50))
        interval = max(0.0, min(float(interval), 60.0))
        self._burst_stop.clear()
        self._burst = threading.Thread(
            target=self._burst_loop, args=(count, interval), daemon=True)
        self._burst.start()
        self.log(f"burst: {count} frame(s), {interval:g}s apart")
        return True, f"burst started: {count} frame(s), {interval:g}s apart"

    def _burst_loop(self, count: int, interval: float) -> None:
        for i in range(count):
            if self._burst_stop.is_set():
                break
            self._shoot_once()
            if i < count - 1:
                self._burst_stop.wait(interval)
        self.log("burst finished" if not self._burst_stop.is_set() else "burst stopped")

    def stop_burst(self) -> tuple[bool, str]:
        self._burst_stop.set()
        return True, "burst stop requested"

    def set_live(self, on: bool) -> tuple[bool, str]:
        if on and self._cam is None:
            return False, "connect first"
        self._live_on = bool(on)
        self._set(live=bool(on))
        if not on:
            with self._dev_lock:
                cam = self._cam
                if cam is not None:
                    try:
                        cam.stop_preview()
                    except Exception as exc:
                        self.log(f"stop preview: {exc}")
            self.log("live view off")
            return True, "live view off"
        self._preview_error = ""
        self.log("live view on")
        return True, "live view on"

    # ---------------------------------------------------------------------- preview

    def preview_snapshot(self) -> tuple[bytes, str]:
        with self._lock:
            return self._preview, self._preview_mime

    def live_loop(self, stop: threading.Event) -> None:
        """One preview at a time, about 1 fps — the rate the gphoto2 path measured."""
        while not stop.wait(0.35):
            if not self._live_on or self._cam is None:
                continue
            if not self._dev_lock.acquire(blocking=False):
                continue
            error = ""
            try:
                cam = self._cam
                if cam is None:
                    continue
                try:
                    data, mime = cam.preview()
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                else:
                    with self._lock:
                        self._preview = data
                        self._preview_mime = mime
                        self._preview_seq += 1
                        self._preview_error = ""
            finally:
                self._dev_lock.release()

            if error:
                with self._lock:
                    changed = error != self._preview_error
                    self._preview_error = error
                if changed:
                    self.log(f"preview: {error}")
            stop.wait(0.55)

    # ---------------------------------------------------------------------- snapshot

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "connected": self._connected,
                "mock": self._mock,
                "busy": self._busy,
                "notice": self._notice,
                "model": self._model,
                "firmware": self._firmware,
                "profile": self._profile,
                "n_props": self._n_props,
                "authority": getattr(self._cam, "authority", "") if self._cam else "",
                "battery": self._battery,
                "shots": self._shots,
                "live": self._live_on,
                "preview_seq": self._preview_seq,
                "preview_mime": self._preview_mime,
                "preview_error": self._preview_error,
                "props": self._props_json(),
                "log": list(self._log_lines),
            }


# ---------------------------------------------------------------------------- http

def make_handler(desk: Desk):
    class Handler(BaseHTTPRequestHandler):
        server_version = "XT1ShootDesk/0.1"

        def log_message(self, *args):  # keep the console for the desk's own log
            pass

        # ------------------------------------------------------------------ helpers

        def _send(self, status: int, body: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, obj: dict, status: int = 200) -> None:
            self._send(status, json.dumps(obj).encode(), "application/json")

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                return {}
            return data if isinstance(data, dict) else {}

        # --------------------------------------------------------------------- GET

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                try:
                    body = (WEB / "index.html").read_bytes()
                except OSError as exc:
                    self._json({"ok": False, "message": str(exc)}, 500)
                    return
                self._send(200, body, "text/html; charset=utf-8")
                return
            if path == "/api/state":
                self._json(desk.snapshot())
                return
            if path == "/api/preview":
                data, mime = desk.preview_snapshot()
                if not data:
                    self._json({"ok": False, "message": "no preview frame yet"}, 503)
                    return
                self._send(200, data, mime)
                return
            if path == "/api/log":
                state = desk.snapshot()
                self._send(200, ("\n".join(state["log"]) + "\n").encode(),
                           "text/plain; charset=utf-8")
                return
            self._json({"ok": False, "message": "not found"}, 404)

        # -------------------------------------------------------------------- POST

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            data = self._body()
            if path == "/api/connect":
                ok, message = desk.connect(str(data.get("mode", "live")))
            elif path == "/api/disconnect":
                ok, message = desk.disconnect()
            elif path == "/api/set":
                try:
                    value = int(data.get("value"))
                    key = str(data.get("key"))
                except (TypeError, ValueError):
                    self._json({"ok": False, "message": "set needs key and integer value"}, 400)
                    return
                ok, message = desk.set_prop(key, value)
            elif path == "/api/shoot":
                try:
                    count = int(data.get("count", 1))
                    interval = float(data.get("interval", 0.0))
                except (TypeError, ValueError):
                    self._json({"ok": False, "message": "shoot needs numeric count/interval"}, 400)
                    return
                if count <= 1:
                    ok, message = desk._shoot_once()
                else:
                    ok, message = desk.start_burst(count, interval)
            elif path == "/api/stop-burst":
                ok, message = desk.stop_burst()
            elif path == "/api/live":
                ok, message = desk.set_live(bool(data.get("on")))
            else:
                self._json({"ok": False, "message": "not found"}, 404)
                return
            self._json({"ok": ok, "message": message})

    return Handler


# ------------------------------------------------------------------------- startup

def _venv_python() -> Path | None:
    candidates = []
    override = os.environ.get("XT1_PYTHON")
    if override:
        candidates.append(Path(override))
    candidates += [
        REPO.parent / ".venv-emu" / "bin" / "python",
        REPO.parent / ".venv-emu" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _ensure_libusb() -> None:
    """Re-exec once into an interpreter that has usb1, the way xt1-ptp.py does."""
    try:
        import usb1  # noqa: F401
        return
    except ImportError:
        pass
    if os.environ.get("XT1_DESK_REEXEC"):
        return
    candidate = _venv_python()
    if candidate is None:
        return
    os.environ["XT1_DESK_REEXEC"] = "1"
    os.execv(str(candidate), [str(candidate), os.path.abspath(__file__), *sys.argv[1:]])


def selftest() -> int:
    """No camera, no browser: exercise the demo path through the real HTTP API."""
    import urllib.request

    desk = Desk()
    ok, message = desk.connect("demo")
    if not ok:
        print(f"SELFTEST FAIL: {message}")
        return 1

    # main() starts this; the selftest builds its own Desk and must do the same,
    # otherwise "live view on" sets a flag nobody acts on.
    live_stop = threading.Event()
    threading.Thread(target=desk.live_loop, args=(live_stop,), daemon=True).start()

    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(desk))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    def get(path: str):
        with urllib.request.urlopen(base + path, timeout=10) as response:
            return response.status, response.headers.get("Content-Type"), response.read()

    def post(path: str, obj: dict) -> dict:
        request = urllib.request.Request(
            base + path, data=json.dumps(obj).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read())

    def wait_for(predicate, seconds: float = 8.0):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            state = json.loads(get("/api/state")[2])
            if predicate(state):
                return state
            time.sleep(0.1)
        return None

    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))
        if not condition:
            failures.append(name)

    try:
        status, ctype, body = get("/")
        check("index served", status == 200 and b"Shoot Desk" in body and "text/html" in ctype)

        state = json.loads(get("/api/state")[2])
        check("demo connected", state["connected"] and state["mock"])
        check("three controls", [p["key"] for p in state["props"]] == ["iso", "shutter", "program"])

        reply = post("/api/set", {"key": "iso", "value": 800})
        state = json.loads(get("/api/state")[2])
        iso = next(p for p in state["props"] if p["key"] == "iso")
        check("ISO write", reply["ok"] and iso["current"] == 800, iso["current_label"])

        reply = post("/api/set", {"key": "shutter", "value": 1000})
        state = json.loads(get("/api/state")[2])
        shutter = next(p for p in state["props"] if p["key"] == "shutter")
        check("shutter write", reply["ok"] and shutter["current"] == 1000,
              shutter["current_label"])

        post("/api/shoot", {"count": 3, "interval": 0.05})
        state = wait_for(lambda s: s["shots"] >= 3, 6)
        check("burst of 3", state is not None, f"shots={state['shots'] if state else '?'}")

        post("/api/live", {"on": True})
        state = wait_for(lambda s: s["preview_seq"] >= 1, 6)
        check("live preview frame", state is not None,
              f"seq={state['preview_seq'] if state else '?'}")

        try:
            status, ctype, body = get("/api/preview")
        except urllib.error.HTTPError as exc:
            status, ctype, body = exc.code, "", b""
        check("preview bytes", status == 200 and ctype.startswith("image/") and len(body) > 200,
              ctype or f"HTTP {status}")

        post("/api/live", {"on": False})
        reply = post("/api/disconnect", {})
        state = json.loads(get("/api/state")[2])
        check("disconnect", reply["ok"] and not state["connected"])
    finally:
        live_stop.set()
        server.shutdown()
        server.server_close()
        desk.disconnect()

    if failures:
        print(f"\nSELFTEST FAILED: {len(failures)} check(s)")
        return 1
    print("\nSELFTEST PASS — demo path, HTTP API and preview served.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true",
                        help="start connected to the demo camera (no USB)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind address (default: loopback only)")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--connect", action="store_true",
                        help="try the live camera at startup instead of waiting for the UI")
    parser.add_argument("--selftest", action="store_true",
                        help="exercise the demo path through the HTTP API and exit")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.demo:
        _ensure_libusb()

    desk = Desk()
    stop = threading.Event()
    threading.Thread(target=desk.live_loop, args=(stop,), daemon=True).start()

    try:
        httpd = ThreadingHTTPServer((args.host, args.port), make_handler(desk))
    except OSError as exc:
        print(f"error: cannot bind {args.host}:{args.port} — {exc}", file=sys.stderr)
        return 2

    # Connect after the server is up, so the page loads and can show the attempt.
    if args.demo:
        desk.connect("demo")
    elif args.connect:
        threading.Thread(target=desk.connect, args=("live",), daemon=True).start()

    url = f"http://{args.host}:{args.port}/"
    print(f"XT-1 Shoot Desk — {url}")
    print("  demo: choose 'Demo' in the UI; live: camera must be in PC SHOOT FIXED")
    print("  Ctrl+C to stop. Only one program can hold the camera's PTP session.")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("\nstopping…")
    finally:
        stop.set()
        httpd.server_close()
        desk.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
