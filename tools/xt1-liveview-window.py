#!/usr/bin/env python3
"""xt1-liveview-window.py — the X-T1's view in a window, updating while you shoot.

WHY
---
The LCD on this body cannot be trusted: on 9 November it went black while the camera
kept working and kept answering. `tools/xt1-liveview.sh` showed preview frames can be
pulled from it. This turns that into something you can actually frame with.

WHAT IT IS, HONESTLY
--------------------
libgphoto2's `--capture-preview` returns one 640x480 JPEG per call, and every call opens
its own PTP session. Measured on this machine, 9 November: 0.93-0.98 s per frame, so
about **1 frame per second**. That is enough to frame a shot and read exposure. It is
not a 60 fps viewfinder and it will feel laggy for anything moving.

Preview capture triggers NO shutter release and writes nothing to the camera, so this
runs safely beside anything that counts actuations (verified: the count held at 48861
across two runs).

FRONT ENDS
  GTK window  (python3-gi, already present on this machine)   <- default
  browser     (--serve, or when there is no display)          -> 127.0.0.1:PORT

USAGE
  tools/xt1-liveview-window.py                  open the window
  tools/xt1-liveview-window.py --serve          browser front end instead
  tools/xt1-liveview-window.py --selftest 3     capture 3 frames, no window, report rate
  tools/xt1-liveview-window.py --port 9000      choose the browser port (default 8765)

While the window is open it holds the camera's PTP lock about once a second, so close it
before running any other camera experiment.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GPHOTO = REPO / "tools" / "bin" / "xt1-gphoto2"


class State:
    """The last frame plus enough bookkeeping to report an honest rate."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.jpeg: bytes | None = None
        self.frames = 0
        self.failures = 0
        self.last_error = ""
        self.times: list[float] = []
        self.stop = threading.Event()

    def publish(self, data: bytes) -> None:
        with self.lock:
            self.jpeg = data
            self.frames += 1
            self.times.append(time.monotonic())
            del self.times[:-12]

    def fail(self, why: str) -> None:
        with self.lock:
            self.failures += 1
            self.last_error = why

    def fps(self) -> float:
        with self.lock:
            if len(self.times) < 2:
                return 0.0
            span = self.times[-1] - self.times[0]
            return (len(self.times) - 1) / span if span > 0 else 0.0

    def snapshot(self):
        with self.lock:
            return self.jpeg, self.frames, self.failures, self.last_error


def grab(workdir: Path) -> bytes | None:
    """Ask the camera for one preview frame. Returns JPEG bytes, or None.

    gphoto2 writes the preview under its own name (thumb_*.jpg), so the directory is
    cleared first and whatever JPEG appears is taken. The shell version assumed a name
    and lost the first frame to it; do not repeat that here.
    """
    for stale in workdir.glob("*.jpg"):
        try:
            stale.unlink()
        except OSError:
            pass
    try:
        subprocess.run(
            [str(GPHOTO), "--capture-preview", "--filename", str(workdir / "lv.jpg")],
            capture_output=True, timeout=30, check=False,
            # gphoto2 drops tmpfileXXXXXX in the CURRENT DIRECTORY, not beside
            # --filename, which is how a run left one in the repo root at 23:41.
            cwd=str(workdir),
        )
    except subprocess.TimeoutExpired:
        return None
    frames = sorted(workdir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
    if not frames:
        return None
    data = frames[-1].read_bytes()
    return data or None


def capture_loop(state: State, interval: float) -> None:
    with tempfile.TemporaryDirectory(prefix="xt1-lv-") as tmp:
        workdir = Path(tmp)
        while not state.stop.is_set():
            started = time.monotonic()
            data = grab(workdir)
            if data:
                state.publish(data)
            else:
                state.fail("no frame returned")
            wait = interval - (time.monotonic() - started)
            if wait > 0:
                state.stop.wait(wait)


def camera_label() -> str:
    """One cheap read for the title bar. Never fatal: the viewer works without it."""
    try:
        def current(prop: str) -> str:
            r = subprocess.run([str(GPHOTO), "--get-config", prop],
                               capture_output=True, text=True, timeout=20)
            return next((l.split(":", 1)[1].strip() for l in r.stdout.splitlines()
                         if l.startswith("Current:")), "?")
        return f"ISO {current('iso')} · {current('shuttercounter')} actuations"
    except Exception:
        return ""


# ------------------------------------------------------------------------------ GTK
def run_gtk(state: State, title: str) -> int:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

    win = Gtk.Window(title=title)
    win.set_default_size(660, 530)
    win.connect("destroy", Gtk.main_quit)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    image = Gtk.Image()
    status = Gtk.Label(label="waiting for the camera…", xalign=0)
    box.pack_start(image, True, True, 0)
    box.pack_start(status, False, False, 6)
    win.add(box)
    win.show_all()

    def on_key(_w, event):
        if event.keyval == Gdk.KEY_Escape:
            state.stop.set()
            Gtk.main_quit()
        return False

    win.connect("key-press-event", on_key)

    shown = {"n": -1, "size": (0, 0), "err": ""}

    def tick():
        data, frames, failures, err = state.snapshot()
        if data and frames != shown["n"]:
            loader = GdkPixbuf.PixbufLoader()
            try:
                loader.write(data)
                loader.close()
                pix = loader.get_pixbuf()
                if pix is not None:
                    image.set_from_pixbuf(pix)
                    shown["size"] = (pix.get_width(), pix.get_height())
                    shown["n"] = frames
            except Exception as exc:  # a torn JPEG must not close the window
                shown["err"] = str(exc)
                try:
                    loader.close()
                except Exception:
                    pass
        note = (f"{frames} frames · {state.fps():.1f} fps · "
                f"{shown['size'][0]}x{shown['size'][1]} · Esc to close")
        if err or shown["err"]:
            note += f" · problem: {(err or shown['err'])[:60]}"
        status.set_text(note)
        # stdout evidence, so a log can show the window is live without anyone looking
        if frames and frames % 10 == 0 and frames != shown.get("logged"):
            shown["logged"] = frames
            print(f"[{time.strftime('%H:%M:%S')}] {note}", flush=True)
        return True

    def _halt(*_):
        state.stop.set()
        Gtk.main_quit()

    signal.signal(signal.SIGTERM, _halt)
    signal.signal(signal.SIGINT, _halt)

    GLib.timeout_add(80, tick)
    print(f"window open: {title}", flush=True)
    try:
        Gtk.main()
    except KeyboardInterrupt:
        state.stop.set()
    state.stop.set()
    return 0 if state.frames else 1


# -------------------------------------------------------------------------- browser
PAGE = b"""<!doctype html><meta charset=utf-8>
<title>X-T1 live view</title>
<style>
  html,body{margin:0;background:#101010;color:#9fdc9f;font:13px monospace}
  #bar{padding:6px 10px;border-bottom:1px solid #222}
  img{display:block;margin:0 auto;max-width:100%}
</style>
<div id=bar>X-T1 live view &mdash; preview frames at about 1 fps, not video.</div>
<img src="/stream" alt="waiting for the camera">
"""


def run_server(state: State, port: int) -> int:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(PAGE)))
                self.end_headers()
                self.wfile.write(PAGE)
                return
            if self.path == "/frame":
                data = state.snapshot()[0]
                if not data:
                    self.send_error(503, "no frame yet")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            if self.path == "/stream":
                self.send_response(200)
                self.send_header("Content-Type",
                                 "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                last = None
                try:
                    while not state.stop.is_set():
                        data = state.snapshot()[0]
                        if data and data is not last:
                            last = data
                            self.wfile.write(
                                b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
                            self.wfile.flush()
                        else:
                            time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # tab closed: a normal way to stop watching
                return
            self.send_error(404)

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"open http://127.0.0.1:{port}/   (Ctrl+C to stop)", flush=True)

    # SIGTERM must actually stop this. Setting the event is not enough: serve_forever()
    # keeps looping, and the 23:41 test needed kill -9 because of it. shutdown() blocks
    # until the loop exits, so it cannot be called from the thread running it.
    def _stop(*_):
        state.stop.set()
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        httpd.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        state.stop.set()
    finally:
        httpd.server_close()
    state.stop.set()
    return 0 if state.frames else 1


# ------------------------------------------------------------------------- selftest
def selftest(n: int) -> int:
    if n < 1:
        print("error: --selftest needs a frame count of 1 or more", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="xt1-lv-test-") as tmp:
        workdir = Path(tmp)
        spans: list[float] = []
        got = 0
        for i in range(1, n + 1):
            started = time.monotonic()
            data = grab(workdir)
            spent = time.monotonic() - started
            spans.append(spent)
            if data:
                got += 1
                print(f"  frame {i}: {len(data):6d} bytes in {spent:5.2f}s")
            else:
                print(f"  frame {i}: none in {spent:5.2f}s")
    mean = sum(spans) / len(spans)
    print(f"\n{got}/{n} frames; mean {mean:.2f}s per frame (~{1/mean:.1f} fps ceiling)")
    return 0 if got else 1


def have_gtk() -> bool:
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401
        return True
    except Exception:
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serve", action="store_true", help="browser front end")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--interval", type=float, default=0.0,
                    help="seconds to wait between frames (default: as fast as it goes)")
    ap.add_argument("--selftest", type=int, metavar="N",
                    help="capture N frames without a window and report the rate")
    args = ap.parse_args(argv)

    if not GPHOTO.exists():
        print(f"error: {GPHOTO} is missing — the pinned wrapper is required (D047)",
              file=sys.stderr)
        return 2
    if args.selftest is not None:
        return selftest(args.selftest)

    state = State()

    def bye(*_):
        state.stop.set()

    signal.signal(signal.SIGINT, bye)
    signal.signal(signal.SIGTERM, bye)

    threading.Thread(target=capture_loop, args=(state, args.interval),
                     daemon=True).start()

    if not args.serve and have_gtk():
        label = camera_label()
        return run_gtk(state, "X-T1 live view" + (f" — {label}" if label else ""))
    if not args.serve:
        print("no display or no GTK here — using the browser front end", flush=True)
    return run_server(state, args.port)


if __name__ == "__main__":
    sys.exit(main())
